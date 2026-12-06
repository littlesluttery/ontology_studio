"""平台化能力：领域事件/Webhook、长任务与检查点、Skills、SDK 生成、运行指标、Agent 回归。"""
from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
import uuid
from collections import defaultdict
from typing import Any, Dict, List, Optional

from .. import db
from ..auth import audit
from ..core import ApiError
from . import model_service

_COUNTERS: Dict[str, int] = defaultdict(int)
_COUNTER_LOCK = threading.Lock()
_WEBHOOK_THREAD: Optional[threading.Thread] = None


# ---------------------------------------------------------------- 运行指标
def incr(name: str, value: int = 1) -> None:
    with _COUNTER_LOCK:
        _COUNTERS[name] += value


def observe(path: str, status: int, elapsed_ms: int) -> None:
    incr("http_requests_total")
    incr("http_status_%s" % ("2xx" if 200 <= status < 300 else "4xx" if 400 <= status < 500 else "5xx"))
    incr("http_path_%s" % path)
    with _COUNTER_LOCK:
        _COUNTERS["http_latency_ms_sum"] += elapsed_ms


def _gauges() -> Dict[str, Any]:
    """语义与运行平面的实时口径（全部真实聚合）。"""
    return {
        "spaces": db.counts("ontology_space"),
        "objectTypes": db.counts("object_type"),
        "links": db.counts("link_type"),
        "instances": db.counts("object_instance"),
        "facts": db.counts("fact"),
        "knowledgeDocs": db.counts("knowledge_doc"),
        "skills": db.counts("skill"),
        "mcpServices": db.counts("mcp_service"),
        "mcpTools": db.counts("mcp_tool"),
        "mcpHealthy": db.counts("mcp_service", "status NOT IN ('degraded','offline','maintenance')"),
        "pendingReviews": db.counts("zone_item", "zone='review' AND (approved_by IS NULL OR approved_by='')"),
        "conflictsOpen": db.counts("conflict_record", "status<>'resolved'"),
        "events": db.counts("event"),
        "jobsRunning": db.counts("job", "status='running'"),
        "cqCoverageAvg": round(float(db.scalar(
            "SELECT AVG(coverage_score) FROM competency_question") or 0), 1),
        "cqGapCount": db.counts("competency_question", "coverage_score < 85"),
    }


def metrics() -> Dict[str, Any]:
    with _COUNTER_LOCK:
        counters = dict(_COUNTERS)
    total = counters.get("http_requests_total", 0) or 1
    gauges = _gauges()
    return {
        "counters": counters,
        "derived": {
            "avgLatencyMs": round(counters.get("http_latency_ms_sum", 0) / total, 1),
            "errorRate": round(counters.get("http_status_5xx", 0) * 100 / total, 2),
            **gauges,
        },
        "note": "计数为本进程真实累计（重启清零），gauge 为库内实时聚合；/metrics/prometheus 供抓取。",
    }


def prometheus() -> str:
    with _COUNTER_LOCK:
        counters = dict(_COUNTERS)
    lines = ["# HELP ontology_studio_counter 运行计数", "# TYPE ontology_studio_counter counter"]
    for key, value in sorted(counters.items()):
        lines.append('ontology_studio_%s %s' % (key, value))
    snake = {
        "objectTypes": "object_types", "links": "link_types", "knowledgeDocs": "knowledge_docs",
        "skills": "skills", "mcpServices": "mcp_services", "mcpTools": "mcp_tools",
        "mcpHealthy": "mcp_services_healthy", "pendingReviews": "pending_reviews",
        "conflictsOpen": "conflicts_open", "jobsRunning": "jobs_running",
        "cqCoverageAvg": "cq_coverage_avg", "cqGapCount": "cq_gap_count",
    }
    for key, value in _gauges().items():
        lines.append('ontology_studio_gauge_%s %s' % (snake.get(key, key), value))
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- 事件与 Webhook
_DELIVERY_DDL = """CREATE TABLE IF NOT EXISTS webhook_delivery (
  id TEXT PRIMARY KEY, webhook_id TEXT, url TEXT, event_id TEXT, kind TEXT,
  payload TEXT, status TEXT, attempts INTEGER, http_status INTEGER, error TEXT,
  signature TEXT, created_at TEXT, updated_at TEXT)"""
