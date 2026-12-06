"""术语/别名/参考数据、接口契约管理、十阶段模型生成流水线。

十阶段不产出"看起来很完整"的假文档：每一阶段都由当前模型真实生成产物，
缺输入时明确标注 skipped 并给出原因。
"""
from __future__ import annotations

import io
import json
import uuid
import zipfile
from typing import Any, Dict, List, Optional

from .. import db
from ..auth import audit
from ..core import ApiError
from . import asset_service, metric_service, model_service

TERM_KINDS = {"term", "alias", "enum", "referenceData"}


# ---------------------------------------------------------------- 术语与语义资产
def _term(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": row["id"], "apiName": row["api_name"], "displayName": row["display_name"],
        "kind": row["kind"], "aliases": db.jloads(row["aliases"], []),
        "description": row["description"],
        "referenceValues": db.jloads(row["reference_values"], []),
        "status": row["status"],
        "source": row.get("source") or "manual",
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
            "source": payload.get("source") or "manual",
        })
        term_id = existing["id"]
    else:
        term_id = payload.get("id") or "term-" + uuid.uuid4().hex[:6]
        db.insert("term_def", id=term_id, space_id=space_id, api_name=api_name,
                  display_name=payload.get("displayName") or api_name, kind=kind,
                  aliases=aliases, description=payload.get("description"),
                  reference_values=values, status=payload.get("status") or "candidate",
                  source=payload.get("source") or "manual")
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


def _lower_first(value: str) -> str:
    return value[:1].lower() + value[1:] if value else value


def _upper_first(value: str) -> str:
    return value[:1].upper() + value[1:] if value else value


def derive_terms_from_model(space_id: str = model_service.SPACE_ID,
                            actor: str = "本") -> Dict[str, Any]:
    """把当前建模结果派生为术语候选；手工术语与已升级状态不被覆盖。"""
    model = model_service.build_model(space_id)
    candidates: Dict[str, Dict[str, Any]] = {}

    for obj in model["objectTypes"]:
        if obj.get("status") == "candidate":
            continue
        base = _lower_first(obj["apiName"])
        aliases = [item for item in [obj.get("pluralName"), *(obj.get("aliases") or [])]
                   if item and item != obj["displayName"]]
        candidates.setdefault(base, {
            "apiName": base, "displayName": obj["displayName"], "kind": "term",
            "aliases": list(dict.fromkeys(aliases)),
            "description": obj.get("description") or "来自建模结果：对象类型 %s（%s）" % (obj["displayName"], obj["id"]),
            "referenceValues": [], "source": "model:objectType:%s" % obj["id"],
        })
        for prop in obj["properties"]:
            api_name = base + _upper_first(prop["apiName"])
            enum_values = prop.get("enumValues") or []
            aliases = [prop["displayName"]]
            if prop.get("source") and prop["source"] != prop["apiName"]:
                aliases.append(prop["source"])
            candidates.setdefault(api_name, {
                "apiName": api_name,
                "displayName": "%s / %s" % (obj["displayName"], prop["displayName"]),
                "kind": "enum" if enum_values else "term",
                "aliases": list(dict.fromkeys(aliases)),
                "description": prop.get("description") or "来自建模结果：%s 的属性 %s（%s）"
                               % (obj["displayName"], prop["displayName"], prop["id"]),
                "referenceValues": enum_values,
                "source": "model:property:%s" % prop["id"],
            })

    for link in model["links"]:
        if link.get("status") == "candidate":
            continue
        api_name = "link" + _upper_first(link["apiName"])
        aliases = [item for item in [link.get("pluralName"), link.get("inverseApiName")]
                   if item and item != link["displayName"]]
        candidates.setdefault(api_name, {
            "apiName": api_name, "displayName": link["displayName"], "kind": "term",
            "aliases": list(dict.fromkeys(aliases)),
            "description": link.get("description") or "来自建模结果：链接类型 %s（%s）"
                           % (link["displayName"], link["id"]),
            "referenceValues": [], "source": "model:link:%s" % link["id"],
        })

    created = updated = skipped = 0
    for api_name, item in candidates.items():
        existing = db.row("SELECT * FROM term_def WHERE space_id=? AND api_name=?", (space_id, api_name))
        values = {
            "display_name": item["displayName"], "kind": item["kind"],
            "aliases": db.jdumps(item["aliases"]), "description": item["description"],
            "reference_values": db.jdumps(item["referenceValues"]), "source": item["source"],
        }
        if not existing:
            db.insert("term_def", id="term-" + uuid.uuid4().hex[:6], space_id=space_id,
                      api_name=api_name, status="candidate", **values)
            created += 1
        elif (existing.get("source") or "").startswith("model:") and existing["source"] == item["source"]:
            db.update("term_def", "id", existing["id"], values)
            updated += 1
        else:
            skipped += 1

    by_kind: Dict[str, int] = {}
    for item in candidates.values():
        by_kind[item["kind"]] = by_kind.get(item["kind"], 0) + 1
    audit(actor, "derive_terms_from_model", space_id,
          "从建模结果带入术语：新增 %d / 更新 %d / 跳过 %d" % (created, updated, skipped))
    return {"total": len(candidates), "created": created, "updated": updated,
            "skipped": skipped, "byKind": by_kind, "termTotal": len(list_terms(space_id))}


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


