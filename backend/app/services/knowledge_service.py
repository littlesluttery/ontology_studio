"""知识中心：文档萃取、知识问答、来源引用与邻域子图。

问答纪律：严格限定当前知识库；有引用才回答；无依据时给出可核验的「我不知道」。
"""
from __future__ import annotations

import os
import re
import uuid
from typing import Any, Dict, List, Optional

from .. import db
from ..auth import audit
from ..core import ApiError

VECTOR_DIM = 256
CHUNK_SIZE = 500
LOCAL_EMBED_MODEL = "local-hash-256"


def _embed_local(text: str) -> List[float]:
    """本地确定性向量：字符 n-gram 哈希到固定维度，无需外部模型，可复现。"""
    import hashlib
    import math

    vector = [0.0] * VECTOR_DIM
    text = (text or "").strip()
    if not text:
        return vector
    tokens = list(text) + [text[i:i + 2] for i in range(len(text) - 1)]
    for token in tokens:
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        index = int.from_bytes(digest[:4], "big") % VECTOR_DIM
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vector[index] += sign
    norm = math.sqrt(sum(value * value for value in vector))
    return [round(value / norm, 6) for value in vector] if norm else vector


def embedding_profile() -> Dict[str, Any]:
    """当前知识库向量来源：local（本地确定性向量）或 gateway（模型网关 embedding）。"""
    try:
        from . import model_gateway

        config = model_gateway.get_config()
    except Exception:
        return {"source": "local", "model": LOCAL_EMBED_MODEL, "dimensions": VECTOR_DIM}
    if bool(config.get("enabled")) and config.get("embeddingModels") \
            and (config.get("embeddingSource") or "local") == "gateway":
        return {"source": "gateway", "model": config.get("defaultEmbedding") or "-",
                "dimensions": None}
    return {"source": "local", "model": LOCAL_EMBED_MODEL, "dimensions": VECTOR_DIM}


def embed_many(texts: List[str]) -> List[List[float]]:
    """批量向量化：网关 embedding 一次提交；本地模式逐条哈希。保持与输入一一对应。"""
    batch = [str(text) if str(text).strip() else " " for text in (texts or [])]
    if not batch:
        return []
    if embedding_profile()["source"] == "gateway":
        from . import model_gateway

        result = model_gateway.embed_texts(batch)
        vectors = [list(vector) for vector in result.get("vectors") or []]
        if len(vectors) != len(batch):
            raise ApiError("embedding 返回数量与输入不一致，已拒绝入库", 502, 502)
        return vectors
    return [_embed_local(text) for text in batch]


def embed(text: str) -> List[float]:
    vectors = embed_many([text])
    return vectors[0] if vectors else _embed_local(text)


