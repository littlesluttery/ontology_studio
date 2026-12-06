"""进程内调度器（FR-3.8 / FR-7.5）：按数据源声明的 intervalMinutes 触发增量刷新。

无外部依赖，单线程顺序执行；每轮先检查是否已有同源运行中的任务，避免重复刷新。
"""
from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from .. import db
from . import platform_service

TICK_SECONDS = 15
_started = False
_thread: Optional[threading.Thread] = None
_stop = threading.Event()


def _schedule_of(row: Dict[str, Any]) -> Optional[int]:
    config = db.jloads(row["config"], {})
    schedule = config.get("schedule")
    if isinstance(schedule, dict):
        try:
            minutes = int(schedule.get("intervalMinutes") or 0)
        except (TypeError, ValueError):
            return None
        return minutes if minutes > 0 else None
    return None


def _last_run(datasource_id: str) -> Optional[str]:
    row = db.row("SELECT created_at FROM job WHERE kind='refresh' AND payload LIKE ? "
                 "ORDER BY created_at DESC LIMIT 1", ('%"%s"%' % datasource_id,))
    return row["created_at"] if row else None


def schedules() -> List[Dict[str, Any]]:
    items = []
    for row in db.rows("SELECT * FROM datasource ORDER BY name"):
        minutes = _schedule_of(row)
        if not minutes:
            continue
        last = _last_run(row["id"])
        next_run = None
        if last:
            try:
                next_run = (datetime.fromisoformat(last) + timedelta(minutes=minutes)).isoformat(timespec="seconds")
            except ValueError:
                next_run = None
        items.append({"datasourceId": row["id"], "name": row["name"], "intervalMinutes": minutes,
                      "lastRunAt": last, "nextRunAt": next_run})
    return items


def _due(item: Dict[str, Any]) -> bool:
    if not item["nextRunAt"]:
        return True
    try:
        return datetime.now() >= datetime.fromisoformat(item["nextRunAt"])
    except ValueError:
        return True


def _tick() -> None:
    for item in schedules():
        if not _due(item):
            continue
        running = db.counts("job", "kind='refresh' AND status='running' AND payload LIKE ?",
                            ('%"%s"%' % item["datasourceId"],))
        if running:
            continue
        try:
            platform_service.submit_refresh({"datasourceId": item["datasourceId"]}, actor="调度器")
        except Exception:
            # 单源失败不阻断其它数据源；失败明细已由 submit_refresh 写入 job
            continue


def _loop() -> None:
    while not _stop.is_set():
        try:
            _tick()
        except Exception:
            pass
        _stop.wait(TICK_SECONDS)


def start() -> Dict[str, Any]:
    global _started, _thread
    if _started:
        return status()
    _stop.clear()
    _thread = threading.Thread(target=_loop, name="os-scheduler", daemon=True)
    _thread.start()
    _started = True
    platform_service.incr("scheduler_started_total")
    return status()


def stop() -> Dict[str, Any]:
    global _started, _thread
    _stop.set()
    _started = False
    _thread = None
    return {"running": False}


def status() -> Dict[str, Any]:
    items = schedules()
    return {"running": _started, "tickSeconds": TICK_SECONDS,
            "scheduled": len(items), "items": items,
            "note": "调度器在进程内运行，按数据源 config.schedule.intervalMinutes 触发增量刷新"}
