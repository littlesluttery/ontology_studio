"""知识中心接口。"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Body, Depends, File, Form, UploadFile

from ..auth import get_user, has_permission, require_permission
from ..core import ApiError, ok
from ..services import knowledge_service

router = APIRouter(tags=["knowledge"])


@router.get("/knowledge/stats")
def stats(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(knowledge_service.stats())


@router.get("/knowledge/docs")
def docs(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = knowledge_service.list_docs()
    return ok({"items": items, "total": len(items)})


@router.post("/knowledge/docs")
def upload(payload: Dict[str, Any] = Body(default={}),
           user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:knowledge")
    return ok(knowledge_service.upload_doc(payload, actor=user["name"]), "文档已登记并解析")


@router.post("/knowledge/docs/upload")
async def upload_doc_file(file: UploadFile = File(...), title: str = Form(default=""),
                          docVersion: str = Form(default="v1"), sourceType: str = Form(default=""),
                          user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:knowledge")
    content = await file.read()
    payload = {"title": title, "docVersion": docVersion or "v1", "sourceType": sourceType}
    return ok(knowledge_service.upload_doc_file(file.filename or "upload.md", content, payload,
                                                actor=user["name"]), "文档已解析入库")


@router.patch("/knowledge/docs/{doc_id}")
def update_doc(doc_id: str, payload: Dict[str, Any] = Body(default={}),
               user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:knowledge")
    return ok(knowledge_service.update_doc(doc_id, payload, actor=user["name"]), "文档已更新")


@router.delete("/knowledge/docs/{doc_id}")
def delete_doc(doc_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:knowledge")
    return ok(knowledge_service.delete_doc(doc_id, actor=user["name"]), "文档与片段已删除")


@router.get("/knowledge/embeddings/status")
def embedding_status(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(knowledge_service.embedding_status())


@router.post("/knowledge/embeddings/rebuild")
def rebuild_embeddings(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    if not (has_permission(user, "edit:knowledge") or has_permission(user, "edit:model")):
        raise ApiError("重建向量需要 edit:knowledge 或 edit:model 权限", 403, 403)
    return ok(knowledge_service.rebuild_embeddings(actor=user["name"]), "知识库向量已按当前来源重建")


@router.get("/knowledge/messages")
def messages(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = knowledge_service.list_messages()
    return ok({"items": items, "total": len(items)})


@router.post("/knowledge/ask")
def ask(payload: Dict[str, Any] = Body(default={}),
        user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(knowledge_service.ask(payload.get("question", "")), "回答已生成（附来源引用）")


@router.post("/knowledge/graphrag")
def graphrag(payload: Dict[str, Any] = Body(default={}),
             user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    """GraphRAG 问答：local 走实体邻域，global 走社区 map-reduce，auto 按问句特征门控。"""
    from ..services import graphrag_service

    question = payload.get("question") or ""
    mode = payload.get("mode") or "auto"
    if mode not in ("local", "global", "auto"):
        raise ApiError("mode 仅支持 local / global / auto", 422, 422)
    return ok(graphrag_service.graphrag(question, mode), "GraphRAG 回答已生成（附来源引用）")


@router.post("/knowledge/semantic-search")
def semantic_search(payload: Dict[str, Any] = Body(default={}),
                    user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    from ..services import graphrag_service

    return ok(graphrag_service.semantic_search(payload.get("query") or "",
                                               int(payload.get("topK") or 5)))


@router.get("/knowledge/communities")
def communities(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    from ..services import graphrag_service

    return ok(graphrag_service.communities())


@router.get("/knowledge/refs")
def refs(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = knowledge_service.refs()
    return ok({"items": items, "total": len(items)})


@router.get("/knowledge/refs/{ref_id}")
def open_ref(ref_id: str, user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(knowledge_service.open_source(ref_id))


@router.get("/knowledge/graph")
def graph(user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    return ok(knowledge_service.graph())


@router.post("/knowledge/extract")
def extract(payload: Dict[str, Any] = Body(default={}),
            user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    require_permission(user, "edit:knowledge")
    return ok(knowledge_service.extract(payload, actor=user["name"]), "知识萃取完成，候选只进候选区")


@router.get("/knowledge/search")
def search(q: str = "", user: Dict[str, Any] = Depends(get_user)) -> Dict[str, Any]:
    items = [
        ref for ref in knowledge_service.refs()
        if q and (q in (ref["snippet"] or "") or q in ref["title"])
    ]
    return ok({"items": items, "query": q, "total": len(items)})
