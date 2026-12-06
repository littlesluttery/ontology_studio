"""备份与恢复（9.5）：SQLite 一致性快照（VACUUM INTO）+ 覆盖恢复。

恢复前自动做一次 pre-restore 快照，恢复后重建连接并核对关键表计数。
"""
from __future__ import annotations

import os
import sqlite3
import time
from typing import Any, Dict, List

from .. import db
from ..auth import audit
from ..core import ApiError

BACKUP_DIR = os.path.join(db.DATA_DIR, "backups")
KEY_TABLES = ("object_type", "object_instance", "fact", "field_mapping", "datasource", "audit_log")


def _ensure_dir() -> None:
    os.makedirs(BACKUP_DIR, exist_ok=True)


def list_backups() -> List[Dict[str, Any]]:
    _ensure_dir()
    items = []
    for name in sorted(os.listdir(BACKUP_DIR), reverse=True):
        if not name.endswith(".db"):
            continue
        path = os.path.join(BACKUP_DIR, name)
        stat = os.stat(path)
        items.append({"name": name, "sizeBytes": stat.st_size,
                      "createdAt": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(stat.st_mtime))})
    return items


def create(actor: str = "本") -> Dict[str, Any]:
    _ensure_dir()
    name = "ontology-%s.db" % time.strftime("%Y%m%d-%H%M%S")
    target = os.path.join(BACKUP_DIR, name)
    conn = sqlite3.connect(db.DB_PATH)
    try:
        conn.execute("VACUUM INTO ?", (target,))
    finally:
        conn.close()
    size = os.path.getsize(target)
    audit(actor, "backup_database", name, "备份 %d 字节" % size)
    return {"name": name, "path": os.path.relpath(target, db.DATA_DIR), "sizeBytes": size}


def _safe_name(name: str) -> str:
    base = os.path.basename(name or "")
    if not base.endswith(".db") or base != name:
        raise ApiError("备份文件名非法", 422, 422)
    return base


def restore(name: str, actor: str = "本") -> Dict[str, Any]:
    source = os.path.join(BACKUP_DIR, _safe_name(name))
    if not os.path.isfile(source):
        raise ApiError("备份不存在：%s" % name, 404, 404)
    pre = "pre-restore-%s.db" % time.strftime("%Y%m%d-%H%M%S")
    db_conn = db.get_conn()
    db_conn.execute("VACUUM INTO ?", (os.path.join(BACKUP_DIR, pre),))
    db_conn.close()
    db._conn = None
    try:
        import shutil
        shutil.copyfile(source, db.DB_PATH)
    finally:
        db.get_conn()
    counts = {table: db.counts(table) for table in KEY_TABLES}
    audit(actor, "restore_database", name, "从 %s 恢复（恢复前快照 %s）" % (name, pre))
    return {"restored": name, "preRestoreSnapshot": pre, "counts": counts,
            "note": "连接已重建；派生的内存指标计数不会随库恢复"}
