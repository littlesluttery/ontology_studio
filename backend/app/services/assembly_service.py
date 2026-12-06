"""应用装配中心：四层装配、对话式开发（会话隔离源码目录）、开发包导出。

代码生成不做假设：目标对象类型、属性、链接均从当前本体模型读取后渲染。
"""
from __future__ import annotations

import io
import json
import os
import uuid
import zipfile
from typing import Any, Dict, List, Optional

from .. import db
from ..auth import audit
from ..core import ApiError
from . import knowledge_service, model_service

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKSPACE_DIR = os.path.join(BASE_DIR, "data", "workspaces")

DEFAULT_SESSION = "session-001"

USE_OBJECT_SET = """import { useEffect, useState } from 'react';

/** 调用本体运行平面对象集接口（REST），不在前端硬编码业务语义。 */
export function useObjectSet(query: { objectType: string; filter?: unknown; properties?: string[] }) {
  const [objects, setObjects] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetch('/api/v1/objects/query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ objectTypeId: query.objectType, filters: query.filter, limit: 50 }),
      signal: controller.signal,
    })
      .then((res) => res.json())
      .then((payload) => setObjects(payload.data?.items ?? []))
      .catch((err) => { if (err.name !== 'AbortError') setError(err); })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, [JSON.stringify(query)]);

  return { objects, loading, error };
}
"""

VIEW_TEMPLATE = """import React from 'react';
import { useObjectSet } from '../hooks/useObjectSet';

/**
 * __LABEL__列表（对象类型 __API_NAME__，主键 __PK__）。
 * 由 Ontology Studio 依据当前本体模型生成，可独立运行。
 */
export default function __COMPONENT__() {
  const { objects, loading, error } = useObjectSet({
    objectType: '__TYPE_ID__',
    properties: [__FIELDS__],
  });

  if (loading) return <div className="empty">正在加载__LABEL__…</div>;
  if (error) return <div className="error">{error.message}</div>;
  if (!objects.length) return <div className="empty">暂无__LABEL__实例，请先运行映射构建。</div>;

  return (
    <section className="object-list">
      <h1>__LABEL__</h1>
      <table>
        <thead>
          <tr>
__HEAD_CELLS__
          </tr>
        </thead>
        <tbody>
          {objects.map((item) => (
            <tr key={String(item.__PK__)}>
__BODY_CELLS__
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
"""

PACKAGE_TEMPLATE = """{
  "name": "__NAME__",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": { "dev": "vite", "build": "vite build", "preview": "vite preview" },
  "dependencies": { "react": "^18.3.1", "react-dom": "^18.3.1" },
  "devDependencies": { "typescript": "^5.5.4", "vite": "^5.4.0", "@vitejs/plugin-react": "^4.3.1" }
}
"""

GUIDE = """# 开发指导书（导出包）

本开发包由 Ontology Studio 依据当前本体模型生成，为标准可运行源码。

## 目录
- `ontology/ontology.ttl`：OWL 2 DL 约束层导出
- `ontology/shacl.ttl`：SHACL 数据质量闸门
- `ontology/model.json`：内部模型（对象类型/属性/链接/操作/函数/CQ）
- `ui/tokens.css`：UI/UE 设计令牌
- `app/`：应用源码（React + TypeScript），会话独立目录
- `architecture/deploy.md`：技术架构与部署说明

## 本地运行
```bash
cd app && npm install && npm run dev
```

## 与平台的关系
- 数据查询通过 REST / MCP 契约调用运行平面，不直连生产库；
- 修改模型必须回到建模工作台，产物侧不反向写模型；
- 任何 Action 执行必须携带 `operation_id` 并幂等。
"""

DEPLOY = """# 技术架构与部署

- 前端：Vue 3 + Element Plus（平台）/ React + TypeScript（导出应用）
- 后端：FastAPI + Uvicorn（BFF，鉴权/聚合）
- 数据：SQLite（元数据与对象实例）/ PostgreSQL（生产可替换）
- 鉴权：RBAC + 字段级 ABAC，令牌来自企业 SSO
- 可观测：X-Trace-Id 贯穿请求；生产可接 OpenTelemetry
- 部署：内网单机即可运行，数据不出内网
"""


