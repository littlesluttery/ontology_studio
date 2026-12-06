"""语义治理与数据中心接口。"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Depends, File, Query, UploadFile

from ..auth import get_user, has_permission, require_permission
from ..core import ApiError, ok
from ..services import access_service, data_service

router = APIRouter(tags=["data"])


@router.get("/datasources")
def list_sources(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = data_service.list_sources()
    return ok({"items": items, "total": len(items), "notice": data_service.READONLY_NOTICE})


@router.post("/datasources")
def create_source(payload: Dict[str, Any] = Body(default={}),
                  user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:datasource")
    return ok(data_service.create_source(payload, actor=user["name"]), "数据源已保存")


@router.put("/datasources/{source_id}")
def update_source(source_id: str, payload: Dict[str, Any] = Body(default={}),
                  user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:datasource")
    return ok(data_service.update_source(source_id, payload, actor=user["name"]), "数据源已更新")


@router.delete("/datasources/{source_id}")
def delete_source(source_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:datasource")
    return ok(data_service.delete_source(source_id, actor=user["name"]), "数据源已删除")


@router.post("/datasources/{source_id}/test")
def test_connection(source_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:datasource")
    return ok(data_service.test_connection(source_id, actor=user["name"]))


@router.post("/datasources/{source_id}/upload")
async def upload_source_file(source_id: str, file: UploadFile = File(...),
                             user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:datasource")
    content = await file.read()
    return ok(data_service.upload_file(source_id, file.filename or "upload.csv", content, actor=user["name"]),
              "文件已解析")


@router.get("/datasources/{source_id}/tables")
def tables(source_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(data_service.tables(source_id))


@router.post("/datasources/{source_id}/automap")
def automap(source_id: str, objectTypeId: str = Query(...), table: Optional[str] = Query(default=None),
            user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:datasource")
    return ok(data_service.automap(source_id, objectTypeId, table, actor=user["name"]), "自动映射已生成")


@router.get("/mappings")
def list_mappings(datasourceId: Optional[str] = Query(default=None),
                  objectTypeId: Optional[str] = Query(default=None),
                  user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = data_service.list_mappings(datasourceId, objectTypeId)
    return ok({"items": items, "total": len(items)})


@router.post("/mappings")
def create_mapping(payload: Dict[str, Any] = Body(default={}),
                   user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:datasource")
    return ok(data_service.create_mapping(payload, actor=user["name"]), "映射已创建")


@router.put("/mappings/{mapping_id}")
def update_mapping(mapping_id: str, payload: Dict[str, Any] = Body(default={}),
                   user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:datasource")
    return ok(data_service.update_mapping(mapping_id, payload, actor=user["name"]), "映射已更新")


@router.delete("/mappings/{mapping_id}")
def delete_mapping(mapping_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:datasource")
    return ok(data_service.delete_mapping(mapping_id, actor=user["name"]), "映射已删除")


@router.post("/mappings/validate")
def validate_mappings(payload: Dict[str, Any] = Body(default={}),
                      user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    datasource_id = payload.get("datasourceId")
    if not datasource_id:
        raise ApiError("datasourceId 必填", 422, 422)
    return ok(data_service.validate_mappings(datasource_id))


@router.post("/mappings/run")
def run_mapping(payload: Dict[str, Any] = Body(default={}),
                user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:datasource")
    datasource_id = payload.get("datasourceId")
    if not datasource_id:
        raise ApiError("datasourceId 必填", 422, 422)
    return ok(data_service.run_mapping(datasource_id, payload.get("objectTypeId"), actor=user["name"]),
              "映射构建完成")


@router.get("/objects/preview")
def preview(objectTypeId: str = Query(...), limit: int = Query(default=5, le=50),
            user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    denied = access_service.denied_fields(objectTypeId, user)
    return ok(data_service.preview(objectTypeId, limit, denied))


@router.get("/objects/lineage")
def lineage(objectTypeId: str = Query(...), user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok({"items": data_service.lineage(objectTypeId)})


@router.post("/objects/query")
def query_objects(payload: Dict[str, Any] = Body(default={}),
                  user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    object_type_id = payload.get("objectTypeId") or payload.get("objectType")
    if not object_type_id:
        raise ApiError("objectTypeId 必填", 422, 422)
    denied = access_service.denied_fields(object_type_id, user)
    return ok(data_service.query_objects(object_type_id, payload.get("filters") or {},
                                        int(payload.get("limit", 20)), int(payload.get("offset", 0)),
                                        denied))


@router.get("/ontologies/{space_id}/objects/{object_type_id}/{primary_key}")
def get_object_scoped(space_id: str, object_type_id: str, primary_key: str,
                      user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    """文档 10.1 约定的空间维度对象读取入口；对象类型必须属于该空间。"""
    from ..services import model_service

    model_service.get_object_type(object_type_id, space_id)
    denied = access_service.denied_fields(object_type_id, user)
    return ok(data_service.get_object(object_type_id, primary_key, denied))


@router.get("/objects/{object_type_id}/{primary_key}")
def get_object(object_type_id: str, primary_key: str,
               user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    denied = access_service.denied_fields(object_type_id, user)
    return ok(data_service.get_object(object_type_id, primary_key, denied))


@router.get("/objects/{object_type_id}/{primary_key}/links")
def traverse(object_type_id: str, primary_key: str, linkApi: Optional[str] = Query(default=None),
             depth: int = Query(default=1, le=3), user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(data_service.traverse(object_type_id, primary_key, linkApi, depth))
