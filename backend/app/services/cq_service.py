"""能力问题（CQ）：建模起点与验收测试集；覆盖度评估驱动迭代。"""
from __future__ import annotations

import uuid
from typing import Any, Dict, List

from .. import db
from ..auth import audit
from ..core import ApiError
from . import model_service

CQ_TYPES = {"SINGLE": "单跳事实", "MULTI": "多跳关系", "AGGREGATE": "聚合指标", "CONSTRAINT": "约束校验"}


def _serialize(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "question": row["question_text"],
        "questionText": row["question_text"],
        "type": row["cq_type"],
        "typeLabel": CQ_TYPES.get(row["cq_type"], row["cq_type"]),
        "linkedElements": db.jloads(row["linked_elements"], []),
        "coverage": round(float(row["coverage_score"] or 0), 1),
        "sparql": row["sparql"],
        "path": db.jloads(row["path"], []),
        "suggestion": db.jloads(row["suggestion"], None),
        "sourceRequirement": row["source_requirement"],
        "createdAt": row["created_at"],
    }


def list_cqs(space_id: str = model_service.SPACE_ID) -> Dict[str, Any]:
    rows = db.rows("SELECT * FROM competency_question WHERE space_id=? ORDER BY id", (space_id,))
    # 每次读取都按当前模型实测覆盖度，避免展示历史分数
    for row in rows:
        measure(row["id"], space_id, persist=True)
    rows = db.rows("SELECT * FROM competency_question WHERE space_id=? ORDER BY id", (space_id,))
    items = [_serialize(r) for r in rows]
    by_type: Dict[str, Dict[str, Any]] = {}
    for code, label in CQ_TYPES.items():
        subset = [i for i in items if i["type"] == code]
        by_type[code] = {
            "label": label,
            "count": len(subset),
            "averageCoverage": round(sum(i["coverage"] for i in subset) / len(subset), 1) if subset else 0,
        }
    coverage = round(sum(i["coverage"] for i in items) / len(items), 1) if items else 0
    return {
        "items": items,
        "total": len(items),
        "coverage": coverage,
        "byType": by_type,
        "threshold": 85,
        "lowCoverage": [i["id"] for i in items if i["coverage"] < 60],
    }


def get_cq(cq_id: str, space_id: str = model_service.SPACE_ID) -> Dict[str, Any]:
    row = db.row("SELECT * FROM competency_question WHERE id=? AND space_id=?", (cq_id, space_id))
    if not row:
        raise ApiError("CQ 不存在：%s" % cq_id, 404, 404)
    return _serialize(row)


def create_cq(payload: Dict[str, Any], space_id: str = model_service.SPACE_ID, actor: str = "本") -> Dict[str, Any]:
    question = (payload.get("question") or payload.get("questionText") or "").strip()
    cq_type = (payload.get("type") or "").upper()
    if not question:
        raise ApiError("CQ 问题文本必填", 422, 422)
    if cq_type not in CQ_TYPES:
        raise ApiError("CQ 类型必须为 SINGLE / MULTI / AGGREGATE / CONSTRAINT", 422, 422)
    cq_id = payload.get("id") or "cq-" + uuid.uuid4().hex[:6]
    db.insert(
        "competency_question",
        id=cq_id,
        space_id=space_id,
        question_text=question,
        cq_type=cq_type,
        linked_elements=db.jdumps(payload.get("linkedElements", [])),
        coverage_score=0,
        sparql=payload.get("sparql"),
        path=db.jdumps(payload.get("path", [])),
        suggestion=None,
        source_requirement=payload.get("sourceRequirement"),
        created_at=db.now(),
    )
    audit(actor, "create_cq", cq_id, question)
    return get_cq(cq_id, space_id)


