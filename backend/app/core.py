"""统一响应、错误模型与请求上下文。"""
from __future__ import annotations

import uuid
from typing import Any

from fastapi import Request


class ApiError(Exception):
    def __init__(self, message: str, code: int = 400, status: int = 400, detail: Any = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status
        self.detail = detail


def trace_id() -> str:
    return uuid.uuid4().hex[:12]


def ok(data: Any = None, message: str = "success") -> dict:
    return {"code": 0, "data": data, "message": message, "traceId": trace_id()}


def current_trace(request: Request) -> str:
    return getattr(request.state, "trace_id", trace_id())
