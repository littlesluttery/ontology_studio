"""能力问题（CQ）接口。"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Body, Depends

from ..auth import get_user, require_permission
from ..core import ok
from ..services import ai_service, cq_service

router = APIRouter(tags=["cq"])


@router.get("/cqs")
def list_cqs(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(cq_service.list_cqs())


@router.post("/cqs")
def create_cq(payload: Dict[str, Any] = Body(default={}),
              user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(cq_service.create_cq(payload, actor=user["name"]), "CQ 已创建")


@router.get("/cqs/{cq_id}")
def get_cq(cq_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(cq_service.get_cq(cq_id))


@router.patch("/cqs/{cq_id}")
def update_cq(cq_id: str, payload: Dict[str, Any] = Body(default={}),
              user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(cq_service.update_cq(cq_id, payload, actor=user["name"]), "CQ 已更新")


@router.delete("/cqs/{cq_id}")
def delete_cq(cq_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(cq_service.delete_cq(cq_id, actor=user["name"]), "CQ 已删除")


@router.post("/cqs/{cq_id}/coverage")
def run_coverage(cq_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(cq_service.run_coverage(cq_id, actor=user["name"]), "覆盖度评估完成")


@router.post("/cqs/{cq_id}/adopt-suggestion")
def adopt(cq_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(cq_service.adopt_suggestion(cq_id, actor=user["name"]), "建模建议已采纳，产物进入候选/评审区")


@router.post("/cqs/generate")
def generate(payload: Dict[str, Any] = Body(default={}),
             user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(cq_service.generate_cqs(context=payload.get("context", "")), "已生成 CQ 候选（需人工确认）")
