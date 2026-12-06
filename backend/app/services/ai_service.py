"""AI 辅助建模：SSE 流式对话、候选模型生成、覆盖缺口分析、候选采纳。

本服务不内置任何业务答案：所有内容都由当前模型、知识库片段与校验结果实时组装；
没有证据时明确说明缺少依据，不编造结论。
"""
from __future__ import annotations

import asyncio
import json
import uuid
from typing import Any, AsyncIterator, Dict, List

from .. import db
from ..auth import audit
from ..core import ApiError
from . import cq_service, knowledge_service, model_service


def _last_user(messages: List[Dict[str, Any]]) -> str:
    for message in reversed(messages or []):
        if message.get("role") == "user":
            return str(message.get("content") or "")
    return ""


def _compose(text: str, scope: str) -> Dict[str, Any]:
    types = [t for t in model_service.list_object_types() if t["status"] != "candidate"]
    links = model_service.list_links()
    candidate: Dict[str, Any] | None = None
    citations: List[Dict[str, Any]] = []

    if any(word in text for word in ("付款条件", "账期", "抽取", "候选", "责任人")):
        doc = db.row("SELECT * FROM knowledge_doc ORDER BY uploaded_at LIMIT 1")
        extracted = knowledge_service.extract({"docId": doc["id"]}, actor="AI 建模助手") if doc else None
        if extracted and extracted["candidates"]:
            first = extracted["candidates"][0]
            candidate = {
                "id": first["id"], "apiName": first["apiName"], "label": first["label"],
                "confidence": first["confidence"], "properties": first["properties"],
                "source": first.get("source", {}).get("title") if first.get("source") else None,
                "zone": "candidate", "evidence": first.get("evidence"),
            }
            citations = [first["source"]] if first.get("source") else []
            content = ("依据知识库原文抽取到 %d 个候选：%s。候选仅进入候选区，需人工确认后才纳入模型。"
                       % (len(extracted["candidates"]),
                          "、".join("%s（证据占比 %.0f%%）" % (c["label"], c["confidence"] * 100)
                                    for c in extracted["candidates"])))
        else:
            content = ("当前知识库中没有可支撑该主题的原文片段（或相关概念已在模型中），"
                       "因此不生成候选。请先上传并解析对应制度文档。")
    elif any(word in text for word in ("CQ", "覆盖", "缺口", "负责")):
        data = cq_service.list_cqs()
        low = sorted(data["items"], key=lambda x: x["coverage"])[:2]
        content = ("当前 %d 条 CQ 实测平均覆盖度 %.1f%%（阈值 %.0f%%）。覆盖最低的：%s。"
                   "缺口来自这些 CQ 依赖的模型元素未达 production 状态，可在 CQ 页查看具体缺失步骤。"
                   % (data["total"], data["coverage"], data["threshold"],
                      "；".join("%s（%.1f%%）" % (q["question"], q["coverage"]) for q in low)))
    elif any(word in text for word in ("校验", "闸", "发布")):
        latest = db.row("SELECT * FROM validation_run ORDER BY created_at DESC LIMIT 1")
        gates = db.jloads(latest["gates"], []) if latest else []
        blocked = [g for g in gates if g["status"] == "block"]
        if not gates:
            content = "尚未运行校验闸，请先到「校验与发布」执行 G1–G5。"
        else:
            content = ("最近一次校验：%s。%s"
                       % (" / ".join("%s=%s" % (g["name"], g["status"]) for g in gates),
                          ("阻断项：" + "；".join(i["message"] for g in blocked for i in g["issues"]
                                                  if i["level"] == "block"))
                          if blocked else "当前无阻断项，可提交发布审批。"))
    else:
        instances = db.counts("object_instance")
        content = ("当前本体包含 %d 个生产对象类型、%d 条链接类型，已物化实例 %d 条。"
                   "我可以：① 依据知识库原文抽取候选对象；② 分析 CQ 覆盖缺口；③ 解释校验结果。"
                   "所有生成物只进入候选区，需人工确认。" % (len(types), len(links), instances))

    return {
        "id": "ai-" + uuid.uuid4().hex[:8],
        "role": "ai",
        "content": content,
        "scope": scope,
        "candidate": candidate,
        "citations": citations,
        "disclaimer": "内容由当前模型/知识库实时组装，无外部大模型参与；未过校验闸前不是资产。",
        "createdAt": db.now(),
    }


async def chat_stream(payload: Dict[str, Any]) -> AsyncIterator[str]:
    messages = payload.get("messages") or []
    scope = (payload.get("context") or {}).get("scope", "modeling")
    text = _last_user(messages) or payload.get("text") or ""
    result = _compose(text, scope)
    yield "event: start\ndata: %s\n\n" % json.dumps({"scope": scope}, ensure_ascii=False)
    content = result["content"]
    step = 8
    for index in range(0, len(content), step):
        yield "data: %s\n\n" % json.dumps({"delta": content[index:index + step], "done": False}, ensure_ascii=False)
        await asyncio.sleep(0.012)
    yield "data: %s\n\n" % json.dumps({"delta": "", "done": True, "message": result}, ensure_ascii=False)


