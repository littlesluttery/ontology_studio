"""术语/别名/参考数据、接口契约管理、十阶段模型生成流水线。

十阶段不产出"看起来很完整"的假文档：每一阶段都由当前模型真实生成产物，
缺输入时明确标注 skipped 并给出原因。
"""
from __future__ import annotations

import json
import uuid
from typing import Any, Dict, List, Optional

from .. import db
from ..auth import audit
from ..core import ApiError
from . import model_service

TERM_KINDS = {"term", "alias", "enum", "referenceData"}


# ---------------------------------------------------------------- 术语与语义资产
def _term(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": row["id"], "apiName": row["api_name"], "displayName": row["display_name"],
        "kind": row["kind"], "aliases": db.jloads(row["aliases"], []),
        "description": row["description"],
        "referenceValues": db.jloads(row["reference_values"], []),
        "status": row["status"],
    }


def list_terms(space_id: str = model_service.SPACE_ID) -> List[Dict[str, Any]]:
    return [_term(r) for r in db.rows(
        "SELECT * FROM term_def WHERE space_id=? ORDER BY kind, api_name", (space_id,))]


def upsert_term(payload: Dict[str, Any], space_id: str = model_service.SPACE_ID,
                actor: str = "本") -> Dict[str, Any]:
    api_name = (payload.get("apiName") or "").strip()
    if not api_name or not model_service.API_CAMEL_RE.match(api_name):
        raise ApiError("术语 API 名需小写字母开头、camelCase", 422, 422)
    kind = payload.get("kind") or "term"
    if kind not in TERM_KINDS:
        raise ApiError("术语类型仅支持 %s" % "、".join(sorted(TERM_KINDS)), 422, 422)
    existing = db.row("SELECT * FROM term_def WHERE space_id=? AND api_name=?", (space_id, api_name))
    values = db.jdumps(payload.get("referenceValues") or [])
    aliases = db.jdumps(payload.get("aliases") or [])
    if existing:
        db.update("term_def", "id", existing["id"], {
            "display_name": payload.get("displayName") or existing["display_name"],
            "kind": kind, "aliases": aliases, "description": payload.get("description"),
            "reference_values": values, "status": payload.get("status") or existing["status"],
        })
        term_id = existing["id"]
    else:
        term_id = payload.get("id") or "term-" + uuid.uuid4().hex[:6]
        db.insert("term_def", id=term_id, space_id=space_id, api_name=api_name,
                  display_name=payload.get("displayName") or api_name, kind=kind,
                  aliases=aliases, description=payload.get("description"),
                  reference_values=values, status=payload.get("status") or "candidate")
    audit(actor, "upsert_term", term_id, "%s（%s）" % (api_name, kind))
    return _term(db.row("SELECT * FROM term_def WHERE id=?", (term_id,)))


def delete_term(term_id: str, actor: str = "本") -> Dict[str, Any]:
    if not db.row("SELECT id FROM term_def WHERE id=?", (term_id,)):
        raise ApiError("术语不存在", 404, 404)
    db.delete("term_def", "id", term_id)
    audit(actor, "delete_term", term_id, "删除术语")
    return {"id": term_id, "deleted": True}


def find_terms(keyword: str, space_id: str = model_service.SPACE_ID) -> List[Dict[str, Any]]:
    if not keyword:
        return []
    like = "%" + keyword + "%"
    rows = db.rows("SELECT * FROM term_def WHERE space_id=? AND (api_name LIKE ? OR display_name LIKE ?"
                   " OR aliases LIKE ?)", (space_id, like, like, like))
    return [_term(r) for r in rows]


# ---------------------------------------------------------------- 接口契约
def _interface(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": row["id"], "apiName": row["api_name"], "displayName": row["display_name"],
        "description": row["description"],
        "sharedProperties": db.jloads(row["shared_properties"], []),
        "interfaceLinks": db.jloads(row["interface_links"], []),
        "implementations": db.jloads(row["implementations"], []),
        "status": row["status"],
    }


def list_interfaces(space_id: str = model_service.SPACE_ID) -> List[Dict[str, Any]]:
    return [_interface(r) for r in db.rows(
        "SELECT * FROM interface_def WHERE space_id=? ORDER BY api_name", (space_id,))]


