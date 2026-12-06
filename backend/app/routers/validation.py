"""校验与发布中心接口。"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Body, Depends

from ..auth import get_user, require_permission
from ..core import ok
from ..services import model_service, validation_service

router = APIRouter(tags=["validation"])


@router.post("/validation/run")
def run_validation(payload: Dict[str, Any] = Body(default={}),
                   user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    space_id = payload.get("spaceId") or model_service.SPACE_ID
    return ok(validation_service.run(space_id, actor=user["name"], persist=True), "三道校验闸已执行")


@router.get("/validation/latest")
def latest_validation(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(validation_service.latest())


@router.get("/validation/anti-patterns")
def anti_patterns(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = validation_service.anti_patterns()
    return ok({"items": items, "total": len(items)})


@router.get("/ontologies/{space_id}/zones")
def zones(space_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(validation_service.zones(space_id))


@router.post("/zone-items/{item_id}/promote")
def promote(item_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(validation_service.promote_candidate(item_id, actor=user["name"]), "候选条目已进入评审区")


@router.post("/zone-items/{item_id}/reject")
def reject(item_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(validation_service.reject_candidate(item_id, actor=user["name"]), "候选条目已忽略")


@router.post("/zone-items/{item_id}/approve")
def approve(item_id: str, payload: Dict[str, Any] = Body(default={}),
            user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "approve:publish")
    return ok(validation_service.approve_review_item(item_id, payload.get("note", ""), actor=user["name"]),
              "评审条目已签核，可进入发布流程")


@router.post("/zone-items/{item_id}/return")
def return_item(item_id: str, payload: Dict[str, Any] = Body(default={}),
                user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(validation_service.return_review_item(item_id, payload.get("note", ""), actor=user["name"]),
              "评审条目已退回候选区")


@router.get("/ontologies/{space_id}/checks")
def checks(space_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok({"items": validation_service.checks(space_id)})
