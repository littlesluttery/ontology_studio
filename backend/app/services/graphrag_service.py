"""GraphRAG：文档实体抽取建图、社区发现、社区摘要、全局 map-reduce 与局部邻域检索。

实体 = 文档中真实出现过的本体类型名；边 = 类型与文档片段的共现。
社区发现用标签传播（确定性遍历，可复现），摘要统计真实计数。
"""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Set

from .. import db
from ..core import ApiError
from . import knowledge_service, model_service

GLOBAL_HINTS = ("全局", "总体", "概览", "有哪些", "汇总", "一共", "整体")


def _entities() -> Dict[str, Set[str]]:
    """类型 → 命中的片段 ID 集合（真实子串匹配，不做概率猜测）。"""
    types = [t for t in model_service.list_object_types() if t["status"] != "candidate"]
    refs = db.rows("SELECT * FROM source_ref")
    mapping: Dict[str, Set[str]] = {t["id"]: set() for t in types}
    for ref in refs:
        text = "%s %s" % (ref.get("snippet") or "", ref.get("doc_title") or "")
        for item in types:
            names = [item["displayName"]] + list(item.get("aliases") or []) + [item["apiName"]]
            if any(name and str(name) in text for name in names):
                mapping[item["id"]].add(ref["id"])
    return mapping


def communities(space_id: str = model_service.SPACE_ID) -> Dict[str, Any]:
    types = {t["id"]: t for t in model_service.list_object_types(space_id) if t["status"] != "candidate"}
    links = [l for l in model_service.list_links(space_id) if l["status"] != "candidate"
             and l["sourceTypeId"] in types and l["targetTypeId"] in types]
    adjacency: Dict[str, Set[str]] = {type_id: set() for type_id in types}
    for link in links:
        adjacency[link["sourceTypeId"]].add(link["targetTypeId"])
        adjacency[link["targetTypeId"]].add(link["sourceTypeId"])
    # 标签传播：每轮取邻居中出现次数最多的标签，直到稳定
    labels = {type_id: index for index, type_id in enumerate(sorted(types))}
    for _ in range(20):
        changed = False
        for type_id in sorted(types):
            votes: Dict[int, int] = {}
            for neighbor in adjacency[type_id]:
                votes[labels[neighbor]] = votes.get(labels[neighbor], 0) + 1
            if not votes:
                continue
            best = sorted(votes.items(), key=lambda pair: (-pair[1], pair[0]))[0][0]
            if best != labels[type_id]:
                labels[type_id] = best
                changed = True
        if not changed:
            break
    grouped: Dict[int, List[str]] = {}
    for type_id, label in labels.items():
        grouped.setdefault(label, []).append(type_id)
    entities = _entities()
    result = []
    for members in grouped.values():
        member_types = [types[type_id] for type_id in sorted(members)]
        instance_count = sum(db.counts("object_instance", "object_type_id=?", (t["id"],)) for t in member_types)
        fact_count = sum(db.counts("fact", "predicate_id LIKE ?", (t["id"] + ".%",)) for t in member_types)
        refs = set()
        for t in member_types:
            refs |= entities.get(t["id"], set())
        result.append({
            "id": "cm-" + uuid.uuid4().hex[:6],
            "types": [{"id": t["id"], "label": t["displayName"]} for t in member_types],
            "instances": instance_count,
            "facts": fact_count,
            "evidenceRefs": sorted(refs),
            "summary": "%s 共 %d 个对象类型、%d 条实例、%d 条事实，%d 条原文片段可引用。"
                       % ("、".join(t["displayName"] for t in member_types), len(member_types),
                          instance_count, fact_count, len(refs)),
        })
    result.sort(key=lambda item: (-len(item["types"]), item["id"]))
    return {"communities": result, "communityCount": len(result), "entityCount": len(types),
            "edgeCount": len(links), "method": "label-propagation + 文档共现"}


def semantic_search(query: str, top_k: int = 5) -> Dict[str, Any]:
    query = (query or "").strip()
    if not query:
        raise ApiError("检索词不能为空", 422, 422)
    vector = knowledge_service.embed(query)
    scored = []
    for ref in db.rows("SELECT * FROM source_ref"):
        text = "%s %s %s" % (ref["doc_title"], ref["section"], ref["snippet"])
        stored = db.jloads(ref.get("embedding"), []) or knowledge_service.embed(text)
        similarity = knowledge_service.cosine(vector, stored)
        if similarity > 0:
            scored.append((similarity, ref))
    scored.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
    items = [{
        "id": ref["id"], "title": ref["doc_title"], "section": ref["section"],
        "snippet": ref["snippet"], "score": score,
        "source": {"chunkId": ref["chunk_id"], "offsetStart": ref["offset_start"],
                   "offsetEnd": ref["offset_end"]},
    } for score, ref in scored[:max(1, int(top_k))]]
    return {"query": query, "items": items, "total": len(items),
            "method": "本地 n-gram 向量余弦（无外部模型）"}


def _local_answer(question: str) -> Dict[str, Any]:
    found = semantic_search(question, 3)
    if not found["items"]:
        return {"mode": "local", "answer": "知识库中没有可引用的原文片段，不做推测。", "citations": [], "tone": "unknown"}
    body = "；".join("《%s》%s：%s" % (item["title"], item["section"], (item["snippet"] or "")[:160])
                    for item in found["items"])
    return {"mode": "local", "answer": "检索到 %d 条原文：%s" % (found["total"], body),
            "citations": found["items"], "tone": "answer"}


def _global_answer(question: str) -> Dict[str, Any]:
    graph = communities()
    if not graph["communities"]:
        return {"mode": "global", "answer": "当前本体没有可聚合的社区。", "citations": [], "tone": "unknown"}
    mapped = [{"community": c["id"], "summary": c["summary"], "types": [t["label"] for t in c["types"]]}
              for c in graph["communities"]]
    reduced = "；".join(item["summary"] for item in mapped)
    citations = []
    for community in graph["communities"]:
        for ref_id in community["evidenceRefs"][:1]:
            row = db.row("SELECT * FROM source_ref WHERE id=?", (ref_id,))
            if row:
                citations.append({"id": row["id"], "title": row["doc_title"], "section": row["section"],
                                  "snippet": row["snippet"]})
    return {"mode": "global", "answer": "（社区 map-reduce 汇总）" + reduced,
            "map": mapped, "citations": citations, "tone": "answer",
            "communityCount": graph["communityCount"]}


def graphrag(question: str, mode: str = "auto") -> Dict[str, Any]:
    question = (question or "").strip()
    if not question:
        raise ApiError("问题不能为空", 422, 422)
    if mode == "auto":
        mode = "global" if any(word in question for word in GLOBAL_HINTS) else "local"
    result = _global_answer(question) if mode == "global" else _local_answer(question)
    result["question"] = question
    return result
