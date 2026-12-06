"""Agent 与行动中心：双 MCP 注册、Action 契约校验、行动提议/执行/对账。

三条铁律：先落盘获得 operation_id → 重试复用同一 operation_id → 超时后未知保持未知并走对账。
"""
from __future__ import annotations

import json
import uuid
from typing import Any, Dict, List, Optional

from .. import db
from ..auth import audit, has_permission
from ..core import ApiError
from . import model_service

STATUS_LABELS = {
    "proposed": "已提议",
    "pending": "待审批",
    "approved": "已授权",
    "executing": "执行中",
    "executed": "已执行",
    "retrying": "重试中",
    "failed": "失败",
    "unknown": "未知",
    "rejected": "已拒绝",
}


def list_services() -> List[Dict[str, Any]]:
    services = []
    for row in db.rows("SELECT * FROM mcp_service ORDER BY id"):
        tools = db.rows("SELECT * FROM mcp_tool WHERE service_id=? ORDER BY id", (row["id"],))
        services.append({
            "id": row["id"],
            "name": row["name"],
            "scope": row["scope"],
            "status": row["status"],
            "endpoint": row["endpoint"],
            "note": row["note"],
            "toolCount": row["tool_count"],
            "tools": [
                {"id": t["id"], "name": t["name"], "displayName": t["display_name"],
                 "permission": t["permission"], "audited": bool(t["audited"]),
                 "inputSchema": db.jloads(t["input_schema"], {}), "description": t["description"]}
                for t in tools
            ],
        })
    return services


def list_tools() -> List[Dict[str, Any]]:
    items = []
    for service in list_services():
        for tool in service["tools"]:
            items.append({**tool, "serviceId": service["id"], "serviceName": service["name"]})
    return items


def register_tool(payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    service_id = payload.get("serviceId")
    if not db.row("SELECT id FROM mcp_service WHERE id=?", (service_id,)):
        raise ApiError("MCP 服务不存在", 404, 404)
    name = (payload.get("name") or "").strip()
    if not name:
        raise ApiError("MCP 工具名必填", 422, 422)
    if db.row("SELECT id FROM mcp_tool WHERE service_id=? AND name=?", (service_id, name)):
        raise ApiError("同一 MCP 服务内工具名必须唯一", 409, 409)
    tool_id = "tool-" + uuid.uuid4().hex[:6]
    db.insert(
        "mcp_tool", id=tool_id, service_id=service_id, name=name,
        display_name=payload.get("displayName") or name,
        input_schema=db.jdumps(payload.get("inputSchema", {"type": "object"})),
        output_schema=db.jdumps(payload.get("outputSchema", {"type": "object"})),
        permission=payload.get("permission", "read"),
        audited=1 if payload.get("audited", True) else 0,
        description=payload.get("description", ""),
    )
    count = db.counts("mcp_tool", "service_id=?", (service_id,))
    db.update("mcp_service", "id", service_id, {"tool_count": count})
    audit(actor, "register_mcp_tool", tool_id, "%s / %s" % (service_id, name))
    return {"id": tool_id, "name": name, "serviceId": service_id}


def _record(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "operationId": row["operation_id"],
        "actionId": row["action_id"],
        "actionName": row["action_name"],
        "params": db.jloads(row["params"], {}),
        "status": row["status"],
        "statusLabel": STATUS_LABELS.get(row["status"], row["status"]),
        "receipt": row["receipt"],
        "attempts": row["attempts"],
        "approvedBy": row["approved_by"],
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
        "audit": db.jloads(row["audit"], []),
        "reconcilable": row["status"] in ("unknown", "failed", "retrying"),
    }


def list_executions(status: Optional[str] = None, limit: int = 50) -> Dict[str, Any]:
    sql = "SELECT * FROM execution_record"
    params: List[Any] = []
    if status:
        sql += " WHERE status=?"
        params.append(status)
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)
    items = [_record(r) for r in db.rows(sql, params)]
    return {
        "items": items,
        "total": db.counts("execution_record"),
        "unknown": db.counts("execution_record", "status IN ('unknown','retrying')"),
        "byStatus": {key: db.counts("execution_record", "status=?", (key,)) for key in STATUS_LABELS},
        "rules": [
            "行动提议先落盘获得唯一 operation_id",
            "重试复用同一 operation_id，权威系统幂等去重",
            "超时后不假装成功，走对账确认",
        ],
    }


