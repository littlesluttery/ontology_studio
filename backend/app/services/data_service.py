"""语义治理与数据中心：真实源探查、字段映射、映射校验、物化构建、对象查询与关系遍历。

所有返回值都来自真实数据源或真实落库数据；没有硬编码表结构，也没有伪造计数。
"""
from __future__ import annotations

import glob
import os
import uuid
from typing import Any, Dict, List, Optional, Tuple

from .. import connect, db
from ..auth import audit
from ..core import ApiError
from . import ingest_service, model_service

READONLY_NOTICE = "只读边界：仅探查表结构与元数据，读业务数据用于物化构建，不回写源库。连接配置本地保存。"
MAX_TRAVERSE_DEPTH = 3
MAX_TRAVERSE_NODES = 200


# ---------------------------------------------------------------- 数据源
def _source_dict(row: Dict[str, Any], remote: Optional[List[Dict[str, Any]]] = None,
                 error: Optional[str] = None) -> Dict[str, Any]:
    config = db.jloads(row["config"], {})
    item = {
        "id": row["id"],
        "name": row["name"],
        "kind": row["kind"],
        "dialect": row["dialect"],
        "status": row["status"],
        "readonly": bool(row["readonly"]),
        "config": config,
        "note": row["note"],
        "tableCount": len(remote or []),
        "mappingCount": db.counts("field_mapping", "datasource_id=?", (row["id"],)),
    }
    if error:
        item["lastError"] = error
    return item


def list_sources() -> List[Dict[str, Any]]:
    items = []
    for row in db.rows("SELECT * FROM datasource ORDER BY name"):
        try:
            remote = connect.tables(row)
            items.append(_source_dict(row, remote))
        except ApiError as exc:
            items.append(_source_dict(row, [], exc.message))
        except Exception as exc:  # noqa: BLE001 - 单个源不可连不应拖垮整个列表
            items.append(_source_dict(row, [], str(exc)[:300]))
    return items


def get_source(source_id: str) -> Dict[str, Any]:
    row = db.row("SELECT * FROM datasource WHERE id=?", (source_id,))
    if not row:
        raise ApiError("数据源不存在：%s" % source_id, 404, 404)
    try:
        return _source_dict(row, connect.tables(row))
    except ApiError as exc:
        return _source_dict(row, [], exc.message)
    except Exception as exc:  # noqa: BLE001 - 驱动/网络异常不应让整个列表 500
        return _source_dict(row, [], str(exc)[:300])


