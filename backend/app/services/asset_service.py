"""对象集、事实双时间、质量报告、实体对齐、冲突裁决、RML 导出。

全部基于真实落库数据计算，不做任何推测性填充。
"""
from __future__ import annotations

import difflib
import re
import uuid
from typing import Any, Dict, List, Optional

from .. import db
from ..auth import audit
from ..core import ApiError
from . import data_service, model_service


# ---------------------------------------------------------------- 对象集
def list_object_sets(space_id: str = model_service.SPACE_ID) -> List[Dict[str, Any]]:
    items = []
    for row in db.rows("SELECT * FROM object_set WHERE space_id=? ORDER BY created_at DESC", (space_id,)):
        items.append({
            "id": row["id"],
            "objectTypeId": row["object_type_id"],
            "name": row["name"],
            "filters": db.jloads(row["filters"], {}),
            "columns": db.jloads(row["columns"], []),
            "createdBy": row["created_by"],
            "createdAt": row["created_at"],
        })
    return items


def create_object_set(payload: Dict[str, Any], space_id: str = model_service.SPACE_ID,
                      actor: str = "本") -> Dict[str, Any]:
    name = (payload.get("name") or "").strip()
    type_id = payload.get("objectTypeId")
    if not name or not type_id:
        raise ApiError("对象集需要名称与对象类型", 422, 422)
    model_service.get_object_type(type_id, space_id)
    set_id = payload.get("id") or "oset-" + uuid.uuid4().hex[:8]
    db.insert("object_set", id=set_id, space_id=space_id, object_type_id=type_id, name=name,
              filters=db.jdumps(payload.get("filters") or {}),
              columns=db.jdumps(payload.get("columns") or []),
              created_by=actor, created_at=db.now())
    audit(actor, "create_object_set", set_id, name)
    return get_object_set(set_id)


def get_object_set(set_id: str) -> Dict[str, Any]:
    row = db.row("SELECT * FROM object_set WHERE id=?", (set_id,))
    if not row:
        raise ApiError("对象集不存在：%s" % set_id, 404, 404)
    return {"id": row["id"], "objectTypeId": row["object_type_id"], "name": row["name"],
            "filters": db.jloads(row["filters"], {}), "columns": db.jloads(row["columns"], []),
            "createdBy": row["created_by"], "createdAt": row["created_at"]}


