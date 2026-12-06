"""真实数据源连接器：database / file / rest 三类，全部执行真实 IO。

约定：
- 不缓存业务数据到接口层，只按请求真实读取；文件解析结果按 (路径, mtime) 做短期内存缓存。
- 任何连接失败都抛出带真实错误信息的 ApiError，绝不返回伪造的表结构或延迟。
"""
from __future__ import annotations

import csv
import json
import os
import sqlite3
import threading
import time
import urllib.parse
import urllib.request
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .core import ApiError

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPLOAD_DIR = os.path.join(BASE_DIR, "data", "uploads")
SAMPLE_DIR = os.path.join(BASE_DIR, "samples")

MAX_FILE_BYTES = 32 * 1024 * 1024
MAX_ROWS = 200000
HTTP_TIMEOUT = 15

_lock = threading.RLock()
_file_cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_engine_cache: Dict[str, Any] = {}

SUPPORTED_FILE_SUFFIXES = (".csv", ".tsv", ".xlsx", ".xlsm")


# ---------------------------------------------------------------- 工具
def resolve_path(raw: str) -> str:
    """把配置里的相对路径解析为绝对路径（相对 backend 根目录）。"""
    if not raw:
        return ""
    path = raw if os.path.isabs(raw) else os.path.join(BASE_DIR, raw)
    return os.path.normpath(path)


def infer_value(value: Any) -> str:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "decimal"
    if isinstance(value, (dict, list)):
        return "json"
    text = "" if value is None else str(value)
    if not text:
        return "string"
    probe = text.strip()
    try:
        int(probe)
        return "int"
    except ValueError:
        pass
    try:
        float(probe)
        return "decimal"
    except ValueError:
        pass
    if len(probe) in (10, 19) and probe[4] == "-" and probe[7] == "-":
        return "date"
    return "string"


def infer_columns(rows: List[Dict[str, Any]], sample: int = 50) -> List[Dict[str, Any]]:
    if not rows:
        return []
    columns: List[Dict[str, Any]] = []
    for name in rows[0].keys():
        types = {infer_value(row.get(name)) for row in rows[:sample]}
        types.discard("string")
        base = types.pop() if len(types) == 1 else "string"
        nullable = any(row.get(name) in (None, "") for row in rows[:sample])
        columns.append({"name": str(name), "type": base, "nullable": nullable})
    return columns


def _config(source: Dict[str, Any]) -> Dict[str, Any]:
    config = source.get("config")
    if isinstance(config, str):
        try:
            config = json.loads(config)
        except ValueError:
            config = {}
    return config if isinstance(config, dict) else {}


# ---------------------------------------------------------------- database
def _engine(source: Dict[str, Any]):
    config = _config(source)
    url = config.get("url")
    if not url:
        dialect = (config.get("dialect") or source.get("dialect") or "sqlite").lower()
        if dialect.startswith("sqlite"):
            path = resolve_path(config.get("path") or config.get("database") or "")
            if not path:
                raise ApiError("SQLite 数据源缺少 config.path", 422, 422)
            url = "sqlite:///" + path.replace("\\", "/")
        elif dialect.startswith("postgres"):
            url = "postgresql+psycopg2://{u}:{p}@{h}:{port}/{db}".format(
                u=urllib.parse.quote(str(config.get("user", "")), safe=""),
                p=urllib.parse.quote(str(config.get("password", "")), safe=""),
                h=config.get("host", "127.0.0.1"),
                port=config.get("port", 5432),
                db=config.get("database", ""),
            )
        elif dialect.startswith(("mysql", "mariadb")):
            url = "mysql+pymysql://{u}:{p}@{h}:{port}/{db}".format(
                u=urllib.parse.quote(str(config.get("user", "")), safe=""),
                p=urllib.parse.quote(str(config.get("password", "")), safe=""),
                h=config.get("host", "127.0.0.1"),
                port=config.get("port", 3306),
                db=config.get("database", ""),
            )
        else:
            raise ApiError("不支持的数据库方言：%s" % dialect, 422, 422)
    key = "%s|%s" % (source.get("id"), url)
    with _lock:
        engine = _engine_cache.get(key)
        if engine is not None:
            return engine
    try:
        from sqlalchemy import create_engine
    except ImportError as exc:  # pragma: no cover
        raise ApiError("缺少依赖 SQLAlchemy，请先安装：pip install SQLAlchemy", 500, 500) from exc
    try:
        engine = create_engine(url, pool_pre_ping=True, future=True)
    except ModuleNotFoundError as exc:
        driver = "psycopg2-binary" if url.startswith("postgresql") else "pymysql"
        raise ApiError("缺少数据库驱动 %s，请先安装：pip install %s" % (driver, driver), 500, 500) from exc
    with _lock:
        _engine_cache[key] = engine
    return engine


def _schema(source: Dict[str, Any]) -> Optional[str]:
    return _config(source).get("schema") or None