def create_source(payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    name = (payload.get("name") or "").strip()
    if not name:
        raise ApiError("数据源名称必填", 422, 422)
    kind = payload.get("kind")
    if kind not in ("database", "file", "rest"):
        raise ApiError("数据源类型仅支持 database / file / rest", 422, 422)
    config = payload.get("config") or {}
    if not isinstance(config, dict):
        raise ApiError("config 必须是对象", 422, 422)
    source_id = payload.get("id") or "ds-" + uuid.uuid4().hex[:6]
    if db.row("SELECT id FROM datasource WHERE id=?", (source_id,)):
        raise ApiError("数据源 ID 已存在：%s" % source_id, 409, 409)
    db.insert(
        "datasource",
        id=source_id,
        name=name,
        kind=kind,
        dialect=payload.get("dialect") or ("SQLite" if kind == "database" else kind),
        status="pending",
        readonly=1,
        config=db.jdumps(config),
        note=payload.get("note") or READONLY_NOTICE,
    )
    audit(actor, "create_datasource", source_id, {"name": name, "kind": kind})
    # 建连失败不影响保存，但状态如实标为 failed（不向前端抛 500）
    try:
        result = connect.test(db.row("SELECT * FROM datasource WHERE id=?", (source_id,)))
    except Exception as exc:  # noqa: BLE001 - 驱动/网络异常统一转成失败态
        result = {"status": "failed", "message": str(exc)[:300]}
    db.update("datasource", "id", source_id, {"status": result["status"]})
    data = get_source(source_id)
    data["connection"] = result
    return data


def _delete_facts(subjects: List[str]) -> int:
    """按主体删除事实；主体兼容「类型:主键」与「类型-主键」两种写法。"""
    removed = 0
    for start in range(0, len(subjects), 200):
        chunk = subjects[start:start + 200]
        marks = ",".join("?" * len(chunk))
        removed += db.counts("fact", "subject_id IN (%s)" % marks, tuple(chunk))
        db.execute("DELETE FROM fact WHERE subject_id IN (%s)" % marks, tuple(chunk))
    return removed


def update_source(source_id: str, payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    """修改数据源名称、说明、方言与连接配置；类型（kind）不允许变更。"""
    row = db.row("SELECT * FROM datasource WHERE id=?", (source_id,))
    if not row:
        raise ApiError("数据源不存在：%s" % source_id, 404, 404)
    name = (payload.get("name") or row["name"]).strip()
    if not name:
        raise ApiError("数据源名称必填", 422, 422)
    changes: Dict[str, Any] = {"name": name}
    if "note" in payload:
        changes["note"] = payload.get("note") or ""
    if payload.get("dialect"):
        changes["dialect"] = payload["dialect"]
    if isinstance(payload.get("config"), dict):
        merged = db.jloads(row["config"], {})
        merged.update(payload["config"])
        changes["config"] = db.jdumps(merged)
    db.update("datasource", "id", source_id, changes)
    try:
        result = connect.test(db.row("SELECT * FROM datasource WHERE id=?", (source_id,)))
    except Exception as exc:  # noqa: BLE001 - 连接失败保存为失败态
        result = {"status": "failed", "message": str(exc)[:300]}
    db.update("datasource", "id", source_id, {"status": result["status"]})
    audit(actor, "update_datasource", source_id, "更新数据源 %s" % name)
    data = get_source(source_id)
    data["connection"] = result
    return data


def delete_source(source_id: str, actor: str = "本") -> Dict[str, Any]:
    get_source(source_id)
    connect.dispose_source(source_id)
    doomed = db.rows("SELECT object_type_id, pk_value FROM object_instance WHERE source_id=?", (source_id,))
    subjects = []
    for row in doomed:
        subjects.append("%s:%s" % (row["object_type_id"], row["pk_value"]))
        subjects.append("%s-%s" % (row["object_type_id"], row["pk_value"]))
    removed = len(doomed)
    db.execute("DELETE FROM field_mapping WHERE datasource_id=?", (source_id,))
    db.execute("DELETE FROM object_instance WHERE source_id=?", (source_id,))
    removed_facts = _delete_facts(subjects)
    db.delete("datasource", "id", source_id)
    removed_files = 0
    upload_dir = os.path.join(db.DATA_DIR, "uploads")
    for path in glob.glob(os.path.join(upload_dir, "src-%s.*" % source_id)):
        try:
            os.remove(path)
            removed_files += 1
        except OSError:
            continue
    audit(actor, "delete_datasource", source_id,
          "删除数据源、映射及 %d 条由其构建的实例、%d 条事实、%d 个上传文件"
          % (removed, removed_facts, removed_files))
    return {"id": source_id, "deleted": True, "removedInstances": removed,
            "removedFacts": removed_facts, "removedFiles": removed_files}


def test_connection(source_id: str, actor: str = "本") -> Dict[str, Any]:
    row = db.row("SELECT * FROM datasource WHERE id=?", (source_id,))
    if not row:
        raise ApiError("数据源不存在：%s" % source_id, 404, 404)
    result = connect.test(row)
    db.update("datasource", "id", source_id, {"status": result["status"]})
    audit(actor, "test_connection", source_id, "连接测试：%s（%d ms）" % (result["status"], result["latencyMs"]))
    return result


def upload_file(source_id: str, filename: str, content: bytes, actor: str = "本") -> Dict[str, Any]:
    """把上传文件落到本地受管目录，并更新文件型数据源的真实路径。"""
    if not content:
        raise ApiError("上传文件为空", 422, 422)
    if len(content) > connect.MAX_FILE_BYTES:
        raise ApiError("文件超过 %d MB 上限" % (connect.MAX_FILE_BYTES // 1024 // 1024), 413, 413)
    suffix = os.path.splitext(filename or "")[1].lower()
    if suffix not in connect.SUPPORTED_FILE_SUFFIXES:
        raise ApiError("不支持的文件类型：%s（支持 csv/tsv/xlsx）" % (suffix or "未知"), 422, 422)
    row = db.row("SELECT * FROM datasource WHERE id=?", (source_id,))
    if not row:
        raise ApiError("数据源不存在：%s" % source_id, 404, 404)
    if row["kind"] != "file":
        raise ApiError("仅文件型数据源支持上传", 422, 422)
    os.makedirs(connect.UPLOAD_DIR, exist_ok=True)
    safe_name = "src-%s%s" % (source_id, suffix)
    target = os.path.join(connect.UPLOAD_DIR, safe_name)
    with open(target, "wb") as handle:
        handle.write(content)
    config = db.jloads(row["config"], {})
    config.update({"path": os.path.relpath(target, connect.BASE_DIR), "originalName": filename,
                   "sizeBytes": len(content)})
    db.update("datasource", "id", source_id, {"config": db.jdumps(config)})
    try:
        result = connect.test({**row, "config": config})
    except Exception as exc:  # noqa: BLE001 - 解析失败同样标注失败态
        result = {"status": "failed", "message": str(exc)[:300]}
    db.update("datasource", "id", source_id, {"status": result["status"]})
    audit(actor, "upload_source_file", source_id, "上传 %s（%d 字节）" % (filename, len(content)))
    data = get_source(source_id)
    data["connection"] = result
    return data


def tables(source_id: str) -> Dict[str, Any]:
    row = db.row("SELECT * FROM datasource WHERE id=?", (source_id,))
    if not row:
        raise ApiError("数据源不存在：%s" % source_id, 404, 404)
    found = connect.tables(row)
    return {"sourceId": source_id, "readonly": bool(row["readonly"]), "notice": READONLY_NOTICE,
            "tables": found}


# ---------------------------------------------------------------- 映射
def _mapping_dict(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "datasourceId": row["datasource_id"],
        "objectTypeId": row["object_type_id"],
        "sourceTable": row["source_table"],
        "sourceField": row["source_field"],
        "sourceType": row["source_type"],
        "targetProp": row["target_prop"],
        "mappingKind": row["mapping_kind"],
        "isPk": bool(row["is_pk"]),
        "isFk": bool(row["is_fk"]),
        "validated": bool(row["validated"]),
        "message": row["message"],
    }


def list_mappings(datasource_id: Optional[str] = None, object_type_id: Optional[str] = None) -> List[Dict[str, Any]]:
    sql = "SELECT * FROM field_mapping WHERE 1=1"
    params: List[Any] = []
    if datasource_id:
        sql += " AND datasource_id=?"
        params.append(datasource_id)
    if object_type_id:
        sql += " AND object_type_id=?"
        params.append(object_type_id)
    sql += " ORDER BY id"
    return [_mapping_dict(row) for row in db.rows(sql, params)]


def create_mapping(payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    source_id = payload.get("datasourceId")
    object_type_id = payload.get("objectTypeId")
    table = payload.get("sourceTable")
    field = payload.get("sourceField")
    target = payload.get("targetProp")
    if not all([source_id, object_type_id, table, field, target]):
        raise ApiError("datasourceId / objectTypeId / sourceTable / sourceField / targetProp 均必填", 422, 422)
    if not db.row("SELECT id FROM datasource WHERE id=?", (source_id,)):
        raise ApiError("数据源不存在：%s" % source_id, 404, 404)
    object_type = model_service.get_object_type(object_type_id)
    kind = payload.get("mappingKind") or "property"
    if kind not in ("property", "link"):
        raise ApiError("mappingKind 仅支持 property / link", 422, 422)
    exists = db.row("SELECT id FROM field_mapping WHERE datasource_id=? AND object_type_id=? AND source_field=?",
                    (source_id, object_type_id, field))
    if exists:
        raise ApiError("该源字段已存在映射：%s" % field, 409, 409)
    mapping_id = payload.get("id") or "map-" + uuid.uuid4().hex[:8]
    source_type = next((f["type"] for t in connect.tables(
        db.row("SELECT * FROM datasource WHERE id=?", (source_id,))) if t["name"] == table
        for f in t["fields"] if f["name"] == field), None)
    db.insert(
        "field_mapping",
        id=mapping_id,
        datasource_id=source_id,
        object_type_id=object_type_id,
        source_table=table,
        source_field=field,
        source_type=source_type,
        target_prop=target,
        mapping_kind=kind,
        is_pk=1 if payload.get("isPk") else 0,
        is_fk=1 if payload.get("isFk") else 0,
        validated=0,
        message=None,
    )
    audit(actor, "create_mapping", mapping_id, "%s.%s → %s.%s" % (table, field, object_type["apiName"], target))
    validation = ingest_service.validate(source_id)
    return {"mapping": _mapping_dict(db.row("SELECT * FROM field_mapping WHERE id=?", (mapping_id,))),
            "validation": validation}


def update_mapping(mapping_id: str, payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    row = db.row("SELECT * FROM field_mapping WHERE id=?", (mapping_id,))
    if not row:
        raise ApiError("映射不存在", 404, 404)
    updates: Dict[str, Any] = {}
    if "targetProp" in payload:
        target = payload["targetProp"]
        object_type = model_service.get_object_type(row["object_type_id"])
        prop_names = {p["apiName"] for p in object_type["properties"]}
        link_names = {link["apiName"] for link in model_service.list_links()}
        if target not in prop_names | link_names:
            raise ApiError("目标属性不在对象类型「%s」的 Schema 内：%s" % (object_type["displayName"], target), 422, 422)
        updates["target_prop"] = target
    if "mappingKind" in payload:
        if payload["mappingKind"] not in ("property", "link"):
            raise ApiError("映射类型仅支持 property / link", 422, 422)
        updates["mapping_kind"] = payload["mappingKind"]
    for field, column in (("isPk", "is_pk"), ("isFk", "is_fk")):
        if field in payload:
            updates[column] = 1 if payload[field] else 0
    if "sourceTable" in payload:
        updates["source_table"] = payload["sourceTable"]
    if updates:
        db.update("field_mapping", "id", mapping_id, updates)
    audit(actor, "update_mapping", mapping_id, updates)
    validation = ingest_service.validate(row["datasource_id"])
    return {"mapping": _mapping_dict(db.row("SELECT * FROM field_mapping WHERE id=?", (mapping_id,))),
            "validation": validation}


def delete_mapping(mapping_id: str, actor: str = "本") -> Dict[str, Any]:
    row = db.row("SELECT * FROM field_mapping WHERE id=?", (mapping_id,))
    if not row:
        raise ApiError("映射不存在", 404, 404)
    db.delete("field_mapping", "id", mapping_id)
    audit(actor, "delete_mapping", mapping_id, "%s.%s" % (row["source_table"], row["source_field"]))
    return {"id": mapping_id, "deleted": True, "validation": ingest_service.validate(row["datasource_id"])}


def validate_mappings(datasource_id: str) -> Dict[str, Any]:
    return ingest_service.validate(datasource_id)


def run_mapping(datasource_id: str, object_type_id: Optional[str] = None, actor: str = "本",
                since: Optional[str] = None, updated_column: Optional[str] = None) -> Dict[str, Any]:
    return ingest_service.materialize(datasource_id, object_type_id, actor=actor,
                                      since=since, updated_column=updated_column)


def automap(datasource_id: str, object_type_id: str, table: Optional[str] = None,
            actor: str = "本") -> Dict[str, Any]:
    """按真实源字段与模型属性（source_column / apiName）匹配，生成字段映射。"""
    row = db.row("SELECT * FROM datasource WHERE id=?", (datasource_id,))
    if not row:
        raise ApiError("数据源不存在：%s" % datasource_id, 404, 404)
    object_type = model_service.get_object_type(object_type_id)
    remote = connect.tables(row)
    if not remote:
        raise ApiError("数据源中没有可用的表", 422, 422)
    links = model_service.list_links()
    created: List[str] = []

    # 先选出与模型字段匹配度最高的表，避免同一属性被从其他表的同名同义字段误映射
    def _score(source_table: Dict[str, Any]) -> int:
        fields = {field["name"] for field in source_table["fields"]}
        hits = sum(1 for prop in object_type["properties"]
                   if (prop.get("source") or prop["apiName"]) in fields)
        hits += sum(1 for link in links
                    if link["sourceTypeId"] == object_type_id and link.get("source_key") in fields)
        return hits

    candidates_tables = [item for item in remote if not table or item["name"] == table]
    if not candidates_tables:
        raise ApiError("源表不存在：%s" % table, 404, 404)
    best = max(candidates_tables, key=_score)
    if _score(best) == 0:
        raise ApiError("对象类型「%s」与源表 %s 没有可匹配的字段" % (object_type["displayName"], best["name"]),
                       422, 422)

    for source_table in [best]:
        name = source_table["name"]
        fields = {field["name"] for field in source_table["fields"]}
        if not fields:
            continue
        candidates: List[Tuple[str, str, str, bool, bool]] = []
        for prop in object_type["properties"]:
            source_field = prop.get("source") or prop["apiName"]
            if source_field in fields:
                candidates.append((name, source_field, prop["apiName"], bool(prop["isPrimaryKey"]), False))
        for link in links:
            if link["sourceTypeId"] == object_type_id and link.get("source_key") in fields:
                candidate_field = link["source_key"]
                if any(item[1] == candidate_field for item in candidates):
                    continue
                candidates.append((name, candidate_field, link["apiName"], False, True))
        for source_table_name, field, target, is_pk, is_fk in candidates:
            exists = db.row(
                "SELECT id FROM field_mapping WHERE datasource_id=? AND object_type_id=? AND source_field=?",
                (datasource_id, object_type_id, field))
            if exists:
                continue
            mapping_id = "map-" + uuid.uuid4().hex[:8]
            db.insert(
                "field_mapping",
                id=mapping_id,
                datasource_id=datasource_id,
                object_type_id=object_type_id,
                source_table=source_table_name,
                source_field=field,
                source_type=next((f["type"] for f in source_table["fields"] if f["name"] == field), None),
                target_prop=target,
                mapping_kind="link" if is_fk else "property",
                is_pk=1 if is_pk else 0,
                is_fk=1 if is_fk else 0,
                validated=0,
                message=None,
            )
            created.append(mapping_id)
    audit(actor, "automap", datasource_id, "对象类型 %s 自动生成 %d 条映射" % (object_type_id, len(created)))
    return {"created": created, "count": len(created),
            "mappings": list_mappings(datasource_id=datasource_id, object_type_id=object_type_id),
            "validation": ingest_service.validate(datasource_id)}


# ---------------------------------------------------------------- 对象
def _mask(payload: Dict[str, Any], denied: Optional[List[str]]) -> Dict[str, Any]:
    if not denied:
        return payload
    return {key: value for key, value in payload.items() if key not in denied}


def _instance_dict(item: Dict[str, Any], denied: Optional[List[str]] = None) -> Dict[str, Any]:
    payload = _mask(db.jloads(item["payload"], {}), denied)
    return {
        "objectTypeId": item["object_type_id"],
        "objectType": item["object_type_id"],
        "primaryKey": item["pk_value"],
        "properties": payload,
        "source": item["source_id"],
        "buildBatch": item["build_batch"],
        "confidence": item["confidence"],
    }


def denied_properties(object_type_id: str, allowed_sensitive: bool) -> List[str]:
    """字段级 ABAC：未授权的敏感字段不返回。"""
    if allowed_sensitive:
        return []
    return [p["apiName"] for p in model_service.get_object_type(object_type_id)["properties"]
            if p.get("sensitive")]


def preview(object_type_id: str, limit: int = 5, denied: Optional[List[str]] = None) -> Dict[str, Any]:
    object_type = model_service.get_object_type(object_type_id)
    instances = db.rows(
        "SELECT * FROM object_instance WHERE object_type_id=? ORDER BY pk_value LIMIT ?",
        (object_type_id, max(1, int(limit))),
    )
    denied = denied or []
    rows = []
    for item in instances:
        payload = _mask(db.jloads(item["payload"], {}), denied)
        payload["__source"] = item["source_id"]
        payload["__batch"] = item["build_batch"]
        payload["__pk"] = item["pk_value"]
        rows.append(payload)
    columns = [p["apiName"] for p in object_type["properties"] if p["apiName"] not in denied]
    return {
        "objectType": {"id": object_type["id"], "apiName": object_type["apiName"],
                       "displayName": object_type["displayName"]},
        "columns": columns + ["__pk", "__source", "__batch"],
        "rows": rows,
        "maskedProperties": denied,
        "lineage": lineage(object_type_id),
        "total": db.counts("object_instance", "object_type_id=?", (object_type_id,)),
    }


def query_objects(object_type_id: str, filters: Optional[Dict[str, Any]] = None,
                  limit: int = 20, offset: int = 0,
                  denied: Optional[List[str]] = None) -> Dict[str, Any]:
    """过滤与分页下推到 SQL（json_extract），避免把整表读进内存。"""
    object_type = model_service.get_object_type(object_type_id)
    prop_names = {p["apiName"] for p in object_type["properties"]}
    filters = {key: value for key, value in (filters or {}).items()
               if value not in (None, "") and key in prop_names}
    where = "object_type_id=?"
    params: List[Any] = [object_type_id]
    for key, value in filters.items():
        where += " AND CAST(json_extract(payload, '$.%s') AS TEXT)=?" % key
        params.append(str(value))
    total = db.counts("object_instance", where, tuple(params))
    start = max(0, int(offset))
    size = max(1, min(int(limit), 500))
    raw = db.rows(
        "SELECT * FROM object_instance WHERE %s ORDER BY pk_value LIMIT ? OFFSET ?" % where,
        tuple(params) + (size, start),
    )
    return {
        "objectType": {"id": object_type["id"], "apiName": object_type["apiName"]},
        "items": [_instance_dict(item, denied) for item in raw],
        "total": total,
        "limit": size,
        "offset": start,
    }


def get_object(object_type_id: str, primary_key: str,
               denied: Optional[List[str]] = None) -> Dict[str, Any]:
    object_type = model_service.get_object_type(object_type_id)
    item = db.row("SELECT * FROM object_instance WHERE object_type_id=? AND pk_value=?",
                  (object_type_id, primary_key))
    if not item:
        raise ApiError("对象实例不存在：%s/%s" % (object_type_id, primary_key), 404, 404)
    # 事实主键在库中存在两种历史写法：种子数据用「类型-主键」，物化构建用「类型:主键」
    subjects = ("%s:%s" % (object_type_id, primary_key), "%s-%s" % (object_type_id, primary_key))
    facts = [
        {"predicate": f["predicate_id"], "object": db.jloads(f["object_value"], f["object_value"]),
         "sourceId": f["source_id"], "chunkId": f["chunk_id"], "confidence": f["confidence"],
         "txnTime": f["txn_time"]}
        for f in db.rows("SELECT * FROM fact WHERE subject_id IN (?,?) ORDER BY id", subjects)
    ]
    types = {t["id"]: t for t in model_service.list_object_types()}
    links = []
    for link in model_service.list_links():
        if link["sourceTypeId"] == object_type_id:
            links.append({"linkApiName": link["apiName"], "direction": "outgoing",
                          "targetTypeId": link["targetTypeId"],
                          "targetLabel": types.get(link["targetTypeId"], {}).get("displayName", "")})
        if link["targetTypeId"] == object_type_id:
            links.append({"linkApiName": link["apiName"], "direction": "incoming",
                          "sourceTypeId": link["sourceTypeId"],
                          "sourceLabel": types.get(link["sourceTypeId"], {}).get("displayName", "")})
    return {
        "objectType": {"id": object_type["id"], "apiName": object_type["apiName"],
                       "displayName": object_type["displayName"]},
        "primaryKey": item["pk_value"],
        "properties": _mask(db.jloads(item["payload"], {}), denied),
        "maskedProperties": denied or [],
        "facts": facts,
        "links": links,
        "provenance": {"sourceId": item["source_id"], "buildBatch": item["build_batch"],
                       "confidence": item["confidence"], "builtAt": item["created_at"]},
    }


def _instance_payload(object_type_id: str, primary_key: str) -> Optional[Dict[str, Any]]:
    row = db.row("SELECT payload FROM object_instance WHERE object_type_id=? AND pk_value=?",
                 (object_type_id, primary_key))
    return db.jloads(row["payload"], {}) if row else None


def _resolve_link(link: Dict[str, Any], type_id: str, primary_key: str,
                  payload: Dict[str, Any]) -> List[Tuple[str, str, str]]:
    """按 link_type 声明的键做真实解析，返回 [(targetTypeId, targetPk, direction)]。"""
    found: List[Tuple[str, str, str]] = []
    source_key = link.get("sourceKey") or ""
    target_key = link.get("targetKey") or ""
    if link["sourceTypeId"] == type_id:
        raw = payload.get(source_key)
        if raw not in (None, ""):
            target_pk = str(raw)
            if db.row("SELECT 1 AS hit FROM object_instance WHERE object_type_id=? AND pk_value=?",
                      (link["targetTypeId"], target_pk)):
                found.append((link["targetTypeId"], target_pk, "outgoing"))
            elif target_key:
                for candidate in db.rows("SELECT pk_value, payload FROM object_instance WHERE object_type_id=?",
                                         (link["targetTypeId"],)):
                    body = db.jloads(candidate["payload"], {})
                    if str(body.get(target_key)) == target_pk:
                        found.append((link["targetTypeId"], candidate["pk_value"], "outgoing"))
                        break
    if link["targetTypeId"] == type_id:
        join_keys = [key for key in (target_key, source_key) if key]
        for candidate in db.rows("SELECT pk_value, payload FROM object_instance WHERE object_type_id=?",
                                 (link["sourceTypeId"],)):
            body = db.jloads(candidate["payload"], {})
            if any(str(body.get(key)) == primary_key for key in join_keys):
                found.append((link["sourceTypeId"], candidate["pk_value"], "incoming"))
    return found


def traverse(object_type_id: str, primary_key: str, link_api: Optional[str] = None,
             depth: int = 1) -> Dict[str, Any]:
    root_detail = get_object(object_type_id, primary_key)
    depth = max(1, min(int(depth or 1), MAX_TRAVERSE_DEPTH))
    types = {t["id"]: t for t in model_service.list_object_types()}
    links = [link for link in model_service.list_links() if not link_api or link["apiName"] == link_api]

    nodes: List[Dict[str, Any]] = [{
        "id": "%s:%s" % (object_type_id, primary_key),
        "type": object_type_id,
        "label": str(root_detail["properties"].get("title")
                     or root_detail["properties"].get("name")
                     or primary_key),
        "depth": 0,
    }]
    edges: List[Dict[str, Any]] = []
    edge_seen = set()
    seen = {(object_type_id, primary_key)}
    queue: List[Tuple[str, str, int]] = [(object_type_id, primary_key, 0)]
    truncated = False

    while queue:
        current_type, current_pk, level = queue.pop(0)
        if level >= depth:
            continue
        payload = _instance_payload(current_type, current_pk)
        if payload is None:
            continue
        for link in links:
            if link["sourceTypeId"] != current_type and link["targetTypeId"] != current_type:
                continue
            for target_type, target_pk, direction in _resolve_link(link, current_type, current_pk, payload):
                source_id = "%s:%s" % (current_type, current_pk)
                target_id = "%s:%s" % (target_type, target_pk)
                if direction == "incoming":
                    source_id, target_id = target_id, source_id
                edge_key = (source_id, target_id, link["apiName"])
                if edge_key not in edge_seen:
                    edge_seen.add(edge_key)
                    edges.append({"source": source_id, "target": target_id, "label": link["apiName"],
                                  "direction": direction})
                if (target_type, target_pk) in seen:
                    continue
                if len(nodes) >= MAX_TRAVERSE_NODES:
                    truncated = True
                    break
                seen.add((target_type, target_pk))
                body = _instance_payload(target_type, target_pk) or {}
                nodes.append({
                    "id": "%s:%s" % (target_type, target_pk),
                    "type": target_type,
                    "label": str(body.get("title") or body.get("name") or target_pk),
                    "depth": level + 1,
                })
                queue.append((target_type, target_pk, level + 1))
            if truncated:
                break
        if truncated:
            break

    note = "按 link_type 声明的 source_key/target_key 解析真实外键，最大 %d 跳。" % depth
    if not edges:
        note += "该实例当前没有可解析的关联实例。"
    if truncated:
        note += "节点数达到上限 %d，已截断。" % MAX_TRAVERSE_NODES
    return {"root": nodes[0], "nodes": nodes, "edges": edges, "hopLimit": depth, "note": note}


def lineage(object_type_id: str) -> List[Dict[str, Any]]:
    object_type = model_service.get_object_type(object_type_id)
    items: List[Dict[str, Any]] = []
    for prop in object_type["properties"]:
        mapping = db.row(
            "SELECT * FROM field_mapping WHERE object_type_id=? AND target_prop=?",
            (object_type_id, prop["apiName"]),
        )
        if not mapping:
            continue
        items.append({
            "from": "%s.%s" % (mapping["source_table"], mapping["source_field"]),
            "to": "%s.%s" % (object_type["apiName"], prop["apiName"]),
            "type": "field->property",
            "datasourceId": mapping["datasource_id"],
        })
    for link in model_service.list_links():
        if link["sourceTypeId"] != object_type_id or not link.get("sourceKey"):
            continue
        mapping = db.row(
            "SELECT * FROM field_mapping WHERE object_type_id=? AND source_field=?",
            (object_type_id, link["sourceKey"]),
        )
        target = db.row("SELECT display_name FROM object_type WHERE id=?", (link["targetTypeId"],))
        items.append({
            "from": "%s.%s" % ((mapping or {}).get("source_table") or "-", link["sourceKey"]),
            "to": "%s.%s → %s" % (object_type["apiName"], link["apiName"],
                                  target["display_name"] if target else link["targetTypeId"]),
            "type": "fk->link",
            "datasourceId": (mapping or {}).get("datasource_id") or "",
        })
    return items