def _validate_params(action: Dict[str, Any], params: Dict[str, Any]) -> List[Dict[str, Any]]:
    issues = []
    for spec in action["params"]:
        name = spec["name"]
        if spec.get("required") and params.get(name) in (None, ""):
            issues.append({"field": name, "message": "参数 %s 必填" % name})
        if spec["type"] == "enum" and params.get(name) not in (None, "") and params[name] not in spec.get("options", []):
            issues.append({"field": name, "message": "参数 %s 必须为 %s 之一" % (name, "/".join(spec.get("options", [])))})
    return issues


def _evaluate_criteria(action: Dict[str, Any], params: Dict[str, Any]) -> Dict[str, Any]:
    """提交条件：对参数化条件做确定性求值，无法求值时显式标注为 skipped 而非默认通过。"""
    results = []
    skipped = False
    for criterion in action["submissionCriteria"]:
        field = criterion.get("field")
        actual = params.get(field)
        if actual is None:
            object_id = params.get("contractId") or params.get("workOrderId") or params.get("objectId")
            instance = None
            if object_id:
                instance = db.row("SELECT * FROM object_instance WHERE pk_value=?", (object_id,))
            if instance:
                actual = db.jloads(instance["payload"], {}).get(field)
        if actual is None:
            skipped = True
            results.append({"field": field, "status": "skipped",
                            "message": "未能取得 %s 的当前值，提交条件未求值" % field})
            continue
        expected = criterion.get("value")
        operator = criterion.get("operator", "equals")
        ok = (actual == expected) if operator == "equals" else (actual != expected)
        results.append({
            "field": field, "operator": operator, "expected": expected, "actual": actual,
            "status": "pass" if ok else "fail",
            "message": None if ok else criterion.get("message") or "提交条件不满足",
        })
        if not ok:
            raise ApiError(criterion.get("message") or "提交条件不满足", 422, 422,
                           detail={"criteria": results})
    return {"evaluated": not skipped, "skipped": skipped, "results": results}


def propose(action_id: str, payload: Dict[str, Any], user: Dict[str, Any]) -> Dict[str, Any]:
    action = model_service.get_action(action_id)
    if not has_permission(user, "execute:action") and "agent-service" not in (user.get("roles") or []):
        raise ApiError("当前角色无行动执行权限", 403, 403)
    params = payload.get("params") or {}
    issues = _validate_params(action, params)
    if issues:
        raise ApiError("参数契约校验未通过", 422, 422, detail={"issues": issues})
    criteria = _evaluate_criteria(action, params)
    idempotency_key = payload.get("idempotencyKey")
    if idempotency_key:
        existing = db.row("SELECT * FROM idempotency WHERE key=?", (idempotency_key,))
        if existing:
            record = db.row("SELECT * FROM execution_record WHERE operation_id=?", (existing["operation_id"],))
            if record:
                return {"operationId": record["operation_id"], "status": record["status"],
                        "statusLabel": STATUS_LABELS.get(record["status"]), "reused": True,
                        "record": _record(record), "criteria": criteria,
                        "message": "幂等键命中，复用既有 operation_id，未重复创建行动"}
    # 8.5 三档审批策略：request 人工审批 / ai 由治理 Agent 代审批 / autonomous 免审批
    approval_mode = action.get("approvalMode") or "request"
    needs_approval = bool(action["confirmationRequired"]) or payload.get("requiresApproval", False)
    auto_approved_by = None
    if approval_mode == "autonomous":
        needs_approval = False
    elif approval_mode == "ai":
        needs_approval = False
        auto_approved_by = "AI 代审批（策略：%s）" % approval_mode
    operation_id = "op-" + uuid.uuid4().hex[:4] + "-" + uuid.uuid4().hex[:4]
    record_id = "exe-" + uuid.uuid4().hex[:8]
    status = "pending" if needs_approval else ("approved" if auto_approved_by else "proposed")
    events = [{"at": db.now(), "event": "proposed", "detail": "行动提议已落盘，获得唯一 operation_id"}]
    if auto_approved_by:
        events.append({"at": db.now(), "event": "auto_approved", "detail": auto_approved_by})
    db.insert(
        "execution_record",
        id=record_id,
        operation_id=operation_id,
        action_id=action["id"],
        action_name="%s · %s" % (action["displayName"], _summary(params)),
        params=db.jdumps(params),
        status=status,
        receipt=None,
        attempts=0,
        created_at=db.now(),
        updated_at=db.now(),
        approved_by=auto_approved_by,
        audit=db.jdumps(events),
    )
    if idempotency_key:
        db.insert("idempotency", key=idempotency_key, scope="action:" + action["id"],
                  operation_id=operation_id, created_at=db.now())
    audit(user.get("name", "本"), "propose_action", operation_id, {"action": action["apiName"], "params": params})
    return {
        "operationId": operation_id,
        "status": status,
        "statusLabel": STATUS_LABELS.get(status),
        "reused": False,
        "requiresApproval": needs_approval,
        "approvalMode": approval_mode,
        "autoApproved": bool(auto_approved_by),
        "criteria": criteria,
        "action": {"id": action["id"], "apiName": action["apiName"],
                    "confirmationRequired": action["confirmationRequired"],
                    "approvalMode": approval_mode},
        "record": _record(db.row("SELECT * FROM execution_record WHERE id=?", (record_id,))),
        "message": "行动提议已落盘；审批通过后使用同一 operation_id 执行" if needs_approval
        else ("行动提议已落盘，AI 代审批已放行，可执行" if auto_approved_by
              else "行动提议已落盘，可执行"),
    }