def dispose_source(source_id: str) -> None:
    """释放该数据源的连接池，避免文件被持续锁定。"""
    with _lock:
        for key in [k for k in _engine_cache if k.startswith(source_id + "|")]:
            try:
                _engine_cache.pop(key).dispose()
            except Exception:
                pass
        for key in [k for k in _file_cache if k.startswith(source_id)]:
            _file_cache.pop(key, None)


def _database_tables(source: Dict[str, Any]) -> List[Dict[str, Any]]:
    from sqlalchemy import inspect
    engine = _engine(source)
    inspector = inspect(engine)
    schema = _schema(source)
    tables: List[Dict[str, Any]] = []
    for name in inspector.get_table_names(schema=schema):
        fields = []
        for column in inspector.get_columns(name, schema=schema):
            fields.append({
                "name": column["name"],
                "type": str(column["type"]),
                "nullable": bool(column.get("nullable", True)),
            })
        fk_by_field: Dict[str, str] = {}
        try:
            for fk in inspector.get_foreign_keys(name, schema=schema):
                target = "%s.%s" % (fk.get("referred_table"), (fk.get("referred_columns") or [""])[0])
                for local in fk.get("constrained_columns") or []:
                    fk_by_field[local] = target
        except Exception:  # 某些方言不支持外键内省
            fk_by_field = {}
        for field in fields:
            if field["name"] in fk_by_field:
                field["fk"] = fk_by_field[field["name"]]
        tables.append({"name": name, "fields": fields})
    return tables


def _database_rows(source: Dict[str, Any], table: str, limit: int, offset: int) -> Tuple[List[str], List[Dict[str, Any]]]:
    from sqlalchemy import text
    known = {item["name"] for item in _database_tables(source)}
    if table not in known:
        raise ApiError("源表不存在：%s" % table, 404, 404)
    engine = _engine(source)
    safe = '"%s"' % table.replace('"', '""')
    sql = "SELECT * FROM %s" % safe
    params: Dict[str, Any] = {}
    if limit is not None:
        sql += " LIMIT :limit OFFSET :offset"
        params = {"limit": int(limit), "offset": int(offset or 0)}
    elif offset:
        dialect = engine.dialect.name
        sql += " LIMIT 1000000 OFFSET :offset" if dialect != "mssql" else " OFFSET :offset ROWS"
        params = {"offset": int(offset)}
    with engine.connect() as conn:
        result = conn.execute(text(sql), params)
        columns = list(result.keys())
        rows = [{col: row._mapping[col] for col in columns} for row in result.fetchall()]
    return columns, rows


