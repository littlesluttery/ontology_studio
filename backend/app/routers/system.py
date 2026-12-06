"""系统级接口：身份、首页、通知、搜索。"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Body, Depends, Query

from ..auth import ROLE_PRESETS, get_user, issue_token, load_user
from ..core import ok
from ..services import dashboard_service

router = APIRouter(tags=["system"])


@router.get("/auth/profile")
def profile(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok({"user": user, "rolePresets": list(ROLE_PRESETS.keys())})


@router.post("/auth/switch-role")
def switch_role(payload: Dict[str, Any]) -> Dict[str, Any]:
    role = payload.get("role")
    if role not in ROLE_PRESETS:
        return ok(load_user(), "角色不存在，返回默认角色")
    return ok(load_user(role), "已切换演示角色：%s" % role)


@router.post("/auth/token")
def token(payload: Dict[str, Any] = Body(default={}),
          user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    """为当前身份签发本地 JWT（HS256），供脱离演示令牌的调用方使用。"""
    ttl = int(payload.get("ttl") or 8 * 3600)
    issued = issue_token(user, ttl)
    return ok(issued, "令牌已签发（Bearer）")


@router.get("/auth/verify")
def verify(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok({"valid": True, "authMode": user.get("authMode"), "user": user})


@router.get("/dashboard/summary")
def summary(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(dashboard_service.summary())


@router.get("/dashboard/activities")
def activities(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(dashboard_service.activities())


@router.get("/notifications")
def notifications(unread: bool = Query(default=False), user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(dashboard_service.notifications(unread_only=unread))


@router.post("/notifications/{notification_id}/read")
def mark_read(notification_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(dashboard_service.mark_read(notification_id))


@router.get("/search")
def search(q: str = Query(default=""), user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(dashboard_service.search(q))