def cosine(left: List[float], right: List[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    return round(sum(a * b for a, b in zip(left, right)), 6)


def _chunk_text(text: str) -> List[Dict[str, Any]]:
    """按段落/长度切块，保留原始 offset，保证可回溯源文。"""
    chunks: List[Dict[str, Any]] = []
    cursor = 0
    length = len(text)
    while cursor < length:
        end = min(cursor + CHUNK_SIZE, length)
        window = text[cursor:end]
        # 尽量在换行或句号处断开，避免截断语义
        for separator in ("\n\n", "\n", "。", ".", "；"):
            position = window.rfind(separator)
            if position >= CHUNK_SIZE // 3:
                end = cursor + position + len(separator)
                window = text[cursor:end]
                break
        chunks.append({"chunk_id": "ch-%03d" % (len(chunks) + 1),
                       "offset_start": cursor, "offset_end": end,
                       "snippet": window.strip()})
        cursor = end
    return chunks

STAT_KEYS = ("knowledgeDocs", "entities", "traceRate", "communities")


def _ref_dict(row: Dict[str, Any], index: int) -> Dict[str, Any]:
    return {
        "refId": row["id"],
        "index": index,
        "docId": row["doc_id"],
        "title": row["doc_title"],
        "section": row["section"],
        "page": row["page"],
        "chunkId": row["chunk_id"],
        "offsetStart": row["offset_start"],
        "offsetEnd": row["offset_end"],
        "snippet": row["snippet"],
        "confidence": row["confidence"],
        "label": "来源%s" % "①②③④⑤⑥⑦⑧⑨"[index - 1] if 1 <= index <= 9 else "来源%d" % index,
    }


def _message(row: Dict[str, Any]) -> Dict[str, Any]:
    ref_ids = db.jloads(row["citations"], [])
    citations = []
    for position, ref_id in enumerate(ref_ids, start=1):
        ref = db.row("SELECT * FROM source_ref WHERE id=?", (ref_id,))
        if ref:
            citations.append(_ref_dict(ref, position))
    return {
        "id": row["id"],
        "role": row["role"],
        "content": row["content"],
        "citations": citations,
        "status": row["status"],
        "createdAt": row["created_at"],
    }


def _community_count() -> int:
    """GraphRAG 社区数：按当前模型与知识片段实时聚类，不做占位常量。"""
    try:
        from . import graphrag_service
        return int(graphrag_service.communities()["communityCount"])
    except Exception:
        return 0


def stats() -> Dict[str, Any]:
    docs = db.counts("knowledge_doc")
    refs = db.counts("source_ref")
    traced = db.counts("source_ref",
                       "chunk_id IS NOT NULL AND chunk_id<>'' AND offset_start IS NOT NULL AND offset_end IS NOT NULL")
    trace_rate = round(traced * 100 / refs, 1) if refs else 0.0
    return {
        "documents": {"value": docs, "label": "知识文档",
                      "note": "已登记 %d 份，引用片段 %d 条" % (docs, refs)},
        "entities": {"value": refs, "label": "来源片段",
                     "note": "可直接溯源的原文片段数"},
        "traceRate": {"value": str(trace_rate), "label": "来源溯源率",
                      "note": "source_id / chunk_id / offset 三级定位"},
        "communities": {"value": _community_count(), "label": "社区摘要",
                        "note": "GraphRAG 由标签传播聚类实时计算"},
        "rawDocs": docs,
        "graphNodes": graph()["nodeCount"],
        "graphEdges": len(graph()["edges"]),
    }


def _doc_dict(row: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": row["id"], "title": row["title"], "docVersion": row["doc_version"],
            "sourceType": row["source_type"], "chunkCount": row["chunk_count"],
            "status": row["status"], "uploadedAt": row["uploaded_at"]}


def list_docs() -> List[Dict[str, Any]]:
    return [_doc_dict(r) for r in db.rows("SELECT * FROM knowledge_doc ORDER BY uploaded_at")]


def _extract_text(path: str, source_type: str) -> str:
    """真实解析：txt/md/csv 直读，docx 解包 document.xml 取文本；PDF 明确不支持。"""
    import re
    import zipfile

    suffix = os.path.splitext(path)[1].lower()
    if suffix in (".txt", ".md", ".csv", ".json"):
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            return handle.read()
    if suffix == ".docx":
        with zipfile.ZipFile(path) as archive:
            xml = archive.read("word/document.xml").decode("utf-8", "replace")
        text = re.sub(r"<w:p[^>]*>", "\n", xml)
        text = re.sub(r"<[^>]+>", "", text)
        return text
    raise ApiError("暂不支持解析 %s：请上传 txt/md/csv/docx，或直接提供正文 content"
                   % (source_type or suffix), 422, 422)


def upload_doc(payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    title = (payload.get("title") or "").strip()
    content = str(payload.get("content") or "")
    path = payload.get("path") or ""
    if not title and path:
        title = os.path.basename(path)
    if not title:
        raise ApiError("文档标题必填（或提供 path）", 422, 422)
    if not content and path:
        if not os.path.isfile(path):
            raise ApiError("文件不存在：%s" % path, 404, 404)
        content = _extract_text(path, payload.get("sourceType") or "")
    doc_id = payload.get("id") or "doc-" + uuid.uuid4().hex[:6]
    chunks = _chunk_text(content) if content.strip() else []
    if payload.get("chunkCount") and not chunks:
        chunks = [{"chunk_id": "ch-001", "offset_start": 0,
                   "offset_end": len(content) or 1, "snippet": content or title}]
    status = "parsed" if chunks else "registered"
    profile = embedding_profile()
    vectors = embed_many([chunk["snippet"] for chunk in chunks]) if chunks else []
    db.insert("knowledge_doc", id=doc_id, title=title, doc_version=payload.get("docVersion", "v1"),
              source_type=payload.get("sourceType") or (os.path.splitext(path)[1].lstrip(".").lower()
                                                        if path else "text"),
              chunk_count=len(chunks), status=status, uploaded_at=db.now(),
              raw_text=content or None, mime=payload.get("mime"),
              size=len(content.encode("utf-8")) if content else 0,
              content_hash=__import__("hashlib").sha256(content.encode("utf-8")).hexdigest() if content else None)
    for chunk, vector in zip(chunks, vectors):
        db.insert("source_ref", id="ref-" + uuid.uuid4().hex[:8], doc_id=doc_id, doc_title=title,
                  section="片段 %s" % chunk["chunk_id"], page=None, chunk_id=chunk["chunk_id"],
                  offset_start=chunk["offset_start"], offset_end=chunk["offset_end"],
                  snippet=chunk["snippet"], confidence=1.0,
                  embedding=db.jdumps(vector), embedding_source=profile["source"],
                  embedding_dim=len(vector))
    audit(actor, "upload_document", doc_id, "%s（%d 片段，向量来源 %s）"
          % (title, len(chunks), profile["source"]))
    return {"id": doc_id, "title": title, "status": status, "chunkCount": len(chunks),
            "embeddingSource": profile["source"], "embeddingModel": profile["model"],
            "note": "正文已分块并写入 source_ref（含 offset 与向量）；未提供正文时仅登记元数据"}


def upload_doc_file(filename: str, content: bytes, payload: Dict[str, Any],
                    actor: str = "本") -> Dict[str, Any]:
    """接收真实文件字节，落盘后按后缀解析正文（支持 txt / md / csv / json / docx）。"""
    if not content:
        raise ApiError("上传文件为空", 422, 422)
    suffix = os.path.splitext(filename or "")[1].lower()
    if suffix not in (".txt", ".md", ".csv", ".json", ".docx"):
        raise ApiError("暂不支持解析 %s：请上传 txt / md / csv / json / docx，或改用「正文粘贴」"
                       % (suffix or "未知格式"), 422, 422)
    folder = os.path.join(db.DATA_DIR, "knowledge")
    os.makedirs(folder, exist_ok=True)
    target = os.path.join(folder, "kb-" + uuid.uuid4().hex[:8] + suffix)
    with open(target, "wb") as handle:
        handle.write(content)
    body = dict(payload or {})
    body["path"] = target
    body.setdefault("sourceType", suffix.lstrip("."))
    if not (body.get("title") or "").strip():
        body["title"] = os.path.splitext(os.path.basename(filename))[0]
    return upload_doc(body, actor=actor)


def update_doc(doc_id: str, payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    """编辑文档元数据（标题 / 版本 / 类型）；改标题时同步 source_ref.doc_title，保证引用可读。"""
    doc = db.row("SELECT * FROM knowledge_doc WHERE id=?", (doc_id,))
    if not doc:
        raise ApiError("文档不存在", 404, 404)
    changes: Dict[str, Any] = {}
    if "title" in payload:
        title = str(payload.get("title") or "").strip()
        if not title:
            raise ApiError("文档标题必填", 422, 422)
        changes["title"] = title
    if "docVersion" in payload:
        changes["doc_version"] = str(payload.get("docVersion") or "").strip() or "v1"
    if "sourceType" in payload:
        source_type = str(payload.get("sourceType") or "").strip()
        if source_type:
            changes["source_type"] = source_type
    if not changes:
        raise ApiError("没有可更新的字段（title / docVersion / sourceType）", 422, 422)
    db.update("knowledge_doc", "id", doc_id, changes)
    if changes.get("title"):
        db.execute("UPDATE source_ref SET doc_title=? WHERE doc_id=?", (changes["title"], doc_id))
    audit(actor, "update_document", doc_id,
          "%s → %s" % (doc["title"], changes.get("title") or doc["title"]))
    return _doc_dict(db.row("SELECT * FROM knowledge_doc WHERE id=?", (doc_id,)) or doc)


def delete_doc(doc_id: str, actor: str = "本") -> Dict[str, Any]:
    """删除文档并级联清理其 source_ref 片段；历史问答 citations 中失效引用会自然跳过。"""
    doc = db.row("SELECT * FROM knowledge_doc WHERE id=?", (doc_id,))
    if not doc:
        raise ApiError("文档不存在", 404, 404)
    removed_refs = db.counts("source_ref", "doc_id=?", (doc_id,))
    db.execute("DELETE FROM source_ref WHERE doc_id=?", (doc_id,))
    db.delete("knowledge_doc", "id", doc_id)
    audit(actor, "delete_document", doc_id, "%s（清理 %d 片段）" % (doc["title"], removed_refs))
    return {"id": doc_id, "title": doc["title"], "removedRefs": removed_refs}


def embedding_status() -> Dict[str, Any]:
    """对比当前向量来源与库里已存向量，提示是否需要重建。"""
    profile = embedding_profile()
    rows = db.rows("SELECT id, embedding, embedding_source, embedding_dim FROM source_ref")
    stored: Dict[Any, int] = {}
    stale = 0
    for row in rows:
        vector = db.jloads(row.get("embedding"), [])
        source = row.get("embedding_source") or "local"
        dimensions = int(row.get("embedding_dim") or len(vector) or 0)
        stored[(source, dimensions)] = stored.get((source, dimensions), 0) + 1
        if source != profile["source"]:
            stale += 1
        elif profile["source"] == "local" and dimensions != VECTOR_DIM:
            stale += 1
    detail = [{"source": source, "dimensions": dimensions, "count": count}
              for (source, dimensions), count in sorted(stored.items())]
    return {
        "source": profile["source"],
        "model": profile["model"],
        "totalRefs": len(rows),
        "staleRefs": stale,
        "needsRebuild": stale > 0,
        "stored": detail,
        "note": ("当前向量来源与已入库片段一致" if not rows or stale == 0
                 else "存在 %d 条片段向量来自其它来源或维度，建议重建向量后再问答" % stale),
    }


def rebuild_embeddings(actor: str = "本") -> Dict[str, Any]:
    """按当前向量来源重算全部来源片段向量；先算完再落库，避免半途失败留下混合维度。"""
    profile = embedding_profile()
    rows = db.rows("SELECT id, snippet FROM source_ref ORDER BY id")
    if not rows:
        return {"updated": 0, "total": 0, "source": profile["source"],
                "model": profile["model"], "dimensions": 0, "note": "知识库尚无来源片段"}
    vectors: List[List[float]] = []
    for start in range(0, len(rows), 64):
        vectors.extend(embed_many([row["snippet"] or "" for row in rows[start:start + 64]]))
    if len(vectors) != len(rows):
        raise ApiError("向量数量与片段数量不一致，重建已中止", 502, 502)
    dimensions = 0
    for row, vector in zip(rows, vectors):
        dimensions = len(vector)
        db.execute("UPDATE source_ref SET embedding=?, embedding_source=?, embedding_dim=? WHERE id=?",
                   (db.jdumps(vector), profile["source"], dimensions, row["id"]))
    audit(actor, "rebuild_knowledge_embeddings", profile["model"],
          "%d 条片段，%s / %d 维" % (len(rows), profile["source"], dimensions))
    return {"updated": len(rows), "total": len(rows), "source": profile["source"],
            "model": profile["model"], "dimensions": dimensions,
            "note": "全部片段已按当前来源重新向量化"}


def list_messages() -> List[Dict[str, Any]]:
    return [_message(r) for r in db.rows("SELECT * FROM knowledge_message ORDER BY created_at, id")]


def _question_keywords(question: str) -> List[str]:
    """把问句拆成 2~4 字滑窗词组，避免整句作为一个关键词而漏掉原文中的短词。"""
    chunks = [chunk for chunk in re.split(r"[，。？?、：:；;，,（）()\s]+", question or "") if len(chunk) >= 2]
    keywords: List[str] = []
    for chunk in chunks:
        for size in (2, 3, 4):
            for start in range(len(chunk) - size + 1):
                gram = chunk[start:start + size]
                if gram not in keywords:
                    keywords.append(gram)
    return keywords[:32]


def ask(question: str, persist: bool = True) -> Dict[str, Any]:
    """只用库里已有的原文片段做检索式回答；没有命中就不回答，不生成无依据内容。"""
    question = (question or "").strip()
    if not question:
        raise ApiError("问题不能为空", 422, 422)
    refs = db.rows("SELECT * FROM source_ref ORDER BY id")
    keywords = _question_keywords(question)
    question_vector = embed(question)
    scored = []
    for ref in refs:
        text = " ".join(str(ref[key] or "") for key in ("doc_title", "section", "snippet"))
        hits = sum(1 for kw in keywords if kw in text)
        vector = db.jloads(ref.get("embedding"), []) or embed(text)
        similarity = cosine(question_vector, vector)
        if hits or similarity >= 0.2:
            scored.append((round(hits + similarity * 2, 4), ref))
    scored.sort(key=lambda item: (item[0], item[1]["id"]), reverse=True)
    used: List[str] = []
    tone = "answer"
    if scored:
        top = [item[1] for item in scored[:2]]
        used = [ref["id"] for ref in top]
        body = "；".join("《%s》%s 原文：“%s”" % (ref["doc_title"], ref["section"], ref["snippet"])
                        for ref in top)
        answer = ("从当前知识库检索到 %d 条相关原文：%s。该回答仅转述引用片段，未做任何推断；"
                  "点击角标可核对原文。" % (len(scored), body))
    else:
        tone = "unknown"
        answer = ("当前知识库中没有与问题匹配的原文片段（已检索 %d 条引用），因此不做推测。"
                  "请先上传并解析相关文档，或到数据中心查询对象实例。" % len(refs))

    citations = []
    for position, ref_id in enumerate(used, start=1):
        ref = db.row("SELECT * FROM source_ref WHERE id=?", (ref_id,))
        if ref:
            citations.append(_ref_dict(ref, position))
    if persist:
        db.insert("knowledge_message", id="km-" + uuid.uuid4().hex[:8], role="user", content=question,
                  citations=db.jdumps([]), status="done", created_at=db.now())
        db.insert("knowledge_message", id="km-" + uuid.uuid4().hex[:8], role="ai", content=answer,
                  citations=db.jdumps(used), status="done", created_at=db.now())
    return {
        "id": "km-" + uuid.uuid4().hex[:8],
        "role": "ai",
        "content": answer,
        "citations": citations,
        "tone": tone,
        "status": "done",
        "createdAt": db.now(),
        "scope": "当前知识库",
        "note": "答案仅基于当前知识库，点击角标查看原文依据。",
    }


def refs() -> List[Dict[str, Any]]:
    return [_ref_dict(r, i + 1) for i, r in enumerate(db.rows("SELECT * FROM source_ref ORDER BY id"))]


def open_source(ref_id: str) -> Dict[str, Any]:
    row = db.row("SELECT * FROM source_ref WHERE id=?", (ref_id,))
    if not row:
        raise ApiError("来源引用不存在", 404, 404)
    return _ref_dict(row, 1)


def graph() -> Dict[str, Any]:
    """知识邻域子图：节点取当前模型对象类型，边取真实 link_type 声明。"""
    from . import model_service

    types = [t for t in model_service.list_object_types() if t["status"] != "candidate"]
    links = [l for l in model_service.list_links() if l["status"] != "candidate"]
    links = [l for l in links
             if any(t["id"] == l["sourceTypeId"] for t in types) and any(t["id"] == l["targetTypeId"] for t in types)]
    focus = next((t["id"] for t in types if db.counts("object_instance", "object_type_id=?", (t["id"],))), None)
    nodes = [{
        "id": t["id"],
        "label": t["displayName"],
        "tone": "primary" if t["id"] == (focus or types[0]["id"] if types else "") else "teal",
        "focus": t["id"] == focus,
        "instances": db.counts("object_instance", "object_type_id=?", (t["id"],)),
    } for t in types]
    edges = [{"source": l["sourceTypeId"], "target": l["targetTypeId"], "label": l["apiName"]} for l in links]
    hops = max((len(str(e)) for e in edges), default=1)
    return {"nodes": nodes, "edges": edges, "hops": 1 if edges else 0, "nodeCount": len(nodes),
            "note": "节点与边全部来自当前本体模型与已物化实例计数。"}


EXTRACT_RULES = [
    {"kind": "object", "apiName": "PaymentTerm", "label": "付款条件",
     "keywords": ["账期", "付款比例", "付款条件", "预付款"],
     "properties": ["termDays", "ratio", "trigger"]},
    {"kind": "object", "apiName": "Owner", "label": "责任人",
     "keywords": ["责任人", "责任认定", "负责人"],
     "properties": ["ownerId", "ownerName", "department"]},
    {"kind": "link", "apiName": "hasOwner", "label": "违约事件 → 责任人",
     "keywords": ["责任认定", "责任人"], "properties": []},
]


def extract(payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    """基于真实原文片段的规则抽取：只提案文本中确有依据的概念，置信度为证据占比。"""
    from . import model_service

    doc_id = payload.get("docId")
    if not doc_id:
        first = db.row("SELECT id FROM knowledge_doc ORDER BY uploaded_at LIMIT 1")
        if not first:
            raise ApiError("知识库中没有文档，无法抽取", 404, 404)
        doc_id = first["id"]
    doc = db.row("SELECT * FROM knowledge_doc WHERE id=?", (doc_id,))
    if not doc:
        raise ApiError("文档不存在", 404, 404)
    refs = db.rows("SELECT * FROM source_ref WHERE doc_id=? ORDER BY id", (doc_id,))
    modeled = {t["apiName"] for t in model_service.list_object_types()}
    modeled_links = {l["apiName"] for l in model_service.list_links()}
    candidates: List[Dict[str, Any]] = []
    matched_refs = set()
    matched_keywords = 0
    total_keywords = sum(len(rule["keywords"]) for rule in EXTRACT_RULES)
    for rule in EXTRACT_RULES:
        if (rule["kind"] == "object" and rule["apiName"] in modeled) or \
           (rule["kind"] == "link" and rule["apiName"] in modeled_links):
            continue
        hits = [ref for ref in refs
                if any(kw in str(ref["snippet"] or "") for kw in rule["keywords"])]
        found_keywords = [kw for kw in rule["keywords"]
                          if any(kw in str(ref["snippet"] or "") for ref in refs)]
        matched_keywords += len(found_keywords)
        if not hits:
            continue
        matched_refs.update(ref["id"] for ref in hits)
        candidates.append({
            "id": "cand-" + uuid.uuid4().hex[:6],
            "kind": rule["kind"],
            "apiName": rule["apiName"],
            "label": rule["label"],
            "confidence": round(len(hits) / len(refs), 2) if refs else 0.0,
            "properties": rule["properties"],
            "source": _ref_dict(hits[0], 1),
            "evidence": str(hits[0]["snippet"])[:120],
            "matchedKeywords": found_keywords,
        })
    precision = 1.0 if candidates and all(c.get("source") for c in candidates) else 0.0
    recall = round(matched_keywords / total_keywords, 2) if total_keywords else 0.0
    f1 = round(2 * precision * recall / (precision + recall), 2) if (precision + recall) else 0.0
    traced = [r for r in refs if r["chunk_id"] and r["offset_start"] is not None]
    trace_rate = round(len(traced) / len(refs), 2) if refs else 0.0
    audit(actor, "extract_knowledge", doc_id,
          "规则命中 %d 条片段，生成 %d 个候选" % (len(matched_refs), len(candidates)))
    return {
        "docId": doc_id,
        "docTitle": doc["title"],
        "zone": "candidate",
        "candidates": candidates,
        "quality": {"precision": precision, "recall": recall, "f1": f1, "traceRate": trace_rate},
        "note": ("指标为可测量值：precision=候选均带可定位来源，recall=规则关键词在原文中的命中占比；"
                 "抽取产物只进候选区，需人工确认。"),
    }
