"""平台域接口：指标、任务与调度、事件与 Webhook、Skills、SDK、备份恢复、函数与 Action 调试。"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Depends, Query, Response

from .. import db
from ..auth import ROLE_PRESETS, get_user, has_permission, require_permission
from ..core import ApiError, ok
from ..services import (access_service, agent_service, audit_store, backup_service, model_gateway,
                        notify_service, platform_service, scheduler)

router = APIRouter(tags=["platform"])


def _allow(user: Dict[str, Any], *permissions: str) -> None:
    if not any(has_permission(user, permission) for permission in permissions):
        raise ApiError("当前角色无操作权限：需要 %s 之一" % " / ".join(permissions), 403, 403)


# ---------------------------------------------------------------- 运行指标
@router.get("/metrics")
def metrics(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(platform_service.metrics())


@router.get("/metrics/prometheus")
def prometheus(user: Dict[str, Any] = Depends(get_user)) -> Response:
    return Response(content=platform_service.prometheus(), media_type="text/plain; version=0.0.4")


# ---------------------------------------------------------------- 长任务与调度
@router.get("/jobs")
def list_jobs(kind: Optional[str] = Query(default=None), limit: int = Query(default=50, le=200),
              user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = platform_service.list_jobs(kind, limit)
    return ok({"items": items, "total": len(items)})


@router.get("/jobs/{job_id}")
def get_job(job_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(platform_service.get_job(job_id))


@router.post("/jobs/{job_id}/cancel")
def cancel_job(job_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:datasource")
    return ok(platform_service.cancel_job(job_id, actor=user["name"]), "任务已取消")


@router.post("/jobs/{job_id}/resume")
def resume_job(job_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:datasource")
    return ok(platform_service.resume_job(job_id, actor=user["name"]), "已从检查点续跑")


@router.post("/jobs/refresh")
def submit_refresh(payload: Dict[str, Any] = Body(default={}),
                   user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:datasource")
    if not payload.get("datasourceId"):
        raise ApiError("datasourceId 必填", 422, 422)
    return ok(platform_service.submit_refresh(payload, actor=user["name"]), "刷新任务已提交")


@router.get("/scheduler")
def scheduler_status(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(scheduler.status())


@router.post("/scheduler/start")
def scheduler_start(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(scheduler.start(), "调度器已启动")


@router.post("/scheduler/stop")
def scheduler_stop(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(scheduler.stop(), "调度器已停止")


# ---------------------------------------------------------------- 事件与 Webhook
@router.get("/events")
def list_events(kind: Optional[str] = Query(default=None), limit: int = Query(default=100, le=500),
                user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = platform_service.list_events(kind, limit)
    return ok({"items": items, "total": len(items)})


@router.post("/events")
def emit_event(payload: Dict[str, Any] = Body(default={}),
               user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    kind = (payload.get("kind") or "").strip()
    if not kind:
        raise ApiError("kind 必填", 422, 422)
    return ok(platform_service.emit(kind, payload.get("target") or "", payload.get("payload") or {},
                                    payload.get("spaceId")), "事件已发布")


@router.get("/webhooks")
def list_webhooks(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = platform_service.list_webhooks()
    return ok({"items": items, "total": len(items)})


@router.post("/webhooks")
def upsert_webhook(payload: Dict[str, Any] = Body(default={}),
                   user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(platform_service.upsert_webhook(payload, actor=user["name"]), "Webhook 已保存")


@router.get("/webhooks/deliveries")
def list_deliveries(status: Optional[str] = Query(default=None), limit: int = Query(default=100, le=500),
                    user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = platform_service.list_deliveries(status, limit)
    return ok({"items": items, "total": len(items)})


@router.post("/webhooks/deliveries/{delivery_id}/redeliver")
def redeliver(delivery_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(platform_service.redeliver(delivery_id, actor=user["name"]), "已重新投递")


# ---------------------------------------------------------------- Skills 与 SDK
@router.get("/skills")
def list_skills(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = platform_service.list_skills()
    return ok({"items": items, "total": len(items)})


@router.post("/skills")
def publish_skill(payload: Dict[str, Any] = Body(default={}),
                  user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    _allow(user, "edit:agent", "edit:model")
    return ok(platform_service.publish_skill(payload, actor=user["name"]), "Skill 已发布")


@router.post("/skills/{api_name}/invoke")
def invoke_skill(api_name: str, payload: Dict[str, Any] = Body(default={}),
                 user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(platform_service.invoke_skill(api_name, payload.get("operation") or "", payload.get("params") or {}))


@router.get("/sdk")
def sdk(language: str = Query(default="python"), user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(platform_service.generate_sdk(language))


@router.get("/sdk/download")
def sdk_download(language: str = Query(default="python"),
                 user: Dict[str, Any] = Depends(get_user)) -> Response:
    bundle = platform_service.generate_sdk(language)
    name, code = next(iter(bundle["files"].items()))
    return Response(content=code, media_type="text/plain; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="%s"' % name})


@router.get("/agent/regression")
def agent_regression(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(platform_service.agent_regression())


# ---------------------------------------------------------------- 备份与恢复
@router.get("/backups")
def list_backups(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = backup_service.list_backups()
    return ok({"items": items, "total": len(items)})


@router.post("/backups")
def create_backup(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(backup_service.create(actor=user["name"]), "备份已完成")


@router.post("/backups/{name}/restore")
def restore_backup(name: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "approve:publish")
    return ok(backup_service.restore(name, actor=user["name"]), "已从备份恢复")


# ---------------------------------------------------------------- 权限管理（8.1）
@router.get("/permissions/roles")
def permission_roles(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = [{"role": role, "permissions": permissions} for role, permissions in ROLE_PRESETS.items()]
    return ok({"items": items, "total": len(items),
               "note": "角色预设来自服务端常量；显式切换角色时按该预设收窄权限，不与基础角色叠加。"})


@router.get("/permissions/check")
def permission_check(permission: str = Query(...),
                     user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok({"permission": permission, "allowed": has_permission(user, permission),
               "activeRole": user.get("activeRole"), "permissions": user.get("permissions", [])})


@router.get("/permissions/users")
def permission_users(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "manage:access")
    items = [{
        "id": row["id"], "name": row["name"], "title": row["title"],
        "roles": db.jloads(row["roles"], []),
        "permissions": db.jloads(row["permissions"], []),
    } for row in db.rows("SELECT * FROM user_account ORDER BY name")]
    return ok({"items": items, "total": len(items)})


@router.post("/permissions/grant")
def permission_grant(payload: Dict[str, Any] = Body(default={}),
                     user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    """授予/撤销：整体替换该用户的 roles 与 permissions（空数组即撤销全部）。"""
    require_permission(user, "manage:access")
    user_id = (payload.get("userId") or "").strip()
    if not user_id:
        raise ApiError("userId 必填", 422, 422)
    row = db.row("SELECT * FROM user_account WHERE id=?", (user_id,))
    if not row:
        raise ApiError("用户不存在：%s" % user_id, 404, 404)
    roles = payload.get("roles", db.jloads(row["roles"], []))
    permissions = payload.get("permissions", db.jloads(row["permissions"], []))
    unknown = [role for role in roles if role not in ROLE_PRESETS]
    if unknown:
        raise ApiError("未知角色：%s（可选 %s）" % ("、".join(unknown), "、".join(ROLE_PRESETS)), 422, 422)
    db.update("user_account", "id", user_id,
              {"roles": db.jdumps(roles), "permissions": db.jdumps(permissions)})
    from ..auth import audit
    audit(user["name"], "grant_access", user_id, {"roles": roles, "permissions": permissions})
    return ok({"userId": user_id, "roles": roles, "permissions": permissions}, "授权已更新")


# ---------------------------------------------------------------- 资源级授权（8.1）
@router.get("/grants")
def list_grants(resourceType: Optional[str] = Query(default=None),
                resourceId: Optional[str] = Query(default=None),
                user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = access_service.list_grants(resourceType, resourceId)
    return ok({"items": items, "total": len(items)})


@router.post("/grants")
def create_grant(payload: Dict[str, Any] = Body(default={}),
                 user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "manage:access")
    return ok(access_service.grant(payload, actor=user["name"]), "资源授权已保存")


@router.delete("/grants/{grant_id}")
def delete_grant(grant_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "manage:access")
    return ok(access_service.revoke(grant_id, actor=user["name"]), "资源授权已撤销")


@router.get("/grants/effective")
def effective_grant(resourceType: str = Query(...), resourceId: str = Query(...),
                    user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok({"resourceType": resourceType, "resourceId": resourceId,
               "level": access_service.effective_level(user, resourceType, resourceId)})


# ---------------------------------------------------------------- 字段级 ABAC（8.1）
@router.get("/field-policies")
def list_field_policies(objectTypeId: Optional[str] = Query(default=None),
                        user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = access_service.list_policies(objectTypeId)
    return ok({"items": items, "total": len(items)})


@router.post("/field-policies")
def upsert_field_policy(payload: Dict[str, Any] = Body(default={}),
                        user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(access_service.upsert_policy(payload, actor=user["name"]), "字段策略已保存")


@router.delete("/field-policies/{policy_id}")
def delete_field_policy(policy_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(access_service.delete_policy(policy_id, actor=user["name"]), "字段策略已删除")


# ---------------------------------------------------------------- Action 审批（8.5）
@router.post("/executions/{operation_id}/approve")
def approve_execution(operation_id: str, payload: Dict[str, Any] = Body(default={}),
                      user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    _allow(user, "execute:action", "approve:publish")
    return ok(agent_service.approve(operation_id, user, payload.get("note") or ""), "行动已审批")


@router.post("/executions/{operation_id}/confirm")
def request_confirmation(operation_id: str, payload: Dict[str, Any] = Body(default={}),
                         user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    _allow(user, "execute:action", "edit:agent")
    return ok(notify_service.request_confirmation(operation_id, payload.get("toEmail") or "",
                                                  actor=user["name"]), "确认令牌已签发")


@router.get("/confirm-channel")
def confirm_channel(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(notify_service.channel_status())


# ---------------------------------------------------------------- 独立审计
@router.get("/audit/verify")
def audit_verify(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(audit_store.verify())


@router.get("/audit/tail")
def audit_tail(limit: int = Query(default=50, le=500), user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = audit_store.tail(limit)
    return ok({"items": items, "total": len(items)})


# ---------------------------------------------------------------- 函数与 Action 调试
@router.post("/functions/{function_id}/invoke")
def invoke_function(function_id: str, payload: Dict[str, Any] = Body(default={}),
                    user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(agent_service.invoke_function(function_id, payload.get("inputs") or payload, user))


@router.post("/actions/{action_id}/test")
def test_action(action_id: str, payload: Dict[str, Any] = Body(default={}),
                user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(agent_service.test_action(action_id, payload, user))


@router.post("/actions/{action_id}/batch")
def batch_execute(action_id: str, payload: Dict[str, Any] = Body(default={}),
                  user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "execute:action")
    items = [dict(item, actionId=action_id) for item in payload.get("items") or []]
    return ok(agent_service.batch_execute({"items": items}, user))


# ---------------------------------------------------------------- 模型网关
@router.get("/ai/gateway")
def gateway_config(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(model_gateway.get_config())


@router.put("/ai/gateway")
def save_gateway(payload: Dict[str, Any] = Body(default={}),
                 user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(model_gateway.save_config(payload, actor=user["name"]), "模型网关配置已保存")


@router.post("/ai/gateway/probe")
def probe_gateway(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(model_gateway.probe())


@router.post("/ai/gateway/complete")
def gateway_complete(payload: Dict[str, Any] = Body(default={}),
                     user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    messages = payload.get("messages") or ([{"role": "user", "content": payload.get("prompt") or ""}]
                                           if payload.get("prompt") else [])
    if not messages:
        raise ApiError("messages 或 prompt 必填", 422, 422)
    return ok(model_gateway.complete(messages, payload.get("model"), actor=user["name"]), "网关调用完成")


@router.post("/ai/gateway/embeddings")
def gateway_embeddings(payload: Dict[str, Any] = Body(default={}),
                       user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    raw = payload.get("input")
    if raw is None:
        raw = payload.get("texts")
    if raw is None and payload.get("prompt"):
        raw = [payload.get("prompt")]
    if isinstance(raw, str):
        raw = [raw]
    if not raw or not isinstance(raw, list):
        raise ApiError("input 必填：字符串或字符串数组", 422, 422)
    texts = [item for item in raw if isinstance(item, str) and item.strip()]
    if not texts:
        raise ApiError("input 需为非空字符串数组", 422, 422)
    return ok(model_gateway.embed_texts(texts, payload.get("model"), actor=user["name"]),
              "embedding 已生成")