def _layer(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "seq": row["seq"],
        "name": row["name"],
        "description": row["description"],
        "tech": row["tech"],
        "status": row["status"],
        "config": db.jloads(row["config"], {}),
    }


def list_layers() -> Dict[str, Any]:
    layers = [_layer(r) for r in db.rows("SELECT * FROM assembly_layer ORDER BY seq")]
    return {
        "layers": layers,
        "allAssembled": all(l["status"] == "ready" for l in layers) if layers else False,
        "target": {
            "appName": _space_name(),
            "objectTypes": db.counts("object_type", "space_id=? AND status<>'candidate'", (model_service.SPACE_ID,)),
            "sessionId": DEFAULT_SESSION,
        },
    }


def _space_name() -> str:
    row = db.row("SELECT name FROM ontology_space WHERE id=?", (model_service.SPACE_ID,))
    return ("%s应用" % row["name"]) if row else "本体应用"


def toggle_layer(layer_id: str, payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    row = db.row("SELECT * FROM assembly_layer WHERE id=?", (layer_id,))
    if not row:
        raise ApiError("装配层不存在", 404, 404)
    status = payload.get("status") or ("ready" if row["status"] != "ready" else "pending")
    if status not in ("ready", "pending", "error"):
        raise ApiError("装配层状态仅支持 ready / pending / error", 422, 422)
    config = {**db.jloads(row["config"], {}), **payload.get("config", {})}
    db.update("assembly_layer", "id", layer_id, {"status": status, "config": db.jdumps(config),
                                                 "tech": payload.get("tech", row["tech"])})
    audit(actor, "toggle_assembly_layer", layer_id, status)
    return list_layers()


def list_messages() -> List[Dict[str, Any]]:
    items = []
    for row in db.rows("SELECT * FROM assembly_message ORDER BY created_at"):
        items.append({
            "id": row["id"], "role": row["role"], "content": row["content"],
            "files": db.jloads(row["files"], []), "sessionId": row["session_id"],
            "createdAt": row["created_at"],
        })
    return items


def _session_dir(session_id: str) -> str:
    safe = "".join(ch for ch in (session_id or "") if ch.isalnum() or ch in ("-", "_")) or DEFAULT_SESSION
    return os.path.join(WORKSPACE_DIR, safe)


def _target_type(prompt: str) -> Optional[Dict[str, Any]]:
    types = [t for t in model_service.list_object_types(model_service.SPACE_ID) if t["status"] != "candidate"]
    if not types:
        return None
    lowered = prompt.lower()
    for item in types:
        if item["displayName"] in prompt or item["apiName"].lower() in lowered:
            return item
    # 未指定目标时，选择实例最多、其次属性最多的类型，避免随机挑选
    return max(types, key=lambda item: (
        db.counts("object_instance", "object_type_id=?", (item["id"],)),
        item["propertyCount"],
    ))


def _render_files(object_type: Dict[str, Any]) -> Dict[str, str]:
    """按真实模型渲染视图 + 数据访问 hook + package.json。"""
    api_name = object_type["apiName"]
    label = object_type["displayName"]
    pk = next((p["apiName"] for p in object_type["properties"] if p["isPrimaryKey"]),
              (object_type["properties"][0]["apiName"] if object_type["properties"] else "id"))
    shown = [p for p in object_type["properties"] if not p["isPrimaryKey"]][:4]
    if not shown and object_type["properties"]:
        shown = object_type["properties"][:4]
    columns = [{"apiName": pk, "displayName": "主键"}] + shown
    fields = ", ".join("'%s'" % p["apiName"] for p in columns)
    head = "\n".join("            <th>%s</th>" % p["displayName"] for p in columns)
    body = "\n".join("              <td>{String(item.%s ?? '')}</td>" % p["apiName"] for p in columns)
    view = (VIEW_TEMPLATE
            .replace("__COMPONENT__", api_name + "List")
            .replace("__LABEL__", label)
            .replace("__API_NAME__", api_name)
            .replace("__TYPE_ID__", object_type["id"])
            .replace("__PK__", pk)
            .replace("__FIELDS__", fields)
            .replace("__HEAD_CELLS__", head)
            .replace("__BODY_CELLS__", body))
    return {
        "src/views/%sList.tsx" % api_name: view,
        "src/hooks/useObjectSet.ts": USE_OBJECT_SET,
        "package.json": PACKAGE_TEMPLATE.replace("__NAME__", object_type["id"] + "-app"),
    }


def _write_files(session_dir: str, files: Dict[str, str]) -> List[str]:
    written = []
    for relative, content in files.items():
        destination = os.path.join(session_dir, relative)
        os.makedirs(os.path.dirname(destination), exist_ok=True)
        with open(destination, "w", encoding="utf-8") as handle:
            handle.write(content)
        written.append(os.path.relpath(destination, WORKSPACE_DIR).replace("\\", "/"))
    return written


def bootstrap_workspace() -> None:
    """首次启动时按当前模型为默认会话生成真实源码目录（无模型时跳过）。"""
    object_type = _target_type("")
    if not object_type:
        return
    os.makedirs(WORKSPACE_DIR, exist_ok=True)
    session_dir = _session_dir(DEFAULT_SESSION)
    if not os.path.isdir(session_dir) or not os.listdir(session_dir):
        _write_files(session_dir, _render_files(object_type))


def generate(prompt: str, session_id: str = DEFAULT_SESSION, actor: str = "本") -> Dict[str, Any]:
    prompt = (prompt or "").strip()
    if not prompt:
        raise ApiError("请描述要生成或修改的功能", 422, 422)
    object_type = _target_type(prompt)
    if not object_type:
        raise ApiError("当前本体没有可用于生成页面的对象类型，请先建模", 422, 422)
    layers = list_layers()
    if not layers["allAssembled"]:
        raise ApiError("四层装配未全部就绪，对话开发只能在装配约束内生成", 422, 422)
    session_dir = _session_dir(session_id)
    written = _write_files(session_dir, _render_files(object_type))
    graph_info = knowledge_service.graph()
    reply = (
        "已按当前模型生成「%s」列表页：`src/views/%sList.tsx`，字段取自该类型真实属性（主键 %s，展示 %d 个属性），"
        "数据通过对象集查询接口获取。\n会话写入 `%s/`，与其他会话互不覆盖。"
        "依据：%d 个生产对象类型、%d 条链接，知识邻域 %d 个节点。"
        % (object_type["displayName"], object_type["apiName"],
           next((p["apiName"] for p in object_type["properties"] if p["isPrimaryKey"]), "-"),
           max(len(object_type["properties"]) - 1, 0),
           os.path.relpath(session_dir, WORKSPACE_DIR).replace("\\", "/"),
           layers["target"]["objectTypes"], db.counts("link_type", "space_id=?", (model_service.SPACE_ID,)),
           graph_info["nodeCount"])
    )
    db.insert("assembly_message", id="asm-" + uuid.uuid4().hex[:8], role="user", content=prompt,
              files=db.jdumps([]), session_id=session_id, created_at=db.now())
    db.insert("assembly_message", id="asm-" + uuid.uuid4().hex[:8], role="ai", content=reply,
              files=db.jdumps(written), session_id=session_id, created_at=db.now())
    audit(actor, "generate_app_code", session_id, {"prompt": prompt, "files": written})
    return {"sessionId": session_id, "sessionDir": os.path.relpath(session_dir, BASE_DIR).replace("\\", "/"),
            "files": written, "message": reply}


def manifest() -> Dict[str, Any]:
    layers = list_layers()["layers"]
    model = model_service.build_model()
    docs = db.counts("knowledge_doc")
    return {
        "appName": _space_name(),
        "ontology": {"version": model["space"]["workingVersion"], "objectTypes": len(model["objectTypes"]),
                     "links": len(model["links"]), "actions": len(model["actions"]),
                     "functions": len(model["functions"]), "cqs": len(model["cqs"])},
        "items": [
            {"key": "ui", "label": "UI/UE 规范文档", "included": True, "detail": "设计令牌 + 组件约定"},
            {"key": "ontology", "label": "本体模型（RDF/OWL + SHACL）", "included": True,
             "detail": "ontology.ttl / shacl.ttl / model.json"},
            {"key": "base", "label": "技术底座源码", "included": True, "detail": "导出应用：React + TypeScript"},
            {"key": "arch", "label": "技术架构与部署配置", "included": True, "detail": "FastAPI + SQLite 部署说明"},
            {"key": "guide", "label": "开发指导书", "included": True, "detail": "README + 运行说明"},
        ],
        "layers": layers,
        "standard": {"privateTemplate": False, "runnableOffline": True,
                     "note": "标准源码，脱离平台可运行；无私有模板约定、无锁定。知识文档 %d 份。" % docs},
    }


def export_package(actor: str = "本") -> Dict[str, Any]:
    model = model_service.build_model()
    object_type = _target_type("")
    buffer = io.BytesIO()
    session_dir = _session_dir(DEFAULT_SESSION)
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("README.md", GUIDE)
        archive.writestr("ontology/ontology.ttl", model_service.export_ttl())
        archive.writestr("ontology/shacl.ttl", model_service.export_shacl())
        archive.writestr("ontology/model.json", json.dumps(model, ensure_ascii=False, indent=2))
        archive.writestr("ui/tokens.css", _tokens_css())
        archive.writestr("ui/components.md", _components_doc())
        archive.writestr("architecture/deploy.md", DEPLOY)
        archive.writestr("architecture/ontology.json", json.dumps(
            {"layers": list_layers()["layers"], "manifest": manifest()["items"]}, ensure_ascii=False, indent=2))
        if os.path.isdir(session_dir):
            for root, _dirs, files in os.walk(session_dir):
                for filename in files:
                    path = os.path.join(root, filename)
                    archive.write(path, "app/" + os.path.relpath(path, session_dir).replace("\\", "/"))
        elif object_type:
            for relative, content in _render_files(object_type).items():
                archive.writestr("app/" + relative, content)
    audit(actor, "export_package", model_service.SPACE_ID, "导出开发包 ZIP")
    buffer.seek(0)
    return {"stream": buffer, "filename": "ontology-app.zip", "size": len(buffer.getvalue())}


def _tokens_css() -> str:
    return """/* UI/UE 设计令牌（与平台一致，导出后可直接复用） */
:root{
  --color-primary:#4F46E5;  --color-primary-bg:#EEF2FF;
  --color-teal:#0D9488;     --color-teal-bg:#F0FDFA;
  --color-success:#16A34A;  --color-success-bg:#F0FDF4;
  --color-warn:#D97706;     --color-warn-bg:#FFFBEB;
  --color-danger:#DC2626;   --color-info:#2563EB;
  --color-text:#1E293B;     --color-text-2:#64748B; --color-text-3:#94A3B8;
  --color-bg:#F4F6FA;       --color-surface:#FFFFFF;
  --color-border:#E3E8F0;   --color-border-2:#EEF1F6;
  --radius:12px; --radius-sm:8px;
  --font-family:"PingFang SC","Microsoft YaHei","Segoe UI",system-ui,sans-serif;
  --font-mono:ui-monospace,Consolas,monospace;
}
"""


def _components_doc() -> str:
    return """# UI/UE 组件约定

| 组件 | 约定 |
|---|---|
| 按钮 | 主按钮 `--color-primary`；危险操作必须有二次确认 |
| 标签 | 三区语义：候选=主色/灰；评审=警告橙；生产=成功绿 |
| 表格 | 主键列等宽字体，血缘列可点击溯源 |
| 空态 | 必须给出下一步动作，不出现纯空白 |
| 可访问性 | 交互元素带 aria-label，键盘可完成主要操作 |
"""