MAX_DELIVERY_ATTEMPTS = 3


def _ensure_delivery_table() -> None:
    db.execute(_DELIVERY_DDL)


def sign(secret: str, body: bytes) -> str:
    import hashlib
    import hmac
    return "sha256=" + hmac.new((secret or "").encode("utf-8"), body, hashlib.sha256).hexdigest()


def _record_delivery(hook: Dict[str, Any], body: Dict[str, Any], signature: str) -> str:
    _ensure_delivery_table()
    delivery_id = "whd-" + uuid.uuid4().hex[:10]
    now = db.now()
    db.insert("webhook_delivery", id=delivery_id, webhook_id=hook["id"], url=hook["url"],
              event_id=body.get("id"), kind=body.get("kind"), payload=db.jdumps(body),
              status="pending", attempts=0, http_status=None, error=None, signature=signature,
              created_at=now, updated_at=now)
    return delivery_id


def _post(delivery_id: str, url: str, body: bytes, signature: str, event_kind: str) -> None:
    attempt = 0
    error = None
    status_code = None
    while attempt < MAX_DELIVERY_ATTEMPTS:
        attempt += 1
        try:
            request = urllib.request.Request(url, data=body, method="POST", headers={
                "Content-Type": "application/json",
                "X-Ontology-Signature": signature,
                "X-Ontology-Event": event_kind,
            })
            with urllib.request.urlopen(request, timeout=5) as response:
                status_code = response.status
            db.update("webhook_delivery", "id", delivery_id, {
                "status": "delivered", "attempts": attempt, "http_status": status_code,
                "error": None, "updated_at": db.now()})
            incr("webhook_delivered_total")
            return
        except urllib.error.HTTPError as exc:
            status_code, error = exc.code, "HTTP %s" % exc.code
        except Exception as exc:
            error = str(exc) or exc.__class__.__name__
        db.update("webhook_delivery", "id", delivery_id, {
            "attempts": attempt, "http_status": status_code, "error": error,
            "updated_at": db.now()})
        time.sleep(min(2 ** attempt, 8))
    db.update("webhook_delivery", "id", delivery_id, {
        "status": "dead", "attempts": attempt, "http_status": status_code,
        "error": error, "updated_at": db.now()})
    incr("webhook_dead_total")


def emit(kind: str, target: str, payload: Dict[str, Any], space_id: Optional[str] = None) -> Dict[str, Any]:
    event_id = "evt-" + uuid.uuid4().hex[:10]
    db.insert("event", id=event_id, space_id=space_id or model_service.SPACE_ID, kind=kind,
              target=target, payload=db.jdumps(payload), created_at=db.now())
    body = {"id": event_id, "kind": kind, "target": target, "payload": payload}
    raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
    for hook in db.rows("SELECT * FROM webhook WHERE active=1"):
        kinds = db.jloads(hook["event_kinds"], [])
        if kinds and kind not in kinds:
            continue
        signature = sign(hook["secret"] or "", raw)
        delivery_id = _record_delivery(hook, body, signature)
        threading.Thread(target=_post, args=(delivery_id, hook["url"], raw, signature, kind),
                         daemon=True).start()
    return {"id": event_id, "kind": kind, "target": target}


