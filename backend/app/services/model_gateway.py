"""模型网关（6.6）：统一登记大模型（chat）与向量模型（embedding）、连接探测、真实调用。

两类部署形态均按 OpenAI 兼容协议对接：
- local：企业内网自建推理服务（vLLM / Ollama / Xinference 等），不出口外网；
- api：现有大模型厂商接口（OpenAI / DeepSeek / 通义 等），复用其已发布 API。

聊天走 /chat/completions，向量走 /embeddings；配置存于本地 data/model_gateway.json，
未配置或调用失败时明确报错，不做伪造生成。
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from .. import db
from ..auth import audit
from ..core import ApiError

CONFIG_PATH = os.path.join(db.DATA_DIR, "model_gateway.json")
KINDS = ("chat", "embedding")
PROVIDERS = ("local", "api")
EMBEDDING_BATCH = 64


def _default_config() -> Dict[str, Any]:
    return {"enabled": False, "models": [], "defaultModel": None, "defaultEmbedding": None,
            "embeddingSource": "local"}


def _is_private_host(host: str) -> bool:
    if host in ("localhost", "127.0.0.1", "0.0.0.0", "::1"):
        return True
    if host.endswith((".local", ".internal", ".lan")):
        return True
    parts = host.split(".")
    if len(parts) == 4 and all(part.isdigit() for part in parts):
        first, second = int(parts[0]), int(parts[1])
        return first == 10 or (first == 192 and second == 168) or (first == 172 and 16 <= second <= 31)
    return False


def _guess_provider(base_url: str) -> str:
    host = (base_url or "").split("//")[-1].split("/")[0].split(":")[0].lower()
    return "local" if _is_private_host(host) else "api"


def _normalize_item(item: Dict[str, Any], index: int) -> Dict[str, Any]:
    base_url = str(item.get("baseUrl") or "").strip().rstrip("/")
    kind = str(item.get("kind") or "chat").strip().lower()
    provider = str(item.get("provider") or "").strip().lower()
    return {
        "name": str(item.get("name") or "").strip() or "model-%d" % (index + 1),
        "kind": kind if kind in KINDS else "chat",
        "provider": provider if provider in PROVIDERS else _guess_provider(base_url),
        "baseUrl": base_url,
        "model": str(item.get("model") or "").strip(),
        "apiKey": str(item.get("apiKey") or ""),
        "timeoutSeconds": int(item.get("timeoutSeconds") or 30),
        "fallback": bool(item.get("fallback")),
    }


def _load() -> Dict[str, Any]:
    config = _default_config()
    if not os.path.isfile(CONFIG_PATH):
        return config
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as handle:
            raw = json.load(handle)
    except (OSError, ValueError):
        return config
    if not isinstance(raw, dict):
        return config
    models = [_normalize_item(item, index)
              for index, item in enumerate(raw.get("models") or []) if isinstance(item, dict)]
    config.update(raw)
    config["models"] = models
    config["enabled"] = bool(raw.get("enabled", bool(models)))
    config["defaultModel"] = _pick_name(models, "chat", raw.get("defaultModel"))
    config["defaultEmbedding"] = _pick_name(models, "embedding", raw.get("defaultEmbedding"))
    source = str(raw.get("embeddingSource") or "local").strip().lower()
    config["embeddingSource"] = source if source in ("local", "gateway") else "local"
    return config


def _pick_name(models: List[Dict[str, Any]], kind: str, name: Optional[str]) -> Optional[str]:
    names = [m["name"] for m in models if m["kind"] == kind]
    if name and name in names:
        return name
    return names[0] if names else None


def _save(config: Dict[str, Any]) -> None:
    os.makedirs(db.DATA_DIR, exist_ok=True)
    with open(CONFIG_PATH, "w", encoding="utf-8") as handle:
        json.dump(config, handle, ensure_ascii=False, indent=2)


def _public(model: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "name": model.get("name"),
        "kind": model.get("kind", "chat"),
        "provider": model.get("provider", "local"),
        "baseUrl": model.get("baseUrl"),
        "model": model.get("model"),
        "apiKeyConfigured": bool(model.get("apiKey")),
        "timeoutSeconds": model.get("timeoutSeconds", 30),
        "fallback": bool(model.get("fallback")),
    }


def get_config() -> Dict[str, Any]:
    config = _load()
    models = config.get("models") or []
    return {
        "enabled": bool(config.get("enabled")),
        "defaultModel": config.get("defaultModel"),
        "defaultEmbedding": config.get("defaultEmbedding"),
        "embeddingSource": config.get("embeddingSource", "local"),
        "models": [_public(m) for m in models],
        "chatModels": [m["name"] for m in models if m["kind"] == "chat"],
        "embeddingModels": [m["name"] for m in models if m["kind"] == "embedding"],
        "counts": {"chat": sum(1 for m in models if m["kind"] == "chat"),
                   "embedding": sum(1 for m in models if m["kind"] == "embedding")},
        "path": os.path.relpath(CONFIG_PATH, db.DATA_DIR),
        "note": "全部配置本地保存；chat 与 embedding 均支持内网自建服务（local）与厂商 API（api），"
                "按 OpenAI 兼容协议调用，平台不代持外网访问。",
    }


def save_config(payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    existing = {m["name"]: m for m in _load().get("models") or []}
    models: List[Dict[str, Any]] = []
    seen = set()
    for index, item in enumerate(payload.get("models") or []):
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip() or "model-%d" % (index + 1)
        if name in seen:
            raise ApiError("模型名称重复：%s" % name, 422, 422)
        seen.add(name)
        base_url = str(item.get("baseUrl") or "").strip().rstrip("/")
        if not base_url.startswith(("http://", "https://")):
            raise ApiError("模型地址必须是 http/https：%s" % name, 422, 422)
        kind = str(item.get("kind") or "chat").strip().lower()
        if kind not in KINDS:
            raise ApiError("模型类型仅支持 chat（大模型）/ embedding（向量模型）：%s" % name, 422, 422)
        provider = str(item.get("provider") or "").strip().lower()
        if provider and provider not in PROVIDERS:
            raise ApiError("部署形态仅支持 local（本地）/ api（现有 API）：%s" % name, 422, 422)
        model_name = str(item.get("model") or "").strip()
        if not model_name:
            raise ApiError("模型名必填（如 qwen2.5 / text-embedding-3-small）：%s" % name, 422, 422)
        api_key = item.get("apiKey")
        if api_key is None:
            api_key = existing.get(name, {}).get("apiKey", "")
        models.append({
            "name": name,
            "kind": kind,
            "provider": provider or _guess_provider(base_url),
            "baseUrl": base_url,
            "model": model_name,
            "apiKey": str(api_key or ""),
            "timeoutSeconds": max(5, int(item.get("timeoutSeconds") or 30)),
            "fallback": bool(item.get("fallback")),
        })

    default_chat = _resolve_default(models, "chat", payload.get("defaultModel"), "默认大模型")
    default_embedding = _resolve_default(models, "embedding", payload.get("defaultEmbedding"),
                                          "默认向量模型")
    source = str(payload.get("embeddingSource") or "local").strip().lower()
    if source not in ("local", "gateway"):
        raise ApiError("知识库向量来源仅支持 local（本地确定性向量）/ gateway（网关 embedding）", 422, 422)
    if source == "gateway" and not default_embedding:
        raise ApiError("选择网关 embedding 作为知识库向量来源前，请先登记并选定默认向量模型", 422, 422)
    enabled = bool(payload.get("enabled", bool(models))) and bool(models)
    _save({"enabled": enabled, "models": models, "defaultModel": default_chat,
           "defaultEmbedding": default_embedding, "embeddingSource": source})
    audit(actor, "save_model_gateway", "gateway",
          "登记 %d 个模型（chat %d / embedding %d），默认 %s / %s"
          % (len(models), sum(1 for m in models if m["kind"] == "chat"),
             sum(1 for m in models if m["kind"] == "embedding"),
             default_chat or "-", default_embedding or "-"))
    return get_config()


def _resolve_default(models: List[Dict[str, Any]], kind: str, name: Optional[str],
                     label: str) -> Optional[str]:
    names = [m["name"] for m in models if m["kind"] == kind]
    if not names:
        return None
    if name and name not in names:
        raise ApiError("%s 必须指向已登记的 %s 模型" % (label, kind), 422, 422)
    return name or names[0]


def _headers(model: Dict[str, Any]) -> Dict[str, str]:
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if model.get("apiKey"):
        headers["Authorization"] = "Bearer %s" % model["apiKey"]
    return headers


def _request_json(model: Dict[str, Any], path: str, body: Optional[Dict[str, Any]] = None,
                  timeout: Optional[int] = None) -> Any:
    url = model["baseUrl"] + path
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(url, data=data, headers=_headers(model),
                                     method="POST" if data is not None else "GET")
    with urllib.request.urlopen(request, timeout=int(timeout or model.get("timeoutSeconds") or 30)) as res:
        return json.loads(res.read().decode("utf-8", "replace")), res.status


def _probe_one(model: Dict[str, Any]) -> Dict[str, Any]:
    started = time.perf_counter()
    base = {"name": model["name"], "kind": model.get("kind", "chat"),
            "provider": model.get("provider", "local")}
    try:
        if model.get("kind") == "embedding":
            payload, status = _request_json(
                model, "/embeddings",
                {"model": model.get("model") or model["name"], "input": ["ping"]},
                timeout=min(int(model.get("timeoutSeconds") or 30), 15))
            rows = payload.get("data") or []
            vector = (rows[0] or {}).get("embedding") if rows else None
            if not vector:
                raise ValueError("响应缺少 embedding 字段")
            return dict(base, status="connected", httpStatus=status,
                        latencyMs=round((time.perf_counter() - started) * 1000, 1),
                        dimensions=len(vector))
        payload, status = _request_json(model, "/models",
                                        timeout=min(int(model.get("timeoutSeconds") or 30), 10))
        return dict(base, status="connected", httpStatus=status,
                    latencyMs=round((time.perf_counter() - started) * 1000, 1),
                    sample=json.dumps(payload, ensure_ascii=False)[:200])
    except urllib.error.HTTPError as exc:
        return dict(base, status="failed", httpStatus=exc.code,
                    error="HTTP %s" % exc.code,
                    latencyMs=round((time.perf_counter() - started) * 1000, 1))
    except Exception as exc:
        return dict(base, status="unavailable",
                    error=str(exc) or exc.__class__.__name__,
                    latencyMs=round((time.perf_counter() - started) * 1000, 1))


def probe() -> Dict[str, Any]:
    config = _load()
    models = config.get("models") or []
    if not models:
        return {"enabled": False, "status": "unconfigured", "items": [],
                "counts": {"chat": 0, "embedding": 0},
                "note": "尚未配置模型网关；本地推理节点或厂商 API 需登记后才能调用"}
    return {"enabled": bool(config.get("enabled")), "status": "checked",
            "items": [_probe_one(m) for m in models],
            "counts": {"chat": sum(1 for m in models if m["kind"] == "chat"),
                       "embedding": sum(1 for m in models if m["kind"] == "embedding")},
            "note": "chat 探测 /models；embedding 通过一次真实 /embeddings 调用校验维度。"}


def _ordered(config: Dict[str, Any], kind: str) -> List[Dict[str, Any]]:
    models = [m for m in config.get("models") or [] if m.get("kind") == kind]
    default = config.get("defaultEmbedding") if kind == "embedding" else config.get("defaultModel")
    head = [m for m in models if m["name"] == default]
    rest = [m for m in models if m["name"] != default]
    return head + rest


def complete(messages: List[Dict[str, str]], model_name: Optional[str] = None,
             actor: str = "本") -> Dict[str, Any]:
    """真实调用 OpenAI 兼容 /chat/completions；失败按候选顺序切换，全失败则如实报错。"""
    config = _load()
    chat_models = [m for m in config.get("models") or [] if m.get("kind") == "chat"]
    if not config.get("enabled") or not chat_models:
        raise ApiError("模型网关未配置或未启用 chat 模型，无法生成；请先登记内网模型或厂商 API",
                       409, 409)
    candidates = [m for m in _ordered(config, "chat") if not model_name or m["name"] == model_name]
    if not candidates:
        raise ApiError("未找到大模型：%s" % model_name, 404, 404)
    errors = []
    for model in candidates:
        started = time.perf_counter()
        try:
            payload, _ = _request_json(
                model, "/chat/completions",
                {"model": model.get("model") or model["name"], "messages": messages,
                 "temperature": 0.1})
            text = ((payload.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            audit(actor, "model_complete", model["name"], "生成 %d 字" % len(text))
            return {"model": model["name"], "kind": "chat", "provider": model.get("provider"),
                    "text": text, "durationMs": round((time.perf_counter() - started) * 1000, 1)}
        except Exception as exc:
            errors.append({"model": model["name"], "error": str(exc) or exc.__class__.__name__})
    raise ApiError("模型网关全部候选调用失败：%s" % json.dumps(errors, ensure_ascii=False), 502, 502)


def embed_texts(texts: List[str], model_name: Optional[str] = None,
                actor: str = "本") -> Dict[str, Any]:
    """真实调用 OpenAI 兼容 /embeddings，支持字符串或数组，按批切分。"""
    batch = [str(text) for text in (texts or []) if str(text).strip()]
    if not batch:
        raise ApiError("embedding 输入不能为空", 422, 422)
    config = _load()
    embedding_models = [m for m in config.get("models") or [] if m.get("kind") == "embedding"]
    if not config.get("enabled") or not embedding_models:
        raise ApiError("模型网关未配置或未启用 embedding 模型；请先登记本地向量服务或厂商 API",
                       409, 409)
    candidates = [m for m in _ordered(config, "embedding")
                  if not model_name or m["name"] == model_name]
    if not candidates:
        raise ApiError("未找到 embedding 模型：%s" % model_name, 404, 404)
    errors = []
    for model in candidates:
        started = time.perf_counter()
        try:
            vectors: List[List[float]] = []
            for start in range(0, len(batch), EMBEDDING_BATCH):
                part = batch[start:start + EMBEDDING_BATCH]
                payload, _ = _request_json(
                    model, "/embeddings",
                    {"model": model.get("model") or model["name"], "input": part})
                rows = sorted(payload.get("data") or [], key=lambda row: int(row.get("index", 0)))
                vectors.extend([list(row.get("embedding") or []) for row in rows])
            if len(vectors) != len(batch):
                raise ValueError("返回向量数量 %d 与输入 %d 不一致" % (len(vectors), len(batch)))
            if not vectors[0]:
                raise ValueError("返回向量为空")
            dimensions = len(vectors[0])
            audit(actor, "model_embedding", model["name"],
                  "%d 条文本，%d 维" % (len(vectors), dimensions))
            return {"model": model["name"], "kind": "embedding",
                    "provider": model.get("provider"), "count": len(vectors),
                    "dimensions": dimensions, "vectors": vectors,
                    "durationMs": round((time.perf_counter() - started) * 1000, 1)}
        except Exception as exc:
            errors.append({"model": model["name"], "error": str(exc) or exc.__class__.__name__})
    raise ApiError("embedding 全部候选调用失败：%s" % json.dumps(errors, ensure_ascii=False), 502, 502)
