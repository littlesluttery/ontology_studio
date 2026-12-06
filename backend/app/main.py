"""Ontology Studio 后端入口（控制平面 + 运行平面 POC，完全私有化）。

- 控制平面：建模、校验、版本发布、三区隔离
- 运行平面：对象/知识服务、Action 执行、审计
- 无外部依赖：SQLite 持久化，模型与产物不出内网
"""
from __future__ import annotations

import os
import threading
import time
import uuid
from collections import defaultdict
from typing import Any, Dict

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import db
from .core import ApiError
from .routers import (agent, ai, assembly, cq, data, governance, knowledge, mcp, ontology, platform,
                      query, system, validation)
from .seed import seed_if_empty
from .services import assembly_service, model_service, platform_service, scheduler, validation_service

RATE_LIMIT_PER_MINUTE = int(os.environ.get("ONTOLOGY_RATE_LIMIT", "600"))
_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: Dict[str, int] = defaultdict(int)
_RATE_WINDOW: Dict[str, int] = defaultdict(int)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "frontend", "dist"))

app = FastAPI(title="Ontology Studio API", version="1.0.0",
              description="端到端本体建模平台：控制平面 / 运行平面分离，完全私有化。")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition", "X-Package-Size"],
)


def _rate_limit_key(request: Request) -> str:
    authorization = request.headers.get("Authorization") or ""
    if authorization.lower().startswith("bearer "):
        return "jwt:" + authorization[7:].strip()[-24:]
    return "token:" + (request.headers.get("X-Token") or request.client.host if request.client else "anon")


def _rate_exceeded(key: str) -> bool:
    now = int(time.time())
    window = now - (now % 60)
    with _RATE_LOCK:
        if _RATE_WINDOW.get(key) != window:
            _RATE_WINDOW[key] = window
            _RATE_BUCKETS[key] = 0
        _RATE_BUCKETS[key] += 1
        return _RATE_BUCKETS[key] > RATE_LIMIT_PER_MINUTE


@app.middleware("http")
async def trace_middleware(request: Request, call_next):
    request.state.trace_id = request.headers.get("X-Trace-Id") or uuid.uuid4().hex[:12]
    started = time.perf_counter()
    path = request.url.path
    if path.startswith("/api/") and path != "/api/v1/health" and _rate_exceeded(_rate_limit_key(request)):
        platform_service.incr("http_status_429")
        response: Any = JSONResponse(status_code=429, content={
            "code": 429, "data": None,
            "message": "请求过于频繁：每分钟上限 %d 次" % RATE_LIMIT_PER_MINUTE,
            "traceId": request.state.trace_id})
    else:
        response = await call_next(request)
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    if path.startswith("/api/"):
        platform_service.observe(path, response.status_code, elapsed_ms)
    response.headers["X-Trace-Id"] = request.state.trace_id
    return response


@app.exception_handler(ApiError)
async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status,
        content={"code": exc.code, "data": exc.detail, "message": exc.message,
                 "traceId": getattr(request.state, "trace_id", "")},
    )


@app.exception_handler(Exception)
async def unhandled_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={"code": 500, "data": None,
                 "message": "服务内部错误：%s" % (str(exc) or exc.__class__.__name__),
                 "traceId": getattr(request.state, "trace_id", "")},
    )


for router in (system, ontology, cq, validation, data, knowledge, agent, assembly, ai, query,
               governance, platform, mcp):
    app.include_router(router.router, prefix="/api/v1")


@app.get("/api/v1/health")
def health() -> dict:
    return {"code": 0, "data": {"status": "ok", "database": os.path.basename(db.DB_PATH),
                                "privacy": "private-network", "modelRuntime": "local"},
            "message": "healthy", "traceId": uuid.uuid4().hex[:12]}


@app.on_event("startup")
def bootstrap() -> None:
    created = seed_if_empty()
    # 仅在存在对象类型时自动跑一次校验，避免空白空间每次启动都写回校验记录
    if db.counts("validation_run") == 0 and db.counts("object_type") > 0:
        validation_service.run(model_service.SPACE_ID, actor="系统", persist=True)
    assembly_service.bootstrap_workspace()
    db.get_conn()
    if os.environ.get("ONTOLOGY_SCHEDULER", "1") != "0":
        scheduler.start()
    if created:
        print("[ontology-studio] 建模配置已初始化（仅模型骨架，不含业务数据）")


@app.on_event("shutdown")
def shutdown() -> None:
    scheduler.stop()


if os.path.isdir(DIST_DIR):
    assets_dir = os.path.join(DIST_DIR, "assets")
    if os.path.isdir(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str) -> Any:
        if full_path.startswith("api/"):
            raise ApiError("接口不存在", 404, 404)
        candidate = os.path.join(DIST_DIR, full_path)
        if full_path and os.path.isfile(candidate):
            return FileResponse(candidate)
        return FileResponse(os.path.join(DIST_DIR, "index.html"))
