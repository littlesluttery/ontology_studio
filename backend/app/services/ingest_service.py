"""真实映射校验与物化构建：从数据源读取真实行，落库为对象实例。

- 校验：源表/字段必须真实存在，主键唯一，外键必须闭环到已声明的链接。
- 构建：逐行读取真实数据 → 按字段映射写入 object_instance（按主键 upsert），
  链接外键值按 link_type.source_key 保留在 payload 中，供真实关系遍历使用。
"""
from __future__ import annotations

import math
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

from .. import connect, db
from ..auth import audit
from ..core import ApiError
from . import model_service

BATCH_ROUTE = "materialized"
ROUTE_NOTE = "物化路线：按字段映射逐行读取源数据写入对象实例表；虚拟路线可按需查询，不落库。"
CHUNK = 2000


def _coerce(base_type: str, value: Any) -> Any:
    if value is None or value == "":
        return None
    if base_type in ("int", "integer"):
        try:
            return int(float(str(value)))
        except (TypeError, ValueError):
            return value
    if base_type == "decimal":
        try:
            number = float(str(value))
            return None if math.isnan(number) else number
        except (TypeError, ValueError):
            return value
    if base_type == "boolean":
        text = str(value).strip().lower()
        if text in ("1", "true", "yes", "y", "是"):
            return True
        if text in ("0", "false", "no", "n", "否"):
            return False
        return value
    if base_type == "date":
        return str(value)
    return str(value)


def _source_fields(tables: Dict[str, Dict[str, Any]], table: str, source: Dict[str, Any]) -> List[str]:
    if table not in tables:
        return []
    return [field["name"] for field in tables[table].get("fields", [])]


def validate(source_id: str) -> Dict[str, Any]:
    """对照真实源结构与模型 Schema 校验映射；结果回写 field_mapping.validated。"""
    source = db.row("SELECT * FROM datasource WHERE id=?", (source_id,))
    if not source:
        raise ApiError("数据源不存在：%s" % source_id, 404, 404)
    mappings = db.rows("SELECT * FROM field_mapping WHERE datasource_id=? ORDER BY id", (source_id,))
    issues: List[Dict[str, Any]] = []
    if not mappings:
        return {"valid": False, "issues": [{"level": "block", "message": "尚未配置任何字段映射"}],
                "summary": "尚未配置任何字段映射"}

    try:
        remote = {item["name"]: item for item in connect.tables(source)}
        source_error = None
    except ApiError as exc:
        remote, source_error = {}, exc.message
        issues.append({"level": "block", "message": "数据源不可用：%s" % exc.message})

    by_type: Dict[str, List[Dict[str, Any]]] = {}
    for mapping in mappings:
        by_type.setdefault(mapping["object_type_id"], []).append(mapping)

    for type_id, rows in by_type.items():
        try:
            object_type = model_service.get_object_type(type_id)
        except ApiError:
            issues.append({"level": "block", "target": type_id, "message": "对象类型不存在：%s" % type_id})
            continue
        prop_names = {p["apiName"] for p in object_type["properties"]}
        pks = [m for m in rows if m["is_pk"]]
        if len(pks) != 1:
            issues.append({"level": "block", "target": object_type["displayName"],
                           "message": "对象类型「%s」必须且只能有一个主键映射（当前 %d 个）"
                                      % (object_type["displayName"], len(pks))})
        for mapping in rows:
            if mapping["mapping_kind"] == "property" and mapping["target_prop"] not in prop_names:
                issues.append({"level": "block", "target": mapping["source_field"],
                               "message": "目标属性不存在：%s" % mapping["target_prop"]})
            if mapping["mapping_kind"] == "link":
                link = db.row("SELECT * FROM link_type WHERE api_name=?", (mapping["target_prop"],))
                if not link:
                    issues.append({"level": "block", "target": mapping["source_field"],
                                   "message": "目标链接不存在：%s" % mapping["target_prop"]})
                elif link["cardinality"] == "MANY_MANY" and not link["mapping_table_id"]:
                    issues.append({"level": "block", "target": mapping["source_field"],
                                   "message": "多对多链接 %s 缺少中间表" % link["api_name"]})
                elif link["cardinality"] == "MANY_MANY" and link["mapping_table_id"] not in remote:
                    issues.append({"level": "block", "target": mapping["source_field"],
                                   "message": "中间表不存在于数据源：%s" % link["mapping_table_id"]})
            if source_error:
                continue
            fields = _source_fields(remote, mapping["source_table"], source)
            if not fields:
                issues.append({"level": "block", "target": mapping["source_table"],
                               "message": "源表不存在：%s" % mapping["source_table"]})
            elif mapping["source_field"] not in fields:
                issues.append({"level": "block", "target": mapping["source_field"],
                               "message": "源字段不存在于表 %s" % mapping["source_table"]})
            if pks and mapping["is_pk"] and mapping["source_table"] not in remote:
                issues.append({"level": "block", "target": mapping["source_field"],
                               "message": "主键源表不存在：%s" % mapping["source_table"]})
        # 主键空值检查基于已物化数据，如实反映当前实例状态
        if len(pks) == 1:
            empty = db.counts("object_instance", "object_type_id=? AND (pk_value IS NULL OR pk_value='')", (type_id,))
            if empty:
                issues.append({"level": "block", "target": pks[0]["source_field"],
                               "message": "已存在 %d 条主键为空的对象实例" % empty})
        # 外键必须闭环到真实链接字段
        for mapping in rows:
            if mapping["is_fk"] and mapping["mapping_kind"] != "link":
                issues.append({"level": "block", "target": mapping["source_field"],
                               "message": "外键字段未映射为链接：%s" % mapping["source_field"]})

    valid = not [i for i in issues if i["level"] == "block"]
    for mapping in mappings:
        db.update("field_mapping", "id", mapping["id"],
                  {"validated": 1 if valid else 0, "message": None if valid else "映射一致性校验未通过"})
    return {
        "valid": valid,
        "issues": issues,
        "summary": ("映射一致性校验通过：源表/字段真实存在，主键唯一，外键闭环"
                    if valid else "映射一致性校验未通过"),
    }