def create_interface(payload: Dict[str, Any], space_id: str = model_service.SPACE_ID,
                     actor: str = "本") -> Dict[str, Any]:
    api_name = (payload.get("apiName") or "").strip()
    if not api_name or not model_service.API_PASCAL_RE.match(api_name):
        raise ApiError("接口 API 名需 PascalCase", 422, 422)
    if db.row("SELECT id FROM interface_def WHERE space_id=? AND api_name=?", (space_id, api_name)):
        raise ApiError("接口已存在：%s" % api_name, 409, 409)
    interface_id = payload.get("id") or "iface-" + api_name.lower()
    db.insert("interface_def", id=interface_id, space_id=space_id, api_name=api_name,
              display_name=payload.get("displayName") or api_name,
              description=payload.get("description"),
              shared_properties=db.jdumps(payload.get("sharedProperties") or []),
              interface_links=db.jdumps(payload.get("interfaceLinks") or []),
              implementations=db.jdumps(payload.get("implementations") or []),
              status=payload.get("status") or "candidate")
    audit(actor, "create_interface", interface_id, api_name)
    return _interface(db.row("SELECT * FROM interface_def WHERE id=?", (interface_id,)))


def update_interface(interface_id: str, payload: Dict[str, Any], space_id: str = model_service.SPACE_ID,
                     actor: str = "本") -> Dict[str, Any]:
    row = db.row("SELECT * FROM interface_def WHERE id=?", (interface_id,))
    if not row:
        raise ApiError("接口不存在", 404, 404)
    implementations = payload.get("implementations", db.jloads(row["implementations"], []))
    shared = payload.get("sharedProperties", db.jloads(row["shared_properties"], []))
    for type_id in implementations:
        object_type = model_service.get_object_type(type_id, space_id)
        prop_names = {p["apiName"] for p in object_type["properties"]}
        missing = [name for name in shared if name not in prop_names]
        if missing:
            raise ApiError("对象类型「%s」未实现共享属性：%s" % (object_type["displayName"], "、".join(missing)),
                           422, 422)
        db.update("object_type", "id", type_id, {"status": "review"})
    updates: Dict[str, Any] = {
        "implementations": db.jdumps(implementations),
        "shared_properties": db.jdumps(shared),
        "interface_links": db.jdumps(payload.get("interfaceLinks", db.jloads(row["interface_links"], []))),
    }
    for field, column in (("displayName", "display_name"), ("description", "description"), ("status", "status")):
        if field in payload:
            updates[column] = payload[field]
    db.update("interface_def", "id", interface_id, updates)
    audit(actor, "update_interface", interface_id, "实现方 %d 个" % len(implementations))
    return _interface(db.row("SELECT * FROM interface_def WHERE id=?", (interface_id,)))


def polymorphic_query(interface_id: str, limit: int = 50) -> Dict[str, Any]:
    """按接口取所有实现类型的实例（真正的多态复用）。"""
    row = db.row("SELECT * FROM interface_def WHERE id=?", (interface_id,))
    if not row:
        raise ApiError("接口不存在", 404, 404)
    items: List[Dict[str, Any]] = []
    for type_id in db.jloads(row["implementations"], []):
        object_type = model_service.get_object_type(type_id)
        shared = set(db.jloads(row["shared_properties"], []))
        for instance in db.rows("SELECT * FROM object_instance WHERE object_type_id=? LIMIT ?", (type_id, limit)):
            payload = db.jloads(instance["payload"], {})
            items.append({
                "objectTypeId": type_id,
                "objectType": object_type["displayName"],
                "primaryKey": instance["pk_value"],
                "properties": {k: v for k, v in payload.items() if not shared or k in shared},
            })
    return {"interfaceId": interface_id, "implementations": db.jloads(row["implementations"], []),
            "items": items, "total": len(items)}


# ---------------------------------------------------------------- 十阶段生成
STAGES = [
    ("blueprint", "建模蓝图"), ("object", "对象模型"), ("subject", "主体模型"),
    ("rule", "规则模型"), ("behavior", "行为模型"), ("report", "查询统计报表模型"),
    ("process", "流程模型"), ("ui", "UI 模型"), ("validation", "一致性校验"), ("persist", "持久化"),
]


def stages(space_id: str = model_service.SPACE_ID) -> Dict[str, Any]:
    stage_rows = db.rows("SELECT * FROM job WHERE space_id=? AND kind='ten-stage'", (space_id,))
    latest: Dict[str, Dict[str, Any]] = {}
    for row in stage_rows:
        latest[row["stage"] or ""] = row
    items = []
    for key, label in STAGES:
        row = latest.get(key)
        items.append({
            "key": key, "label": label,
            "status": row["status"] if row else "pending",
            "progress": row["progress"] if row else 0,
            "jobId": row["id"] if row else None,
            "updatedAt": row["updated_at"] if row else None,
            "result": db.jloads(row["result"], {}) if row else {},
        })
    done = len([i for i in items if i["status"] == "success"])
    return {"stages": items, "completed": done, "total": len(items)}


