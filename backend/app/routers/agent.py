"""Agent 与行动中心接口：双 MCP、Action 提议/执行/状态/对账、审计。"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Depends, Header, Query

from ..auth import get_user, require_permission
from ..core import ok
from ..services import agent_service, model_service

router = APIRouter(tags=["agent"])


@router.get("/agent/mcp-services")
def mcp_services(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = agent_service.list_services()
    return ok({"items": items, "total": len(items),
               "boundary": "\"改模型\"与\"用模型\"分开授权；所有工具声明类型化输入输出、权限范围与审计钩子。"})


@router.get("/agent/tools")
def mcp_tools(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = agent_service.list_tools()
    return ok({"items": items, "total": len(items)})


@router.post("/agent/tools")
def register_tool(payload: Dict[str, Any] = Body(default={}),
                  user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(agent_service.register_tool(payload, actor=user["name"]), "MCP 工具已注册")


@router.get("/agent/executions")
def executions(status: Optional[str] = Query(default=None),
               user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(agent_service.list_executions(status))


@router.post("/actions/{action_id}/propose")
def propose(action_id: str, payload: Dict[str, Any] = Body(default={}),
            user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(agent_service.propose(action_id, payload, user), "行动提议已落盘")


@router.post("/actions/{action_id}/execute")
def execute(action_id: str, payload: Dict[str, Any] = Body(default={}),
            idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
            user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    if idempotency_key and not payload.get("idempotencyKey"):
        payload["idempotencyKey"] = idempotency_key
    return ok(agent_service.execute(action_id, payload, user), "执行结果已记录")


@router.get("/actions/status/{operation_id}")
def status(operation_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(agent_service.status(operation_id))


@router.post("/executions/{operation_id}/retry")
def retry(operation_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(agent_service.retry(operation_id, user), "重试已提交（复用同一 operation_id）")


@router.post("/executions/{operation_id}/reconcile")
def reconcile(operation_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(agent_service.reconcile(operation_id, user), "对账完成")


@router.get("/executions/{operation_id}/audit")
def execution_audit(operation_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(agent_service.audit_for(operation_id))


@router.get("/audit-logs")
def audit_logs(limit: int = Query(default=50, le=200), user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = agent_service.audit_logs(limit)
    return ok({"items": items, "total": len(items)})


@router.get("/action-types/{action_id}")
def action_detail(action_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(model_service.get_action(action_id))
