"""查询引擎：本地虚拟 RDF 视图 + 受限 SPARQL / Cypher 子集真实执行。

诚实边界：
- 三元组在查询时由当前模型与实例即时投影，不预先物化、不拷贝数据；这不是 Ontop
  的 SPARQL→SQL 重写，复杂查询会退化为逐三元组匹配，故设置规模上限并明确回报。
- 只支持文档化的子集语法，其余语法一律 422 报错，绝不伪造结果。
"""
from __future__ import annotations

import re
import time
from typing import Any, Dict, Iterator, List, Optional, Tuple

from .. import db
from ..core import ApiError
from . import model_service

MAX_TRIPLES = 200000
VAR = re.compile(r"^\?(\w+)$")
IRI = re.compile(r"^:([\w\-]+)$")
LITERAL = re.compile(r'^"(.*)"$')
BARE = re.compile(r"^\w[\w\-]*$")


def _object_rows(space_id: str) -> List[Dict[str, Any]]:
    type_ids = {t["id"]: t for t in model_service.list_object_types(space_id)}
    out = []
    for row in db.rows("SELECT * FROM object_instance"):
        object_type = type_ids.get(row["object_type_id"])
        if not object_type:
            continue
        out.append({"type": object_type, "pk": row["pk_value"], "payload": db.jloads(row["payload"], {})})
    return out


def triple_count(space_id: str = model_service.SPACE_ID) -> int:
    types = model_service.list_object_types(space_id)
    instances = _object_rows(space_id)
    prop_total = sum(len(t["properties"]) for t in types)
    return len(types) + len(instances) * (1 + prop_total) + len(model_service.list_links(space_id))


def triples(space_id: str = model_service.SPACE_ID) -> Iterator[Tuple[str, str, str]]:
    """即时投影出的虚拟三元组：(subject, predicate, object)。"""
    types = model_service.list_object_types(space_id)
    links = model_service.list_links(space_id)
    emitted = 0
    for t in types:
        yield (t["id"], "rdf:type", "Class")
        emitted += 1
        if emitted >= MAX_TRIPLES:
            return
    for unit in _object_rows(space_id):
        type_api = unit["type"]["apiName"]
        subject = "%s/%s" % (type_api, unit["pk"])
        yield (subject, "rdf:type", type_api)
        emitted += 1
        for prop in unit["type"]["properties"]:
            value = unit["payload"].get(prop["apiName"])
            if value in (None, ""):
                continue
            yield (subject, "%s-%s" % (type_api, prop["apiName"]), str(value))
            emitted += 1
            if emitted >= MAX_TRIPLES:
                return
        for link in links:
            if link["sourceTypeId"] != unit["type"]["id"] or not link.get("sourceKey"):
                continue
            value = unit["payload"].get(link["sourceKey"])
            if value in (None, ""):
                continue
            target = next((t for t in types if t["id"] == link["targetTypeId"]), None)
            if target:
                yield (subject, link["apiName"], "%s/%s" % (target["apiName"], value))
                emitted += 1
            if emitted >= MAX_TRIPLES:
                return


def _term(text: str) -> Tuple[str, Optional[str]]:
    text = text.strip()
    match = VAR.match(text)
    if match:
        return "var", match.group(1)
    match = IRI.match(text)
    if match:
        return "term", match.group(1)
    match = LITERAL.match(text)
    if match:
        return "term", match.group(1)
    if text == "a":
        return "term", "rdf:type"
    if BARE.match(text):
        return "term", text
    raise ApiError("不支持的查询词：%s" % text, 422, 422)


def _patterns(body: str) -> List[Tuple[Tuple[str, Optional[str]], ...]]:
    result = []
    for chunk in re.split(r"\s*\.\s*", body.strip().rstrip(".")):
        if not chunk.strip():
            continue
        parts = re.findall(r'"[^"]*"|\?\w+|:\w[\w\-]*|\b\w[\w\-]*\b', chunk)
        if len(parts) != 3:
            raise ApiError("仅支持三元组模式（s p o），收到：%s" % chunk.strip(), 422, 422)
        result.append(tuple(_term(p) for p in parts))
    if not result:
        raise ApiError("WHERE 子句不能为空", 422, 422)
    return result