def _source_priority(space_id: str, type_id: str, prop: str, source_id: str) -> int:
    row = db.row(
        "SELECT priority FROM source_priority WHERE space_id=? AND object_type_id=? AND prop=? AND source_id=?",
        (space_id, type_id, prop, source_id),
    )
    return int(row["priority"]) if row else 0


def _persist(object_type: Dict[str, Any], payloads: List[Tuple[str, Dict[str, Any]]],
             source_id: str, batch: str) -> Dict[str, int]:
    """写实例 + 写事实（带 provenance/双时间）+ 冲突检测（按来源优先级裁决）。"""
    type_id = object_type["id"]
    space_id = object_type["spaceId"]
    existing = {
        row["pk_value"]: row
        for row in db.rows("SELECT id, pk_value, payload, source_id FROM object_instance WHERE object_type_id=?",
                           (type_id,))
    }
    now = db.now()
    created = updated = conflicts = fact_count = 0
    facts: List[Tuple[Any, ...]] = []
    for pk, payload in payloads:
        old = existing.get(pk)
        old_payload = db.jloads(old["payload"], {}) if old else {}
        for prop, value in payload.items():
            if value is None or value == "":
                continue
            if old and old["source_id"] and old["source_id"] != source_id and prop in old_payload \
                    and str(old_payload[prop]) != str(value):
                prior_score = _source_priority(space_id, type_id, prop, old["source_id"])
                new_score = _source_priority(space_id, type_id, prop, source_id)
                keep_prior = prior_score > new_score
                db.insert(
                    "conflict_record",
                    id="cf-" + uuid.uuid4().hex[:10],
                    space_id=space_id,
                    object_type_id=type_id,
                    pk_value=pk,
                    prop=prop,
                    values_text=db.jdumps([
                        {"source": old["source_id"], "value": old_payload[prop], "priority": prior_score},
                        {"source": source_id, "value": value, "priority": new_score},
                    ]),
                    winner=old["source_id"] if keep_prior else source_id,
                    status="resolved",
                    created_at=now,
                )
                conflicts += 1
                if keep_prior:
                    continue
            # 双时间：同一 (subject,predicate,source) 的旧事实置为失效
            db.execute(
                "UPDATE fact SET valid_to=? WHERE subject_id=? AND predicate_id=? AND source_id=? AND valid_to IS NULL",
                (now, "%s:%s" % (type_id, pk), "%s.%s" % (type_id, prop), source_id),
            )
            facts.append(("%s:%s" % (type_id, pk), "%s.%s" % (type_id, prop),
                          db.jdumps(value) if isinstance(value, (dict, list)) else str(value),
                          source_id, None, None, None, 1.0, now, None, now))
        body = db.jdumps(payload)
        if old:
            db.update("object_instance", "id", old["id"],
                      {"payload": body, "source_id": source_id, "build_batch": batch})
            updated += 1
            existing[pk] = {**old, "payload": body, "source_id": source_id}
        else:
            instance_id = "inst-" + uuid.uuid4().hex[:10]
            db.insert(
                "object_instance",
                id=instance_id,
                space_id=space_id,
                object_type_id=type_id,
                pk_value=pk,
                payload=body,
                source_id=source_id,
                build_batch=batch,
                confidence=1.0,
                created_at=now,
            )
            existing[pk] = {"id": instance_id, "pk_value": pk, "payload": body, "source_id": source_id}
            created += 1
    if facts:
        db.executemany(
            "INSERT INTO fact (subject_id, predicate_id, object_value, source_id, chunk_id, offset_start,"
            " offset_end, confidence, valid_from, valid_to, txn_time) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            facts,
        )
        fact_count = len(facts)
    return {"created": created, "updated": updated, "conflicts": conflicts, "facts": fact_count}