# ---------------------------------------------------------------- file
def _parse_file(path: str) -> Dict[str, Any]:
    """解析 csv/tsv/xlsx 为 {table: {columns, rows}}，按 mtime 缓存。"""
    if not os.path.isfile(path):
        raise ApiError("文件不存在：%s" % path, 404, 404)
    stat = os.stat(path)
    key = path
    with _lock:
        cached = _file_cache.get(key)
        if cached and cached[0] == stat.st_mtime:
            return cached[1]
    suffix = os.path.splitext(path)[1].lower()
    if suffix not in SUPPORTED_FILE_SUFFIXES:
        raise ApiError("不支持的文件类型：%s（支持 csv/tsv/xlsx）" % (suffix or "未知"), 422, 422)
    if stat.st_size > MAX_FILE_BYTES:
        raise ApiError("文件超过 %d MB 上限" % (MAX_FILE_BYTES // 1024 // 1024), 422, 422)
    table_name = os.path.splitext(os.path.basename(path))[0]
    if suffix in (".csv", ".tsv"):
        delimiter = "\t" if suffix == ".tsv" else ","
        with open(path, "r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle, delimiter=delimiter)
            rows = [{k: v for k, v in row.items() if k is not None} for row in reader]
    else:
        try:
            from openpyxl import load_workbook
        except ImportError as exc:  # pragma: no cover
            raise ApiError("缺少依赖 openpyxl，无法解析 Excel：pip install openpyxl", 500, 500) from exc
        workbook = load_workbook(path, read_only=True, data_only=True)
        rows = []
        try:
            for sheet in workbook.worksheets:
                iterator = sheet.iter_rows(values_only=True)
                header = next(iterator, None)
                if not header:
                    continue
                names = [str(cell) if cell is not None else "col_%d" % index for index, cell in enumerate(header)]
                rows = [{names[i]: (values[i] if i < len(values) else None) for i in range(len(names))}
                        for values in iterator]
                table_name = sheet.title
                break
        finally:
            workbook.close()
    if len(rows) > MAX_ROWS:
        rows = rows[:MAX_ROWS]
    payload = {"table": table_name, "columns": infer_columns(rows), "rows": rows}
    with _lock:
        _file_cache[key] = (stat.st_mtime, payload)
    return payload


def _file_table(source: Dict[str, Any]) -> str:
    config = _config(source)
    path = resolve_path(config.get("path") or config.get("filename") or "")
    parsed = _parse_file(path)
    return config.get("sheet") or parsed["table"]


# ---------------------------------------------------------------- rest
def _http_get(source: Dict[str, Any]) -> Any:
    config = _config(source)
    url = config.get("url") or config.get("baseUrl") or ""
    if not url:
        raise ApiError("REST 数据源缺少 config.url", 422, 422)
    headers = {"Accept": "application/json"}
    if config.get("token"):
        headers["Authorization"] = "Bearer %s" % config["token"]
    headers.update({str(k): str(v) for k, v in (config.get("headers") or {}).items()})
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as response:
            body = response.read()
            status = response.status
    except Exception as exc:
        raise ApiError("请求失败：%s" % exc, 502, 502) from exc
    if status >= 400:
        raise ApiError("远端返回 HTTP %s" % status, 502, 502)
    try:
        return json.loads(body.decode("utf-8", "replace"))
    except ValueError as exc:
        raise ApiError("远端返回的不是合法 JSON：%s" % exc, 502, 502) from exc


def _dig(payload: Any, path: str) -> Any:
    node = payload
    for part in [p for p in (path or "").split(".") if p]:
        if isinstance(node, dict) and part in node:
            node = node[part]
        else:
            return None
    return node


def _rest_rows(source: Dict[str, Any]) -> Tuple[List[str], List[Dict[str, Any]]]:
    config = _config(source)
    payload = _http_get(source)
    data = _dig(payload, config.get("dataPath", "")) if config.get("dataPath") else payload
    if isinstance(data, dict):
        data = data.get("items") or data.get("rows") or [data]
    if not isinstance(data, list):
        raise ApiError("REST 数据集不是数组，请用 config.dataPath 指定数组字段", 422, 422)
    rows = [item for item in data if isinstance(item, dict)]
    if len(rows) > MAX_ROWS:
        rows = rows[:MAX_ROWS]
    return list(rows[0].keys()) if rows else [], rows


def _rest_table(source: Dict[str, Any]) -> str:
    config = _config(source)
    if config.get("table"):
        return str(config["table"])
    path = urllib.parse.urlparse(config.get("url") or config.get("baseUrl") or "").path.strip("/")
    return path.split("/")[-1] or "rest_dataset"


# ---------------------------------------------------------------- 统一入口
def tables(source: Dict[str, Any]) -> List[Dict[str, Any]]:
    kind = source.get("kind")
    if kind == "database":
        return _database_tables(source)
    if kind == "file":
        path = resolve_path(_config(source).get("path") or _config(source).get("filename") or "")
        parsed = _parse_file(path)
        return [{"name": parsed["table"], "fields": parsed["columns"]}]
    if kind == "rest":
        _, rows = _rest_rows(source)
        return [{"name": _rest_table(source), "fields": infer_columns(rows)}]
    raise ApiError("暂不支持的数据源类型：%s（支持 database / file / rest）" % kind, 422, 422)


def read_rows(source: Dict[str, Any], table: str, limit: Optional[int] = None,
              offset: int = 0) -> Tuple[List[str], List[Dict[str, Any]]]:
    kind = source.get("kind")
    if kind == "database":
        return _database_rows(source, table, limit, offset)
    if kind == "file":
        config = _config(source)
        parsed = _parse_file(resolve_path(config.get("path") or config.get("filename") or ""))
        if config.get("sheet") and config["sheet"] != parsed["table"]:
            raise ApiError("文件工作簿中没有工作表：%s" % config["sheet"], 404, 404)
        columns = [item["name"] for item in parsed["columns"]]
        rows = parsed["rows"]
    elif kind == "rest":
        columns, rows = _rest_rows(source)
    else:
        raise ApiError("暂不支持的数据源类型：%s" % kind, 422, 422)
    sliced = rows[offset: offset + limit] if limit is not None else rows[offset:]
    return columns, sliced


def row_count(source: Dict[str, Any], table: str) -> int:
    kind = source.get("kind")
    if kind == "database":
        from sqlalchemy import text
        known = {item["name"] for item in _database_tables(source)}
        if table not in known:
            raise ApiError("源表不存在：%s" % table, 404, 404)
        engine = _engine(source)
        safe = '"%s"' % table.replace('"', '""')
        with engine.connect() as conn:
            return int(conn.execute(text("SELECT COUNT(*) FROM %s" % safe)).scalar() or 0)
    _, rows = read_rows(source, table, None, 0)
    return len(rows)


def test(source: Dict[str, Any]) -> Dict[str, Any]:
    """真实建连并做一次轻量探查，返回实测延迟与表清单。"""
    started = time.perf_counter()
    try:
        found = tables(source)
        elapsed = int(round((time.perf_counter() - started) * 1000))
        return {
            "sourceId": source.get("id"),
            "status": "connected" if source.get("kind") == "database" else "parsed",
            "latencyMs": elapsed,
            "readonly": bool(source.get("readonly", True)),
            "tables": [item["name"] for item in found],
            "message": "连接成功，实测 %d ms" % elapsed,
        }
    except ApiError as exc:
        elapsed = int(round((time.perf_counter() - started) * 1000))
        return {
            "sourceId": source.get("id"),
            "status": "failed",
            "latencyMs": elapsed,
            "readonly": bool(source.get("readonly", True)),
            "tables": [],
            "message": "连接失败：%s" % exc.message,
        }
