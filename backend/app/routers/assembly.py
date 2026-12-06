"""应用装配中心接口。"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Body, Depends
from fastapi.responses import StreamingResponse

from ..auth import get_user, require_permission
from ..core import ok
from ..services import assembly_service

router = APIRouter(tags=["assembly"])


@router.get("/assembly/layers")
def layers(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(assembly_service.list_layers())


@router.patch("/assembly/layers/{layer_id}")
def toggle_layer(layer_id: str, payload: Dict[str, Any] = Body(default={}),
                 user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(assembly_service.toggle_layer(layer_id, payload, actor=user["name"]), "装配层已更新")


@router.get("/assembly/messages")
def messages(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = assembly_service.list_messages()
    return ok({"items": items, "total": len(items), "sessionId": assembly_service.DEFAULT_SESSION})


@router.post("/assembly/generate")
def generate(payload: Dict[str, Any] = Body(default={}),
             user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(assembly_service.generate(payload.get("prompt", ""),
                                        payload.get("sessionId") or assembly_service.DEFAULT_SESSION,
                                        actor=user["name"]), "代码已生成到会话独立目录")


@router.get("/assembly/manifest")
def manifest(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(assembly_service.manifest())


@router.get("/assembly/export")
def export_package(user: Dict[str, Any] = Depends(get_user)):
    result = assembly_service.export_package(actor=user["name"])
    return StreamingResponse(
        result["stream"],
        media_type="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="%s"' % result["filename"],
            "X-Package-Size": str(result["size"]),
        },
    )
