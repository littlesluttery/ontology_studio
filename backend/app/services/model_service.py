"""本体建模引擎（控制平面）：模型读写、命名校验、图数据、标准导出、版本发布。"""
from __future__ import annotations

import json
import os
import re
import uuid
from typing import Any, Dict, List, Optional

from .. import db
from ..auth import audit
from ..core import ApiError

SPACE_ID = "supply-chain"
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SNAPSHOT_DIR = os.path.join(BASE_DIR, "data", "snapshots")

RESERVED = {"ontology", "object", "property", "link", "relation", "rid", "primaryKey", "typeId", "ontologyObject"}
OBJECT_ID_RE = re.compile(r"^[a-z][a-z0-9-]*$")
API_PASCAL_RE = re.compile(r"^[A-Z][A-Za-z0-9]*$")
API_CAMEL_RE = re.compile(r"^[a-z][A-Za-z0-9]*$")
PROP_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")

BASE_TYPES = {"string", "int", "decimal", "date", "enum", "boolean", "ref", "media"}
CARDINALITIES = {"ONE_ONE", "ONE_MANY", "MANY_ONE", "MANY_MANY"}


# ---------------------------------------------------------------- 序列化
def _prop(row: Dict[str, Any]) -> Dict[str, Any]:
    enum_values = db.jloads(row.get("enum_values"), [])
    return {
        "id": row["id"],
        "objectTypeId": row["object_type_id"],
        "apiName": row["api_name"],
        "label": row["display_name"],
        "displayName": row["display_name"],
        "dataType": row["base_type"],
        "baseType": row["base_type"],
        "required": bool(row["required"]),
        "isPrimaryKey": bool(row["is_primary_key"]),
        "isTitleKey": bool(row["is_title_key"]),
        "isShared": bool(row["is_shared"]),
        "sensitive": bool(row.get("sensitive")),
        "enumValues": enum_values,
        "min": row["min_value"],
        "max": row["max_value"],
        "source": row["source_column"],
        "description": row["description"],
        "sortOrder": row["sort_order"],
    }


def _link(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "apiName": row["api_name"],
        "label": row["display_name"],
        "displayName": row["display_name"],
        "pluralName": row["plural_name"],
        "sourceTypeId": row["source_type_id"],
        "targetTypeId": row["target_type_id"],
        "cardinality": row["cardinality"],
        "sourceKey": row["source_key"],
        "targetKey": row["target_key"],
        "mappingTableId": row["mapping_table_id"],
        "inverseApiName": row["inverse_api_name"],
        "description": row["description"],
        "status": row["status"],
    }


def _constraint(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "objectTypeId": row["object_type_id"],
        "kind": row["kind"],
        "target": row["target"],
        "rule": row["rule"],
        "message": row["message"],
        "status": row["status"],
        "severity": row["severity"],
        "meta": db.jloads(row["meta"], {}),
    }


