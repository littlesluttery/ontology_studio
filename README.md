# Ontology Studio · 端到端本体建模平台

> 一套**完全私有化**的本体（Ontology）建模与运行平台：语义建模 → 校验发布 → 数据接入 → 知识问答 → Agent 行动契约 → 平台运维，端到端闭环；数据、模型与产物不出内网。

- 控制平面：空间、对象类型/属性/链接/接口/函数/操作、CQ 覆盖度、三道校验闸、三区（候选 / 评审 / 生产）签核与版本发布
- 运行平面：对象与事实服务、受控查询、知识与 GraphRAG、Action 提议/审批/执行/对账、独立哈希链审计
- 技术路线：**属性图为主**（本体约束层 + RDF/SHACL/TTL 标准导出），SQLite 单文件持久化，无外部中间件

---

## 目录

- [核心能力](#核心能力)
- [技术栈](#技术栈)
- [目录结构](#目录结构)
- [快速开始](#快速开始)
- [配置项](#配置项)
- [模型网关与知识向量](#模型网关与知识向量)
- [认证与权限](#认证与权限)
- [API 概览](#api-概览)
- [数据与运维](#数据与运维)
- [测试](#测试)
- [文档](#文档)
- [已知边界](#已知边界)

---

## 核心能力

| 模块 | 能力概览 |
|---|---|
| 工作台首页 | 指标卡、活动流、通知、全局搜索 |
| 本体建模工作台 | 对象类型 / 属性 / 链接 / 接口 / 函数 / 操作定义，AntV X6 画布，候选区与生产区隔离 |
| CQ 覆盖度 | 能力问题清单、覆盖度评估、建议采纳（只进候选区）、AI 生成候选需人工确认 |
| 校验与发布中心 | 三道校验闸、反模式检查、候选 → 评审 → 生产流转、版本 diff / 发布 / 回滚 |
| 数据中心 | 数据源连接（SQLite / PostgreSQL / MySQL / 文件上传）、自动映射、映射校验、构建对象实例、多跳遍历、血缘 |
| 知识中心 | 文档上传（md / txt / csv / json / docx）与登记解析、文档编辑/删除、语义检索、GraphRAG（local / global / auto 门控）、知识萃取候选、源引用回链；向量来源可切换并重建 |
| Agent 与行动中心 | 双 MCP 服务、工具注册、Action 提议 / 执行（`Idempotency-Key`）/ 状态 / 重试 / 对账、行动审批与邮件二次确认 |
| 应用装配中心 | 四层装配、对话式生成前端代码到会话独立工作区、清单与开发包导出 |
| 受控查询控制台 | Cypher / SPARQL 子集，只读校验 + 本地真实执行，禁写子句 |
| 语义治理中心 | 术语表（可从建模结果一键带入对象类型 / 属性 / 枚举 / 链接，手工术语不被覆盖）、接口契约 / 指标模型 / 对象集的编辑与治理文件 ZIP 导出、十阶段生成流水线、事实（asOf）、质量、对齐、冲突与来源优先级、RML 导出、模型资产包 |
| 平台运维中心 | 运行指标与 Prometheus 文本、长任务断点续跑、调度器、事件与 Webhook 投递、Skills / SDK 生成、资源授权与字段策略、备份恢复、审计链校验、模型网关（chat + embedding，本地 / 现有 API） |
| 使用指南（`/guide`） | 先按页面介绍每个模块的功能与适用角色，最后给出端到端使用案例、验收清单与常见问题 |

---

## 技术栈

- **后端**：Python + FastAPI 0.110 + Uvicorn，SQLite（WAL）单文件持久化，HS256 JWT，自研 JSON-RPC 2.0 MCP 端点，函数沙箱（Python 受限 builtins / Node 子进程），OpenAI 兼容模型网关（chat / embedding，本地 / 厂商 API）
- **前端**：Vue 3（`<script setup>` + TypeScript）+ Vite 5 + Element Plus + Pinia + Vue Router + Axios + AntV X6 + ECharts
- **响应约定**：统一信封 `{ code, data, message, traceId }`，`code === 0` 为成功；响应头回带 `X-Trace-Id`

---

## 目录结构

```
ontology_studio/
├─ backend/                     # FastAPI 控制平面 + 运行平面
│  ├─ app/
│  │  ├─ main.py                # 入口：CORS、限流、traceId、异常信封、路由挂载、SPA 托管
│  │  ├─ auth.py                # 演示身份、角色预设、RBAC/ABAC 判定、审计写入
│  │  ├─ db.py                  # SQLite 连接、建表、幂等迁移
│  │  ├─ seed.py                # 启动初始化（仅建模骨架，不含业务数据）
│  │  ├─ sandbox.py             # 函数执行沙箱
│  │  ├─ mcp_server.py          # 双 MCP 服务端核心
│  │  ├─ routers/               # 13 个领域路由（211 个端点）
│  │  ├─ services/              # 24 个领域服务
│  │  └─ data/                  # 装配中心会话工作区（运行时产物）
│  ├─ data/                     # 持久化：ontology.db、.jwt_secret、model_gateway.json、audit/、backups/、uploads/
│  ├─ requirements.txt
│  ├─ run.py                    # python run.py → 0.0.0.0:8000
│  └─ _e2e3.ps1                 # 授权 / 字段策略 / 审批确认端到端验证脚本
├─ frontend/
│  ├─ src/
│  │  ├─ api/                   # 15 个请求模块，request.ts 统一拦截器与错误码映射
│  │  ├─ stores/                # 11 个 Pinia store
│  │  ├─ views/                 # 11 个页面（与路由一一对应）
│  │  ├─ components/            # 基础组件 + 业务组件
│  │  ├─ composables/           # 组合式函数（权限、画布等）
│  │  ├─ types/                 # DTO 类型定义
│  │  └─ router/index.ts        # 路由 + 角色守卫
│  ├─ tests/unit/               # vitest 单测
│  ├─ vite.config.ts            # dev 服务 5173，/api 代理到 8000
│  └─ package.json
├─ doc/                         # 技术方案、Palantir 手册、组件清单、UIUE 设计图
└─ README.md
```

---

## 快速开始

### 环境要求

- Python 3.10+
- Node.js 18+（仅前端开发 / 构建需要；纯后端部署可跳过）
- 无需安装数据库：首次启动自动创建 `backend/data/ontology.db` 并写入建模骨架

### 1. 启动后端

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

- 服务地址：`http://127.0.0.1:8000`（默认监听 `0.0.0.0:8000`，内网可访问）
- 健康检查：`GET http://127.0.0.1:8000/api/v1/health`
- 接口文档：`http://127.0.0.1:8000/docs`
- 数据库驱动按需安装：PostgreSQL `psycopg2-binary`，MySQL `pymysql`（SQLite 无需额外驱动）
- 注意：`run.py` 使用 `reload=False`，修改后端代码后需重启进程，否则旧进程仍返回旧接口（典型现象是新接口 405）

### 2. 启动前端（开发模式）

```powershell
cd frontend
npm install
npm run dev
```

- 访问 `http://127.0.0.1:5173`，`/api` 自动代理到 `http://127.0.0.1:8000`
- 页面按角色守卫：当前角色不在路由白名单内会提示并回到工作台首页

### 3. 一体部署（单端口）

```powershell
cd frontend
npm run build      # vue-tsc --noEmit && vite build，产物 frontend/dist
```

随后只需启动后端：`backend/app/main.py` 检测到 `frontend/dist` 存在时，会自动挂载静态资源并对非 `/api` 路径回退 `index.html`（前端 history 路由可直接访问）。

---

## 配置项

环境变量全部使用 `ONTOLOGY_*` 前缀（不配置即使用默认值）。模型网关是例外：它保存在本地 JSON 文件中，由「平台运维中心 → 模型网关」页面维护，详见下一节。

| 变量 | 默认值 | 说明 |
|---|---|---|
| `ONTOLOGY_JWT_SECRET` | 随机 32 字节（落盘 `backend/data/.jwt_secret`） | JWT HS256 签名密钥 |
| `ONTOLOGY_RATE_LIMIT` | `600` | 每令牌 / IP 每分钟 API 请求上限，超限返回 429 |
| `ONTOLOGY_SCHEDULER` | `1` | 启动时是否开启进程内调度器（`=0` 关闭） |
| `ONTOLOGY_SMTP_HOST` | 空 | SMTP 主机；未配置时「请求二次确认」直接返回 409 |
| `ONTOLOGY_SMTP_PORT` | `25` | SMTP 端口 |
| `ONTOLOGY_SMTP_USER` / `ONTOLOGY_SMTP_PASS` | 空 | SMTP 账号与口令 |
| `ONTOLOGY_SMTP_FROM` | `SMTP_USER` 或 `ontology@local` | 发件人 |
| `ONTOLOGY_SMTP_SSL` | `0` | `=1` 直连 SSL |
| `ONTOLOGY_SMTP_TLS` | `0` | `=1` 启用 STARTTLS |
| `ONTOLOGY_CONFIRM_ECHO` | `0` | `=1` 离线联调：不发邮件，直接回显确认令牌 |

示例（离线联调二次确认）：

```powershell
$env:ONTOLOGY_CONFIRM_ECHO = "1"
python run.py
```

---

## 模型网关与知识向量

模型网关统一登记大模型与向量模型，配置保存在 `backend/data/model_gateway.json`（不走环境变量），通过「平台运维中心 → 模型网关」页面维护。两类模型、两种部署形态均按 OpenAI 兼容协议调用：

| 维度 | 取值 | 说明 |
|---|---|---|
| 模型类型 `kind` | `chat` / `embedding` | chat 调 `/chat/completions`；embedding 调 `/embeddings` |
| 部署形态 `provider` | `local` / `api` | local 为内网自建服务（vLLM / Ollama / Xinference 等），api 为现有厂商接口（OpenAI / DeepSeek / 通义等） |
| 默认模型 | `defaultModel` / `defaultEmbedding` | 分别对应 chat 与 embedding；未指定时自动取同类第一个 |

模型条目字段：`name`、`kind`、`provider`、`baseUrl`（含 `/v1`）、`model`、`apiKey`、`timeoutSeconds`、`fallback`。API Key 在页面留空时沿用已保存密钥。配置示例：

```json
{
  "enabled": true,
  "defaultModel": "chat-local",
  "defaultEmbedding": "embed-api",
  "embeddingSource": "gateway",
  "models": [
    { "name": "chat-local", "kind": "chat", "provider": "local", "baseUrl": "http://127.0.0.1:11434/v1", "model": "qwen2.5", "apiKey": "", "timeoutSeconds": 30, "fallback": false },
    { "name": "embed-api", "kind": "embedding", "provider": "api", "baseUrl": "https://api.deepseek.com/v1", "model": "embedding-model", "apiKey": "<secret>", "timeoutSeconds": 30, "fallback": false }
  ]
}
```

知识库向量来源 `embeddingSource`：

- `local`（默认）：本地确定性哈希向量，256 维，零外部依赖；
- `gateway`：使用网关默认 embedding 模型，入库批量调用，查询使用同一来源；
- 切换来源后必须点击「重建向量」，把已有 `source_ref` 片段重新向量化。页面显示当前来源、片段总数与「需重建 N 条」状态；维度不一致时相似度直接判为 0，不做静默截断比较。

相关接口：`GET/PUT /ai/gateway`、`POST /ai/gateway/probe`、`POST /ai/gateway/complete`、`POST /ai/gateway/embeddings`、`GET /knowledge/embeddings/status`、`POST /knowledge/embeddings/rebuild`。网关未配置或调用失败时明确报错，不返回伪造生成结果。

---

## 认证与权限

**身份来源**

- 页面登录：访问 `/login` 选择角色 → `POST /api/v1/auth/login` 签发本地 HS256 JWT（TTL 8 小时）并写入浏览器；退出调用 `POST /api/v1/auth/logout` 撤销本次令牌并清理本地状态。
- API 调用：显式携带 `X-Token: ontology-studio-demo-token` 或 `Authorization: Bearer <JWT>`；未带任何身份返回 401，浏览器不再隐式回退演示令牌。
- `POST /api/v1/auth/token` 可为已有身份签发 JWT；`X-Active-Role` 显式切换角色，且优先于令牌中的角色；切换后**只取该角色预设权限，不与基础角色叠加**。
- 种子用户：`u-1`「本」（本体工程师 · 治理委员会），账号表无密码字段，登录角色即身份；生产环境应由内网网关对接 SSO。

**角色预设（8 个）**

| 角色 | 定位 |
|---|---|
| `ontology-owner` | 全权：建模、发布、授权、敏感数据、行动执行 |
| `ontology-editor` | 建模与候选区 / 评审区写入 |
| `ontology-reviewer` | 评审签核与发布审批 |
| `ontology-viewer` | 只读本体与结构 |
| `data-engineer` | 数据源接入与映射 |
| `knowledge-operator` | 知识文档与检索 |
| `agent-engineer` | Agent 工具注册与行动执行 |
| `discoverer` | 仅元数据视图（能看到有哪些对象类型，看不到属性与约束） |

**权限码**：`read:ontology`、`read:schema`、`read:metadata`、`read:sensitive`、`read:data`、`edit:ontology`、`edit:model`、`edit:datasource`、`edit:knowledge`、`edit:agent`、`approve:publish`、`execute:action`、`manage:access`、`zone:write:candidate|review|production`

**三层授权**

1. 角色级：`ROLE_PRESETS` 决定基础权限；
2. 资源级：`resource_grant`（资源类型 × 资源 ID × 主体 × `viewer|editor|owner`），存在授权时以资源级为准，可收窄角色权限；
3. 字段级：`field_policy` 按 `minPermission` 或 `attrKey/attrValue`（ABAC）判定；无 `read:sensitive` 时敏感字段从返回结果中剔除。

所有写操作同时落三处：业务 `audit_log`、活动流 `activity`、独立哈希链审计文件 `backend/data/audit/audit-log.jsonl`（`GET /api/v1/audit/verify` 校验完整性）。

---

## API 概览

所有接口挂在 `/api/v1` 下，按领域分为 13 个路由模块（共 211 个端点）：

| 路由 | 端点数 | 领域 |
|---|---|---|
| `system.py` | 11 | 登录/登出、身份、工作台、通知、搜索 |
| `ontology.py` | 31 | 空间、对象类型、属性、链接、接口、函数、操作、导入导出、版本发布 |
| `cq.py` | 8 | 能力问题（CQ）与覆盖度 |
| `validation.py` | 9 | 校验闸、三区流转、签核 |
| `data.py` | 20 | 数据源、映射、对象实例、遍历、血缘 |
| `knowledge.py` | 18 | 文档上传/编辑/删除、问答、GraphRAG、引用回链、萃取、向量状态与重建 |
| `agent.py` | 12 | 双 MCP、Action 提议/执行/状态/对账、审计 |
| `assembly.py` | 6 | 四层装配、对话式生成、开发包导出 |
| `ai.py` | 5 | AI 辅助建模（SSE 流式）、候选采纳 |
| `query.py` | 3 | Cypher / SPARQL 子集，`/query/capabilities` 声明边界 |
| `governance.py` | 36 | 术语（含建模结果带入）、接口契约 / 指标 / 对象集增删改、治理文件导出、十阶段、事实、质量、对齐、冲突、RML、资产包 |
| `platform.py` | 49 | 指标、任务调度、事件、Webhook、Skills/SDK、备份、授权、字段策略、审批确认、审计、模型网关（chat / embedding） |
| `mcp.py` | 2 | MCP 传输：`GET /mcp` 能力描述，`POST /mcp` JSON-RPC 2.0 |

常用示例：

```bash
curl http://127.0.0.1:8000/api/v1/health
curl -H "X-Token: ontology-studio-demo-token" http://127.0.0.1:8000/api/v1/object-types
curl -X POST -H "X-Token: ontology-studio-demo-token" -H "Content-Type: application/json" \
     -d '{"resourceType":"object-type","resourceId":"<objectTypeId>","principalType":"role","principalId":"ontology-viewer","access":"viewer"}' \
     http://127.0.0.1:8000/api/v1/grants
curl -X POST -H "X-Token: ontology-studio-demo-token" -H "Content-Type: application/json" \
     -d '{"input":["合同违约责任如何认定？"]}' \
     http://127.0.0.1:8000/api/v1/ai/gateway/embeddings
```

---

## 数据与运维

- **持久化**：`backend/data/ontology.db`（WAL 模式，单连接 + 线程锁串行化）；启动时懒建 42 张表 + 4 张按需表（共 46 张），并执行幂等补列迁移
- **模型网关配置**：`backend/data/model_gateway.json`，记录 chat / embedding 模型、local / api 部署形态、默认模型与知识库向量来源
- **知识向量**：`source_ref` 记录 `embedding_source` / `embedding_dim`；切换向量来源后需重建，旧数据按 local / 256 维兼容
- **初始化数据**：仅建模骨架（供应链协同本体空间、对象类型/属性/链接、约束、接口、函数、操作、CQ、装配层、双 MCP 工具、演示用户）；对象实例、事实、指标、执行记录、知识文档等由真实数据源「连接 → 映射 → 构建」产生
- **调度器**：进程内单线程，15 秒 tick，按数据源 `config.schedule.intervalMinutes` 触发增量刷新；同源有运行中任务时跳过，单源失败不阻断其它源
- **备份恢复**：`VACUUM INTO` 一致性快照，恢复前自动生成 `pre-restore` 快照，需要 `approve:publish` 权限
- **可观测**：`GET /metrics` 进程内计数器与派生指标，`GET /metrics/prometheus` Prometheus 文本抓取；每请求 `X-Trace-Id`
- **Webhook**：HMAC-SHA256 签名，失败自动重试并进入死信，可手动重投
- **装配工作区**：`backend/app/data/workspaces/<session>/` 为对话式生成代码的会话目录（运行时产物，可清理）

---

## 测试

```powershell
cd frontend
npm run test          # vitest run：cq-store / source-trace / validation-store
npm run typecheck     # vue-tsc --noEmit
```

后端未内置 pytest 用例；仓库提供 PowerShell 端到端验证脚本（需后端已启动）：

```powershell
powershell -ExecutionPolicy Bypass -File backend/_e2e3.ps1
```

覆盖：资源授权收窄与撤销后的权限回落、字段策略 ABAC 生效、行动审批模式与确认令牌签发。

---

## 文档

平台内置使用指南（v1.1）：点击页面右上角的文档图标（或直接访问 `/guide`）。指南先按页面介绍全部 12 个模块的功能、路径与适用角色，再以「公安案件侦查本体」为例，用文字 + 真实页面截图演示端到端案例：「写 CQ → 建对象类型/属性/链接 → 三道校验闸 → 三区签核 → 发布 → 受控查询 → 数据接入 → Agent / 装配扩展」，最后附验收清单与常见问题。

新库启动时会预置一个空的「公安案件侦查本体」空间（模型由用户按指南步骤建立），配套数据与文档在 `sample-data/police/`，按该目录 README 上传后即可跑通完整案例。受控查询支持 `RETURN n[, n.prop...]`、单属性等值 `WHERE`（含 `$param`）以及 SPARQL `PREFIX` / `SELECT` / `ASK`。

| 文件 | 内容 |
|---|---|
| `doc/端到端本体建模平台技术方案.md` | 系统级技术方案：需求、架构、领域模型、模块设计、AI 能力、选型、实施路线、风险 |
| `doc/Palantir Ontology 本体搭建指导手册.md` | Foundry Ontology 核心概念与搭建流程中文化整理 |
| `doc/前端Vue组件清单.md` | 逐屏拆解组件树，明确职责、Props、Emits、状态与 API 依赖 |
| `doc/本体建模平台-UIUE设计图.html` | 9 个界面的 UI/UE 原型 |

---

## 已知边界

- 演示身份为开发便捷设计（固定令牌 + 角色切换），生产必须换成内网 SSO / 网关鉴权
- Cypher / SPARQL 仅支持声明子集，边界以 `GET /api/v1/query/capabilities` 为准，禁写子句一律拒绝
- 单机 SQLite + 进程内调度器，适合内网单实例部署；水平扩展需替换持久化与调度实现
- 模型网关仅支持 OpenAI 兼容协议（chat / embedding 均可指向内网 local 服务或现有厂商 API）；未配置或不连通时明确报错，不返回伪造内容
- 切换知识库向量来源后必须重建向量；未重建时维度不一致的片段相似度按 0 处理，语义召回会降级
