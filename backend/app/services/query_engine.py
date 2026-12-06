"""查询引擎：本地虚拟 RDF 视图 + 受限 SPARQL / Cypher 子集真实执行。

诚实边界：
- 三元组在查询时由当前模型与实例即时投影，不预先物化、不拷贝数据；这不是外部 Ontop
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
            yield (subject, prop["apiName"], str(value))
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


def _prepare_sparql(text: str) -> str:
    """去掉注释 / PREFIX / BASE 声明，并把 ont:Case 归一为 :Case。"""
    lines = [line for line in (text or "").splitlines() if not line.strip().startswith("#")]
    text = "\n".join(lines)
    text = re.sub(r"(?im)^\s*(?:PREFIX\s+[\w-]*:\s*<[^>]*>|BASE\s*<[^>]*>)\s*", "", text)
    text = re.sub(r"(?is)^\s*ASK\s+WHERE\s*\{", "ASK {", text)
    return re.sub(r"\b[\w-]+:([\w-]+)\b", r":\1", text).strip()


def sparql(query: str, space_id: str = model_service.SPACE_ID, limit: int = 50) -> Dict[str, Any]:
    """受限 SPARQL：SELECT / ASK + BGP（不支持 FILTER/OPTIONAL/聚合）。"""
    text = _prepare_sparql(query or "")
    ask = bool(re.match(r"(?is)^\s*ASK\s*\{", text))
    select = None if ask else re.match(r"(?is)^\s*SELECT\s+(.+?)\s*(?:WHERE\s*)?\{", text)
    if not ask and not select:
        raise ApiError("仅支持 SELECT ... WHERE { ... } 或 ASK { ... } 形式", 422, 422)
    body_match = re.search(r"(?is)\{(.*)\}", text)
    if not body_match:
        raise ApiError("缺少 WHERE / ASK 的 { } 子句", 422, 422)
    projection = [] if ask else [v.lstrip("?") for v in re.findall(r"\?\w+", select.group(1))]
    patterns = _patterns(body_match.group(1))
    limit_match = re.search(r"(?is)\bLIMIT\s+(\d+)", text)
    size = min(int(limit_match.group(1)) if limit_match else limit, 500)
    if size < 1:
        size = 1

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
    if ask:
        exists = bool(rows)
        return {
            "dialect": "sparql", "executed": True, "virtual": True, "query": query,
            "columns": ["ask"], "ask": exists,
            "items": [{"ask": exists}], "total": 1,
            "scannedTriples": scanned, "truncated": truncated,
            "durationMs": round((time.perf_counter() - started) * 1000, 1),
            "supportedSubset": "ASK + 三元组模式(BGP)；不支持 FILTER/OPTIONAL/聚合/属性路径",
            "note": "存在性判断在本地虚拟 RDF 视图上真实执行，空结果返回 false",
        }
    items = [{key: row.get(key) for key in (projection or list(row.keys()))} for row in rows[:size]]
    return {
        "dialect": "sparql",
        "executed": True,
        "virtual": True,
        "query": query,
        "columns": projection,
        "items": items,
        "total": len(items),
        "scannedTriples": scanned,
        "truncated": truncated,
        "durationMs": round((time.perf_counter() - started) * 1000, 1),
        "supportedSubset": "SELECT + 三元组模式(BGP) + LIMIT；PREFIX 声明可用；不支持 FILTER/OPTIONAL/聚合",
        "note": "三元组由当前模型与实例即时投影（虚拟视图，不落库）；大规模查询请走对象查询接口",
    }


def _match(pattern: Tuple[Tuple[str, Optional[str]], ...], triple: Tuple[str, str, str],
           bindings: List[Dict[str, str]]) -> bool:
    for term, value in zip(pattern, triple):
        if term[0] == "term" and term[1] != value:
            return False
    if not bindings:
        return True
    for binding in bindings:
        if all(not (term[0] == "var" and term[1] in binding and binding[term[1]] != value)
               for term, value in zip(pattern, triple)):
            return True
    return False


CYPHER_RE = re.compile(
    r"(?is)^\s*MATCH\s*\(\s*(\w+)\s*:\s*([\w\-]+)\s*\)"
    r"(?:\s*WHERE\s+(\w+)\.(\w+)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|\$([\w]+)))?"
    r"\s*RETURN\s+(.+?)(?:\s+LIMIT\s+(\d+))?\s*$")


def cypher(query: str, limit: int = 50, denied: Optional[List[str]] = None,
           params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """受限 Cypher：MATCH (n:Type) [WHERE n.prop = 'v'|$p] RETURN n[, n.prop...] [LIMIT n]。"""
    from . import data_service

    text = (query or "").strip()
    match = CYPHER_RE.match(text)
    if not match:
        raise ApiError("仅支持 MATCH (n:Type) [WHERE n.prop = 'v'|$p] RETURN n[, n.prop...] [LIMIT n]；"
                       "不支持多跳、变长路径与聚合", 422, 422)
    alias, label, where_alias, where_prop, quoted, single, param_name, return_expr, cap = match.groups()
    if where_alias and where_alias != alias:
        raise ApiError("WHERE 的左值必须是 %s 的属性" % alias, 422, 422)
    returned: List[str] = []
    whole = False
    for part in return_expr.split(","):
        part = part.strip()
        prop_match = re.match(r"^(\w+)(?:\.(\w+))?$", part)
        if not prop_match or prop_match.group(1) != alias:
            raise ApiError("RETURN 只能返回 %s 或 %s.属性" % (alias, alias), 422, 422)
        if prop_match.group(2):
            returned.append(prop_match.group(2))
        else:
            whole = True
    if not whole and not returned:
        raise ApiError("RETURN 不能为空", 422, 422)
    object_type = None
    for candidate in model_service.list_object_types():
        if label in (candidate["apiName"], candidate["id"]):
            object_type = candidate
            break
    if not object_type:
        raise ApiError("对象类型不存在：%s" % label, 404, 404)
    filters: Dict[str, Any] = {}
    if where_prop:
        if param_name:
            values = params or {}
            if param_name not in values:
                raise ApiError("缺少查询参数 $%s" % param_name, 422, 422)
            filters[where_prop] = values[param_name]
        else:
            filters[where_prop] = quoted if quoted is not None else single
    size = min(int(cap) if cap else limit, 500)
    started = time.perf_counter()
    result = data_service.query_objects(object_type["id"], filters, size, 0, denied)
    columns = ["primaryKey", "properties"] if whole else returned
    items = []
    for item in result["items"]:
        if whole:
            items.append({"primaryKey": item["primaryKey"], "properties": item["properties"]})
        else:
            props = item["properties"] or {}
            items.append({prop: props.get(prop) for prop in returned})
    return {
        "dialect": "cypher",
        "executed": True,
        "query": text,
        "objectType": {"id": object_type["id"], "apiName": object_type["apiName"]},
        "columns": columns,
        "items": items,
        "total": len(items),
        "durationMs": round((time.perf_counter() - started) * 1000, 1),
        "supportedSubset": "单节点 MATCH + 单属性等值 WHERE + RETURN n[, n.prop...] + LIMIT；支持 $参数",
        "note": "在本地对象库真实执行（应用层属性过滤）；仅支持受限子集，超出语法会明确报错",
    }