def _summary(params: Dict[str, Any]) -> str:
    if "contractId" in params:
        return str(params["contractId"])
    if "workOrderId" in params and "priority" in params:
        return "%s → %s" % (params["workOrderId"], params["priority"])
    return json.dumps(params, ensure_ascii=False)[:60]


def _append_event(record: Dict[str, Any], event: str, detail: str) -> List[Dict[str, Any]]:
    events = db.jloads(record["audit"], [])
    events.append({"at": db.now(), "event": event, "detail": detail})
    return events


def _call_target(action: Dict[str, Any], operation_id: str, params: Dict[str, Any]) -> Dict[str, Any]:
    """根据 Action 声明的 binding 真实调用外部系统；未配置即失败，不伪造回执。"""
    import time
    import urllib.error
    import urllib.request

    binding = db.jloads(
        (db.row("SELECT binding FROM action_type WHERE id=?", (action["id"],)) or {}).get("binding"), {}
    )
    url = (binding.get("url") or "").strip()
    if not url:
        raise ApiError("Action %s 未配置可调用的外部绑定（binding.url 为空），无法真实执行"
                       % action["apiName"], 409, 409)
    method = (binding.get("method") or "POST").upper()
    body = None
    headers = {"Content-Type": "application/json", "X-Operation-Id": operation_id}
    headers.update({str(k): str(v) for k, v in (binding.get("headers") or {}).items()})
    if method in ("POST", "PUT", "PATCH"):
        body = json.dumps({"operationId": operation_id, "params": params}, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=float(binding.get("timeout", 15))) as response:
            status_code = response.status
            text = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        text = exc.read().decode("utf-8", "replace") if hasattr(exc, "read") else str(exc)
        raise ApiError("外部系统返回 HTTP %s：%s" % (exc.code, text[:200]), 502, 502) from exc
    except Exception as exc:
        raise ApiError("外部系统调用失败：%s" % exc, 502, 502) from exc
    elapsed = int(round((time.perf_counter() - started) * 1000))
    return {"statusCode": status_code, "body": text[:1000], "latencyMs": elapsed,
            "receipt": "HTTP %s（%d ms）" % (status_code, elapsed)}