def create_space(payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    name = (payload.get("name") or "").strip()
    if not name:
        raise ApiError("本体空间名称必填", 422, 422)
    space_id = payload.get("id") or "space-" + uuid.uuid4().hex[:6]
    if not OBJECT_ID_RE.match(space_id):
        raise ApiError("本体空间 ID 需小写字母开头，仅含小写字母、数字、短横线", 422, 422)
    if db.row("SELECT id FROM ontology_space WHERE id=?", (space_id,)):
        raise ApiError("本体空间 ID 已存在", 409, 409)
    db.insert(
        "ontology_space",
        id=space_id,
        name=name,
        org_id=payload.get("orgId") or "demo-org",
        visibility=payload.get("visibility") or "private",
        owner_group=payload.get("ownerGroup") or "ontology-governance",
        current_version_id=None,
        production_version_no="v0.1",
        description=payload.get("description") or "新建本体空间，先写 CQ 再建模。",
        created_at=db.now(),
        updated_at=db.now(),
    )
    audit(actor, "create_ontology_space", space_id, name)
    return get_space(space_id)


def list_spaces() -> List[Dict[str, Any]]:
    result = []
    for space in db.rows("SELECT * FROM ontology_space ORDER BY created_at"):
        result.append(
            {
                "id": space["id"],
                "name": space["name"],
                "orgId": space["org_id"],
                "visibility": space["visibility"],
                "ownerGroup": space["owner_group"],
                "version": space["production_version_no"],
                "workingVersion": _version_no(space["current_version_id"]),
                "description": space["description"],
                "objectTypeCount": db.counts("object_type", "space_id=? AND status<>'candidate'", (space["id"],)),
                "linkTypeCount": db.counts("link_type", "space_id=?", (space["id"],)),
                "cqCoverage": _coverage(space["id"]),
            }
        )
    return result


def _coverage(space_id: str) -> float:
    value = db.scalar("SELECT AVG(coverage_score) FROM competency_question WHERE space_id=?", (space_id,))
    return round(float(value or 0), 1)


def _version_no(version_id: Optional[str]) -> Optional[str]:
    if not version_id:
        return None
    row = db.row("SELECT version_no FROM ontology_version WHERE id=?", (version_id,))
    return row["version_no"] if row else None


def get_space(space_id: str) -> Dict[str, Any]:
    space = db.row("SELECT * FROM ontology_space WHERE id=?", (space_id,))
    if not space:
        raise ApiError("本体空间不存在：%s" % space_id, 404, 404)
    data = list_spaces()
    for item in data:
        if item["id"] == space_id:
            item["createdAt"] = space["created_at"]
            item["updatedAt"] = space["updated_at"]
            return item
    raise ApiError("本体空间不存在", 404, 404)


def list_object_types(space_id: str = SPACE_ID, status: Optional[str] = None) -> List[Dict[str, Any]]:
    sql = "SELECT * FROM object_type WHERE space_id=?"
    params: List[Any] = [space_id]
    if status:
        statuses = [s.strip() for s in status.split(",") if s.strip()]
        sql += " AND status IN (%s)" % ",".join("?" for _ in statuses)
        params.extend(statuses)
    sql += " ORDER BY created_at, display_name"
    return [_object_type(r) for r in db.rows(sql, params)]


def _object_type(row: Dict[str, Any]) -> Dict[str, Any]:
    props = [_prop(p) for p in db.rows(
        "SELECT * FROM property_def WHERE object_type_id=? ORDER BY sort_order, api_name", (row["id"],)
    )]
    links = [_link(l) for l in db.rows(
        "SELECT * FROM link_type WHERE source_type_id=? OR target_type_id=? ORDER BY api_name",
        (row["id"], row["id"]),
    )]
    constraints = [_constraint(c) for c in db.rows(
        "SELECT * FROM constraint_def WHERE object_type_id=? ORDER BY id", (row["id"],)
    )]
    return {
        "id": row["id"],
        "spaceId": row["space_id"],
        "apiName": row["api_name"],
        "label": row["display_name"],
        "displayName": row["display_name"],
        "pluralName": row["plural_name"],
        "description": row["description"],
        "icon": row["icon"],
        "groups": db.jloads(row["groups"], []),
        "aliases": db.jloads(row.get("aliases"), []),
        "parentTypeId": row.get("parent_type_id"),
        "primaryKeyId": row["primary_key_id"],
        "titleKeyId": row["title_key_id"],
        "backingDatasourceId": row["backing_datasource_id"],
        "status": row["status"],
        "x": row["x"],
        "y": row["y"],
        "properties": props,
        "links": links,
        "constraints": constraints,
        "propertyCount": len(props),
        "version": _version_no(db.row("SELECT current_version_id FROM ontology_space WHERE id=?", (row["space_id"],))["current_version_id"]),
    }


def get_object_type(type_id: str, space_id: str = SPACE_ID) -> Dict[str, Any]:
    row = db.row("SELECT * FROM object_type WHERE id=? AND space_id=?", (type_id, space_id))
    if not row:
        raise ApiError("对象类型不存在：%s" % type_id, 404, 404)
    return _object_type(row)


# ---------------------------------------------------------------- 命名校验
def validate_object_type(payload: Dict[str, Any], space_id: str = SPACE_ID, current_id: Optional[str] = None) -> None:
    type_id = (payload.get("id") or "").strip()
    api_name = (payload.get("apiName") or "").strip()
    display_name = (payload.get("displayName") or payload.get("label") or "").strip()
    plural = (payload.get("pluralName") or "").strip()
    if not type_id or not OBJECT_ID_RE.match(type_id):
        raise ApiError("对象类型 ID 需为小写字母开头，仅含小写字母、数字、短横线", 422, 422)
    if type_id in RESERVED:
        raise ApiError("对象类型 ID 不能使用保留字：%s" % type_id, 422, 422)
    if not api_name or not API_PASCAL_RE.match(api_name):
        raise ApiError("对象类型 API 名需大写字母开头、PascalCase、仅字母数字", 422, 422)
    if api_name.lower() in {w.lower() for w in RESERVED}:
        raise ApiError("对象类型 API 名不能使用保留字：%s" % api_name, 422, 422)
    if not display_name:
        raise ApiError("显示名称必填", 422, 422)
    if not plural:
        raise ApiError("复数显示名称必填", 422, 422)
    dup = db.row("SELECT id FROM object_type WHERE space_id=? AND (id=? OR api_name=?)",
                 (space_id, type_id, api_name))
    if dup and dup["id"] != current_id:
        raise ApiError("对象类型 ID 或 API 名已存在", 409, 409)


def validate_property(payload: Dict[str, Any], type_id: str, current_id: Optional[str] = None) -> None:
    api_name = (payload.get("apiName") or "").strip()
    if not api_name or not API_CAMEL_RE.match(api_name):
        raise ApiError("属性 API 名需小写字母开头、camelCase、仅字母数字", 422, 422)
    if api_name in RESERVED:
        raise ApiError("属性 API 名不能使用保留字：%s" % api_name, 422, 422)
    base_type = payload.get("baseType") or payload.get("dataType") or "string"
    if base_type not in BASE_TYPES:
        raise ApiError("不支持的基础类型：%s" % base_type, 422, 422)
    if base_type == "enum" and not payload.get("enumValues"):
        raise ApiError("枚举属性必须提供枚举值", 422, 422)
    dup = db.row("SELECT id FROM property_def WHERE object_type_id=? AND api_name=?", (type_id, api_name))
    if dup and dup["id"] != current_id:
        raise ApiError("同一对象类型内属性 API 名必须唯一", 409, 409)


def validate_link(payload: Dict[str, Any], space_id: str = SPACE_ID, current_id: Optional[str] = None) -> None:
    api_name = (payload.get("apiName") or "").strip()
    if not api_name or not API_CAMEL_RE.match(api_name):
        raise ApiError("链接类型 API 名需小写字母开头、camelCase", 422, 422)
    if payload.get("cardinality") not in CARDINALITIES:
        raise ApiError("基数必须为 ONE_ONE / ONE_MANY / MANY_ONE / MANY_MANY", 422, 422)
    if payload.get("cardinality") == "MANY_MANY" and not payload.get("mappingTableId"):
        raise ApiError("多对多基数必须提供支持数据源映射表", 422, 422)
    for key in ("sourceTypeId", "targetTypeId"):
        if not db.row("SELECT id FROM object_type WHERE id=? AND space_id=?", (payload.get(key), space_id)):
            raise ApiError("链接两端对象类型必须存在于同一本体空间", 422, 422)
    dup = db.row("SELECT id FROM link_type WHERE space_id=? AND api_name=?", (space_id, api_name))
    if dup and dup["id"] != current_id:
        raise ApiError("链接类型 API 名在同一本体空间内唯一", 409, 409)
    source = payload.get("sourceTypeId")
    exists = db.row(
        "SELECT id FROM link_type WHERE source_type_id=? AND api_name=?",
        (source, api_name),
    )
    if exists and exists["id"] != current_id:
        raise ApiError("同一对象类型关联的链接 API 名必须唯一", 409, 409)


# ---------------------------------------------------------------- 写操作
def _parent_cycle(type_id: str, parent_id: Optional[str], space_id: str) -> None:
    """继承链不允许成环，也不允许父类型跨空间。"""
    seen = set()
    cursor = parent_id
    while cursor:
        if cursor == type_id:
            raise ApiError("继承关系成环：%s 不能间接继承自身" % type_id, 422, 422)
        if cursor in seen:
            raise ApiError("继承链已存在环：%s" % " → ".join(sorted(seen)), 422, 422)
        seen.add(cursor)
        row = db.row("SELECT parent_type_id FROM object_type WHERE id=? AND space_id=?", (cursor, space_id))
        if not row:
            raise ApiError("父对象类型不存在或不在同一空间：%s" % cursor, 422, 422)
        cursor = row["parent_type_id"]


def _zone_candidate(ref_id: str, space_id: str, kind: str, title: str,
                    detail: Dict[str, Any]) -> None:
    """新建的模型元素默认进入候选区，供后续评审流转；重复调用不重复插入。"""
    if not ref_id or db.row("SELECT id FROM zone_item WHERE ref_id=?", (ref_id,)):
        return
    db.insert(
        "zone_item",
        id="zone-" + ref_id,
        space_id=space_id,
        zone="candidate",
        kind=kind,
        title="%s（候选）" % (title or ref_id),
        meta=db.jdumps(["建模工作台新建", "待评审"]),
        ref_id=ref_id,
        payload=db.jdumps(detail),
    )


def create_object_type(payload: Dict[str, Any], space_id: str = SPACE_ID, actor: str = "本") -> Dict[str, Any]:
    validate_object_type(payload, space_id)
    type_id = payload["id"].strip()
    parent_id = payload.get("parentTypeId")
    if parent_id:
        _parent_cycle(type_id, parent_id, space_id)
    db.insert(
        "object_type",
        id=type_id,
        space_id=space_id,
        api_name=payload["apiName"].strip(),
        display_name=payload.get("displayName") or payload.get("label"),
        plural_name=payload.get("pluralName") or payload.get("displayName", "") + "列表",
        description=payload.get("description", ""),
        icon=payload.get("icon", "object"),
        groups=db.jdumps(payload.get("groups", [])),
        aliases=db.jdumps(payload.get("aliases", [])),
        parent_type_id=parent_id,
        primary_key_id=None,
        title_key_id=None,
        backing_datasource_id=payload.get("backingDatasourceId"),
        status=payload.get("status", "candidate"),
        x=payload.get("x", 120),
        y=payload.get("y", 120),
        created_at=db.now(),
        updated_at=db.now(),
    )
    audit(actor, "create_object_type", type_id, "新增对象类型 %s" % payload["apiName"])
    _zone_candidate(type_id, space_id, "object", payload.get("displayName") or payload["apiName"],
                    {"apiName": payload["apiName"], "label": payload.get("displayName")})
    return get_object_type(type_id, space_id)


def update_object_type(type_id: str, payload: Dict[str, Any], space_id: str = SPACE_ID, actor: str = "本") -> Dict[str, Any]:
    current = get_object_type(type_id, space_id)
    merged = {
        "id": type_id,
        "apiName": payload.get("apiName", current["apiName"]),
        "displayName": payload.get("displayName", current["displayName"]),
        "pluralName": payload.get("pluralName", current["pluralName"]),
    }
    validate_object_type(merged, space_id, current_id=type_id)
    if "parentTypeId" in payload:
        parent_id = payload["parentTypeId"] or None
        if parent_id:
            _parent_cycle(type_id, parent_id, space_id)
    updates: Dict[str, Any] = {"updated_at": db.now()}
    for field, column in (
        ("apiName", "api_name"), ("displayName", "display_name"), ("pluralName", "plural_name"),
        ("description", "description"), ("icon", "icon"), ("backingDatasourceId", "backing_datasource_id"),
        ("primaryKeyId", "primary_key_id"), ("titleKeyId", "title_key_id"), ("status", "status"),
        ("parentTypeId", "parent_type_id"),
    ):
        if field in payload:
            updates[column] = payload[field]
    if "groups" in payload:
        updates["groups"] = db.jdumps(payload["groups"])
    if "aliases" in payload:
        updates["aliases"] = db.jdumps(payload["aliases"])
    db.update("object_type", "id", type_id, updates)
    audit(actor, "update_object_type", type_id, payload)
    return get_object_type(type_id, space_id)


def delete_object_type(type_id: str, space_id: str = SPACE_ID, actor: str = "本") -> Dict[str, Any]:
    get_object_type(type_id, space_id)
    refs = db.rows("SELECT api_name FROM link_type WHERE source_type_id=? OR target_type_id=?", (type_id, type_id))
    if refs:
        raise ApiError("对象类型仍被链接类型引用：%s，请先删除或调整链接" % "、".join(r["api_name"] for r in refs), 422, 422)
    impl = db.rows("SELECT api_name, implementations FROM interface_def WHERE space_id=?", (space_id,))
    for item in impl:
        if type_id in db.jloads(item["implementations"], []):
            raise ApiError("对象类型仍实现接口 %s，请先解除实现关系" % item["api_name"], 422, 422)
    db.delete("property_def", "object_type_id", type_id)
    db.delete("constraint_def", "object_type_id", type_id)
    db.delete("zone_item", "ref_id", type_id)
    db.delete("object_type", "id", type_id)
    audit(actor, "delete_object_type", type_id, "删除对象类型")
    return {"id": type_id, "deleted": True}


def add_property(type_id: str, payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    get_object_type(type_id)
    validate_property(payload, type_id)
    prop_id = payload.get("id") or "%s-%s" % (type_id, payload["apiName"])
    is_pk = bool(payload.get("isPrimaryKey"))
    is_title = bool(payload.get("isTitleKey"))
    db.insert(
        "property_def",
        id=prop_id,
        object_type_id=type_id,
        api_name=payload["apiName"],
        display_name=payload.get("displayName") or payload.get("label") or payload["apiName"],
        base_type=payload.get("baseType") or payload.get("dataType") or "string",
        required=1 if payload.get("required") else 0,
        is_shared=1 if payload.get("isShared") else 0,
        sensitive=1 if payload.get("sensitive") else 0,
        is_primary_key=1 if is_pk else 0,
        is_title_key=1 if is_title else 0,
        source_column=payload.get("source"),
        enum_values=db.jdumps(payload.get("enumValues")) if payload.get("enumValues") else None,
        min_value=payload.get("min"),
        max_value=payload.get("max"),
        description=payload.get("description"),
        sort_order=db.counts("property_def", "object_type_id=?", (type_id,)),
    )
    if is_pk:
        db.update("object_type", "id", type_id, {"primary_key_id": prop_id, "updated_at": db.now()})
    if is_title:
        db.update("object_type", "id", type_id, {"title_key_id": prop_id, "updated_at": db.now()})
    audit(actor, "add_property", type_id, payload)
    return get_object_type(type_id)


def update_property(prop_id: str, payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    row = db.row("SELECT * FROM property_def WHERE id=?", (prop_id,))
    if not row:
        raise ApiError("属性不存在", 404, 404)
    type_id = row["object_type_id"]
    validate_property(
        {"apiName": payload.get("apiName", row["api_name"]),
         "baseType": payload.get("baseType", row["base_type"]),
         "enumValues": payload.get("enumValues", db.jloads(row["enum_values"], []))},
        type_id, current_id=prop_id,
    )
    updates: Dict[str, Any] = {}
    for field, column in (
        ("apiName", "api_name"), ("displayName", "display_name"), ("description", "description"),
        ("source", "source_column"), ("min", "min_value"), ("max", "max_value"),
    ):
        if field in payload:
            updates[column] = payload[field]
    if "baseType" in payload or "dataType" in payload:
        updates["base_type"] = payload.get("baseType") or payload.get("dataType")
    if "enumValues" in payload:
        updates["enum_values"] = db.jdumps(payload["enumValues"]) if payload["enumValues"] else None
    for field, column in (("required", "required"), ("isShared", "is_shared"), ("sensitive", "sensitive")):
        if field in payload:
            updates[column] = 1 if payload[field] else 0
    if "isPrimaryKey" in payload:
        updates["is_primary_key"] = 1 if payload["isPrimaryKey"] else 0
        if payload["isPrimaryKey"]:
            db.update("object_type", "id", type_id, {"primary_key_id": prop_id})
    if "isTitleKey" in payload:
        updates["is_title_key"] = 1 if payload["isTitleKey"] else 0
        if payload["isTitleKey"]:
            db.update("object_type", "id", type_id, {"title_key_id": prop_id})
    db.update("property_def", "id", prop_id, updates)
    audit(actor, "update_property", prop_id, payload)
    return get_object_type(type_id)


def delete_property(prop_id: str, actor: str = "本") -> Dict[str, Any]:
    row = db.row("SELECT * FROM property_def WHERE id=?", (prop_id,))
    if not row:
        raise ApiError("属性不存在", 404, 404)
    if row["is_primary_key"]:
        raise ApiError("主键属性不可删除，请先变更主键", 422, 422)
    db.delete("property_def", "id", prop_id)
    db.delete("constraint_def", "target", row["api_name"])
    audit(actor, "delete_property", prop_id, "删除属性 %s" % row["api_name"])
    return get_object_type(row["object_type_id"])


def list_links(space_id: str = SPACE_ID) -> List[Dict[str, Any]]:
    return [_link(r) for r in db.rows("SELECT * FROM link_type WHERE space_id=? ORDER BY api_name", (space_id,))]


def create_link(payload: Dict[str, Any], space_id: str = SPACE_ID, actor: str = "本") -> Dict[str, Any]:
    validate_link(payload, space_id)
    link_id = payload.get("id") or "link-" + payload["apiName"].lower()
    db.insert(
        "link_type",
        id=link_id,
        space_id=space_id,
        api_name=payload["apiName"],
        display_name=payload.get("displayName") or payload["apiName"],
        plural_name=payload.get("pluralName"),
        source_type_id=payload["sourceTypeId"],
        target_type_id=payload["targetTypeId"],
        cardinality=payload["cardinality"],
        source_key=payload.get("sourceKey"),
        target_key=payload.get("targetKey"),
        mapping_table_id=payload.get("mappingTableId"),
        inverse_api_name=payload.get("inverseApiName"),
        description=payload.get("description"),
        status=payload.get("status", "candidate"),
    )
    audit(actor, "create_link", link_id, payload)
    _zone_candidate(link_id, space_id, "link", payload.get("displayName") or payload["apiName"],
                    {"apiName": payload["apiName"], "source": payload["sourceTypeId"],
                     "target": payload["targetTypeId"], "cardinality": payload["cardinality"]})
    return {"id": link_id, **payload}


def update_link(link_id: str, payload: Dict[str, Any], space_id: str = SPACE_ID, actor: str = "本") -> Dict[str, Any]:
    row = db.row("SELECT * FROM link_type WHERE id=? AND space_id=?", (link_id, space_id))
    if not row:
        raise ApiError("链接类型不存在", 404, 404)
    merged = {
        "apiName": payload.get("apiName", row["api_name"]),
        "cardinality": payload.get("cardinality", row["cardinality"]),
        "sourceTypeId": payload.get("sourceTypeId", row["source_type_id"]),
        "targetTypeId": payload.get("targetTypeId", row["target_type_id"]),
        "mappingTableId": payload.get("mappingTableId", row["mapping_table_id"]),
    }
    validate_link(merged, space_id, current_id=link_id)
    updates: Dict[str, Any] = {}
    for field, column in (
        ("apiName", "api_name"), ("displayName", "display_name"), ("pluralName", "plural_name"),
        ("cardinality", "cardinality"), ("sourceKey", "source_key"), ("targetKey", "target_key"),
        ("mappingTableId", "mapping_table_id"), ("inverseApiName", "inverse_api_name"),
        ("description", "description"), ("status", "status"),
    ):
        if field in payload:
            updates[column] = payload[field]
    db.update("link_type", "id", link_id, updates)
    audit(actor, "update_link", link_id, payload)
    return {"id": link_id, **merged, **updates}


def delete_link(link_id: str, actor: str = "本") -> Dict[str, Any]:
    if not db.row("SELECT id FROM link_type WHERE id=?", (link_id,)):
        raise ApiError("链接类型不存在", 404, 404)
    db.delete("link_type", "id", link_id)
    audit(actor, "delete_link", link_id, "删除链接类型")
    return {"id": link_id, "deleted": True}


# ---------------------------------------------------------------- 接口 / 函数 / 操作
def list_interfaces(space_id: str = SPACE_ID) -> List[Dict[str, Any]]:
    items = []
    for row in db.rows("SELECT * FROM interface_def WHERE space_id=? ORDER BY api_name", (space_id,)):
        items.append({
            "id": row["id"],
            "apiName": row["api_name"],
            "displayName": row["display_name"],
            "description": row["description"],
            "sharedProperties": db.jloads(row["shared_properties"], []),
            "interfaceLinks": db.jloads(row["interface_links"], []),
            "implementations": db.jloads(row["implementations"], []),
            "status": row["status"],
        })
    return items


def create_interface(payload: Dict[str, Any], space_id: str = SPACE_ID, actor: str = "本") -> Dict[str, Any]:
    api_name = (payload.get("apiName") or "").strip()
    if not api_name or not API_PASCAL_RE.match(api_name):
        raise ApiError("接口 API 名需 PascalCase", 422, 422)
    if db.row("SELECT id FROM interface_def WHERE space_id=? AND api_name=?", (space_id, api_name)):
        raise ApiError("接口 API 名已存在", 409, 409)
    interface_id = payload.get("id") or "iface-" + api_name.lower()
    db.insert(
        "interface_def",
        id=interface_id,
        space_id=space_id,
        api_name=api_name,
        display_name=payload.get("displayName") or api_name,
        description=payload.get("description"),
        shared_properties=db.jdumps(payload.get("sharedProperties", [])),
        interface_links=db.jdumps(payload.get("interfaceLinks", [])),
        implementations=db.jdumps(payload.get("implementations", [])),
        status=payload.get("status", "candidate"),
    )
    audit(actor, "create_interface", interface_id, payload)
    return {"id": interface_id, **payload}


def list_functions(space_id: str = SPACE_ID) -> List[Dict[str, Any]]:
    items = []
    for row in db.rows("SELECT * FROM function_def WHERE space_id=? ORDER BY api_name", (space_id,)):
        items.append({
            "id": row["id"],
            "apiName": row["api_name"],
            "displayName": row["display_name"],
            "language": row["language"],
            "signature": row["signature"],
            "dependencies": db.jloads(row["dependencies"], []),
            "timeout": row["timeout_seconds"],
            "deploymentMode": row["deployment_mode"],
            "description": row["description"],
            "status": row["status"],
        })
    return items


def create_function(payload: Dict[str, Any], space_id: str = SPACE_ID, actor: str = "本") -> Dict[str, Any]:
    api_name = (payload.get("apiName") or "").strip()
    if not API_CAMEL_RE.match(api_name):
        raise ApiError("函数 API 名需 camelCase", 422, 422)
    if payload.get("language", "typescript") not in ("typescript", "python"):
        raise ApiError("函数语言仅支持 typescript / python", 422, 422)
    fn_id = payload.get("id") or "fn-" + api_name.lower()
    db.insert(
        "function_def",
        id=fn_id,
        space_id=space_id,
        api_name=api_name,
        display_name=payload.get("displayName") or api_name,
        language=payload.get("language", "typescript"),
        signature=payload.get("signature", ""),
        dependencies=db.jdumps(payload.get("dependencies", [])),
        timeout_seconds=min(int(payload.get("timeout", 60)), 60),
        deployment_mode=payload.get("deploymentMode", "serverless"),
        description=payload.get("description"),
        status=payload.get("status", "candidate"),
    )
    audit(actor, "create_function", fn_id, payload)
    return {"id": fn_id, **payload}


def list_actions(space_id: str = SPACE_ID) -> List[Dict[str, Any]]:
    items = []
    for row in db.rows("SELECT * FROM action_type WHERE space_id=? ORDER BY display_name", (space_id,)):
        items.append({
            "id": row["id"],
            "apiName": row["api_name"],
            "displayName": row["display_name"],
            "description": row["description"],
            "params": db.jloads(row["params"], []),
            "rules": db.jloads(row["rules"], []),
            "submissionCriteria": db.jloads(row["submission_criteria"], []),
            "sideEffects": db.jloads(row["side_effects"], []),
            "permissions": db.jloads(row["permissions"], {}),
            "confirmationRequired": bool(row["confirmation_required"]),
            "approvalMode": (row["approval_mode"] if "approval_mode" in row.keys() else "request") or "request",
            "riskLevel": row["risk_level"],
            "binding": db.jloads(row["binding"], {}),
            "status": row["status"],
        })
    return items


def get_action(action_id: str) -> Dict[str, Any]:
    for item in list_actions():
        if item["id"] == action_id or item["apiName"] == action_id:
            return item
    raise ApiError("操作类型不存在：%s" % action_id, 404, 404)


def create_action(payload: Dict[str, Any], space_id: str = SPACE_ID, actor: str = "本") -> Dict[str, Any]:
    api_name = (payload.get("apiName") or "").strip()
    if not API_CAMEL_RE.match(api_name):
        raise ApiError("操作 API 名需 camelCase", 422, 422)
    if not payload.get("params"):
        raise ApiError("操作必须声明参数契约", 422, 422)
    if payload.get("riskLevel") == "high" and not payload.get("confirmationRequired"):
        raise ApiError("高风险操作必须开启二次确认", 422, 422)
    approval_mode = payload.get("approvalMode") or "request"
    if approval_mode not in ("request", "ai", "autonomous"):
        raise ApiError("approvalMode 仅支持 request / ai / autonomous", 422, 422)
    if payload.get("riskLevel") == "high" and approval_mode == "autonomous":
        raise ApiError("高风险操作不允许完全自主执行", 422, 422)
    action_id = payload.get("id") or "action-" + api_name.lower()
    db.insert(
        "action_type",
        id=action_id,
        space_id=space_id,
        api_name=api_name,
        display_name=payload.get("displayName") or api_name,
        description=payload.get("description"),
        params=db.jdumps(payload.get("params", [])),
        rules=db.jdumps(payload.get("rules", [])),
        submission_criteria=db.jdumps(payload.get("submissionCriteria", [])),
        side_effects=db.jdumps(payload.get("sideEffects", [])),
        permissions=db.jdumps(payload.get("permissions", {})),
        confirmation_required=1 if payload.get("confirmationRequired") else 0,
        approval_mode=approval_mode,
        risk_level=payload.get("riskLevel", "low"),
        binding=db.jdumps(payload.get("binding", {})),
        status=payload.get("status", "candidate"),
    )
    audit(actor, "create_action", action_id, payload)
    return get_action(action_id)


# ---------------------------------------------------------------- 图与资源树
def _zone_confidence(space_id: str) -> Dict[str, Any]:
    """候选节点的置信度取自候选区里记录的真实证据占比（若有）。"""
    confidences: Dict[str, Any] = {}
    for item in db.rows("SELECT ref_id, meta FROM zone_item WHERE space_id=? AND zone='candidate'", (space_id,)):
        for text in db.jloads(item["meta"], []):
            if isinstance(text, str) and "证据占比" in text:
                try:
                    confidences[item["ref_id"]] = round(float(text.split("证据占比")[-1].strip()), 2)
                except ValueError:
                    continue
    return confidences


def graph(space_id: str = SPACE_ID, show_candidates: bool = True) -> Dict[str, Any]:
    nodes: List[Dict[str, Any]] = []
    confidences = _zone_confidence(space_id)
    for row in db.rows("SELECT * FROM object_type WHERE space_id=? ORDER BY created_at", (space_id,)):
        if row["status"] == "candidate" and not show_candidates:
            continue
        props = [_prop(p) for p in db.rows(
            "SELECT * FROM property_def WHERE object_type_id=? ORDER BY sort_order", (row["id"],))]
        node = {
            "id": row["id"],
            "label": row["display_name"],
            "apiName": row["api_name"],
            "kind": "candidate" if row["status"] == "candidate" else "object",
            "status": row["status"],
            "x": row["x"],
            "y": row["y"],
            "properties": props,
            "confidence": confidences.get(row["id"]),
            "propertyCount": len(props),
            "primaryKey": next((p["apiName"] for p in props if p["isPrimaryKey"]), None),
        }
        nodes.append(node)

    edges = []
    for row in db.rows("SELECT * FROM link_type WHERE space_id=?", (space_id,)):
        edges.append({
            "id": row["id"],
            "source": row["source_type_id"],
            "target": row["target_type_id"],
            "label": row["api_name"],
            "cardinality": {"ONE_ONE": "1:1", "ONE_MANY": "1:N", "MANY_ONE": "N:1", "MANY_MANY": "N:M"}.get(
                row["cardinality"], row["cardinality"]
            ),
            "kind": "normal" if row["status"] == "production" else "destructive",
            "status": row["status"],
            "apiName": row["api_name"],
        })
    return {"nodes": nodes, "edges": edges}


def resources(space_id: str = SPACE_ID) -> List[Dict[str, Any]]:
    object_types = list_object_types(space_id)
    production = [t for t in object_types if t["status"] != "candidate"]
    candidates = [t for t in object_types if t["status"] == "candidate"]
    return [
        {
            "key": "objectTypes",
            "label": "对象类型",
            "count": len(production),
            "items": [
                {"id": t["id"], "label": t["displayName"], "apiName": t["apiName"], "count": t["propertyCount"],
                 "kind": "object"}
                for t in production
            ],
        },
        {
            "key": "candidates",
            "label": "AI 候选",
            "count": len(candidates),
            "items": [
                {"id": t["id"], "label": "%s（候选）" % t["displayName"], "apiName": t["apiName"],
                 "count": t["propertyCount"], "kind": "candidate"}
                for t in candidates
            ],
        },
        {
            "key": "links",
            "label": "链接类型",
            "count": len(list_links(space_id)),
            "items": [
                {"id": l["id"], "label": l["apiName"], "apiName": l["apiName"], "kind": "link"}
                for l in list_links(space_id)
            ],
        },
        {
            "key": "interfaces",
            "label": "接口",
            "count": len(list_interfaces(space_id)),
            "items": [
                {"id": i["id"], "label": i["displayName"], "apiName": i["apiName"],
                 "count": len(i["sharedProperties"]), "kind": "interface"}
                for i in list_interfaces(space_id)
            ],
        },
        {
            "key": "functions",
            "label": "函数",
            "count": len(list_functions(space_id)),
            "items": [
                {"id": f["id"], "label": f["apiName"], "apiName": f["apiName"],
                 "count": f.get("timeoutSeconds") or 0, "kind": "function"}
                for f in list_functions(space_id)
            ],
        },
        {
            "key": "actions",
            "label": "操作",
            "count": len(list_actions(space_id)),
            "items": [
                {"id": a["id"], "label": a["displayName"], "apiName": a["apiName"],
                 "count": len(a["params"]), "kind": "action"}
                for a in list_actions(space_id)
            ],
        },
    ]


# ---------------------------------------------------------------- 标准导出
def build_model(space_id: str = SPACE_ID) -> Dict[str, Any]:
    space = get_space(space_id)
    return {
        "space": space,
        "objectTypes": list_object_types(space_id),
        "links": list_links(space_id),
        "interfaces": list_interfaces(space_id),
        "functions": list_functions(space_id),
        "actions": list_actions(space_id),
        "constraints": [_constraint(c) for c in db.rows(
            "SELECT * FROM constraint_def WHERE space_id=?", (space_id,))],
        "cqs": [
            {"id": c["id"], "question": c["question_text"], "type": c["cq_type"], "coverage": c["coverage_score"]}
            for c in db.rows("SELECT * FROM competency_question WHERE space_id=?", (space_id,))
        ],
    }


def export_ttl(space_id: str = SPACE_ID) -> str:
    model = build_model(space_id)
    base = "https://ontology.internal/%s#" % space_id
    lines = [
        "@prefix : <%s> ." % base,
        "@prefix owl: <http://www.w3.org/2002/07/owl#> .",
        "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .",
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .",
        "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .",
        "@prefix sh: <http://www.w3.org/ns/shacl#> .",
        "",
        ":ontology a owl:Ontology ;",
        '  rdfs:label "%s" ;' % model["space"]["name"],
        '  owl:versionInfo "%s" .' % (model["space"]["workingVersion"] or "v1"),
        "",
    ]
    type_map = {"string": "xsd:string", "int": "xsd:integer", "decimal": "xsd:decimal",
                "date": "xsd:date", "boolean": "xsd:boolean", "ref": "owl:Thing", "media": "xsd:anyURI"}
    for t in model["objectTypes"]:
        if t["status"] == "candidate":
            continue
        lines.append(":%s a owl:Class ;" % t["apiName"])
        lines.append('  rdfs:label "%s"@zh ;' % t["displayName"])
        if t["description"]:
            lines.append('  rdfs:comment "%s"@zh ;' % t["description"].replace('"', "'"))
        parent = next((item for item in model["objectTypes"] if item["id"] == t.get("parentTypeId")), None)
        if parent:
            lines.append("  rdfs:subClassOf :%s ;" % parent["apiName"])
        if t.get("aliases"):
            lines.append('  rdfs:label %s ;' % " , ".join(
                '"%s"@zh' % alias for alias in t["aliases"]))
        lines.append("  rdfs:isDefinedBy :ontology .")
        lines.append("")
        for p in t["properties"]:
            prop = ":%s-%s" % (t["apiName"], p["apiName"])
            if p["baseType"] == "ref":
                lines.append("%s a owl:ObjectProperty ;" % prop)
                lines.append('  rdfs:label "%s"@zh ;' % p["label"])
                lines.append("  rdfs:domain :%s ." % t["apiName"])
            else:
                lines.append("%s a owl:DatatypeProperty ;" % prop)
                lines.append('  rdfs:label "%s"@zh ;' % p["label"])
                lines.append("  rdfs:domain :%s ;" % t["apiName"])
                lines.append("  rdfs:range %s ." % type_map.get(p["baseType"], "xsd:string"))
            lines.append("")
    for l in model["links"]:
        if l["status"] == "candidate":
            continue
        lines.append(":%s a owl:ObjectProperty ;" % l["apiName"])
        lines.append('  rdfs:label "%s"@zh ;' % l["label"])
        lines.append("  rdfs:domain :%s ;" % next((t["apiName"] for t in model["objectTypes"] if t["id"] == l["sourceTypeId"]), "owl:Thing"))
        lines.append("  rdfs:range :%s ." % next((t["apiName"] for t in model["objectTypes"] if t["id"] == l["targetTypeId"]), "owl:Thing"))
        if l["cardinality"] in ("ONE_ONE", "MANY_ONE"):
            lines.append(":%s rdfs:subPropertyOf :functionalProperty ." % l["apiName"])
        lines.append("")
    emitted = set()
    for c in model["constraints"]:
        if c["kind"] != "owl" or c["rule"] != "disjoint":
            continue
        meta = c.get("meta") or {}
        left = [str(item) for item in meta.get("classes") or []]
        if not left:
            continue
        for index, first in enumerate(left):
            for second in left[index + 1:]:
                pair = tuple(sorted([first, second]))
                if pair in emitted:
                    continue
                emitted.add(pair)
                lines.append(":%s owl:disjointWith :%s ." % (pair[0], pair[1]))
    if emitted:
        lines.append("")
    lines.append("# 导出时间：%s · 由 Ontology Studio 生成（OWL 2 DL 约束层）" % db.now())
    return "\n".join(lines)


def export_shacl(space_id: str = SPACE_ID) -> str:
    model = build_model(space_id)
    base = "https://ontology.internal/%s#" % space_id
    lines = [
        "@prefix sh: <http://www.w3.org/ns/shacl#> .",
        "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .",
        "@prefix : <%s> ." % base,
        "",
    ]
    for t in model["objectTypes"]:
        if t["status"] == "candidate":
            continue
        lines.append(":%sShape a sh:NodeShape ;" % t["apiName"])
        lines.append("  sh:targetClass :%s ;" % t["apiName"])
        for p in t["properties"]:
            if not p["required"] and p["min"] is None and not p["enumValues"]:
                continue
            lines.append("  sh:property [")
            lines.append("    sh:path :%s-%s ;" % (t["apiName"], p["apiName"]))
            if p["required"]:
                lines.append("    sh:minCount 1 ;")
            if p["min"] is not None:
                lines.append("    sh:minInclusive %s ;" % p["min"])
            if p["enumValues"]:
                lines.append("    sh:in ( %s ) ;" % " ".join('"%s"' % v for v in p["enumValues"]))
            lines.append('    sh:message "%s" ] ;' % (p["description"] or p["label"] + "约束"))
        lines[-1] = lines[-1].rstrip(" ;") + " ."
        lines.append("")
    lines.append("# SHACL 仅用于数据质量闸门（封闭语义、可判定、报错精确）")
    return "\n".join(lines)


def export_json(space_id: str = SPACE_ID) -> Dict[str, Any]:
    return build_model(space_id)


def import_json(payload: Dict[str, Any], space_id: str = SPACE_ID, actor: str = "本") -> Dict[str, Any]:
    """导入内部 JSON 模型资产：对象类型、属性、链接；仅写入候选区。"""
    object_types = payload.get("objectTypes") or payload.get("object_types") or []
    links = payload.get("links") or []
    created_types, created_props, created_links, skipped = [], 0, 0, []
    for item in object_types:
        candidate = {
            "id": item.get("id") or item.get("apiName", "").lower(),
            "apiName": item.get("apiName"),
            "displayName": item.get("displayName") or item.get("label") or item.get("apiName"),
            "pluralName": item.get("pluralName") or (item.get("displayName") or item.get("apiName")) + "列表",
            "description": item.get("description", "导入资产"),
            "status": "candidate",
            "x": item.get("x", 400),
            "y": item.get("y", 540),
        }
        try:
            validate_object_type(candidate, space_id)
        except ApiError as exc:
            skipped.append({"item": candidate.get("apiName"), "reason": exc.message})
            continue
        result = create_object_type(candidate, space_id, actor)
        created_types.append(result["id"])
        for prop in item.get("properties", []):
            try:
                add_property(result["id"], prop, actor)
                created_props += 1
            except ApiError as exc:
                skipped.append({"item": prop.get("apiName"), "reason": exc.message})
    for link in links:
        try:
            create_link({**link, "status": "candidate"}, space_id, actor)
            created_links += 1
        except ApiError as exc:
            skipped.append({"item": link.get("apiName"), "reason": exc.message})
    return {
        "createdObjectTypes": created_types,
        "createdProperties": created_props,
        "createdLinks": created_links,
        "skipped": skipped,
        "zone": "candidate",
    }


# ---------------------------------------------------------------- 版本与发布
def list_versions(space_id: str = SPACE_ID) -> List[Dict[str, Any]]:
    items = []
    for row in db.rows("SELECT * FROM ontology_version WHERE space_id=? ORDER BY published_at DESC", (space_id,)):
        items.append({
            "id": row["id"],
            "version": row["version_no"],
            "snapshotUri": row["snapshot_uri"],
            "diff": db.jloads(row["diff"], []),
            "breakingChanges": db.jloads(row["breaking_changes"], []),
            "cqRegression": db.jloads(row["cq_regression"], {}),
            "publishedBy": row["published_by"],
            "publishedAt": row["published_at"],
            "status": row["status"],
            "note": row["note"],
        })
    return items


def diff(space_id: str = SPACE_ID) -> Dict[str, Any]:
    versions = list_versions(space_id)
    review = next((v for v in versions if v["status"] == "review"), None)
    production = next((v for v in versions if v["status"] == "production"), None)
    lines = review["diff"] if review else []
    breaking = (review or {}).get("breakingChanges", [])
    cqs = db.rows("SELECT id FROM competency_question WHERE space_id=?", (space_id,))
    affected_cqs = cqs
    if breaking:
        affected_cqs = [
            cq for cq in cqs
            if any(change.get("key") and change["key"] in
                   db.jdumps([cq["id"], db.jdumps(db.jloads(cq["linked_elements"], []))])
                   for change in breaking)
        ] or cqs
    mcp_tools = db.counts("mcp_tool")
    sessions = db.scalar("SELECT COUNT(DISTINCT session_id) FROM assembly_message")
    actions = db.counts("action_type", "space_id=?", (space_id,))
    message = ("本次变更未检出破坏性调整" if not breaking else
               "检出 %d 项破坏性变更（%s），影响 %d 条 CQ 回归、%d 个 Action 回归、%d 个 MCP 工具暴露面。"
               "必须走破坏性变更审批。" % (len(breaking), "、".join(change.get("key", "-") for change in breaking[:5]),
                                   len(affected_cqs), actions, mcp_tools))
    return {
        "fromVersion": production["version"] if production else None,
        "toVersion": review["version"] if review else None,
        "lines": lines,
        "breakingChanges": breaking,
        "impact": {
            "downstreamApps": sessions,
            "mcpTools": mcp_tools,
            "cqRegressions": len(affected_cqs),
            "agentRegressions": actions,
            "affectedCqs": [cq["id"] for cq in affected_cqs],
            "message": message,
        },
    }


def _snapshot_path(space_id: str, version_no: str) -> str:
    return os.path.join(SNAPSHOT_DIR, "%s-%s.json" % (space_id, version_no))


def publish(space_id: str, payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    from . import validation_service

    space = get_space(space_id)
    gates = validation_service.run(space_id, actor=actor, persist=True)["gates"]
    blocked = [g for g in gates if g["status"] == "block"]
    checks = db.rows("SELECT * FROM gate_check WHERE space_id=?", (space_id,))
    blocked_checks = [c for c in checks if c["status"] == "block"]
    if blocked or blocked_checks:
        reasons = [g["name"] + "：" + "；".join(i["message"] for i in g["issues"] if i["level"] == "block")
                   for g in blocked]
        reasons += [c["label"] + "：" + (c["note"] or "") for c in blocked_checks]
        raise ApiError("发布被门禁拦截，请修复后重新校验", 409, 409, detail={"reasons": reasons})

    pending_sign = db.scalar(
        "SELECT COUNT(*) FROM zone_item WHERE space_id=? AND zone='review' AND (approved_by IS NULL OR approved_by='')",
        (space_id,),
    )
    if pending_sign:
        raise ApiError("发布被门禁拦截：评审区仍有 %d 条未签核条目" % pending_sign, 409, 409,
                       detail={"reasons": ["评审区待签核 %d 条，请先完成专家签核" % pending_sign]})

    review = db.row("SELECT * FROM ontology_version WHERE space_id=? AND status='review'", (space_id,))
    production = db.row("SELECT * FROM ontology_version WHERE space_id=? AND status='production'", (space_id,))
    next_no = payload.get("version") or _bump_version(production["version_no"] if production else "v0.1")
    version_id = "ver-" + next_no.replace(".", "-")
    if db.row("SELECT id FROM ontology_version WHERE id=?", (version_id,)):
        raise ApiError("目标版本号已存在：%s" % next_no, 409, 409)

    # 9.5：写生产区之前先做自动备份（发布前，而非发布后）
    from . import backup_service, platform_service

    backup_name = None
    try:
        backup_name = backup_service.create(actor="发布前自动备份")["name"]
    except Exception:
        backup_name = None
    os.makedirs(SNAPSHOT_DIR, exist_ok=True)
    snapshot = _snapshot_path(space_id, next_no)
    with open(snapshot, "w", encoding="utf-8") as handle:
        json.dump({"model": build_model(space_id), "createdAt": db.now(), "version": next_no},
                  handle, ensure_ascii=False, indent=2)

    from . import cq_service

    production_diff = _compute_diff(space_id, production)
    breaking = [d for d in production_diff if d["kind"] == "del"]
    measured = cq_service.measure_all(space_id)
    cqs = db.rows("SELECT id FROM competency_question WHERE space_id=?", (space_id,))
    passed = len([item for item in measured["items"] if item["coverage"] >= 60])
    cq_regression = {
        "total": len(cqs),
        "passed": passed,
        "score": round(measured["average"] / 100, 2),
        "coverage": measured["average"],
    }
    snapshot_uri = os.path.relpath(snapshot, BASE_DIR).replace("\\", "/")
    db.insert(
        "ontology_version",
        id=version_id,
        space_id=space_id,
        version_no=next_no,
        snapshot_uri="file:" + snapshot_uri,
        diff=db.jdumps(production_diff),
        breaking_changes=db.jdumps(breaking),
        cq_regression=db.jdumps(cq_regression),
        published_by=payload.get("approver") or actor,
        published_at=db.now(),
        status="production",
        note=payload.get("note") or "经发布审批写入生产区，不可变快照已归档。",
    )
    if review:
        db.update("ontology_version", "id", review["id"], {"status": "superseded"})
    db.update("ontology_space", "id", space_id,
              {"production_version_no": next_no, "current_version_id": version_id, "updated_at": db.now()})
    db.execute("UPDATE object_type SET status='production' WHERE space_id=? AND status='review'", (space_id,))
    db.execute("UPDATE link_type SET status='production' WHERE space_id=? AND status='review'", (space_id,))
    db.execute("UPDATE zone_item SET zone='production' WHERE space_id=? AND zone='review' AND approved_by IS NOT NULL",
               (space_id,))
    for check in checks:
        if check["status"] != "block":
            db.update("gate_check", "id", check["id"], {"status": "pass"})
    audit(actor, "publish", "%s %s" % (space_id, next_no), "发布至生产区，CQ 回归 %d/%d，快照 %s" % (passed, len(cqs), snapshot))
    from . import platform_service

    platform_service.emit("model.published", "%s %s" % (space_id, next_no), {
        "version": next_no,
        "versionId": version_id,
        "cqCoverage": cq_regression["coverage"],
        "breakingChanges": len(breaking),
        "prePublishBackup": backup_name,
    }, space_id=space_id)
    return {
        "version": next_no,
        "versionId": version_id,
        "snapshotUri": "file:" + snapshot_uri,
        "cqRegression": cq_regression,
        "breakingChanges": breaking,
        "publishedAt": db.now(),
        "prePublishBackup": backup_name,
    }


def _bump_version(version_no: str) -> str:
    parts = version_no.lstrip("v").split(".")
    try:
        parts = [int(p) for p in parts]
    except ValueError:
        return "v1.0"
    while len(parts) < 2:
        parts.append(0)
    parts[1] += 1
    return "v" + ".".join(str(p) for p in parts)


def _previous_model(production: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    uri = (production.get("snapshot_uri") or "").replace("file:", "")
    if not uri:
        return None
    path = uri if os.path.isabs(uri) else os.path.join(BASE_DIR, uri)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return (json.load(handle) or {}).get("model")
    except (OSError, ValueError):
        return None


def _compute_diff(space_id: str, production: Optional[Dict[str, Any]]) -> List[Dict[str, str]]:
    """真实差异：优先用评审 diff；否则与生产快照逐元素比对（add/del/modify）。"""
    review = db.row("SELECT * FROM ontology_version WHERE space_id=? AND status='review'", (space_id,))
    if review:
        stored = db.jloads(review["diff"], [])
        if stored:
            return stored
    if not production:
        return []
    previous = _previous_model(production)
    current = build_model(space_id)
    if not previous:
        published_at = production.get("published_at") or ""
        return [
            {"kind": "add", "scope": "objectType", "key": row["api_name"], "note": "生产发布后新增对象类型"}
            for row in db.rows("SELECT * FROM object_type WHERE space_id=? AND created_at>? ORDER BY created_at",
                               (space_id, published_at))
        ]
    lines: List[Dict[str, str]] = []
    old_types = {t["id"]: t for t in previous.get("objectTypes", [])}
    new_types = {t["id"]: t for t in current.get("objectTypes", []) if t["status"] != "candidate"}
    for type_id in sorted(set(new_types) - set(old_types)):
        lines.append({"kind": "add", "scope": "objectType", "key": new_types[type_id]["apiName"],
                      "note": "新增对象类型"})
    for type_id in sorted(set(old_types) - set(new_types)):
        lines.append({"kind": "del", "scope": "objectType", "key": old_types[type_id]["apiName"],
                      "note": "删除对象类型（破坏性）"})
    for type_id in sorted(set(new_types) & set(old_types)):
        old_props = {p["apiName"]: p for p in old_types[type_id]["properties"]}
        new_props = {p["apiName"]: p for p in new_types[type_id]["properties"]}
        for name in sorted(set(new_props) - set(old_props)):
            lines.append({"kind": "add", "scope": "property",
                          "key": "%s.%s" % (new_types[type_id]["apiName"], name), "note": "新增属性"})
        for name in sorted(set(old_props) - set(new_props)):
            lines.append({"kind": "del", "scope": "property",
                          "key": "%s.%s" % (new_types[type_id]["apiName"], name),
                          "note": "删除属性（破坏性）"})
        for name in sorted(set(old_props) & set(new_props)):
            if old_props[name].get("baseType") != new_props[name].get("baseType") or \
                    bool(old_props[name].get("required")) != bool(new_props[name].get("required")):
                lines.append({"kind": "modify", "scope": "property",
                              "key": "%s.%s" % (new_types[type_id]["apiName"], name),
                              "note": "属性类型或必填性变更"})
    old_links = {l["id"]: l for l in previous.get("links", [])}
    new_links = {l["id"]: l for l in current.get("links", []) if l["status"] != "candidate"}
    for link_id in sorted(set(new_links) - set(old_links)):
        lines.append({"kind": "add", "scope": "link", "key": new_links[link_id]["apiName"], "note": "新增链接类型"})
    for link_id in sorted(set(old_links) - set(new_links)):
        lines.append({"kind": "del", "scope": "link", "key": old_links[link_id]["apiName"],
                      "note": "删除链接类型（破坏性）"})
    for link_id in sorted(set(new_links) & set(old_links)):
        old, new = old_links[link_id], new_links[link_id]
        if any(old.get(key) != new.get(key) for key in ("cardinality", "sourceTypeId", "targetTypeId")):
            lines.append({"kind": "modify", "scope": "link", "key": new["apiName"],
                          "note": "链接基数或端点变更"})
    return lines


def rollback(space_id: str, payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    target = payload.get("versionId") or payload.get("version")
    if not target:
        raise ApiError("必须指定回滚目标版本", 422, 422)
    version = db.row("SELECT * FROM ontology_version WHERE space_id=? AND (id=? OR version_no=?)",
                     (space_id, target, target))
    if not version:
        raise ApiError("目标版本不存在", 404, 404)
    if version["status"] != "production":
        raise ApiError("只能回滚到已发布的生产区版本", 422, 422)
    db.update("ontology_version", "id", version["id"], {"published_at": db.now(), "note": "回滚目标版本"})
    db.update("ontology_space", "id", space_id,
              {"production_version_no": version["version_no"], "current_version_id": version["id"],
               "updated_at": db.now()})
    audit(actor, "rollback", "%s %s" % (space_id, version["version_no"]), "回滚至 %s" % version["version_no"])
    return {"version": version["version_no"], "snapshotUri": version["snapshot_uri"], "rolledBackAt": db.now()}


# ---------------------------------------------------------------- 检索
def search(space_id: str, keyword: str) -> List[Dict[str, Any]]:
    kw = "%" + (keyword or "").strip() + "%"
    results: List[Dict[str, Any]] = []
    for row in db.rows(
        "SELECT * FROM object_type WHERE space_id=? AND (display_name LIKE ? OR api_name LIKE ?) LIMIT 5",
        (space_id, kw, kw),
    ):
        results.append({"kind": "objectType", "id": row["id"], "title": row["display_name"],
                        "subtitle": row["api_name"], "path": "/modeling/%s" % space_id})
    for row in db.rows(
        "SELECT * FROM competency_question WHERE space_id=? AND question_text LIKE ? LIMIT 5",
        (space_id, kw),
    ):
        results.append({"kind": "cq", "id": row["id"], "title": row["question_text"],
                        "subtitle": "CQ · 覆盖 %s%%" % row["coverage_score"],
                        "path": "/modeling/%s/cq" % space_id})
    for row in db.rows(
        "SELECT * FROM knowledge_doc WHERE title LIKE ? LIMIT 5", (kw,)
    ):
        results.append({"kind": "document", "id": row["id"], "title": row["title"],
                        "subtitle": "知识文档 · %s" % row["doc_version"], "path": "/knowledge"})
    for row in db.rows(
        "SELECT * FROM action_type WHERE space_id=? AND display_name LIKE ? LIMIT 5", (space_id, kw)
    ):
        results.append({"kind": "action", "id": row["id"], "title": row["display_name"],
                        "subtitle": "Action 类型", "path": "/agent"})
    return results
