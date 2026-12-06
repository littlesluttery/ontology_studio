"""SQLite 持久层：私有化部署下零外部依赖，元数据/版本/事实/审计统一落库。

设计对应技术方案 4.7 节核心表结构；当前实现用 SQLite 保存对象实例，
不依赖外部图数据库；如需对接 Neo4j 等图库，可在持久层替换实现。
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional, Tuple

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "ontology.db")

_lock = threading.RLock()
_conn: Optional[sqlite3.Connection] = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS ontology_space (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  org_id TEXT NOT NULL,
  visibility TEXT NOT NULL,
  owner_group TEXT NOT NULL,
  current_version_id TEXT,
  production_version_no TEXT,
  description TEXT,
  created_at TEXT,
  updated_at TEXT
);

CREATE TABLE IF NOT EXISTS object_type (
  id TEXT PRIMARY KEY,
  space_id TEXT NOT NULL,
  api_name TEXT NOT NULL,
  display_name TEXT NOT NULL,
  plural_name TEXT NOT NULL,
  description TEXT,
  icon TEXT,
  groups TEXT,
  primary_key_id TEXT,
  title_key_id TEXT,
  backing_datasource_id TEXT,
  status TEXT,
  x REAL DEFAULT 0,
  y REAL DEFAULT 0,
  created_at TEXT,
  updated_at TEXT,
  UNIQUE(space_id, api_name)
);

CREATE TABLE IF NOT EXISTS property_def (
  id TEXT PRIMARY KEY,
  object_type_id TEXT NOT NULL,
  api_name TEXT NOT NULL,
  display_name TEXT NOT NULL,
  base_type TEXT NOT NULL,
  required INTEGER DEFAULT 0,
  is_shared INTEGER DEFAULT 0,
  is_primary_key INTEGER DEFAULT 0,
  is_title_key INTEGER DEFAULT 0,
  source_column TEXT,
  enum_values TEXT,
  min_value REAL,
  max_value REAL,
  description TEXT,
  sort_order INTEGER DEFAULT 0,
  UNIQUE(object_type_id, api_name)
);

CREATE TABLE IF NOT EXISTS link_type (
  id TEXT PRIMARY KEY,
  space_id TEXT NOT NULL,
  api_name TEXT NOT NULL,
  display_name TEXT NOT NULL,
  plural_name TEXT,
  source_type_id TEXT NOT NULL,
  target_type_id TEXT NOT NULL,
  cardinality TEXT NOT NULL,
  source_key TEXT,
  target_key TEXT,
  mapping_table_id TEXT,
  inverse_api_name TEXT,
  description TEXT,
  status TEXT,
  UNIQUE(space_id, api_name)
);

CREATE TABLE IF NOT EXISTS constraint_def (
  id TEXT PRIMARY KEY,
  space_id TEXT NOT NULL,
  object_type_id TEXT,
  kind TEXT NOT NULL,
  target TEXT,
  rule TEXT,
  message TEXT,
  status TEXT,
  severity TEXT,
  meta TEXT
);

CREATE TABLE IF NOT EXISTS interface_def (
  id TEXT PRIMARY KEY,
  space_id TEXT NOT NULL,
  api_name TEXT NOT NULL,
  display_name TEXT NOT NULL,
  description TEXT,
  shared_properties TEXT,
  interface_links TEXT,
  implementations TEXT,
  status TEXT,
  UNIQUE(space_id, api_name)
);

CREATE TABLE IF NOT EXISTS function_def (
  id TEXT PRIMARY KEY,
  space_id TEXT NOT NULL,
  api_name TEXT NOT NULL,
  display_name TEXT NOT NULL,
  language TEXT NOT NULL,
  signature TEXT,
  dependencies TEXT,
  timeout_seconds INTEGER DEFAULT 60,
  deployment_mode TEXT,
  description TEXT,
  status TEXT
);

CREATE TABLE IF NOT EXISTS action_type (
  id TEXT PRIMARY KEY,
  space_id TEXT NOT NULL,
  api_name TEXT NOT NULL,
  display_name TEXT NOT NULL,
  description TEXT,
  params TEXT,
  rules TEXT,
  submission_criteria TEXT,
  side_effects TEXT,
  permissions TEXT,
  confirmation_required INTEGER DEFAULT 0,
  risk_level TEXT,
  binding TEXT,
  status TEXT,
  UNIQUE(space_id, api_name)
);

CREATE TABLE IF NOT EXISTS competency_question (
  id TEXT PRIMARY KEY,
  space_id TEXT NOT NULL,
  question_text TEXT NOT NULL,
  cq_type TEXT NOT NULL,
  linked_elements TEXT,
  coverage_score REAL DEFAULT 0,
  sparql TEXT,
  path TEXT,
  suggestion TEXT,
  source_requirement TEXT,
  created_at TEXT
);

CREATE TABLE IF NOT EXISTS validation_run (
  id TEXT PRIMARY KEY,
  space_id TEXT NOT NULL,
  gates TEXT NOT NULL,
  duration_ms INTEGER,
  created_at TEXT
);

CREATE TABLE IF NOT EXISTS ontology_version (
  id TEXT PRIMARY KEY,
  space_id TEXT NOT NULL,
  version_no TEXT NOT NULL,
  snapshot_uri TEXT NOT NULL,
  diff TEXT,
  breaking_changes TEXT,
  cq_regression TEXT,
  published_by TEXT,
  published_at TEXT,
  status TEXT,
  note TEXT
);

CREATE TABLE IF NOT EXISTS zone_item (
  id TEXT PRIMARY KEY,
  space_id TEXT NOT NULL,
  zone TEXT NOT NULL,
  kind TEXT,
  title TEXT NOT NULL,
  meta TEXT,
  ref_id TEXT,
  payload TEXT,
  approved_by TEXT,
  approved_at TEXT,
  sign_note TEXT
);

CREATE TABLE IF NOT EXISTS gate_check (
  id TEXT PRIMARY KEY,
  space_id TEXT NOT NULL,
  code TEXT NOT NULL,
  label TEXT NOT NULL,
  status TEXT NOT NULL,
  note TEXT
);

CREATE TABLE IF NOT EXISTS datasource (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  kind TEXT NOT NULL,
  dialect TEXT,
  status TEXT,
  readonly INTEGER DEFAULT 1,
  config TEXT,
  note TEXT
);

CREATE TABLE IF NOT EXISTS field_mapping (
  id TEXT PRIMARY KEY,
  datasource_id TEXT NOT NULL,
  object_type_id TEXT NOT NULL,
  source_table TEXT,
  source_field TEXT NOT NULL,
  source_type TEXT,
  target_prop TEXT,
  mapping_kind TEXT,
  is_pk INTEGER DEFAULT 0,
  is_fk INTEGER DEFAULT 0,
  validated INTEGER DEFAULT 1,
  message TEXT
);

CREATE TABLE IF NOT EXISTS object_instance (
  id TEXT PRIMARY KEY,
  space_id TEXT NOT NULL,
  object_type_id TEXT NOT NULL,
  pk_value TEXT NOT NULL,
  payload TEXT,
  source_id TEXT,
  build_batch TEXT,
  confidence REAL DEFAULT 1.0,
  created_at TEXT
);

CREATE TABLE IF NOT EXISTS fact (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  subject_id TEXT NOT NULL,
  predicate_id TEXT NOT NULL,
  object_value TEXT NOT NULL,
  source_id TEXT,
  chunk_id TEXT,
  offset_start INTEGER,
  offset_end INTEGER,
  confidence REAL,
  valid_from TEXT,
  valid_to TEXT,
  txn_time TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS knowledge_doc (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  doc_version TEXT,
  source_type TEXT,
  chunk_count INTEGER DEFAULT 0,
  status TEXT,
  uploaded_at TEXT
);

CREATE TABLE IF NOT EXISTS source_ref (
  id TEXT PRIMARY KEY,
  doc_id TEXT,
  doc_title TEXT NOT NULL,
  section TEXT,
  page TEXT,
  chunk_id TEXT,
  offset_start INTEGER,
  offset_end INTEGER,
  snippet TEXT,
  confidence REAL
);

CREATE TABLE IF NOT EXISTS knowledge_message (
  id TEXT PRIMARY KEY,
  role TEXT NOT NULL,
  content TEXT NOT NULL,
  citations TEXT,
  status TEXT,
  created_at TEXT
);

CREATE TABLE IF NOT EXISTS mcp_service (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  scope TEXT,
  status TEXT,
  endpoint TEXT,
  note TEXT,
  tool_count INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS mcp_tool (
  id TEXT PRIMARY KEY,
  service_id TEXT NOT NULL,
  name TEXT NOT NULL,
  display_name TEXT,
  input_schema TEXT,
  output_schema TEXT,
  permission TEXT,
  audited INTEGER DEFAULT 1,
  description TEXT
);

CREATE TABLE IF NOT EXISTS execution_record (
  id TEXT PRIMARY KEY,
  operation_id TEXT NOT NULL,
  action_id TEXT,
  action_name TEXT NOT NULL,
  params TEXT,
  status TEXT NOT NULL,
  receipt TEXT,
  attempts INTEGER DEFAULT 0,
  created_at TEXT,
  updated_at TEXT,
  approved_by TEXT,
  audit TEXT
);

CREATE TABLE IF NOT EXISTS idempotency (
  key TEXT PRIMARY KEY,
  scope TEXT,
  operation_id TEXT,
  created_at TEXT
);

CREATE TABLE IF NOT EXISTS assembly_layer (
  id TEXT PRIMARY KEY,
  seq INTEGER,
  name TEXT NOT NULL,
  description TEXT,
  tech TEXT,
  status TEXT,
  config TEXT
);

CREATE TABLE IF NOT EXISTS assembly_message (
  id TEXT PRIMARY KEY,
  role TEXT NOT NULL,
  content TEXT NOT NULL,
  files TEXT,
  session_id TEXT,
  created_at TEXT
);

CREATE TABLE IF NOT EXISTS activity (
  id TEXT PRIMARY KEY,
  kind TEXT,
  title TEXT NOT NULL,
  description TEXT,
  at TEXT
);

CREATE TABLE IF NOT EXISTS notification (
  id TEXT PRIMARY KEY,
  kind TEXT,
  title TEXT NOT NULL,
  body TEXT,
  path TEXT,
  read INTEGER DEFAULT 0,
  at TEXT
);

CREATE TABLE IF NOT EXISTS audit_log (
  id TEXT PRIMARY KEY,
  actor TEXT,
  action TEXT NOT NULL,
  target TEXT,
  detail TEXT,
  at TEXT
);

CREATE TABLE IF NOT EXISTS user_account (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  title TEXT,
  avatar TEXT,
  roles TEXT,
  permissions TEXT
);

CREATE TABLE IF NOT EXISTS metric (
  key TEXT PRIMARY KEY,
  label TEXT,
  value TEXT,
  unit TEXT,
  note TEXT
);

-- 术语与语义资产（FR-1.3）
CREATE TABLE IF NOT EXISTS term_def (
  id TEXT PRIMARY KEY,
  space_id TEXT NOT NULL,
  api_name TEXT NOT NULL,
  display_name TEXT NOT NULL,
  kind TEXT,
  aliases TEXT,
  description TEXT,
  reference_values TEXT,
  status TEXT,
  source TEXT,
  UNIQUE(space_id, api_name)
);

-- 对象集保存复用（FR-4.1）
CREATE TABLE IF NOT EXISTS object_set (
  id TEXT PRIMARY KEY,
  space_id TEXT NOT NULL,
  object_type_id TEXT NOT NULL,
  name TEXT NOT NULL,
  filters TEXT,
  columns TEXT,
  created_by TEXT,
  created_at TEXT
);

-- 实体对齐（FR-3.5）
CREATE TABLE IF NOT EXISTS entity_alignment (
  id TEXT PRIMARY KEY,
  space_id TEXT NOT NULL,
  object_type_id TEXT NOT NULL,
  canonical_pk TEXT NOT NULL,
  member_source TEXT,
  member_pk TEXT NOT NULL,
  score REAL,
  method TEXT,
  status TEXT,
  created_at TEXT
);

-- 冲突事实（FR-3.6）
CREATE TABLE IF NOT EXISTS conflict_record (
  id TEXT PRIMARY KEY,
  space_id TEXT,
  object_type_id TEXT,
  pk_value TEXT,
  prop TEXT,
  values_text TEXT,
  winner TEXT,
  status TEXT,
  created_at TEXT
);

CREATE TABLE IF NOT EXISTS source_priority (
  space_id TEXT,
  object_type_id TEXT,
  prop TEXT,
  source_id TEXT,
  priority INTEGER,
  PRIMARY KEY (space_id, object_type_id, prop, source_id)
);

-- 长任务与检查点（FR-7.5）
CREATE TABLE IF NOT EXISTS job (
  id TEXT PRIMARY KEY,
  space_id TEXT,
  kind TEXT NOT NULL,
  status TEXT NOT NULL,
  stage TEXT,
  progress REAL DEFAULT 0,
  checkpoint TEXT,
  payload TEXT,
  result TEXT,
  error TEXT,
  created_at TEXT,
  updated_at TEXT
);

-- 领域事件与 Webhook（10.4）
CREATE TABLE IF NOT EXISTS event (
  id TEXT PRIMARY KEY,
  space_id TEXT,
  kind TEXT NOT NULL,
  target TEXT,
  payload TEXT,
  created_at TEXT
);

CREATE TABLE IF NOT EXISTS webhook (
  id TEXT PRIMARY KEY,
  space_id TEXT,
  url TEXT NOT NULL,
  event_kinds TEXT,
  secret TEXT,
  active INTEGER DEFAULT 1,
  created_at TEXT
);

-- 本体发布为 Skills（FR-6.4）
CREATE TABLE IF NOT EXISTS skill (
  id TEXT PRIMARY KEY,
  space_id TEXT NOT NULL,
  object_type_id TEXT,
  api_name TEXT NOT NULL,
  display_name TEXT,
  operations TEXT,
  contract TEXT,
  status TEXT,
  created_at TEXT,
  UNIQUE(space_id, api_name)
);

-- 指标模型（FR-5.2）
CREATE TABLE IF NOT EXISTS metric_def (
  id TEXT PRIMARY KEY,
  space_id TEXT NOT NULL,
  api_name TEXT NOT NULL,
  display_name TEXT NOT NULL,
  definition TEXT,
  sql_text TEXT,
  unit TEXT,
  status TEXT,
  created_at TEXT,
  UNIQUE(space_id, api_name)
);

-- 函数执行记录（FR-5.1）
CREATE TABLE IF NOT EXISTS function_run (
  id TEXT PRIMARY KEY,
  space_id TEXT,
  function_id TEXT,
  inputs TEXT,
  output TEXT,
  status TEXT,
  duration_ms INTEGER,
  error TEXT,
  created_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_property_object ON property_def(object_type_id);
CREATE INDEX IF NOT EXISTS idx_link_space ON link_type(space_id);
CREATE INDEX IF NOT EXISTS idx_fact_subject ON fact(subject_id);
CREATE INDEX IF NOT EXISTS idx_fact_predicate ON fact(predicate_id);
CREATE INDEX IF NOT EXISTS idx_instance_type ON object_instance(object_type_id);
CREATE INDEX IF NOT EXISTS idx_instance_pk ON object_instance(object_type_id, pk_value);
CREATE INDEX IF NOT EXISTS idx_exec_op ON execution_record(operation_id);
CREATE INDEX IF NOT EXISTS idx_job_status ON job(status, kind);
CREATE INDEX IF NOT EXISTS idx_event_kind ON event(kind, created_at);
CREATE INDEX IF NOT EXISTS idx_align_type ON entity_alignment(object_type_id, canonical_pk);
"""


