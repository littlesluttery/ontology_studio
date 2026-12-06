"""独立审计存储（8.4）：与业务库分离的追加式日志，带哈希链，可校验防篡改。

写入失败不影响主流程（由 auth.audit 兜底），但校验接口会如实报告断链位置。
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from typing import Any, Dict, List

from .. import db

AUDIT_DIR = os.path.join(db.DATA_DIR, "audit")
AUDIT_PATH = os.path.join(AUDIT_DIR, "audit-log.jsonl")
_lock = threading.Lock()


def _last_hash() -> str:
    if not os.path.isfile(AUDIT_PATH):
        return "GENESIS"
    last = ""
    with open(AUDIT_PATH, "r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                last = line
    if not last:
        return "GENESIS"
    try:
        return json.loads(last)["hash"]
    except (ValueError, KeyError):
        return "BROKEN"


def append(record: Dict[str, Any]) -> Dict[str, Any]:
    os.makedirs(AUDIT_DIR, exist_ok=True)
    with _lock:
        prev = _last_hash()
        seq = 1
        if os.path.isfile(AUDIT_PATH):
            with open(AUDIT_PATH, "r", encoding="utf-8") as handle:
                seq = sum(1 for line in handle if line.strip()) + 1
        entry = {"seq": seq, "prevHash": prev, "at": record.get("at") or db.now(), "record": record}
        digest = hashlib.sha256((prev + json.dumps(entry["record"], ensure_ascii=False, sort_keys=True))
                                .encode("utf-8")).hexdigest()
        entry["hash"] = digest
        with open(AUDIT_PATH, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry


def verify() -> Dict[str, Any]:
    if not os.path.isfile(AUDIT_PATH):
        return {"ok": True, "entries": 0, "brokenAt": None, "note": "审计日志尚未产生记录"}
    prev = "GENESIS"
    count = 0
    broken_at = None
    with open(AUDIT_PATH, "r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            count += 1
            try:
                entry = json.loads(line)
            except ValueError:
                broken_at = count
                break
            expected = hashlib.sha256((prev + json.dumps(entry.get("record"), ensure_ascii=False,
                                                         sort_keys=True)).encode("utf-8")).hexdigest()
            if entry.get("prevHash") != prev or entry.get("hash") != expected:
                broken_at = count
                break
            prev = entry["hash"]
    return {"ok": broken_at is None, "entries": count, "brokenAt": broken_at,
            "path": os.path.relpath(AUDIT_PATH, db.DATA_DIR),
            "note": "哈希链逐条校验；断链即说明日志被改动"}


def tail(limit: int = 50) -> List[Dict[str, Any]]:
    if not os.path.isfile(AUDIT_PATH):
        return []
    with open(AUDIT_PATH, "r", encoding="utf-8") as handle:
        lines = [line for line in handle if line.strip()]
    items = []
    for line in lines[-max(1, min(int(limit), 500)):]:
        try:
            items.append(json.loads(line))
        except ValueError:
            continue
    return list(reversed(items))
