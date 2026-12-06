"""AI 辅助建模接口（SSE 流式）。"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Body, Depends
from fastapi.responses import StreamingResponse

from ..auth import get_user, require_permission
from ..core import ok
from ..services import ai_service

router = APIRouter(tags=["ai"])


@router.post("/ai/chat")
async def chat(payload: Dict[str, Any] = Body(default={}),
               user: Dict[str, Any] = Depends(get_user)):
    return StreamingResponse(
        ai_service.chat_stream(payload),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


@router.post("/ai/generate")
def generate(payload: Dict[str, Any] = Body(default={}),
             user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(ai_service.generate_candidates(payload, actor=user["name"]), "候选模型已生成（只进候选区）")


@router.post("/ai/check-coverage")
def check_coverage(payload: Dict[str, Any] = Body(default={}),
                   user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(ai_service.check_coverage(payload))


@router.post("/ai/candidates/{candidate_id}/adopt")
def adopt(candidate_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(ai_service.adopt_candidate(candidate_id, actor=user["name"]), "候选已纳入评审区")


@router.post("/ai/candidates/{candidate_id}/ignore")
def ignore(candidate_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:model")
    return ok(ai_service.ignore_candidate(candidate_id, actor=user["name"]), "候选已忽略")