def now() -> str:
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")


COLUMN_ADDITIONS = {
    "zone_item": {"approved_by": "TEXT", "approved_at": "TEXT", "sign_note": "TEXT"},
    "object_type": {"parent_type_id": "TEXT", "aliases": "TEXT"},
    "property_def": {"sensitive": "INTEGER DEFAULT 0", "description_long": "TEXT"},
    "function_def": {"code": "TEXT", "entrypoint": "TEXT"},
    "knowledge_doc": {"raw_text": "TEXT", "mime": "TEXT", "size": "INTEGER", "content_hash": "TEXT"},
    "source_ref": {"embedding": "TEXT", "embedding_source": "TEXT", "embedding_dim": "INTEGER"},
    "ontology_version": {"agent_regression": "TEXT"},
    "action_type": {"approval_mode": "TEXT DEFAULT 'request'"},
    "user_account": {"attributes": "TEXT"},
    "term_def": {"source": "TEXT"},
}


def _migrate(conn: sqlite3.Connection) -> None:
    """为既有 SQLite 库补齐新增列（幂等）。"""
    for table, additions in COLUMN_ADDITIONS.items():
        existing = {item[1] for item in conn.execute("PRAGMA table_info(%s)" % table).fetchall()}
        if not existing:
            continue
        for column, ddl in additions.items():
            if column not in existing:
                conn.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, column, ddl))


