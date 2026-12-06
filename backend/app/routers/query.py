"""受控查询接口：只读校验 + 本地真实执行（受限子集）。

执行对象：
- Cypher 子集 → 本地对象库（对象实例 + 应用层属性过滤）；
- SPARQL 子集 → 查询时即时投影的虚拟 RDF 视图（不落库、不拷贝）。
超出子集的语法一律 422 说明原因，不返回伪造结果。
"""
from __future__ import annotations

import re
from typing import Any, Dict

from fastapi import APIRouter, Body, Depends

from ..auth import get_user, has_permission
from ..core import ApiError, ok
from ..services import access_service, model_service, query_engine

router = APIRouter(tags=["query"])

CYPHER_WRITE = re.compile(r"\b(CREATE|MERGE|DELETE|DETACH|SET|REMOVE|DROP|CALL\s+\{.*?write)\b", re.I)
SPARQL_WRITE = re.compile(r"\b(INSERT|DELETE|DROP|CLEAR|LOAD|CREATE)\b", re.I)


@router.post("/query/cypher")
def run_cypher(payload: Dict[str, Any] = Body(default={}),
               user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    cypher = (payload.get("cypher") or "").strip()
    if not cypher:
        raise ApiError("Cypher 不能为空", 422, 422)
    if CYPHER_WRITE.search(cypher):
        raise ApiError("查询接口只读：禁止 CREATE/MERGE/DELETE/SET/REMOVE 等写子句", 422, 422)
    denied = None
    label_match = re.search(r":\s*([\w\-]+)", cypher)
    if label_match:
        type_id = next((t["id"] for t in model_service.list_object_types()
                        if label_match.group(1) in (t["id"], t["apiName"])), None)
        if type_id:
            denied = access_service.denied_fields(type_id, user)
    params = payload.get("params") or {}
    result = query_engine.cypher(cypher, int(payload.get("limit") or 50), denied, params)
    result.update({"readOnly": True, "valid": True, "params": params,
                   "sample": (result.get("items") or [])[:10]})
    return ok(result)


@router.post("/query/sparql")
def run_sparql(payload: Dict[str, Any] = Body(default={}),
               user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    sparql = (payload.get("sparql") or "").strip()
    if not sparql:
        raise ApiError("SPARQL 不能为空", 422, 422)
    if SPARQL_WRITE.search(sparql):
        raise ApiError("查询接口只读：禁止 INSERT/DELETE/DROP/CLEAR 等更新操作", 422, 422)
    result = query_engine.sparql(sparql, payload.get("spaceId") or model_service.SPACE_ID,
                                 int(payload.get("limit") or 50))
    result.update({"readOnly": True, "valid": True,
                   "sample": (result.get("items") or [])[:10]})
    return ok(result)


@router.get("/query/capabilities")
def capabilities(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok({
        "cypher": {
            "executed": True,
            "target": "本地对象库（SQLite + 应用层属性过滤）",
            "supportedSubset": "MATCH (n:Type) [WHERE n.prop = 'v'|$p] RETURN n[, n.prop...] [LIMIT n]",
            "unsupported": ["多跳路径", "变长路径", "聚合", "OPTIONAL/WITH", "写操作"],
        },
        "sparql": {
            "executed": True,
            "target": "虚拟 RDF 视图（查询时投影，不落库）",
            "supportedSubset": "SELECT ?vars WHERE { 三元组模式 } LIMIT n / ASK { 三元组模式 }",
            "unsupported": ["FILTER", "OPTIONAL", "聚合", "属性路径", "SERVICE"],
            "tripleCount": query_engine.triple_count(),
        },
        "note": "本地受限执行引擎；超出子集会 422 说明，不会返回空结果冒充成功",
    })
