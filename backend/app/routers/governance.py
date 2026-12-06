"""治理域接口：术语、接口契约、十阶段、指标模型、对象集、事实、质量、对齐、冲突、RML、模型资产包。"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Depends, File, Query, Response, UploadFile
from fastapi.responses import StreamingResponse

from ..auth import get_user, has_permission, require_permission
from ..core import ApiError, ok
from ..services import (access_service, asset_service, data_service, governance_service,
                        metric_service, model_service, package_service)

router = APIRouter(tags=["governance"])


# ---------------------------------------------------------------- 术语与语义资产
@router.get("/terms")
def list_terms(spaceId: str = Query(default=model_service.SPACE_ID),
               user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = governance_service.list_terms(spaceId)
    return ok({"items": items, "total": len(items)})


@router.get("/terms/find")
def find_terms(q: str = Query(default=""), spaceId: str = Query(default=model_service.SPACE_ID),
               user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = governance_service.find_terms(q, spaceId)
    return ok({"items": items, "total": len(items), "query": q})


@router.post("/terms/derive-from-model")
def derive_terms_from_model(payload: Dict[str, Any] = Body(default={}),
                            user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    space_id = payload.get("spaceId") or model_service.SPACE_ID
    return ok(governance_service.derive_terms_from_model(space_id, actor=user["name"]),
              "已从建模结果带入术语")


@router.post("/terms")
def upsert_term(payload: Dict[str, Any] = Body(default={}),
                user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(governance_service.upsert_term(payload, actor=user["name"]), "术语已保存")


@router.delete("/terms/{term_id}")
def delete_term(term_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(governance_service.delete_term(term_id, actor=user["name"]), "术语已删除")


# ---------------------------------------------------------------- 接口契约
@router.get("/interface-defs")
def list_interfaces(spaceId: str = Query(default=model_service.SPACE_ID),
                    user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = governance_service.list_interfaces(spaceId)
    return ok({"items": items, "total": len(items)})


@router.post("/interface-defs")
def create_interface(payload: Dict[str, Any] = Body(default={}),
                     user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(governance_service.create_interface(payload, actor=user["name"]), "接口已创建")


@router.patch("/interface-defs/{interface_id}")
def update_interface(interface_id: str, payload: Dict[str, Any] = Body(default={}),
                     user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(governance_service.update_interface(interface_id, payload, actor=user["name"]), "接口已更新")


@router.delete("/interface-defs/{interface_id}")
def delete_interface(interface_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(governance_service.delete_interface(interface_id, actor=user["name"]), "接口已删除")


@router.get("/interface-defs/{interface_id}/objects")
def polymorphic_objects(interface_id: str, limit: int = Query(default=50, le=200),
                        user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(governance_service.polymorphic_query(interface_id, limit))


# ---------------------------------------------------------------- 十阶段生成
@router.get("/model-stages")
def stages(spaceId: str = Query(default=model_service.SPACE_ID),
           user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(governance_service.stages(spaceId))


@router.post("/model-stages/{stage}/run")
def run_stage(stage: str, spaceId: str = Query(default=model_service.SPACE_ID),
              user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(governance_service.run_stage(stage, spaceId, actor=user["name"]), "阶段已生成")


@router.post("/model-stages/run")
def run_pipeline(spaceId: str = Query(default=model_service.SPACE_ID),
                 user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(governance_service.run_pipeline(spaceId, actor=user["name"]), "十阶段流水线已执行")


@router.get("/model-stages/jobs/{job_id}")
def stage_artifact(job_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(governance_service.export_stage_artifact(job_id))


# ---------------------------------------------------------------- 指标模型
@router.get("/metric-defs")
def list_metrics(spaceId: str = Query(default=model_service.SPACE_ID),
                 user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = metric_service.list_metrics(spaceId)
    return ok({"items": items, "total": len(items)})


@router.post("/metric-defs")
def upsert_metric(payload: Dict[str, Any] = Body(default={}),
                  user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(metric_service.upsert_metric(payload, actor=user["name"]), "指标已保存")


@router.delete("/metric-defs/{metric_id}")
def delete_metric(metric_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(metric_service.delete_metric(metric_id, actor=user["name"]), "指标已删除")


@router.post("/metric-defs/{metric_id}/run")
def run_metric(metric_id: str, limit: int = Query(default=200, le=1000),
               user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(metric_service.run_metric(metric_id, limit))


# ---------------------------------------------------------------- 对象集
@router.get("/object-sets")
def list_object_sets(spaceId: str = Query(default=model_service.SPACE_ID),
                     user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = asset_service.list_object_sets(spaceId)
    return ok({"items": items, "total": len(items)})


@router.post("/object-sets")
def create_object_set(payload: Dict[str, Any] = Body(default={}),
                      user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(asset_service.create_object_set(payload, actor=user["name"]), "对象集已保存")


@router.get("/object-sets/{set_id}")
def get_object_set(set_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(asset_service.get_object_set(set_id))


@router.patch("/object-sets/{set_id}")
def update_object_set(set_id: str, payload: Dict[str, Any] = Body(default={}),
                      user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(asset_service.update_object_set(set_id, payload, actor=user["name"]), "对象集已更新")


@router.post("/object-sets/{set_id}/run")
def run_object_set(set_id: str, limit: int = Query(default=50, le=500),
                   offset: int = Query(default=0, ge=0),
                   user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    item = asset_service.get_object_set(set_id)
    denied = access_service.denied_fields(item["objectTypeId"], user)
    return ok(asset_service.run_object_set(set_id, limit, offset, denied))


@router.delete("/object-sets/{set_id}")
def delete_object_set(set_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(asset_service.delete_object_set(set_id, actor=user["name"]), "对象集已删除")


# ---------------------------------------------------------------- 事实、质量、对齐、冲突
@router.get("/facts")
def facts(objectTypeId: Optional[str] = Query(default=None),
          primaryKey: Optional[str] = Query(default=None),
          asOf: Optional[str] = Query(default=None),
          predicate: Optional[str] = Query(default=None),
          limit: int = Query(default=200, le=1000),
          user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(asset_service.facts(objectTypeId, primaryKey, asOf, predicate, limit))


@router.get("/objects/quality")
def quality(objectTypeId: str = Query(...), user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(asset_service.quality_report(objectTypeId))


@router.post("/alignments/run")
def run_alignment(objectTypeId: str = Query(...), threshold: float = Query(default=0.86, gt=0, le=1),
                  spaceId: str = Query(default=model_service.SPACE_ID),
                  user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(asset_service.align(objectTypeId, threshold, spaceId, actor=user["name"]), "实体对齐已完成")


@router.get("/alignments")
def alignments(objectTypeId: Optional[str] = Query(default=None),
               user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = asset_service.alignments(objectTypeId)
    return ok({"items": items, "total": len(items)})


@router.get("/conflicts")
def conflicts(status: Optional[str] = Query(default=None),
              user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = asset_service.conflicts(status)
    return ok({"items": items, "total": len(items)})


@router.post("/conflicts/{conflict_id}/resolve")
def resolve_conflict(conflict_id: str, payload: Dict[str, Any] = Body(default={}),
                     user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    winner = payload.get("winnerSource") or payload.get("winner")
    if not winner:
        raise ApiError("winnerSource 必填", 422, 422)
    return ok(asset_service.resolve_conflict(conflict_id, winner, actor=user["name"]), "冲突已裁决")


@router.post("/source-priority")
def set_source_priority(payload: Dict[str, Any] = Body(default={}),
                        user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:datasource")
    return ok(asset_service.set_source_priority(payload, actor=user["name"]), "来源优先级已保存")


@router.get("/source-priority")
def list_source_priority(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    from .. import db
    items = [{"spaceId": r["space_id"], "objectTypeId": r["object_type_id"], "prop": r["prop"],
              "sourceId": r["source_id"], "priority": r["priority"]}
             for r in db.rows("SELECT * FROM source_priority ORDER BY object_type_id, prop")]
    return ok({"items": items, "total": len(items)})


# ---------------------------------------------------------------- RML 导出
@router.get("/mappings/rml")
def export_rml(datasourceId: str = Query(...), objectTypeId: Optional[str] = Query(default=None),
               user: Dict[str, Any] = Depends(get_user)) -> Response:
    text = asset_service.rml(datasourceId, objectTypeId)
    return Response(content=text, media_type="text/turtle",
                    headers={"Content-Disposition": 'attachment; filename="mapping.rml.ttl"'})


# ---------------------------------------------------------------- 治理资产导出
@router.get("/governance/export")
def export_governance_bundle(spaceId: str = Query(default=model_service.SPACE_ID),
                             user: Dict[str, Any] = Depends(get_user)) -> StreamingResponse:
    bundle = governance_service.export_governance_bundle(spaceId, actor=user["name"])
    return StreamingResponse(
        bundle["stream"], media_type="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="%s"' % bundle["filename"],
            "X-Package-Size": str(bundle["size"]),
        },
    )


# ---------------------------------------------------------------- 模型资产包
@router.get("/ontologies/{space_id}/package")
def export_package(space_id: str, user: Dict[str, Any] = Depends(get_user)) -> Response:
    bundle = package_service.export_package(space_id)
    return Response(content=bundle["content"], media_type="application/zip",
                    headers={"Content-Disposition": 'attachment; filename="%s"' % bundle["filename"],
                             "X-Package-Size": str(bundle["sizeBytes"])})


@router.post("/ontologies/{space_id}/package/import")
async def import_package(space_id: str, file: UploadFile = File(...),
                         user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    content = await file.read()
    return ok(package_service.import_package(file.filename or "package.zip", content, space_id,
                                             actor=user["name"]), "资产包已导入候选区")