def get_conn() -> sqlite3.Connection:
    global _conn
    with _lock:
        if _conn is None:
            os.makedirs(DATA_DIR, exist_ok=True)
            _conn = sqlite3.connect(DB_PATH, check_same_thread=False)
            _conn.row_factory = sqlite3.Row
            _conn.execute("PRAGMA journal_mode=WAL")
            _conn.executescript(SCHEMA)
            _migrate(_conn)
            _conn.commit()
        return _conn


def rows(sql: str, params: Iterable[Any] = ()) -> List[Dict[str, Any]]:
    with _lock:
        cur = get_conn().execute(sql, tuple(params))
        return [dict(r) for r in cur.fetchall()]


def row(sql: str, params: Iterable[Any] = ()) -> Optional[Dict[str, Any]]:
    result = rows(sql, params)
    return result[0] if result else None


def scalar(sql: str, params: Iterable[Any] = ()) -> Any:
    with _lock:
        cur = get_conn().execute(sql, tuple(params))
        value = cur.fetchone()
        return value[0] if value else None


def execute(sql: str, params: Iterable[Any] = ()) -> None:
    with _lock:
        conn = get_conn()
        conn.execute(sql, tuple(params))
        conn.commit()


def executemany(sql: str, seq: Iterable[Iterable[Any]]) -> None:
    with _lock:
        conn = get_conn()
        conn.executemany(sql, [tuple(p) for p in seq])
        conn.commit()


