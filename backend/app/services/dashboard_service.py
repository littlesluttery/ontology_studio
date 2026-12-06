"""工作台首页：资产总览、最近活动、语义健康度、通知与全局搜索。

统计值全部由真实库表聚合或按当前模型实测得出，不含任何预置指标。
"""
from __future__ import annotations

from typing import Any, Dict, List

from .. import db
from ..core import ApiError
from . import cq_service, model_service, validation_service


def _stat(label: str, value: Any, unit: str, note: str) -> Dict[str, Any]:
    return {"label": label, "value": str(value), "unit": unit, "note": note}


def _emit_drift_once(drifts: List[Dict[str, Any]]) -> None:
    """语义漂移告警：一小时内同一告警只发一次，避免每次读首页都刷事件。"""
    from datetime import datetime, timedelta

    from . import platform_service

    cutoff = (datetime.now() - timedelta(hours=1)).isoformat(timespec="seconds")
    if db.row("SELECT id FROM event WHERE kind='semantic.drift' AND created_at > ?", (cutoff,)):
        return
    platform_service.emit("semantic.drift", model_service.SPACE_ID, {
        "count": len(drifts),
        "samples": [{"objectType": d.get("objectType"), "property": d.get("property"),
                     "value": d.get("value")} for d in drifts[:3]],
    }, space_id=model_service.SPACE_ID)
    platform_service.incr("semantic_drift_alerts_total")


def _enum_drift() -> List[Dict[str, Any]]:
    """真实扫描已物化实例：枚举属性出现未声明的取值即为语义漂移。"""
    drifts: List[Dict[str, Any]] = []
    for object_type in model_service.list_object_types():
        for prop in object_type["properties"]:
            if prop["baseType"] != "enum" or not prop["enumValues"]:
                continue
            allowed = set(prop["enumValues"])
            seen = set()
            for row in db.rows("SELECT payload FROM object_instance WHERE object_type_id=?", (object_type["id"],)):
                value = db.jloads(row["payload"], {}).get(prop["apiName"])
                if value not in (None, "") and str(value) not in allowed:
                    seen.add(str(value))
            if seen:
                drifts.append({
                    "objectType": object_type["displayName"],
                    "property": prop["apiName"],
                    "values": sorted(seen),
                })
    return drifts


def summary() -> Dict[str, Any]:
    space = db.row("SELECT * FROM ontology_space WHERE id=?", (model_service.SPACE_ID,))
    measured = cq_service.measure_all(model_service.SPACE_ID)
    checks = validation_service.checks()
    anti = validation_service.anti_patterns()
    drifts = _enum_drift()
    if drifts:
        _emit_drift_once(drifts)

    instances = db.counts("object_instance")
    facts = db.counts("fact")
    traced = db.counts("fact", "source_id IS NOT NULL AND source_id<>'' AND chunk_id IS NOT NULL AND chunk_id<>''")
    trace_rate = round(traced * 100 / facts, 1) if facts else 0.0
    pending = db.counts("zone_item", "zone='review' AND (approved_by IS NULL OR approved_by='')")
    lowest = min(measured["items"], key=lambda i: i["coverage"], default=None)
    hint = "暂无 CQ，先建模再评估覆盖度"
    if lowest:
        cq = cq_service.get_cq(lowest["id"])
        gaps = [s.get("label") for s in (cq.get("path") or []) if s.get("status") == "missing"]
        hint = "CQ「%s」实测覆盖 %.1f%%%s" % (
            cq["question"][:24], lowest["coverage"],
            ("，缺口：" + "、".join(gaps[:3])) if gaps else "，缺口在模型元素状态（非 production）")

    return {
        "stats": {
            "spaces": _stat("本体空间", db.counts("ontology_space"), "个",
                            "%d 个空间在库" % db.counts("ontology_space")),
            "objectTypes": _stat("对象类型", db.counts("object_type", "status<>'candidate'"), "个",
                                 "候选 %d 个待确认" % db.counts("object_type", "status='candidate'")),
            "instances": _stat("实例数", instances, "条",
                               "由映射构建写入" if instances else "尚无实例，需配置数据源并运行构建"),
            "cqCoverage": _stat("CQ 覆盖度", measured["average"], "%",
                                "实测 %d 条 CQ，低覆盖 %d 条" % (measured["count"], len(measured["low"]))),
            "pendingApprovals": _stat("待办审批", pending, "项",
                                      "评审区未签核条目" if pending else "无待签核事项"),
        },
        "live": {
            "spaces": db.counts("ontology_space"),
            "objectTypes": db.counts("object_type", "status<>'candidate'"),
            "candidateTypes": db.counts("object_type", "status='candidate'"),
            "links": db.counts("link_type"),
            "cqs": measured["count"],
            "knowledgeDocs": db.counts("knowledge_doc"),
            "openNotifications": db.counts("notification", "read=0"),
            "instances": instances,
            "facts": facts,
        },
        "health": {
            "coverage": measured["average"],
            "consistency": "pass" if all(c["status"] != "block" for c in checks if c["code"] in ("G1", "G2")) else "block",
            "antiPatterns": len(anti),
            "drift": "warning" if drifts else "normal",
            "traceRate": str(trace_rate),
            "hint": hint,
        },
        "drift": drifts,
        "space": model_service.get_space(model_service.SPACE_ID) if space else None,
    }


def activities(limit: int = 6) -> List[Dict[str, Any]]:
    return [
        {"id": r["id"], "kind": r["kind"], "title": r["title"], "description": r["description"], "at": r["at"]}
        for r in db.rows("SELECT * FROM activity ORDER BY at DESC LIMIT ?", (limit,))
    ]


def notifications(unread_only: bool = False) -> Dict[str, Any]:
    sql = "SELECT * FROM notification"
    if unread_only:
        sql += " WHERE read=0"
    sql += " ORDER BY at DESC"
    items = [
        {"id": r["id"], "kind": r["kind"], "title": r["title"], "body": r["body"], "path": r["path"],
         "read": bool(r["read"]), "at": r["at"]}
        for r in db.rows(sql)
    ]
    return {"items": items, "unreadCount": len([i for i in items if not i["read"]])}


def mark_read(notification_id: str) -> Dict[str, Any]:
    if not db.row("SELECT id FROM notification WHERE id=?", (notification_id,)):
        raise ApiError("通知不存在", 404, 404)
    db.update("notification", "id", notification_id, {"read": 1})
    return notifications()


def search(keyword: str) -> Dict[str, Any]:
    keyword = (keyword or "").strip()
    if not keyword:
        return {"keyword": keyword, "groups": []}
    results = model_service.search(model_service.SPACE_ID, keyword)
    groups: Dict[str, List[Dict[str, Any]]] = {}
    labels = {"objectType": "对象类型", "cq": "能力问题", "document": "知识文档", "action": "操作类型"}
    for item in results:
        groups.setdefault(labels.get(item["kind"], "其他"), []).append(item)
    return {"keyword": keyword, "total": len(results),
            "groups": [{"label": key, "items": value} for key, value in groups.items()]}