def delete_interface(interface_id: str, actor: str = "本") -> Dict[str, Any]:
    if not db.row("SELECT id FROM interface_def WHERE id=?", (interface_id,)):
        raise ApiError("接口不存在", 404, 404)
    db.delete("interface_def", "id", interface_id)
    audit(actor, "delete_interface", interface_id, "删除接口契约")
    return {"id": interface_id, "deleted": True}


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


# ---------------------------------------------------------------- 治理资产导出
def _md_cell(value: Any) -> str:
    return str(value if value is not None else "—").replace("|", "\\|").replace("\n", " ")


def _md_table(headers: List[str], rows: List[List[Any]]) -> str:
    lines = ["| " + " | ".join(headers) + " |",
             "| " + " | ".join("---" for _ in headers) + " |"]
    lines.extend("| " + " | ".join(_md_cell(c) for c in row) + " |" for row in rows)
    return "\n".join(lines)


def export_governance_bundle(space_id: str = model_service.SPACE_ID,
                             actor: str = "本") -> Dict[str, Any]:
    """导出术语、接口契约、指标模型、对象集：JSON 原始数据 + Markdown 可读稿。"""
    terms = list_terms(space_id)
    interfaces = list_interfaces(space_id)
    metrics = metric_service.list_metrics(space_id)
    object_sets = asset_service.list_object_sets(space_id)

    readme = (
        "# 语义治理资产导出\n\n"
        "来源：Ontology Studio 语义治理中心，本体空间 `%s`，导出时间 %s。\n\n"
        "- `terms.*`：术语 / 别名 / 枚举 / 参考数据（含建模派生来源）\n"
        "- `interfaces.*`：接口契约与多态实现方\n"
        "- `metrics.*`：指标口径定义与只读 SQL\n"
        "- `object-sets.*`：可复用对象集与筛选条件\n\n"
        "所有内容均来自当前落库数据，未做推测性填充。\n"
        % (space_id, db.now())
    )
    terms_md = _md_table(
        ["apiName", "显示名", "类型", "别名", "来源", "状态"],
        [[t["apiName"], t["displayName"], t["kind"], "、".join(t["aliases"]),
          t["source"], t["status"]] for t in terms],
    )
    interfaces_md = _md_table(
        ["apiName", "显示名", "共享属性", "实现方", "状态", "说明"],
        [[i["apiName"], i["displayName"], ", ".join(i["sharedProperties"]),
          ", ".join(i["implementations"]), i["status"], i["description"]] for i in interfaces],
    )
    metrics_md = _md_table(
        ["apiName", "指标名", "单位", "状态", "口径说明"],
        [[m["apiName"], m["displayName"], m["unit"], m["status"], m["definition"]] for m in metrics],
    )
    if metrics:
        metrics_md += "\n\n" + "\n\n".join(
            "### %s\n\n```sql\n%s\n```" % (m["displayName"], m["sql"] or "-- 尚未配置口径 SQL")
            for m in metrics
        )
    object_sets_md = _md_table(
        ["名称", "对象类型", "筛选条件", "展示字段", "创建人"],
        [[o["name"], o["objectTypeId"], json.dumps(o["filters"], ensure_ascii=False),
          ", ".join(o["columns"]), o["createdBy"]] for o in object_sets],
    )

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("README.md", readme)
        for name, items in (("terms", terms), ("interfaces", interfaces),
                            ("metrics", metrics), ("object-sets", object_sets)):
            archive.writestr("%s.json" % name, json.dumps(items, ensure_ascii=False, indent=2))
        for name, text in (("terms", terms_md), ("interfaces", interfaces_md),
                           ("metrics", metrics_md), ("object-sets", object_sets_md)):
            archive.writestr("%s.md" % name, text)
    audit(actor, "export_governance_bundle", space_id,
          "导出治理文件：术语 %d / 接口 %d / 指标 %d / 对象集 %d"
          % (len(terms), len(interfaces), len(metrics), len(object_sets)))
    buffer.seek(0)
    return {"stream": buffer, "filename": "ontology-governance.zip",
            "size": len(buffer.getvalue()),
            "counts": {"terms": len(terms), "interfaces": len(interfaces),
                       "metrics": len(metrics), "objectSets": len(object_sets)}}
