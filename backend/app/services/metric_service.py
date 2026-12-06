"""指标模型（FR-5.2）：定义、口径、参考 SQL 的真实 CRUD 与试算。

SQL 口径只允许只读 SELECT，试算真实执行并返回结果与耗时，不做任何估算填充。
"""
from __future__ import annotations

import re
import time
import uuid
from typing import Any, Dict, List, Optional

from .. import db
from ..auth import audit
from ..core import ApiError
from . import model_service

SELECT_ONLY = re.compile(r"^\s*(SELECT|WITH)\b", re.I)
WRITE_WORDS = re.compile(r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|ATTACH|PRAGMA)\b", re.I)


def _row_dict(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": row["id"], "spaceId": row["space_id"], "apiName": row["api_name"],
        "displayName": row["display_name"], "definition": row["definition"],
        "sql": row["sql_text"], "unit": row["unit"], "status": row["status"],
        "createdAt": row["created_at"],
    }


def list_metrics(space_id: str = model_service.SPACE_ID) -> List[Dict[str, Any]]:
    return [_row_dict(r) for r in db.rows(
        "SELECT * FROM metric_def WHERE space_id=? ORDER BY api_name", (space_id,))]


def get_metric(metric_id: str) -> Dict[str, Any]:
    row = db.row("SELECT * FROM metric_def WHERE id=?", (metric_id,))
    if not row:
        raise ApiError("指标不存在：%s" % metric_id, 404, 404)
    return _row_dict(row)


def _clean_sql(sql: Optional[str]) -> Optional[str]:
    if not sql:
        return None
    text = sql.strip()
    if not SELECT_ONLY.match(text):
        raise ApiError("指标口径必须是只读 SELECT / WITH 查询", 422, 422)
    if WRITE_WORDS.search(text):
        raise ApiError("指标口径禁止写操作", 422, 422)
    return text


def upsert_metric(payload: Dict[str, Any], space_id: str = model_service.SPACE_ID,
                  actor: str = "本") -> Dict[str, Any]:
    api_name = (payload.get("apiName") or "").strip()
    if not api_name or not model_service.API_CAMEL_RE.match(api_name):
        raise ApiError("指标 API 名需小写字母开头、camelCase", 422, 422)
    sql = _clean_sql(payload.get("sql"))
    metric_id = (payload.get("id") or "").strip()
    existing = db.row("SELECT * FROM metric_def WHERE id=?", (metric_id,)) if metric_id else None
    if not existing:
        existing = db.row("SELECT * FROM metric_def WHERE space_id=? AND api_name=?", (space_id, api_name))
    by_name = db.row("SELECT * FROM metric_def WHERE space_id=? AND api_name=?", (space_id, api_name))
    if by_name and (not existing or by_name["id"] != existing["id"]):
        raise ApiError("指标 API 名已存在：%s" % api_name, 409, 409)
    if existing:
        db.update("metric_def", "id", existing["id"], {
            "api_name": api_name,
            "display_name": payload.get("displayName") or existing["display_name"],
            "definition": payload.get("definition", existing["definition"]),
            "sql_text": sql if sql is not None else existing["sql_text"],
            "unit": payload.get("unit", existing["unit"]),
            "status": payload.get("status") or existing["status"] or "draft",
        })
        metric_id = existing["id"]
    else:
        metric_id = payload.get("id") or "mtr-" + uuid.uuid4().hex[:8]
        db.insert("metric_def", id=metric_id, space_id=space_id, api_name=api_name,
                  display_name=payload.get("displayName") or api_name,
                  definition=payload.get("definition"), sql_text=sql,
                  unit=payload.get("unit"), status=payload.get("status") or "draft",
                  created_at=db.now())
    audit(actor, "upsert_metric", metric_id, "%s（%s）" % (api_name, payload.get("displayName") or ""))
    return get_metric(metric_id)


def delete_metric(metric_id: str, actor: str = "本") -> Dict[str, Any]:
    get_metric(metric_id)
    db.delete("metric_def", "id", metric_id)
    audit(actor, "delete_metric", metric_id, "删除指标定义")
    return {"id": metric_id, "deleted": True}


def run_metric(metric_id: str, limit: int = 200) -> Dict[str, Any]:
    """真实执行指标 SQL（只读），返回结果行、列、耗时；无口径时明确报错。"""
    metric = get_metric(metric_id)
    sql = metric["sql"]
    if not sql:
        raise ApiError("指标「%s」尚未配置参考 SQL，拒绝试算" % metric["apiName"], 422, 422)
    started = time.perf_counter()
    rows = db.rows(sql, ())
    elapsed = round((time.perf_counter() - started) * 1000, 1)
    return {
        "metric": {"id": metric["id"], "apiName": metric["apiName"], "unit": metric["unit"]},
        "columns": list(rows[0].keys()) if rows else [],
        "rows": rows[:max(1, min(int(limit), 1000))],
        "total": len(rows),
        "durationMs": elapsed,
        "executed": True,
        "note": "口径 SQL 在本库只读执行，结果即真实数据",
    }
