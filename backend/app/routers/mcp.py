"""MCP 传输端点（10.3）：JSON-RPC 2.0 over HTTP，支持 initialize / tools/list / tools/call。

协议版本与 Streamable HTTP 的单次响应模式对齐：POST 直接返回 JSON，不做 SSE 长连接；
GET 返回服务能力描述，便于外部 Agent 探测。
"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, Request

from .. import mcp_server
from ..auth import get_user, has_permission
from ..core import ApiError, ok

router = APIRouter(tags=["mcp"])


@router.get("/mcp")
def describe(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    tools = mcp_server.list_tools()
    return ok({
        "protocolVersion": mcp_server.PROTOCOL_VERSION,
        "transport": "http-json",
        "methods": ["initialize", "tools/list", "tools/call", "ping"],
        "toolCount": tools["total"],
        "servers": [{"id": s["id"], "name": s["name"], "status": s["status"]}
                    for s in mcp_server.db.rows("SELECT * FROM mcp_service ORDER BY id")],
        "note": "POST /api/v1/mcp 发送 JSON-RPC 2.0 请求；工具名统一 snake_case，历史 camelCase 名称仍可用。",
    })


@router.post("/mcp")
async def handle(request: Request, user: Dict[str, Any] = Depends(get_user)) -> Any:
    try:
        body = await request.json()
    except ValueError:
        raise ApiError("请求体必须是 JSON-RPC 2.0 对象", 400, 400)
    if isinstance(body, list):
        return [mcp_server.handle(item, user) for item in body]
    if not isinstance(body, dict) or body.get("jsonrpc") != "2.0":
        raise ApiError("缺少 jsonrpc=2.0 字段", 400, 400)
    response = mcp_server.handle(body, user)
    if body.get("method") == "tools/list":
        response["result"]["permissions"] = {
            scope: [p for p in permissions if has_permission(user, p)]
            for scope, permissions in mcp_server.PERMISSION_MAP.items()
        }
    return response
