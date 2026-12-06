"""双 MCP 服务端（JSON-RPC 2.0 over HTTP）。

工具清单来自 mcp_tool 表（真实契约），调用分发到真实服务；写操作一律进候选区，
执行类工具要求 execute 权限；每次调用都落审计。
"""
from __future__ import annotations

import json
import uuid
from typing import Any, Dict, List, Optional

from . import db
from .auth import audit, has_permission
from .core import ApiError
from .services import (agent_service, cq_service, data_service, graphrag_service,
                       knowledge_service, model_service, platform_service, validation_service)

PROTOCOL_VERSION = "2024-11-05"
# 对外统一 snake_case 工具名（10.3），历史 camelCase 名称保留为别名
CANONICAL_ALIASES = {
    "list_ontologies": "listOntologies",
    "get_object_types": "getObjectTypes",
    "get_object_type_schema": "getObjectTypeSchema",
    "propose_property": "proposeProperty",
    "propose_link": "proposeLink",
    "validate_model": "validateModel",
    "check_cq_coverage": "checkCqCoverage",
}
SNAKE_BY_CANONICAL = {value: key for key, value in CANONICAL_ALIASES.items()}


def canonical_name(name: str) -> str:
    return CANONICAL_ALIASES.get(name, name)


def declared_name(name: str) -> str:
    return SNAKE_BY_CANONICAL.get(name, name)


PERMISSION_MAP = {
    "read": ["read:ontology", "edit:model", "read:data"],
    "candidate-write": ["edit:model"],
    "write": ["edit:model", "edit:knowledge"],
    "execute": ["execute:action"],
}


def _tools() -> List[Dict[str, Any]]:
    return db.rows("SELECT * FROM mcp_tool ORDER BY service_id, name")


def list_tools(service_id: Optional[str] = None) -> Dict[str, Any]:
    items = []
    for row in _tools():
        if service_id and row["service_id"] != service_id:
            continue
        items.append({
            "name": declared_name(row["name"]),
            "canonicalName": declared_name(row["name"]),
            "legacyName": row["name"],
            "description": row["description"] or row["display_name"],
            "inputSchema": db.jloads(row["input_schema"], {"type": "object"}),
            "service": row["service_id"],
            "permission": row["permission"],
        })
    return {"tools": items, "total": len(items)}


def _require(user: Dict[str, Any], tool: Dict[str, Any]) -> None:
    allowed = PERMISSION_MAP.get(tool["permission"] or "read", ["read:ontology"])
    if not any(has_permission(user, permission) for permission in allowed):
        raise ApiError("当前身份无权调用工具 %s（需要 %s）" % (tool["name"], tool["permission"]), 403, 403)