def update_cq(cq_id: str, payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    current = get_cq(cq_id)
    updates: Dict[str, Any] = {}
    if "question" in payload or "questionText" in payload:
        question = (payload.get("question") or payload.get("questionText") or "").strip()
        if not question:
            raise ApiError("CQ 问题文本必填", 422, 422)
        updates["question_text"] = question
    if "type" in payload:
        cq_type = str(payload["type"]).upper()
        if cq_type not in CQ_TYPES:
            raise ApiError("CQ 类型不合法", 422, 422)
        updates["cq_type"] = cq_type
    for field, column in (("sparql", "sparql"), ("sourceRequirement", "source_requirement"),
                          ("coverage", "coverage_score")):
        if field in payload:
            updates[column] = payload[field]
    for field, column in (("linkedElements", "linked_elements"), ("path", "path")):
        if field in payload:
            updates[column] = db.jdumps(payload[field])
    db.update("competency_question", "id", cq_id, updates)
    audit(actor, "update_cq", cq_id, updates)
    return get_cq(cq_id)


def delete_cq(cq_id: str, actor: str = "本") -> Dict[str, Any]:
    get_cq(cq_id)
    db.delete("competency_question", "id", cq_id)
    audit(actor, "delete_cq", cq_id, "删除 CQ")
    return {"id": cq_id, "deleted": True}


def _resolve_step(step: Dict[str, Any], types: List[Dict[str, Any]], links: List[Dict[str, Any]]) -> float:
    label = step.get("label", "")
    if step.get("status") == "missing" and not step.get("auto"):
        return 0.0
    if "→" in label:
        left, right = [part.strip() for part in label.split("→", 1)]
        match = None
        for link in links:
            source = next((t for t in types if t["id"] == link["sourceTypeId"]), None)
            target = next((t for t in types if t["id"] == link["targetTypeId"]), None)
            if not source or not target:
                continue
            if left in (source["displayName"], source["apiName"]) and right in (target["displayName"], target["apiName"]):
                match = link
                break
            if left in (target["displayName"], target["apiName"]) and right in (source["displayName"], source["apiName"]):
                match = link
                break
        if not match:
            return 0.0
        return 1.0 if match["status"] == "production" else 0.0
    return 0.0 if step.get("status") == "missing" else 1.0


def _build_path(linked: List[str], types: List[Dict[str, Any]],
                links: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """按 CQ 关联的模型元素推导可测量的覆盖路径（路径即评估依据）。"""
    by_type = {t["id"]: t for t in types}
    by_link = {l["id"]: l for l in links}
    steps: List[Dict[str, Any]] = []
    for element in linked:
        if element in by_type:
            item = by_type[element]
            steps.append({"label": item["displayName"], "element": element,
                          "status": "ok" if item["status"] == "production" else "missing",
                          "weight": 1.0})
        elif element in by_link:
            link = by_link[element]
            source = by_type.get(link["sourceTypeId"], {}).get("displayName", link["sourceTypeId"])
            target = by_type.get(link["targetTypeId"], {}).get("displayName", link["targetTypeId"])
            steps.append({"label": "%s → %s" % (source, target), "element": element,
                          "status": "ok" if link["status"] == "production" else "missing",
                          "weight": 1.0})
        else:
            constraint = db.row("SELECT * FROM constraint_def WHERE id=?", (element,))
            if constraint:
                steps.append({"label": "约束 %s" % element, "element": element,
                              "status": "ok" if constraint["status"] == "active" else "missing",
                              "weight": 1.0})
                continue
            action = db.row("SELECT * FROM action_type WHERE id=?", (element,))
            if action:
                steps.append({"label": "Action %s" % action["display_name"], "element": element,
                              "status": "ok" if action["status"] == "production" else "missing",
                              "weight": 1.0})
    return steps


def measure(cq_id: str, space_id: str = model_service.SPACE_ID, persist: bool = True) -> Dict[str, Any]:
    """按当前模型真实计算 CQ 覆盖度；不使用任何预置分数。"""
    row = db.row("SELECT * FROM competency_question WHERE id=? AND space_id=?", (cq_id, space_id))
    if not row:
        raise ApiError("CQ 不存在：%s" % cq_id, 404, 404)
    linked = db.jloads(row["linked_elements"], [])
    types = [t for t in model_service.list_object_types(space_id)]
    links = model_service.list_links(space_id)
    path = db.jloads(row["path"], [])
    if not path:
        path = _build_path(linked, types, links)
    total_weight = 0.0
    score = 0.0
    for step in path:
        weight = float(step.get("weight", 1.0))
        resolved = _resolve_step(step, types, links)
        step["status"] = "ok" if resolved >= 1.0 else ("partial" if resolved > 0 else "missing")
        total_weight += weight
        score += weight * resolved
    coverage = round(score / total_weight * 100, 1) if total_weight else 0.0
    if persist:
        db.update("competency_question", "id", cq_id,
                  {"coverage_score": coverage, "path": db.jdumps(path)})
    return {"id": cq_id, "coverage": coverage, "path": path, "linkedElements": linked}


def measure_all(space_id: str = model_service.SPACE_ID) -> Dict[str, Any]:
    rows = db.rows("SELECT id FROM competency_question WHERE space_id=? ORDER BY id", (space_id,))
    items = [measure(r["id"], space_id, persist=True) for r in rows]
    average = round(sum(i["coverage"] for i in items) / len(items), 1) if items else 0.0
    return {
        "count": len(items),
        "average": average,
        "items": items,
        "low": [i["id"] for i in items if i["coverage"] < 60],
    }


def run_coverage(cq_id: str, actor: str = "本") -> Dict[str, Any]:
    result = measure(cq_id)
    audit(actor, "run_cq_coverage", cq_id, "覆盖度评估 %.1f%%" % result["coverage"])
    data = get_cq(cq_id)
    data["gap"] = [s for s in data["path"] if s.get("status") == "missing"]
    return data


def adopt_suggestion(cq_id: str, actor: str = "本") -> Dict[str, Any]:
    """采纳 CQ 建议：只按建议中声明的目标元素落地，覆盖度由模型重新实测。"""
    cq = get_cq(cq_id)
    suggestion = cq.get("suggestion")
    if not suggestion:
        raise ApiError("该 CQ 没有可采纳的建模建议", 422, 422)
    created: Dict[str, Any] = {}
    target_type = suggestion.get("objectTypeId")
    target_link = suggestion.get("linkTypeId")
    if target_type and db.row("SELECT id FROM object_type WHERE id=?", (target_type,)):
        db.update("object_type", "id", target_type, {"status": "review"})
        created["objectType"] = target_type
    if target_link and db.row("SELECT id FROM link_type WHERE id=?", (target_link,)):
        db.update("link_type", "id", target_link, {"status": "review"})
        created["linkType"] = target_link
    if target_type or target_link:
        ref = target_link or target_type
        for item in db.rows("SELECT id FROM zone_item WHERE ref_id=?", (ref,)):
            db.update("zone_item", "id", item["id"], {"zone": "review"})
        created["zone"] = "review"
    if not created:
        api_name = suggestion.get("apiName") or ("Candidate" + uuid.uuid4().hex[:6].capitalize().replace("-", ""))
        display_name = suggestion.get("displayName") or ("候选模型（%s）" % cq["question"][:12])
        created_type = model_service.create_object_type({
            "apiName": api_name,
            "displayName": display_name,
            "pluralName": display_name + "列表",
            "description": suggestion.get("text") or cq["question"],
            "status": "candidate",
            "x": 520,
            "y": 600,
        }, actor=actor)
        zone_id = "cand-" + uuid.uuid4().hex[:6]
        db.insert(
            "zone_item",
            id=zone_id,
            space_id=model_service.SPACE_ID,
            zone="candidate",
            kind="object",
            title="%s（候选）" % created_type["displayName"],
            meta=db.jdumps(["模型建议", "CQ 驱动"]),
            ref_id=created_type["id"],
            payload=suggestion.get("source"),
        )
        created = {"objectType": created_type["id"], "zoneItem": zone_id}
    measured = measure(cq_id)
    db.update("competency_question", "id", cq_id, {"suggestion": None})
    audit(actor, "adopt_suggestion", cq_id, "采纳建模建议，实测覆盖度 %.1f%%" % measured["coverage"])
    data = get_cq(cq_id)
    data["created"] = created
    data["coverage"] = measured["coverage"]
    data["gap"] = [s for s in measured["path"] if s.get("status") == "missing"]
    return data


def _proposal(elements: List[str], question: str, cq_type: str, rationale: str,
              types: List[Dict[str, Any]], links: List[Dict[str, Any]]) -> Dict[str, Any]:
    steps = _build_path(elements, types, links)
    resolved = [s for s in steps if s["status"] == "ok"]
    confidence = round(len(resolved) / len(steps), 2) if steps else 0.0
    return {
        "id": "ai-cq-" + uuid.uuid4().hex[:6],
        "question": question,
        "type": cq_type,
        "linkedElements": elements,
        "confidence": confidence,
        "rationale": rationale,
    }


def generate_cqs(space_id: str = model_service.SPACE_ID, context: str = "") -> Dict[str, Any]:
    """按当前模型（对象/链接/约束/操作）生成 CQ 候选：只提案，不落库。

    confidence 为候选所依赖元素在模型中的实际解析比例，不是预置分数。
    """
    types = [t for t in model_service.list_object_types(space_id) if t["status"] != "candidate"]
    links = model_service.list_links(space_id)
    constraints = [_constraint_row(r) for r in
                   db.rows("SELECT * FROM constraint_def WHERE space_id=? ORDER BY id", (space_id,))][:2]
    actions = db.rows("SELECT * FROM action_type WHERE space_id=? ORDER BY id", (space_id,))[:2]
    proposals: List[Dict[str, Any]] = []
    for item in types[:4]:
        proposals.append(_proposal(
            [item["id"]],
            "%s的关键属性有哪些？" % item["displayName"],
            "SINGLE",
            "单跳事实类 CQ，用于校验对象 %s 的属性完备性" % item["apiName"],
            types, links,
        ))
    for link in links[:4]:
        source = next((t["displayName"] for t in types if t["id"] == link["sourceTypeId"]), link["sourceTypeId"])
        target = next((t["displayName"] for t in types if t["id"] == link["targetTypeId"]), link["targetTypeId"])
        proposals.append(_proposal(
            [link["sourceTypeId"], link["targetTypeId"], link["id"]],
            "%s关联的%s有哪些？" % (source, target),
            "MULTI",
            "多跳关系类 CQ，直接对应已声明链接 %s" % link["apiName"],
            types, links,
        ))
    for con in constraints:
        proposals.append(_proposal(
            [con["object_type_id"], con["id"]] if con.get("object_type_id") else [con["id"]],
            con["message"] or ("约束 %s 是否被满足？" % con["id"]),
            "CONSTRAINT",
            "约束校验类 CQ，对应 %s/%s" % (con["kind"], con["rule"]),
            types, links,
        ))
    for action in actions:
        proposals.append(_proposal(
            [action["id"]],
            "%s执行前需要哪些前置条件？" % action["display_name"],
            "CONSTRAINT",
            "操作前置条件类 CQ，对应已声明 Action %s" % action["api_name"],
            types, links,
        ))
    space = db.row("SELECT name FROM ontology_space WHERE id=?", (space_id,))
    return {
        "proposals": proposals,
        "context": context or (space["name"] if space else space_id),
        "note": "只输出候选 CQ，需人工确认后入库；confidence 依据模型元素可解析度计算。",
    }


def _constraint_row(row: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": row["id"], "object_type_id": row["object_type_id"], "kind": row["kind"],
            "rule": row["rule"], "message": row["message"]}