def update_object_set(set_id: str, payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    current = get_object_set(set_id)
    name = (payload.get("name") or "").strip() or current["name"]
    type_id = payload.get("objectTypeId") or current["objectTypeId"]
    model_service.get_object_type(type_id, model_service.SPACE_ID)
    db.update("object_set", "id", set_id, {
        "object_type_id": type_id, "name": name,
        "filters": db.jdumps(payload.get("filters", current["filters"])),
        "columns": db.jdumps(payload.get("columns", current["columns"])),
    })
    audit(actor, "update_object_set", set_id, name)
    return get_object_set(set_id)


def run_object_set(set_id: str, limit: int = 50, offset: int = 0,
                   denied: Optional[List[str]] = None) -> Dict[str, Any]:
    item = get_object_set(set_id)
    result = data_service.query_objects(item["objectTypeId"], item["filters"], limit, offset, denied)
    result["objectSet"] = {"id": item["id"], "name": item["name"]}
    return result


def delete_object_set(set_id: str, actor: str = "本") -> Dict[str, Any]:
    get_object_set(set_id)
    db.delete("object_set", "id", set_id)
    audit(actor, "delete_object_set", set_id, "删除对象集")
    return {"id": set_id, "deleted": True}


# ---------------------------------------------------------------- 事实：双时间
def facts(object_type_id: Optional[str] = None, primary_key: Optional[str] = None,
          as_of: Optional[str] = None, predicate: Optional[str] = None,
          limit: int = 200) -> Dict[str, Any]:
    where = "1=1"
    params: List[Any] = []
    if object_type_id and primary_key:
        where += " AND subject_id=?"
        params.append("%s:%s" % (object_type_id, primary_key))
    elif object_type_id:
        where += " AND subject_id LIKE ?"
        params.append(object_type_id + ":%")
    if predicate:
        where += " AND predicate_id=?"
        params.append(predicate)
    if as_of:
        where += " AND valid_from<=? AND (valid_to IS NULL OR valid_to>?)"
        params.extend([as_of, as_of])
    rows = db.rows("SELECT * FROM fact WHERE %s ORDER BY id DESC LIMIT ?" % where,
                   tuple(params) + (max(1, min(int(limit), 1000)),))
    items = [{
        "id": r["id"], "subject": r["subject_id"], "predicate": r["predicate_id"],
        "object": db.jloads(r["object_value"], r["object_value"]),
        "sourceId": r["source_id"], "chunkId": r["chunk_id"],
        "offset": [r["offset_start"], r["offset_end"]],
        "confidence": r["confidence"], "validFrom": r["valid_from"], "validTo": r["valid_to"],
        "txnTime": r["txn_time"],
    } for r in rows]
    return {"items": items, "total": len(items), "asOf": as_of}


# ---------------------------------------------------------------- 质量报告
def quality_report(object_type_id: str) -> Dict[str, Any]:
    object_type = model_service.get_object_type(object_type_id)
    props = object_type["properties"]
    instances = db.rows("SELECT * FROM object_instance WHERE object_type_id=?", (object_type_id,))
    issues: List[Dict[str, Any]] = []
    seen_pk = set()
    filled = {p["apiName"]: 0 for p in props}
    for item in instances:
        payload = db.jloads(item["payload"], {})
        pk = item["pk_value"]
        if pk in seen_pk:
            issues.append({"level": "block", "code": "DUPLICATE_PK", "target": pk,
                           "message": "主键重复：%s" % pk})
        seen_pk.add(pk)
        for prop in props:
            name = prop["apiName"]
            value = payload.get(name)
            if value not in (None, ""):
                filled[name] += 1
            if prop["required"] and value in (None, ""):
                issues.append({"level": "block", "code": "REQUIRED", "target": "%s.%s" % (pk, name),
                               "message": "必填属性为空"})
            if value in (None, ""):
                continue
            base = prop["baseType"]
            if base in ("int", "decimal") and not isinstance(value, (int, float)):
                issues.append({"level": "warn", "code": "TYPE", "target": "%s.%s" % (pk, name),
                               "message": "类型不符：期望 %s" % base})
            if base == "enum" and prop["enumValues"] and str(value) not in prop["enumValues"]:
                issues.append({"level": "warn", "code": "ENUM", "target": "%s.%s" % (pk, name),
                               "message": "枚举越界：%s" % value})
    # 悬空外键：payload 中的 FK 值在目标类型中不存在
    links = [l for l in model_service.list_links() if l["sourceTypeId"] == object_type_id]
    dangling = 0
    for link in links:
        target_pks = {r["pk_value"] for r in db.rows(
            "SELECT pk_value FROM object_instance WHERE object_type_id=?", (link["targetTypeId"],))}
        for item in instances:
            value = db.jloads(item["payload"], {}).get(link.get("sourceKey") or "")
            if value not in (None, "") and str(value) not in target_pks:
                dangling += 1
                issues.append({"level": "warn", "code": "DANGLING_FK",
                               "target": "%s.%s" % (item["pk_value"], link["apiName"]),
                               "message": "外键值 %s 在 %s 中不存在" % (value, link["targetTypeId"])})
    total = len(instances)
    completeness = {name: (round(count * 100 / total, 1) if total else 0.0) for name, count in filled.items()}
    return {
        "objectTypeId": object_type_id,
        "instances": total,
        "issues": issues,
        "counts": {
            "block": len([i for i in issues if i["level"] == "block"]),
            "warn": len([i for i in issues if i["level"] == "warn"]),
            "danglingForeignKeys": dangling,
        },
        "completeness": completeness,
        "pass": not [i for i in issues if i["level"] == "block"],
    }


# ---------------------------------------------------------------- 实体对齐
def _norm(text: Any) -> str:
    return re.sub(r"[\s\-_（）()]+", "", str(text or "")).lower()


def align(object_type_id: str, threshold: float = 0.86, space_id: str = model_service.SPACE_ID,
          actor: str = "本") -> Dict[str, Any]:
    """按业务标识 + 属性相似度跨来源聚类；结果写入 entity_alignment，供查询合并。"""
    object_type = model_service.get_object_type(object_type_id, space_id)
    title_prop = next((p["apiName"] for p in object_type["properties"] if p["isTitleKey"]), None)
    instances = db.rows("SELECT * FROM object_instance WHERE object_type_id=?", (object_type_id,))
    groups: List[Dict[str, Any]] = []
    for item in instances:
        payload = db.jloads(item["payload"], {})
        text = payload.get(title_prop) if title_prop else payload.get(object_type["properties"][0]["apiName"])
        key = _norm(text)
        placed = False
        for group in groups:
            score = difflib.SequenceMatcher(None, key, group["key"]).ratio()
            if key and key == group["key"]:
                score = 1.0
            if score >= threshold:
                group["members"].append(item)
                group["score"] = min(group["score"], round(score, 3))
                placed = True
                break
        if not placed:
            groups.append({"key": key, "score": 1.0, "members": [item]})

    db.execute("DELETE FROM entity_alignment WHERE object_type_id=?", (object_type_id,))
    merged = 0
    for group in groups:
        if len(group["members"]) < 2:
            continue
        canonical = sorted(group["members"], key=lambda m: (-len(str(m["pk_value"])), m["pk_value"]))[0]
        for member in group["members"]:
            db.insert("entity_alignment", id="ea-" + uuid.uuid4().hex[:8], space_id=space_id,
                      object_type_id=object_type_id, canonical_pk=canonical["pk_value"],
                      member_source=member["source_id"], member_pk=member["pk_value"],
                      score=group["score"], method="business-key+similarity", status="candidate",
                      created_at=db.now())
            merged += 1
    audit(actor, "align_entities", object_type_id, "生成 %d 组对齐，涉及 %d 条实例" %
          (len([g for g in groups if len(g["members"]) > 1]), merged))
    return {"objectTypeId": object_type_id, "threshold": threshold,
            "groups": [{"canonical": g["members"][0]["pk_value"],
                        "members": [m["pk_value"] for m in g["members"]], "score": g["score"]}
                       for g in groups if len(g["members"]) > 1],
            "alignedMembers": merged}


def alignments(object_type_id: Optional[str] = None) -> List[Dict[str, Any]]:
    sql = "SELECT * FROM entity_alignment"
    params: List[Any] = []
    if object_type_id:
        sql += " WHERE object_type_id=?"
        params.append(object_type_id)
    sql += " ORDER BY canonical_pk, member_pk"
    return [{"id": r["id"], "objectTypeId": r["object_type_id"], "canonicalPk": r["canonical_pk"],
             "memberSource": r["member_source"], "memberPk": r["member_pk"], "score": r["score"],
             "method": r["method"], "status": r["status"], "createdAt": r["created_at"]}
            for r in db.rows(sql, tuple(params))]


# ---------------------------------------------------------------- 冲突与优先级
def conflicts(status: Optional[str] = None) -> List[Dict[str, Any]]:
    sql = "SELECT * FROM conflict_record"
    params: List[Any] = []
    if status:
        sql += " WHERE status=?"
        params.append(status)
    sql += " ORDER BY created_at DESC"
    return [{"id": r["id"], "objectTypeId": r["object_type_id"], "pk": r["pk_value"], "prop": r["prop"],
             "values": db.jloads(r["values_text"], []), "winner": r["winner"], "status": r["status"],
             "createdAt": r["created_at"]} for r in db.rows(sql, tuple(params))]


def resolve_conflict(conflict_id: str, winner_source: str, actor: str = "本") -> Dict[str, Any]:
    row = db.row("SELECT * FROM conflict_record WHERE id=?", (conflict_id,))
    if not row:
        raise ApiError("冲突记录不存在", 404, 404)
    values = db.jloads(row["values_text"], [])
    if winner_source not in [v.get("source") for v in values]:
        raise ApiError("winner_source 必须是冲突记录中的来源之一", 422, 422)
    db.update("conflict_record", "id", conflict_id, {"winner": winner_source, "status": "resolved"})
    audit(actor, "resolve_conflict", conflict_id, "裁决来源 %s" % winner_source)
    return {"id": conflict_id, "winner": winner_source, "status": "resolved"}


def set_source_priority(payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    space_id = payload.get("spaceId") or model_service.SPACE_ID
    type_id, prop, source_id = payload.get("objectTypeId"), payload.get("prop"), payload.get("sourceId")
    if not type_id or not source_id:
        raise ApiError("需要 objectTypeId 与 sourceId", 422, 422)
    db.execute(
        "INSERT OR REPLACE INTO source_priority (space_id, object_type_id, prop, source_id, priority)"
        " VALUES (?,?,?,?,?)",
        (space_id, type_id, prop or "*", source_id, int(payload.get("priority", 0))),
    )
    audit(actor, "set_source_priority", "%s/%s" % (type_id, prop), "来源 %s 优先级 %s"
          % (source_id, payload.get("priority")))
    return {"objectTypeId": type_id, "prop": prop, "sourceId": source_id,
            "priority": int(payload.get("priority", 0))}


# ---------------------------------------------------------------- RML 导出
def rml(datasource_id: str, object_type_id: Optional[str] = None) -> str:
    source = db.row("SELECT * FROM datasource WHERE id=?", (datasource_id,))
    if not source:
        raise ApiError("数据源不存在", 404, 404)
    sql = "SELECT * FROM field_mapping WHERE datasource_id=?" + (
        " AND object_type_id=?" if object_type_id else "") + " ORDER BY object_type_id, id"
    mappings = db.rows(sql, (datasource_id, object_type_id) if object_type_id else (datasource_id,))
    if not mappings:
        raise ApiError("没有可导出的映射", 422, 422)
    base = "https://ontology.internal/%s#" % model_service.SPACE_ID
    lines = [
        "@prefix rr: <http://www.w3.org/ns/r2rml#> .",
        "@prefix ql: <http://semweb.mmlab.be/ns/ql#> .",
        "@prefix : <%s> ." % base,
        "",
    ]
    by_type: Dict[str, List[Dict[str, Any]]] = {}
    for item in mappings:
        by_type.setdefault(item["object_type_id"], []).append(item)
    for type_id, rows in by_type.items():
        table = rows[0]["source_table"]
        pk = next((m for m in rows if m["is_pk"]), rows[0])
        lines += [
            "<#TriplesMap_%s> a rr:TriplesMap ;" % type_id,
            "  rr:logicalTable [ rr:tableName \"%s\" ] ;" % table,
            "  rr:subjectMap [ rr:template \"%s{%s}\" ; rr:class :%s ] ;"
            % (base + type_id + "/", pk["source_field"], type_id),
        ]
        for mapping in rows:
            if mapping["mapping_kind"] == "link" or mapping["is_pk"]:
                continue
            lines.append("  rr:predicateObjectMap [")
            lines.append("    rr:predicate :%s-%s ;" % (type_id, mapping["target_prop"]))
            lines.append("    rr:objectMap [ rr:column \"%s\" ]" % mapping["source_field"])
            lines.append("  ] ;")
        lines.append("  .")
        lines.append("")
    return "\n".join(lines)