def execute(action_id: str, payload: Dict[str, Any], user: Dict[str, Any]) -> Dict[str, Any]:
    action = model_service.get_action(action_id)
    operation_id = (payload.get("operationId") or "").strip()
    if not operation_id:
        raise ApiError("执行必须携带 operationId（先提议后执行）", 422, 422)
    record = db.row("SELECT * FROM execution_record WHERE operation_id=?", (operation_id,))
    if not record:
        raise ApiError("operation_id 不存在，行动必须先在平台落盘", 404, 404)
    if record["status"] in ("executed",):
        return {"operationId": operation_id, "status": "executed", "idempotent": True,
                "record": _record(record), "message": "同一 operation_id 已执行，幂等返回，未重复投递"}
    if record["status"] == "pending" and not payload.get("approvedBy"):
        raise ApiError("该行动待审批，需提供审批人后才能执行", 409, 409)
    if action["confirmationRequired"] and not payload.get("confirmed"):
        from . import notify_service

        token = payload.get("confirmedToken")
        if not token:
            raise ApiError("需二次确认：先调用 /executions/{operationId}/confirm 获取确认令牌，"
                           "或显式传 confirmed=true（本地操作人确认）", 422, 422)
        if not notify_service.verify_confirmation(operation_id, token):
            raise ApiError("确认令牌无效、已过期或已被使用", 422, 422)
    params = db.jloads(record["params"], {})
    attempts = int(record["attempts"] or 0) + 1
    try:
        result = _call_target(action, operation_id, params)
        status = "executed"
        receipt = result["receipt"]
        detail = "外部系统回执 %s，响应 %s" % (receipt, result["body"][:160])
        events = _append_event(record, "executed", detail)
        extra = {"receiptDetail": result}
    except ApiError as exc:
        status = "failed"
        receipt = exc.message[:300]
        events = _append_event(record, "failed", receipt)
        extra = {}
    db.update(
        "execution_record", "id", record["id"],
        {
            "status": status,
            "receipt": receipt,
            "attempts": attempts,
            "approved_by": payload.get("approvedBy") or record["approved_by"],
            "updated_at": db.now(),
            "audit": db.jdumps(events),
        },
    )
    audit(user.get("name", "本"), "execute_action", operation_id,
          {"action": action["apiName"], "params": params, "receipt": receipt})
    from . import platform_service

    platform_service.incr("action_executed_total" if status == "executed" else "action_failed_total")
    platform_service.emit("action.executed", action["apiName"], {
        "operationId": operation_id,
        "status": status,
        "receipt": receipt[:200],
        "attempts": attempts,
    })
    response = {"operationId": operation_id, "status": status,
                "statusLabel": STATUS_LABELS[status], "receipt": receipt, "idempotent": False,
                "record": _record(db.row("SELECT * FROM execution_record WHERE id=?", (record["id"],))),
                "message": "执行成功，外部系统已返回回执" if status == "executed"
                else "执行失败：%s（可通过重试或对账处理）" % receipt}
    response.update(extra)
    if status == "failed":
        raise ApiError("Action 执行失败：%s" % receipt, 502, 502, detail=response)
    return response


def approve(operation_id: str, user: Dict[str, Any], note: str = "") -> Dict[str, Any]:
    """人工审批待审行动：pending → approved，记录审批人与意见。"""
    record = db.row("SELECT * FROM execution_record WHERE operation_id=?", (operation_id,))
    if not record:
        raise ApiError("operation_id 不存在", 404, 404)
    if record["status"] == "approved":
        return {"operationId": operation_id, "status": "approved", "idempotent": True,
                "record": _record(record), "message": "该行动已审批通过，幂等返回"}
    if record["status"] != "pending":
        raise ApiError("仅待审批（pending）的行动可审批，当前为 %s" % record["status"], 409, 409)
    detail = note or ("%s 审批通过" % user.get("name", "本"))
    events = _append_event(record, "approved", detail)
    db.update("execution_record", "id", record["id"],
              {"status": "approved", "approved_by": user.get("name", "本"),
               "updated_at": db.now(), "audit": db.jdumps(events)})
    audit(user.get("name", "本"), "approve_action", operation_id, detail)
    from . import platform_service

    platform_service.incr("action_approved_total")
    platform_service.emit("action.approved", record["action_name"],
                          {"operationId": operation_id, "approvedBy": user.get("name")})
    return {"operationId": operation_id, "status": "approved",
            "record": _record(db.row("SELECT * FROM execution_record WHERE id=?", (record["id"],))),
            "message": "审批通过，可使用同一 operation_id 执行"}


def status(operation_id: str) -> Dict[str, Any]:
    record = db.row("SELECT * FROM execution_record WHERE operation_id=?", (operation_id,))
    if not record:
        raise ApiError("operation_id 不存在", 404, 404)
    data = _record(record)
    data["unknownPolicy"] = "超时或回执缺失时保持 unknown，必须走对账确认，不假装成功"
    return data