def insert(table: str, data: Optional[Dict[str, Any]] = None, **kwargs: Any) -> None:
    """支持 insert(table, {...}) 与 insert(table, id=..., ...) 两种写法。"""
    merged: Dict[str, Any] = dict(data or {})
    merged.update(kwargs)
    if not merged:
        raise ValueError("insert 需要至少一个字段")
    cols = list(merged.keys())
    placeholders = ",".join("?" for _ in cols)
    execute(
        "INSERT INTO {t} ({c}) VALUES ({p})".format(t=table, c=",".join(cols), p=placeholders),
        [merged[c] for c in cols],
    )


def update(table: str, key_field: str, key_value: Any, data: Dict[str, Any]) -> None:
    if not data:
        return
    sets = ",".join("{k}=?".format(k=k) for k in data.keys())
    execute(
        "UPDATE {t} SET {s} WHERE {k}=?".format(t=table, s=sets, k=key_field),
        list(data.values()) + [key_value],
    )


def delete(table: str, key_field: str, key_value: Any) -> None:
    execute("DELETE FROM {t} WHERE {k}=?".format(t=table, k=key_field), [key_value])


def jloads(value: Any, default: Any) -> Any:
    if not value:
        return default
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


def jdumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=False)


def counts(table: str, where: str = "", params: Tuple[Any, ...] = ()) -> int:
    sql = "SELECT COUNT(*) FROM {t}".format(t=table)
    if where:
        sql += " WHERE " + where
    return int(scalar(sql, params) or 0)