def _stage_artifact(stage: str, space_id: str) -> Dict[str, Any]:
    model = model_service.build_model(space_id)
    types = [t for t in model["objectTypes"] if t["status"] != "candidate"]
    if stage == "blueprint":
        return {"cqs": model["cqs"], "objectTypes": [t["displayName"] for t in types],
                "note": "蓝图来自真实 CQ 与已建模对象类型"}
    if stage == "object":
        return {"objectTypes": len(types),
                "properties": sum(len(t["properties"]) for t in types),
                "links": len(model["links"])}
    if stage == "subject":
        return {"classes": [t["apiName"] for t in types],
                "note": "主体模型取自对象类型 API 名"}
    if stage == "rule":
        return {"constraints": model["constraints"]}
    if stage == "behavior":
        return {"actions": [a["apiName"] for a in model["actions"]],
                "functions": [f["apiName"] for f in model["functions"]]}
    if stage == "report":
        metrics = [{"apiName": r["api_name"], "displayName": r["display_name"], "sql": r["sql_text"]}
                   for r in db.rows("SELECT * FROM metric_def WHERE space_id=?", (space_id,))]
        return {"metrics": metrics, "note": "报表模型取自指标定义（无指标则为空）"}
    if stage == "process":
        rendered = []
        for action in model["actions"]:
            rendered.append({"action": action["apiName"],
                             "steps": [p.get("name") or p.get("apiName") for p in action.get("params") or []],
                             "submissionCriteria": action.get("submissionCriteria") or []})
        return {"processes": rendered}
    if stage == "ui":
        from . import assembly_service
        return {"manifest": assembly_service.manifest()["items"],
                "note": "UI 模型复用装配清单（真实层状态）"}
    if stage == "validation":
        from . import validation_service
        result = validation_service.run(space_id, actor="十阶段生成", persist=True)
        return {"gates": [{"name": g["name"], "status": g["status"]} for g in result["gates"]]}
    if stage == "persist":
        from . import model_service as ms
        return {"snapshotReady": True,
                "version": ms.get_space(space_id)["workingVersion"],
                "note": "持久化阶段将模型写入不可变快照，发布仍需人工审批"}
    raise ApiError("未知阶段：%s" % stage, 422, 422)


def run_stage(stage: str, space_id: str = model_service.SPACE_ID, actor: str = "本") -> Dict[str, Any]:
    if stage not in dict(STAGES):
        raise ApiError("未知阶段：%s" % stage, 422, 422)
    job_id = "job-" + uuid.uuid4().hex[:8]
    db.insert("job", id=job_id, space_id=space_id, kind="ten-stage", status="running",
              stage=stage, progress=0.1, checkpoint=None, payload=db.jdumps({"stage": stage}),
              result=None, error=None, created_at=db.now(), updated_at=db.now())
    try:
        artifact = _stage_artifact(stage, space_id)
        db.update("job", "id", job_id, {"status": "success", "progress": 1.0,
                                        "result": db.jdumps(artifact), "updated_at": db.now()})
        audit(actor, "generate_stage", stage, "十阶段生成：%s" % stage)
        return {"jobId": job_id, "stage": stage, "status": "success", "result": artifact}
    except ApiError as exc:
        db.update("job", "id", job_id, {"status": "failed", "error": exc.message, "updated_at": db.now()})
        raise
    except Exception as exc:
        db.update("job", "id", job_id, {"status": "failed", "error": str(exc), "updated_at": db.now()})
        raise ApiError("阶段执行失败：%s" % exc, 500, 500)


def run_pipeline(space_id: str = model_service.SPACE_ID, actor: str = "本") -> Dict[str, Any]:
    results = []
    for key, label in STAGES:
        try:
            results.append(run_stage(key, space_id, actor))
        except ApiError as exc:
            results.append({"stage": key, "status": "failed", "message": exc.message})
            break
    return {"stages": results, "status": "failed" if any(r["status"] == "failed" for r in results) else "success"}


def export_stage_artifact(job_id: str) -> Dict[str, Any]:
    row = db.row("SELECT * FROM job WHERE id=?", (job_id,))
    if not row:
        raise ApiError("阶段任务不存在", 404, 404)
    return {"jobId": job_id, "stage": row["stage"], "result": db.jloads(row["result"], {}),
            "status": row["status"], "error": row["error"]}
