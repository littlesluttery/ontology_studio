"""本体管理接口：空间、对象类型、属性、链接、接口、函数、操作、导出导入、版本发布。"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Depends, Query
from fastapi.responses import PlainTextResponse

from .. import db
from ..auth import get_user, has_permission, require_permission, require_zone_write
from ..core import ApiError, ok
from ..services import access_service, model_service, validation_service

router = APIRouter(tags=["ontology"])


@router.get("/ontologies")
def list_ontologies(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok({"items": model_service.list_spaces(), "total": len(model_service.list_spaces())})


@router.post("/ontologies")
def create_ontology(payload: Dict[str, Any] = Body(default={}),
                    user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:ontology")
    return ok(model_service.create_space(payload, actor=user["name"]), "本体空间已创建")


@router.get("/ontologies/{space_id}")
def get_ontology(space_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(model_service.get_space(space_id))


@router.get("/ontologies/{space_id}/graph")
def get_graph(space_id: str, candidates: bool = Query(default=True),
              user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(model_service.graph(space_id, show_candidates=candidates))


@router.get("/ontologies/{space_id}/resources")
def get_resources(space_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok({"groups": model_service.resources(space_id)})


@router.get("/object-types")
def list_object_types(status: Optional[str] = Query(default=None),
                      spaceId: str = Query(default=model_service.SPACE_ID),
                      user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    if not (has_permission(user, "read:schema") or has_permission(user, "edit:model")):
        raise ApiError("当前角色仅有元数据权限，请改用 /ontologies/{spaceId}/metadata", 403, 403)
    candidate_hidden = not (has_permission(user, "edit:model") or has_permission(user, "approve:publish"))
    if candidate_hidden:
        # 8.2：候选区对查看者不可见
        status = "review,production"
    items = model_service.list_object_types(spaceId, status=status)
    return ok({"items": items, "total": len(items), "candidateHidden": candidate_hidden})


@router.post("/object-types")
def create_object_type(payload: Dict[str, Any] = Body(default={}),
                       user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    require_zone_write(user, payload.get("status") or "candidate")
    return ok(model_service.create_object_type(payload, actor=user["name"]), "对象类型已创建")


@router.get("/object-types/{type_id}")
def get_object_type(type_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    if not (has_permission(user, "read:schema") or has_permission(user, "edit:model")):
        raise ApiError("当前角色仅有元数据权限，无法查看对象类型模式", 403, 403)
    return ok(model_service.get_object_type(type_id))


@router.patch("/object-types/{type_id}")
def update_object_type(type_id: str, payload: Dict[str, Any] = Body(default={}),
                       user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    access_service.require_resource(user, "object-type", type_id, "editor")
    if "status" in payload:
        require_zone_write(user, payload["status"])
    return ok(model_service.update_object_type(type_id, payload, actor=user["name"]), "对象类型已更新")


@router.delete("/object-types/{type_id}")
def delete_object_type(type_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    access_service.require_resource(user, "object-type", type_id, "owner")
    return ok(model_service.delete_object_type(type_id, actor=user["name"]), "对象类型已删除")


@router.post("/object-types/{type_id}/properties")
def add_property(type_id: str, payload: Dict[str, Any] = Body(default={}),
                 user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(model_service.add_property(type_id, payload, actor=user["name"]), "属性已创建")


@router.patch("/properties/{prop_id}")
def update_property(prop_id: str, payload: Dict[str, Any] = Body(default={}),
                    user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(model_service.update_property(prop_id, payload, actor=user["name"]), "属性已更新")


@router.delete("/properties/{prop_id}")
def delete_property(prop_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(model_service.delete_property(prop_id, actor=user["name"]), "属性已删除")


@router.get("/link-types")
def list_links(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = model_service.list_links()
    return ok({"items": items, "total": len(items)})


@router.post("/link-types")
def create_link(payload: Dict[str, Any] = Body(default={}),
                user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(model_service.create_link(payload, actor=user["name"]), "链接类型已创建")


@router.patch("/link-types/{link_id}")
def update_link(link_id: str, payload: Dict[str, Any] = Body(default={}),
                user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    access_service.require_resource(user, "link-type", link_id, "editor")
    if "status" in payload:
        require_zone_write(user, payload["status"])
    return ok(model_service.update_link(link_id, payload, actor=user["name"]), "链接类型已更新")


@router.delete("/link-types/{link_id}")
def delete_link(link_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    access_service.require_resource(user, "link-type", link_id, "owner")
    return ok(model_service.delete_link(link_id, actor=user["name"]), "链接类型已删除")


@router.get("/interfaces")
def list_interfaces(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = model_service.list_interfaces()
    return ok({"items": items, "total": len(items)})


@router.post("/interfaces")
def create_interface(payload: Dict[str, Any] = Body(default={}),
                     user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(model_service.create_interface(payload, actor=user["name"]), "接口已创建")


@router.get("/functions")
def list_functions(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = model_service.list_functions()
    return ok({"items": items, "total": len(items)})


@router.post("/functions")
def create_function(payload: Dict[str, Any] = Body(default={}),
                    user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(model_service.create_function(payload, actor=user["name"]), "函数已创建")


@router.get("/actions")
def list_actions(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = model_service.list_actions()
    return ok({"items": items, "total": len(items)})


@router.post("/actions")
def create_action(payload: Dict[str, Any] = Body(default={}),
                  user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(model_service.create_action(payload, actor=user["name"]), "操作类型已创建")


@router.get("/ontologies/{space_id}/export", response_class=PlainTextResponse)
def export_model(space_id: str, format: str = Query(default="ttl"),
                 user: Dict[str, Any] = Depends(get_user)):
    if format == "ttl":
        return PlainTextResponse(model_service.export_ttl(space_id), media_type="text/turtle; charset=utf-8")
    if format == "shacl":
        return PlainTextResponse(model_service.export_shacl(space_id), media_type="text/turtle; charset=utf-8")
    return ok(model_service.export_json(space_id))


@router.post("/ontologies/{space_id}/import")
def import_model(space_id: str, payload: Dict[str, Any] = Body(default={}),
                 user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    if payload.get("format", "json") != "json":
        return ok({"supported": ["json"], "message": "导入支持内部 JSON 资产；TTL/SHACL 由导出提供并可在 Protégé 校验"})
    return ok(model_service.import_json(payload.get("model") or payload, space_id, actor=user["name"]),
              "模型资产已导入候选区")


@router.get("/ontologies/{space_id}/metadata")
def space_metadata(space_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    """Discoverer 元数据视图（8.1）：只给名称与规模，不给属性、链接与约束。"""
    space = model_service.get_space(space_id)
    types = model_service.list_object_types(space_id)
    return ok({
        "space": {"id": space["id"], "name": space["name"],
                  "productionVersion": space.get("productionVersionNo")},
        "objectTypes": [{"id": t["id"], "apiName": t["apiName"], "displayName": t["displayName"],
                          "status": t["status"], "propertyCount": len(t["properties"])}
                         for t in types],
        "counts": {"objectTypes": len(types), "links": len(model_service.list_links(space_id)),
                   "instances": db.counts("object_instance")},
        "note": "元数据视图仅暴露名称与规模；查看属性/链接/约束需要 read:schema（Viewer 及以上）。",
    })


@router.get("/ontologies/{space_id}/versions")
def list_versions(space_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = model_service.list_versions(space_id)
    return ok({"items": items, "total": len(items)})


@router.get("/ontologies/{space_id}/diff")
def get_diff(space_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(model_service.diff(space_id))


@router.post("/ontologies/{space_id}/publish")
def publish(space_id: str, payload: Dict[str, Any] = Body(default={}),
            user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "approve:publish")
    return ok(model_service.publish(space_id, payload, actor=user["name"]), "已发布至生产区")


@router.post("/ontologies/{space_id}/rollback")
def rollback(space_id: str, payload: Dict[str, Any] = Body(default={}),
             user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "approve:publish")
    return ok(model_service.rollback(space_id, payload, actor=user["name"]), "已回滚")


@router.get("/gate-checks")
def gate_checks(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok({"items": validation_service.checks()})