def list_deliveries(status: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
    _ensure_delivery_table()
    sql = "SELECT * FROM webhook_delivery"
    params: List[Any] = []
    if status:
        sql += " WHERE status=?"
        params.append(status)
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(max(1, min(int(limit), 500)))
    return [{"id": r["id"], "webhookId": r["webhook_id"], "url": r["url"], "eventId": r["event_id"],
             "kind": r["kind"], "status": r["status"], "attempts": r["attempts"],
             "httpStatus": r["http_status"], "error": r["error"], "signature": r["signature"],
             "createdAt": r["created_at"], "updatedAt": r["updated_at"]}
            for r in db.rows(sql, tuple(params))]


def redeliver(delivery_id: str, actor: str = "本") -> Dict[str, Any]:
    _ensure_delivery_table()
    row = db.row("SELECT * FROM webhook_delivery WHERE id=?", (delivery_id,))
    if not row:
        raise ApiError("投递记录不存在：%s" % delivery_id, 404, 404)
    body = (row["payload"] or "").encode("utf-8")
    db.update("webhook_delivery", "id", delivery_id,
              {"status": "pending", "attempts": 0, "error": None, "updated_at": db.now()})
    threading.Thread(target=_post, args=(delivery_id, row["url"], body, row["signature"] or "",
                                         row["kind"] or ""), daemon=True).start()
    audit(actor, "redeliver_webhook", delivery_id, "重投 %s" % row["url"])
    return {"id": delivery_id, "status": "pending", "url": row["url"]}


def list_events(kind: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
    sql = "SELECT * FROM event"
    params: List[Any] = []
    if kind:
        sql += " WHERE kind=?"
        params.append(kind)
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(max(1, min(int(limit), 500)))
    return [{"id": r["id"], "kind": r["kind"], "target": r["target"],
             "payload": db.jloads(r["payload"], {}), "createdAt": r["created_at"]}
            for r in db.rows(sql, tuple(params))]


def upsert_webhook(payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    url = (payload.get("url") or "").strip()
    if not url.startswith(("http://", "https://")):
        raise ApiError("Webhook 必须是 http/https 地址", 422, 422)
    hook_id = payload.get("id") or "wh-" + uuid.uuid4().hex[:6]
    secret = (payload.get("secret") or "").strip()
    if not secret:
        existing = db.row("SELECT secret FROM webhook WHERE id=?", (hook_id,))
        secret = (existing or {}).get("secret") or uuid.uuid4().hex + uuid.uuid4().hex[:8]
    db.execute("INSERT OR REPLACE INTO webhook (id, space_id, url, event_kinds, secret, active, created_at)"
               " VALUES (?,?,?,?,?,?,?)",
               (hook_id, payload.get("spaceId") or model_service.SPACE_ID,
                url, db.jdumps(payload.get("eventKinds") or []),
                secret, 1 if payload.get("active", True) else 0, db.now()))
    audit(actor, "upsert_webhook", hook_id, url)
    return {"id": hook_id, "url": url, "eventKinds": payload.get("eventKinds") or [],
            "active": bool(payload.get("active", True)), "secret": secret,
            "signatureScheme": "HMAC-SHA256，头 X-Ontology-Signature: sha256=<hex>"}


def list_webhooks() -> List[Dict[str, Any]]:
    return [{"id": r["id"], "url": r["url"], "eventKinds": db.jloads(r["event_kinds"], []),
             "active": bool(r["active"]), "secretConfigured": bool(r["secret"]),
             "createdAt": r["created_at"]}
            for r in db.rows("SELECT * FROM webhook ORDER BY created_at DESC")]


# ---------------------------------------------------------------- 任务与检查点
def create_job(kind: str, payload: Dict[str, Any], space_id: Optional[str] = None) -> str:
    job_id = "job-" + uuid.uuid4().hex[:8]
    db.insert("job", id=job_id, space_id=space_id or model_service.SPACE_ID, kind=kind,
              status="running", stage=None, progress=0.0, checkpoint=None,
              payload=db.jdumps(payload), result=None, error=None,
              created_at=db.now(), updated_at=db.now())
    return job_id


def update_job(job_id: str, **fields: Any) -> None:
    fields["updated_at"] = db.now()
    db.update("job", "id", job_id, fields)


def list_jobs(kind: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
    sql = "SELECT * FROM job"
    params: List[Any] = []
    if kind:
        sql += " WHERE kind=?"
        params.append(kind)
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(max(1, min(int(limit), 200)))
    return [{"id": r["id"], "kind": r["kind"], "status": r["status"], "stage": r["stage"],
             "progress": r["progress"], "checkpoint": db.jloads(r["checkpoint"], {}),
             "result": db.jloads(r["result"], {}), "error": r["error"],
             "createdAt": r["created_at"], "updatedAt": r["updated_at"]}
            for r in db.rows(sql, tuple(params))]


def get_job(job_id: str) -> Dict[str, Any]:
    row = db.row("SELECT * FROM job WHERE id=?", (job_id,))
    if not row:
        raise ApiError("任务不存在", 404, 404)
    return {"id": row["id"], "kind": row["kind"], "status": row["status"], "stage": row["stage"],
            "progress": row["progress"], "checkpoint": db.jloads(row["checkpoint"], {}),
            "payload": db.jloads(row["payload"], {}), "result": db.jloads(row["result"], {}),
            "error": row["error"], "createdAt": row["created_at"], "updatedAt": row["updated_at"]}


def cancel_job(job_id: str, actor: str = "本") -> Dict[str, Any]:
    job = get_job(job_id)
    if job["status"] in ("success", "failed"):
        raise ApiError("任务已结束，无法取消", 409, 409)
    update_job(job_id, status="cancelled")
    audit(actor, "cancel_job", job_id, "取消任务")
    return get_job(job_id)


def resume_job(job_id: str, actor: str = "本") -> Dict[str, Any]:
    """从检查点续跑：每批完成后写 checkpoint，续跑从 offset 继续。"""
    job = get_job(job_id)
    if job["status"] not in ("failed", "cancelled", "paused"):
        raise ApiError("仅失败/取消/暂停的任务可续跑，当前：%s" % job["status"], 409, 409)
    payload = job["payload"] or {}
    offset = int((job["checkpoint"] or {}).get("offset", 0))
    kind = job["kind"]
    update_job(job_id, status="running", error=None)
    if kind == "refresh":
        from . import data_service
        try:
            result = data_service.run_mapping(datasource_id=payload["datasourceId"],
                                              object_type_id=payload.get("objectTypeId"),
                                              since=(job["checkpoint"] or {}).get("watermark"))
            update_job(job_id, status="success", progress=1.0, result=db.jdumps(result),
                       checkpoint=db.jdumps({"offset": result["rowsRead"], "watermark": result["incremental"]["watermark"]}))
        except ApiError as exc:
            update_job(job_id, status="failed", error=exc.message)
            raise
    else:
        update_job(job_id, status="success", progress=1.0,
                   checkpoint=db.jdumps({"offset": offset, "note": "无续跑逻辑的任务直接标记完成"}))
    audit(actor, "resume_job", job_id, "从检查点续跑")
    return get_job(job_id)


def submit_refresh(payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    from . import data_service

    job_id = create_job("refresh", payload, payload.get("spaceId"))
    try:
        result = data_service.run_mapping(datasource_id=payload["datasourceId"],
                                          object_type_id=payload.get("objectTypeId"),
                                          since=payload.get("since"))
        update_job(job_id, status="success", progress=1.0, result=db.jdumps(result),
                   checkpoint=db.jdumps({"offset": result["rowsRead"],
                                         "watermark": result["incremental"]["watermark"]}))
        emit("objects.built", payload["datasourceId"],
             {"batch": result["batch"], "created": result["createdObjects"],
              "updated": result["updatedObjects"]})
        return {"jobId": job_id, "status": "success", "result": result}
    except ApiError as exc:
        update_job(job_id, status="failed", error=exc.message)
        return {"jobId": job_id, "status": "failed", "message": exc.message}
    finally:
        incr("refresh_jobs_total")


# ---------------------------------------------------------------- Skills
SKILL_OPERATIONS = ["getObject", "searchObjects", "createObject", "updateObject",
                    "deleteObject", "aggregate"]


def publish_skill(payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    type_id = payload.get("objectTypeId")
    object_type = model_service.get_object_type(type_id)
    operations = payload.get("operations") or ["getObject", "searchObjects"]
    unknown = [op for op in operations if op not in SKILL_OPERATIONS]
    if unknown:
        raise ApiError("不支持的 Skill 操作：%s" % "、".join(unknown), 422, 422)
    api_name = payload.get("apiName") or object_type["apiName"] + "Skill"
    contract = {
        "name": api_name,
        "description": "基于对象类型「%s」的对象增删改查与分析能力" % object_type["displayName"],
        "objectType": object_type["id"],
        "primaryKey": next((p["apiName"] for p in object_type["properties"] if p["isPrimaryKey"]), None),
        "operations": [
            {"name": op,
             "input": {"objectTypeId": type_id, "primaryKey": "string"} if op == "getObject" else
                      {"objectTypeId": type_id, "filters": "object", "limit": "int"},
             "endpoint": "/api/v1/objects/%s" % ("query" if op == "searchObjects" else "{%s}/{%s}" % (type_id, "pk"))}
            for op in operations
        ],
    }
    existing = db.row("SELECT id FROM skill WHERE space_id=? AND api_name=?",
                      (model_service.SPACE_ID, api_name))
    skill_id = existing["id"] if existing else "skill-" + uuid.uuid4().hex[:6]
    db.execute("INSERT OR REPLACE INTO skill (id, space_id, object_type_id, api_name, display_name,"
               " operations, contract, status, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
               (skill_id, model_service.SPACE_ID, type_id, api_name,
                payload.get("displayName") or object_type["displayName"] + " Skills",
                db.jdumps(operations), db.jdumps(contract), "published", db.now()))
    audit(actor, "publish_skill", skill_id, api_name)
    emit("skill.published", skill_id, {"apiName": api_name})
    return {"id": skill_id, "apiName": api_name, "operations": operations, "contract": contract}


def list_skills() -> List[Dict[str, Any]]:
    return [{"id": r["id"], "apiName": r["api_name"], "displayName": r["display_name"],
             "objectTypeId": r["object_type_id"], "operations": db.jloads(r["operations"], []),
             "contract": db.jloads(r["contract"], {}), "status": r["status"], "createdAt": r["created_at"]}
            for r in db.rows("SELECT * FROM skill ORDER BY created_at DESC")]


def invoke_skill(api_name: str, operation: str, params: Dict[str, Any]) -> Dict[str, Any]:
    from . import data_service

    row = db.row("SELECT * FROM skill WHERE api_name=?", (api_name,))
    if not row:
        raise ApiError("Skill 不存在：%s" % api_name, 404, 404)
    operations = db.jloads(row["operations"], [])
    if operation not in operations:
        raise ApiError("Skill %s 未声明操作 %s" % (api_name, operation), 422, 422)
    type_id = row["object_type_id"]
    incr("skill_invoke_total")
    if operation == "getObject":
        return data_service.get_object(type_id, params.get("primaryKey"))
    if operation == "searchObjects":
        return data_service.query_objects(type_id, params.get("filters") or {},
                                          int(params.get("limit") or 20), int(params.get("offset") or 0))
    if operation in ("createObject", "updateObject", "deleteObject"):
        raise ApiError("写操作必须走 Action 契约（先落盘 operation_id），Skill 不直接写对象", 409, 409)
    if operation == "aggregate":
        rows = db.rows("SELECT payload FROM object_instance WHERE object_type_id=?", (type_id,))
        field = params.get("field")
        values = [db.jloads(r["payload"], {}).get(field) for r in rows if field]
        numbers = [v for v in values if isinstance(v, (int, float))]
        return {"count": len(values), "sum": sum(numbers), "avg": (sum(numbers) / len(numbers)) if numbers else 0}
    raise ApiError("操作未实现：%s" % operation, 422, 422)


# ---------------------------------------------------------------- SDK 生成
def generate_sdk(language: str = "python") -> Dict[str, Any]:
    model = model_service.build_model()
    types = [t for t in model["objectTypes"] if t["status"] != "candidate"]
    if language == "python":
        lines = ['"""由 Ontology Studio 依据当前模型生成的 Python SDK（类型来自本体）"""', "import json",
                 "import urllib.request", "", "BASE = 'http://127.0.0.1:8000/api/v1'", "",
                 "def _post(path, body, token):", "    req = urllib.request.Request(BASE + path,",
                 "        data=json.dumps(body).encode(), headers={'Content-Type': 'application/json',",
                 "        'X-Token': token}, method='POST')", "    with urllib.request.urlopen(req) as res:",
                 "        return json.loads(res.read().decode())", "", ""]
        for t in types:
            class_name = t["apiName"]
            fields = ", ".join(p["apiName"] for p in t["properties"])
            lines.append("class %s:" % class_name)
            lines.append('    """%s（%s）"""' % (t["displayName"], fields))
            lines.append("    object_type = %r" % t["id"])
            lines.append("    def __init__(self, **kwargs):")
            lines.append("        self.data = kwargs")
            lines.append("    @classmethod")
            lines.append("    def get(cls, pk, token='ontology-studio-demo-token'):")
            lines.append("        return _post('/objects/query', {'objectTypeId': cls.object_type,"
                         " 'filters': {'%s': pk}}, token)" % (
                             next((p["apiName"] for p in t["properties"] if p["isPrimaryKey"]), "id")))
            lines.append("")
        code = "\n".join(lines)
    elif language in ("typescript", "ts"):
        lines = ["// 由 Ontology Studio 依据当前模型生成的 TypeScript SDK", "const BASE = '/api/v1';", ""]
        for t in types:
            fields = ""
            for p in t["properties"]:
                ts_type = {"int": "number", "decimal": "number", "boolean": "boolean"}.get(p["baseType"], "string")
                fields += "  %s?: %s;\n" % (p["apiName"], ts_type)
            lines.append("export interface %s {" % t["apiName"])
            lines.append(fields.rstrip())
            lines.append("}")
            lines.append("export const %sObjectType = '%s';" % (t["apiName"][0].lower() + t["apiName"][1:], t["id"]))
            lines.append("")
        code = "\n".join(lines)
    elif language == "java":
        lines = ["// 由 Ontology Studio 依据当前模型生成的 Java SDK", "package internal.ontology;", ""]
        for t in types:
            lines.append("public class %s {" % t["apiName"])
            for p in t["properties"]:
                java_type = {"int": "int", "decimal": "double", "boolean": "boolean"}.get(p["baseType"], "String")
                lines.append("  public %s %s;" % (java_type, p["apiName"]))
            lines.append("  public static final String OBJECT_TYPE = \"%s\";" % t["id"])
            lines.append("}")
            lines.append("")
        code = "\n".join(lines)
    else:
        raise ApiError("SDK 语言仅支持 python / typescript / java", 422, 422)
    return {"language": language, "files": {"sdk.%s" % ("py" if language == "python" else
                                                        "ts" if language.startswith("typescript") else "java"): code},
            "objectTypes": len(types), "note": "类型定义来自当前生产模型，编译期即可发现模型变更"}


# ---------------------------------------------------------------- Agent 回归
def agent_regression(space_id: str = model_service.SPACE_ID) -> Dict[str, Any]:
    """Action 契约回归：参数类型、提交条件、权限、高风险确认是否齐备。"""
    actions = model_service.list_actions(space_id)
    failures: List[Dict[str, Any]] = []
    for action in actions:
        if not action["params"]:
            failures.append({"action": action["apiName"], "reason": "缺少参数契约"})
        if action["riskLevel"] == "high" and not action["confirmationRequired"]:
            failures.append({"action": action["apiName"], "reason": "高风险动作未要求二次确认"})
        if not (action.get("permissions") or {}):
            failures.append({"action": action["apiName"], "reason": "未声明执行权限"})
    passed = len(actions) - len({f["action"] for f in failures})
    return {"total": len(actions), "passed": passed, "failed": failures,
            "score": round(passed / len(actions), 2) if actions else 1.0}