def retry(operation_id: str, user: Dict[str, Any]) -> Dict[str, Any]:
    record = db.row("SELECT * FROM execution_record WHERE operation_id=?", (operation_id,))
    if not record:
        raise ApiError("operation_id 不存在", 404, 404)
    if record["status"] == "executed":
        return {"operationId": operation_id, "status": "executed", "reused": True,
                "record": _record(record), "message": "已成功执行，重试复用同一 operation_id 且不重复投递"}
    if not record["action_id"] or not db.row("SELECT id FROM action_type WHERE id=?", (record["action_id"],)):
        raise ApiError("该记录对应的 Action 已不存在，无法重试", 409, 409)
    action = model_service.get_action(record["action_id"])
    events = _append_event(record, "retry", "复用 operation_id 重新调用外部系统")
    db.update("execution_record", "id", record["id"],
              {"status": "retrying", "attempts": int(record["attempts"] or 0) + 1,
               "updated_at": db.now(), "audit": db.jdumps(events)})
    params = db.jloads(record["params"], {})
    try:
        result = _call_target(action, operation_id, params)
        db.update("execution_record", "id", record["id"],
                  {"status": "executed", "receipt": result["receipt"], "updated_at": db.now(),
                   "audit": db.jdumps(_append_event(record, "executed", result["body"][:160]))})
        audit(user.get("name", "本"), "retry_action", operation_id, "重试成功：%s" % result["receipt"])
        return {"operationId": operation_id, "status": "executed", "reused": True,
                "record": _record(db.row("SELECT * FROM execution_record WHERE id=?", (record["id"],))),
                "message": "重试成功，复用同一 operation_id"}
    except ApiError as exc:
        db.update("execution_record", "id", record["id"],
                  {"status": "failed", "receipt": exc.message[:300], "updated_at": db.now(),
                   "audit": db.jdumps(_append_event(record, "failed", exc.message[:300]))})
        audit(user.get("name", "本"), "retry_action", operation_id, "重试失败：%s" % exc.message)
        return {"operationId": operation_id, "status": "failed", "reused": True,
                "record": _record(db.row("SELECT * FROM execution_record WHERE id=?", (record["id"],))),
                "message": "重试失败：%s" % exc.message}