def _dispatch(name: str, args: Dict[str, Any], user: Dict[str, Any]) -> Any:
    if name == "listOntologies":
        return model_service.list_spaces()
    if name == "getObjectTypes":
        space_id = args.get("ontologyId") or model_service.SPACE_ID
        return model_service.list_object_types(space_id)
    if name == "getObjectTypeSchema":
        return model_service.get_object_type(args.get("objectTypeId") or "")
    if name == "propose_object_class":
        return model_service.create_object_type({
            "id": args.get("id") or "class-" + uuid.uuid4().hex[:4],
            "apiName": args.get("apiName"),
            "displayName": args.get("displayName") or args.get("apiName"),
            "pluralName": (args.get("displayName") or args.get("apiName") or "") + "列表",
            "description": args.get("description"),
            "status": "candidate",
        }, actor=user.get("name", "mcp"))
    if name == "proposeProperty":
        return model_service.add_property(args.get("objectTypeId") or "", {
            "apiName": args.get("apiName"),
            "displayName": args.get("displayName"),
            "baseType": args.get("baseType") or "string",
            "required": bool(args.get("required")),
            "description": args.get("description"),
        }, actor=user.get("name", "mcp"))
    if name == "proposeLink":
        return model_service.create_link({
            "apiName": args.get("apiName"),
            "sourceTypeId": args.get("sourceTypeId"),
            "targetTypeId": args.get("targetTypeId"),
            "cardinality": args.get("cardinality") or "MANY_ONE",
            "sourceKey": args.get("sourceKey"),
            "targetKey": args.get("targetKey"),
            "mappingTableId": args.get("mappingTableId"),
            "status": "candidate",
        }, actor=user.get("name", "mcp"))
    if name == "validateModel":
        return validation_service.run(args.get("ontologyId") or model_service.SPACE_ID, persist=False)
    if name == "checkCqCoverage":
        return cq_service.list_cqs(args.get("ontologyId") or model_service.SPACE_ID)
    if name == "search_objects":
        return data_service.query_objects(args.get("objectTypeId") or "", args.get("filters") or {},
                                          int(args.get("limit") or 20), int(args.get("offset") or 0))
    if name == "get_object":
        return data_service.get_object(args.get("objectTypeId") or "", args.get("primaryKey") or "")
    if name == "traverse_links":
        return data_service.traverse(args.get("objectTypeId") or "", args.get("primaryKey") or "",
                                     args.get("linkApiName"), int(args.get("depth") or 1))
    if name == "query_object_set":
        from .services import asset_service
        if args.get("objectSetId"):
            return asset_service.run_object_set(args["objectSetId"])
        return data_service.query_objects(args.get("objectTypeId") or "", args.get("filters") or {})
    if name == "invoke_function":
        return agent_service.invoke_function(args.get("functionId") or "", args.get("inputs") or {},
                                             user)
    if name == "list_actions":
        return model_service.list_actions(args.get("ontologyId") or model_service.SPACE_ID)
    if name == "propose_action":
        return agent_service.propose(args.get("actionId") or "", args, user)
    if name == "execute_action":
        return agent_service.execute(args.get("actionId") or "", args, user)
    if name == "get_operation_status":
        return agent_service.status(args.get("operationId") or "")
    if name == "reconcile_operation":
        return agent_service.reconcile(args.get("operationId") or "", user)
    if name == "extract_objects":
        return knowledge_service.extract({"docId": args.get("docId")}, actor=user.get("name", "mcp"))
    if name == "semantic_search":
        return graphrag_service.semantic_search(args.get("query") or "", int(args.get("topK") or 5))
    raise ApiError("工具未实现：%s" % name, 404, 404)


def handle(request: Dict[str, Any], user: Dict[str, Any]) -> Dict[str, Any]:
    request_id = request.get("id")
    method = request.get("method")
    params = request.get("params") or {}

    def ok(result: Any) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": request_id, "result": result}

    def fail(code: int, message: str) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}

    if method == "initialize":
        return ok({"protocolVersion": PROTOCOL_VERSION,
                   "serverInfo": {"name": "ontology-studio-mcp", "version": "1.0.0"},
                   "capabilities": {"tools": {"listChanged": False}}})
    if method in ("notifications/initialized", "ping"):
        return ok({})
    if method == "tools/list":
        return ok(list_tools(params.get("serviceId")))
    if method == "tools/call":
        name = canonical_name(params.get("name") or "")
        tool = next((t for t in _tools() if canonical_name(t["name"]) == name), None)
        if not tool:
            return fail(-32602, "未知工具：%s" % params.get("name"))
        try:
            _require(user, tool)
            arguments = params.get("arguments") or {}
            result = _dispatch(name, arguments, user)
            audit(user.get("name", "mcp"), "mcp_call", name, json.dumps(arguments, ensure_ascii=False)[:500])
            platform_service.incr("mcp_calls_total")
            platform_service.incr("mcp_tool_calls_total")
            return ok({"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False, default=str)}],
                       "isError": False})
        except ApiError as exc:
            return ok({"content": [{"type": "text", "text": exc.message}], "isError": True})
        except Exception as exc:
            return fail(-32603, "工具执行失败：%s" % exc)
    return fail(-32601, "不支持的方法：%s" % method)