def sparql(query: str, space_id: str = model_service.SPACE_ID, limit: int = 50) -> Dict[str, Any]:
    """受限 SPARQL：SELECT ?vars WHERE { BGP } LIMIT n（不支持 FILTER/OPTIONAL/聚合）。"""
    text = (query or "").strip()
    select = re.match(r"(?is)^\s*SELECT\s+(.+?)\s+WHERE\s*\{", text)
    if not select:
        raise ApiError("仅支持 SELECT ... WHERE { ... } 形式", 422, 422)
    body_match = re.search(r"(?is)\{(.*)\}", text)
    if not body_match:
        raise ApiError("缺少 WHERE { } 子句", 422, 422)
    projection = [v.lstrip("?") for v in re.findall(r"\?\w+", select.group(1))]
    patterns = _patterns(body_match.group(1))
    limit_match = re.search(r"(?is)\bLIMIT\s+(\d+)", text)
    size = min(int(limit_match.group(1)) if limit_match else limit, 500)

    started = time.perf_counter()
    rows: List[Dict[str, str]] = [{}]
    scanned = 0
    truncated = False
    for pattern in patterns:
        next_rows: List[Dict[str, str]] = []
        for candidate in triples(space_id):
            scanned += 1
            if scanned > MAX_TRIPLES:
                truncated = True
                break
            if not _match(pattern, candidate, rows):
                continue
            for binding in rows:
                merged = dict(binding)
                for term, value in zip(pattern, candidate):
                    if term[0] == "var":
                        merged[term[1]] = value
                if merged not in next_rows:
                    next_rows.append(merged)
            if len(next_rows) > 5000:
                break
        rows = next_rows
        if not rows:
            break
    items = [{key: row.get(key) for key in (projection or list(row.keys()))} for row in rows[:size]]
    return {
        "dialect": "sparql",
        "executed": True,
        "virtual": True,
        "query": text,
        "columns": projection,
        "items": items,
        "total": len(items),
        "scannedTriples": scanned,
        "truncated": truncated,
        "durationMs": round((time.perf_counter() - started) * 1000, 1),
        "supportedSubset": "SELECT + 三元组模式(BGP) + LIMIT；不支持 FILTER/OPTIONAL/聚合/属性路径",
        "note": "三元组由当前模型与实例即时投影（虚拟视图，不落库）；大规模查询请走对象查询接口",
    }


def _match(pattern: Tuple[Tuple[str, Optional[str]], ...], triple: Tuple[str, str, str],
           bindings: List[Dict[str, str]]) -> bool:
    for term, value in zip(pattern, triple):
        if term[0] == "term" and term[1] != value:
            return False
    for binding in bindings:
        for term, value in zip(pattern, triple):
            if term[0] == "var" and term[1] in binding and binding[term[1]] != value:
                return False
    return True


CYPHER_RE = re.compile(
    r"(?is)^\s*MATCH\s*\(\s*(\w+)\s*:\s*([\w\-]+)\s*\)"
    r"(?:\s*WHERE\s+(\w+)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'))?"
    r"\s*RETURN\s+(\w+)(?:\.(\w+))?"
    r"(?:\s*LIMIT\s+(\d+))?\s*$")


def cypher(query: str, limit: int = 50, denied: Optional[List[str]] = None) -> Dict[str, Any]:
    """受限 Cypher：MATCH (n:Type) [WHERE n.prop = 'v'] RETURN n[.prop] [LIMIT n]。"""
    from . import data_service

    text = (query or "").strip()
    match = CYPHER_RE.match(text)
    if not match:
        raise ApiError("仅支持 MATCH (n:Type) [WHERE n.prop = 'v'] RETURN n[.prop] [LIMIT n]；"
                       "不支持多跳、变长路径与聚合", 422, 422)
    alias, label, where_prop, quoted, single, ret_alias, ret_prop, cap = match.groups()
    if ret_alias != alias:
        raise ApiError("RETURN 只能返回 MATCH 中的变量 %s" % alias, 422, 422)
    object_type = None
    for candidate in model_service.list_object_types():
        if label in (candidate["apiName"], candidate["id"]):
            object_type = candidate
            break
    if not object_type:
        raise ApiError("对象类型不存在：%s" % label, 404, 404)
    filters = {}
    if where_prop:
        filters[where_prop] = quoted if quoted is not None else single
    size = min(int(cap) if cap else limit, 500)
    started = time.perf_counter()
    result = data_service.query_objects(object_type["id"], filters, size, 0, denied)
    if ret_prop:
        items = [{ret_prop: (item["properties"] or {}).get(ret_prop)} for item in result["items"]]
    else:
        items = [{"primaryKey": item["primaryKey"], "properties": item["properties"]}
                 for item in result["items"]]
    return {
        "dialect": "cypher",
        "executed": True,
        "query": text,
        "objectType": {"id": object_type["id"], "apiName": object_type["apiName"]},
        "items": items,
        "total": len(items),
        "durationMs": round((time.perf_counter() - started) * 1000, 1),
        "supportedSubset": "单节点 MATCH + 单属性等值 WHERE + RETURN n[.prop] + LIMIT",
        "note": "在本地对象库真实执行（json_extract 下推），非 Neo4j 图引擎",
    }