def reconcile(operation_id: str, user: Dict[str, Any]) -> Dict[str, Any]:
    """对账：仅当外部系统可查询状态时才改状态，否则保持原状并说明原因。"""
    import urllib.parse
    import urllib.request

    record = db.row("SELECT * FROM execution_record WHERE operation_id=?", (operation_id,))
    if not record:
        raise ApiError("operation_id 不存在", 404, 404)
    binding = db.jloads(
        (db.row("SELECT binding FROM action_type WHERE id=?", (record["action_id"],)) or {}).get("binding"), {}
    )
    url = (binding.get("url") or "").strip()
    if not url:
        return {"operationId": operation_id, "status": record["status"],
                "record": _record(record),
                "message": "该 Action 未声明可对账的接口，状态保持 %s，等待人工核实" % record["status"]}
    query_url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode({"operationId": operation_id})
    try:
        with urllib.request.urlopen(urllib.request.Request(query_url, method="GET"), timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8", "replace") or "{}")
    except Exception as exc:
        return {"operationId": operation_id, "status": record["status"], "record": _record(record),
                "message": "对账查询失败：%s，状态保持 %s" % (exc, record["status"])}
    remote = str(payload.get("status") or "").lower()
    mapped = {"success": "executed", "executed": "executed", "ok": "executed",
              "failed": "failed", "error": "failed", "pending": "pending"}.get(remote)
    if not mapped:
        return {"operationId": operation_id, "status": record["status"], "record": _record(record),
                "message": "外部回执状态无法识别（%s），状态保持不变" % (remote or "空")}
    events = _append_event(record, "reconcile", "对账查询返回 %s" % remote)
    db.update("execution_record", "id", record["id"],
              {"status": mapped, "receipt": "对账确认：外部状态 %s" % remote,
               "updated_at": db.now(), "audit": db.jdumps(events)})
    audit(user.get("name", "本"), "reconcile_action", operation_id, "对账确认 %s" % remote)
    return {"operationId": operation_id, "status": mapped,
            "record": _record(db.row("SELECT * FROM execution_record WHERE id=?", (record["id"],))),
            "message": "对账完成，外部状态 %s" % remote}


def invoke_function(function_id: str, inputs: Dict[str, Any], user: Dict[str, Any]) -> Dict[str, Any]:
    """真实执行函数：Python / TypeScript 子进程沙箱，硬超时，结果落 function_run。"""
    from ..sandbox import run_function

    row = db.row("SELECT * FROM function_def WHERE id=?", (function_id,))
    if not row:
        raise ApiError("函数不存在：%s" % function_id, 404, 404)
    if not has_permission(user, "execute:action") and not has_permission(user, "edit:model"):
        raise ApiError("无权执行函数：需要 execute:action 权限", 403, 403)
    code = row.get("code") or ""
    if not (code or "").strip():
        raise ApiError("函数 %s 尚未配置可执行代码（code 为空），拒绝伪造结果" % row["api_name"], 422, 422)
    timeout = int(row["timeout_seconds"] or 60)
    result = run_function(row["language"], code, inputs or {}, timeout)
    run_id = "fn-" + uuid.uuid4().hex[:8]
    db.insert("function_run", id=run_id, space_id=row["space_id"], function_id=function_id,
              inputs=db.jdumps(inputs or {}), output=db.jdumps(result.get("output")),
              status="success" if result.get("ok") else "failed",
              duration_ms=result.get("durationMs"), error=result.get("error"),
              created_at=db.now())
    audit(user.get("name", "本"), "invoke_function", function_id,
          "执行 %s：%s" % (row["api_name"], "成功" if result.get("ok") else result.get("error")))
    if not result.get("ok"):
        raise ApiError("函数执行失败：%s" % result.get("error"), 502, 502)
    return {"runId": run_id, "functionId": function_id, "output": result.get("output"),
            "durationMs": result.get("durationMs"), "status": "success"}


def test_action(action_id: str, payload: Dict[str, Any], user: Dict[str, Any]) -> Dict[str, Any]:
    """干跑：只做参数与提交条件校验，不调用外部系统。"""
    action = model_service.get_action(action_id)
    params = payload.get("params") or {}
    issues = _validate_params(action, params)
    criteria = _evaluate_criteria(action, params)
    audit(user.get("name", "本"), "test_action", action_id, "干跑校验")
    return {"actionId": action_id, "apiName": action["apiName"], "valid": not issues,
            "issues": issues, "criteria": criteria,
            "note": "干跑不产生 operation_id，也不调用外部系统"}


def batch_execute(payload: Dict[str, Any], user: Dict[str, Any]) -> Dict[str, Any]:
    results = []
    for item in payload.get("items") or []:
        try:
            results.append({"operationId": item.get("operationId"),
                            "result": execute(item.get("actionId"), item, user)})
        except ApiError as exc:
            results.append({"operationId": item.get("operationId"), "status": "failed",
                            "message": exc.message})
    ok_count = len([r for r in results if isinstance(r.get("result"), dict)])
    return {"total": len(results), "succeeded": ok_count, "failed": len(results) - ok_count,
            "items": results}


def audit_for(operation_id: str) -> Dict[str, Any]:
    record = db.row("SELECT * FROM execution_record WHERE operation_id=?", (operation_id,))
    if not record:
        raise ApiError("operation_id 不存在", 404, 404)
    logs = db.rows("SELECT * FROM audit_log WHERE target=? ORDER BY at", (operation_id,))
    return {
        "operationId": operation_id,
        "events": db.jloads(record["audit"], []),
        "logs": [{"id": l["id"], "actor": l["actor"], "action": l["action"], "detail": l["detail"], "at": l["at"]}
                 for l in logs],
    }


def audit_logs(limit: int = 50) -> List[Dict[str, Any]]:
    return [
        {"id": r["id"], "actor": r["actor"], "action": r["action"], "target": r["target"],
         "detail": r["detail"], "at": r["at"]}
        for r in db.rows("SELECT * FROM audit_log ORDER BY at DESC LIMIT ?", (limit,))
    ]