def generate_candidates(payload: Dict[str, Any], actor: str = "AI 建模助手") -> Dict[str, Any]:
    doc_id = payload.get("docId")
    doc = db.row("SELECT * FROM knowledge_doc WHERE id=?", (doc_id,)) if doc_id else None
    if not doc:
        doc = db.row("SELECT * FROM knowledge_doc ORDER BY uploaded_at LIMIT 1")
    if not doc:
        raise ApiError("知识库中没有文档，无法生成候选", 404, 404)
    extracted = knowledge_service.extract({"docId": doc["id"]}, actor)
    existing_types = {t["apiName"] for t in model_service.list_object_types()}
    existing_links = {l["apiName"] for l in model_service.list_links()}
    added: List[str] = []
    for candidate in extracted["candidates"]:
        if candidate["kind"] == "object":
            ref_id = next((t["id"] for t in model_service.list_object_types()
                           if t["apiName"] == candidate["apiName"]), None)
        else:
            ref_id = next((l["id"] for l in model_service.list_links()
                           if l["apiName"] == candidate["apiName"]), None)
        if ref_id and db.row("SELECT id FROM zone_item WHERE ref_id=?", (ref_id,)):
            continue
        zone_id = candidate["id"]
        db.insert(
            "zone_item",
            id=zone_id,
            space_id=model_service.SPACE_ID,
            zone="candidate",
            kind=candidate["kind"],
            title="%s（候选）" % candidate["label"],
            meta=db.jdumps(["证据占比 %.2f" % candidate["confidence"], "原文命中 %d 个关键词"
                            % len(candidate.get("matchedKeywords") or [])]),
            ref_id=ref_id,
            payload=db.jdumps({
                "apiName": candidate["apiName"],
                "label": candidate["label"],
                "properties": candidate["properties"],
                "source": candidate.get("source"),
                "evidence": candidate.get("evidence"),
                "modeled": bool(ref_id),
            }),
        )
        added.append(zone_id)
    audit(actor, "generate_candidates", doc["id"], "生成 %d 个候选" % len(added))
    return {
        "candidates": extracted["candidates"],
        "zone": "candidate",
        "addedZoneItems": added,
        "quality": extracted["quality"],
        "note": "候选只进候选区；采纳后仍需通过校验闸与专家签核。",
    }


def check_coverage(payload: Dict[str, Any]) -> Dict[str, Any]:
    data = cq_service.list_cqs()
    lowest = sorted(data["items"], key=lambda x: x["coverage"])[:3]
    return {
        "coverage": data["coverage"],
        "threshold": data["threshold"],
        "byType": data["byType"],
        "gaps": [
            {
                "cqId": item["id"],
                "question": item["question"],
                "coverage": item["coverage"],
                "missing": [step for step in item["path"] if step.get("status") == "missing"],
                "suggestion": item.get("suggestion"),
            }
            for item in lowest
        ],
        "note": "低分项进入下一轮迭代；CQ 同时作为发布前回归测试用例。",
    }


def _zone_item(candidate_id: str) -> Dict[str, Any]:
    item = db.row("SELECT * FROM zone_item WHERE id=?", (candidate_id,))
    if not item:
        raise ApiError("候选不存在或已被处理：%s" % candidate_id, 404, 404)
    return item


def adopt_candidate(candidate_id: str, actor: str = "本") -> Dict[str, Any]:
    item = _zone_item(candidate_id)
    payload = db.jloads(item["payload"], {})
    ref_id = item["ref_id"]
    api_name = payload.get("apiName") or item["title"]
    if not ref_id:
        if item["kind"] == "object":
            created = model_service.create_object_type({
                "apiName": api_name,
                "displayName": payload.get("label") or item["title"],
                "pluralName": (payload.get("label") or item["title"]) + "列表",
                "description": payload.get("evidence") or "由知识抽取产生的候选对象",
                "status": "candidate",
                "x": 520,
                "y": 600,
            }, actor=actor)
            ref_id = created["id"]
        else:
            raise ApiError("链接候选缺少已声明的两端对象类型，无法自动创建", 422, 422)
    if db.row("SELECT id FROM object_type WHERE id=?", (ref_id,)):
        db.update("object_type", "id", ref_id, {"status": "review"})
    if db.row("SELECT id FROM link_type WHERE id=?", (ref_id,)):
        db.update("link_type", "id", ref_id, {"status": "review"})
    db.update("zone_item", "id", candidate_id, {"zone": "review", "ref_id": ref_id})
    audit(actor, "adopt_candidate", candidate_id, "纳入评审区，等待专家签核")
    return {
        "candidateId": candidate_id,
        "refId": ref_id,
        "zone": "review",
        "message": "候选已纳入评审区；生产区写入仍需 CI 准入与专家签核。",
    }


def ignore_candidate(candidate_id: str, actor: str = "本") -> Dict[str, Any]:
    item = _zone_item(candidate_id)
    ref_id = item["ref_id"]
    db.delete("zone_item", "id", candidate_id)
    if ref_id and db.row("SELECT id FROM object_type WHERE id=? AND status='candidate'", (ref_id,)):
        db.delete("property_def", "object_type_id", ref_id)
        db.delete("object_type", "id", ref_id)
    if ref_id and db.row("SELECT id FROM link_type WHERE id=? AND status='candidate'", (ref_id,)):
        db.delete("link_type", "id", ref_id)
    audit(actor, "ignore_candidate", candidate_id, "忽略抽取候选")
    return {"candidateId": candidate_id, "ignored": True}