def _link_key(link_api: str) -> Optional[str]:
    row = db.row("SELECT source_key FROM link_type WHERE api_name=?", (link_api,))
    return row["source_key"] if row else None


def materialize(source_id: str, object_type_id: Optional[str] = None, actor: str = "本",
                since: Optional[str] = None, updated_column: Optional[str] = None) -> Dict[str, Any]:
    started_at = db.now()
    clock = time.perf_counter()
    result = validate(source_id)
    if not result["valid"]:
        raise ApiError("映射一致性校验未通过，禁止运行构建", 422, 422, detail=result)

    source = db.row("SELECT * FROM datasource WHERE id=?", (source_id,))
    if not source:
        raise ApiError("数据源不存在：%s" % source_id, 404, 404)
    config = connect._config(source)
    updated_column = updated_column or config.get("updatedColumn")
    since = since or config.get("watermark")
    mappings = db.rows(
        "SELECT * FROM field_mapping WHERE datasource_id=?" + (" AND object_type_id=?" if object_type_id else "") + " ORDER BY id",
        (source_id, object_type_id) if object_type_id else (source_id,),
    )
    by_type: Dict[str, List[Dict[str, Any]]] = {}
    for mapping in mappings:
        by_type.setdefault(mapping["object_type_id"], []).append(mapping)

    batch = "B-" + uuid.uuid4().hex[:6].upper()
    created_total = updated_total = skipped = rows_total = conflicts_total = facts_total = 0
    details: List[Dict[str, Any]] = []
    watermark = since
    for type_id, rows in by_type.items():
        object_type = model_service.get_object_type(type_id)
        props = {p["apiName"]: p for p in object_type["properties"]}
        pk_mapping = next((m for m in rows if m["is_pk"]), None)
        if not pk_mapping:
            continue
        table = pk_mapping["source_table"]
        columns, data = connect.read_rows(source, table, None, 0)
        if since and updated_column:
            data = [row for row in data
                    if row.get(updated_column) is not None and str(row.get(updated_column)) > str(since)]
            for row in data:
                value = row.get(updated_column)
                if value is not None and (watermark is None or str(value) > str(watermark)):
                    watermark = str(value)
        if not data:
            details.append({"objectTypeId": type_id, "rows": 0, "created": 0, "updated": 0,
                            "conflicts": 0, "facts": 0})
            continue
        payloads: List[Tuple[str, Dict[str, Any]]] = []
        for row in data:
            rows_total += 1
            raw_pk = row.get(pk_mapping["source_field"])
            if raw_pk is None or str(raw_pk).strip() == "":
                skipped += 1
                continue
            payload: Dict[str, Any] = {}
            for mapping in rows:
                value = row.get(mapping["source_field"])
                if mapping["mapping_kind"] == "link":
                    key = _link_key(mapping["target_prop"] or "")
                    payload[key or mapping["target_prop"] or mapping["source_field"]] = value
                    continue
                base = props.get(mapping["target_prop"] or "", {}).get("baseType", "string")
                payload[mapping["target_prop"]] = _coerce(base, value)
            payloads.append((str(raw_pk).strip(), payload))
        outcome = _persist(object_type, payloads, source_id, batch)
        created_total += outcome["created"]
        updated_total += outcome["updated"]
        conflicts_total += outcome["conflicts"]
        facts_total += outcome["facts"]
        details.append({"objectTypeId": type_id, "rows": len(payloads), "created": outcome["created"],
                        "updated": outcome["updated"], "conflicts": outcome["conflicts"],
                        "facts": outcome["facts"]})

    if watermark and watermark != since:
        config["watermark"] = watermark
        config["updatedColumn"] = updated_column
        db.update("datasource", "id", source_id, {"config": db.jdumps(config)})
    finished_at = db.now()
    elapsed = int(round((time.perf_counter() - clock) * 1000))
    audit(actor, "run_mapping", source_id,
          "构建批次 %s：读取 %d 行，新建 %d，更新 %d，跳过 %d，冲突 %d，事实 %d"
          % (batch, rows_total, created_total, updated_total, skipped, conflicts_total, facts_total))
    return {
        "batch": batch,
        "datasourceId": source_id,
        "objectTypeId": object_type_id,
        "mappings": len(mappings),
        "rowsRead": rows_total,
        "createdObjects": created_total,
        "updatedObjects": updated_total,
        "skippedRows": skipped,
        "conflicts": conflicts_total,
        "factsWritten": facts_total,
        "incremental": {"since": since, "updatedColumn": updated_column, "watermark": watermark},
        "details": details,
        "route": BATCH_ROUTE,
        "routeNote": ROUTE_NOTE,
        "startedAt": started_at,
        "finishedAt": finished_at,
        "elapsedMs": elapsed,
        "validation": result,
    }
