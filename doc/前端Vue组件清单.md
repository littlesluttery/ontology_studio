# 端到端本体建模平台 · 前端 Vue 组件清单

> **依据**：`端到端本体建模平台技术方案.md`（FR-1~FR-7、技术选型、五期路线图）与 `本体建模平台-UIUE设计图.html`（9 个界面）。
>
> **技术栈**：Vue 3（`<script setup>` + TypeScript）+ Vite + Element Plus + Pinia + Vue Router + Axios + AntV X6（本体画布）+ ECharts（图表）。
>
> **目标**：把 UI/UE 原型逐屏拆解为可直接分工开发的组件树，明确每个组件的职责、Props、Emits、状态与 API 依赖，并按实施路线图给出开发顺序。

---

## 第一部分 工程约定

### 1.1 目录结构

```
src/
├─ api/                      # 请求层：每个后端模块一个文件
│  ├─ request.ts             # axios 实例、拦截器、错误码映射
│  ├─ ontology.ts  object.ts  cq.ts  validation.ts
│  ├─ datasource.ts  knowledge.ts  action.ts  ai.ts
├─ assets/
│  ├─ styles/
│  │  ├─ tokens.css          # 设计令牌（对应 UI 图色板/字体/圆角）
│  │  ├─ element-overrides.css
│  │  └─ utilities.css
│  └─ icons/                 # SVG 图标
├─ components/
│  ├─ base/                  # 原子组件：对 Element Plus 的二次封装
│  ├─ layout/                # 布局骨架：顶栏、侧栏、面包屑
│  ├─ business/              # 业务组件：按领域分子目录
│  │  ├─ modeling/  cq/  validation/
│  │  ├─ data/  knowledge/  agent/  assembly/
│  │  └─ common/             # 跨页面业务组件（三区标识、来源引用等）
│  └─ charts/                # ECharts 封装
├─ composables/              # 组合式函数（逻辑复用）
├─ stores/                   # Pinia（按域拆分）
├─ router/                   # 路由表 + 守卫
├─ types/                    # TS 类型（与后端 DTO 对齐）
├─ utils/                    # 纯函数工具
├─ views/                    # 页面级组件（9 个界面）
├─ App.vue
└─ main.ts
```

### 1.2 命名与规范

| 项 | 约定 |
|---|---|
| 组件文件 | PascalCase，如 `OntologyCanvas.vue`；页面以 `XxxView.vue` 结尾 |
| Props | 驼峰；布尔 prop 默认 `false`；对象/数组 prop 用 `() => ({})` 工厂 |
| Emits | kebab-case 事件名，如 `node-select`、`zone-change`，全部在 `defineEmits` 声明类型 |
| Store | `useXxxStore`，setup 语法；跨 store 调用在 composable 内完成，不在组件内直接互调 |
| API | `getXxx / postXxx / putXxx / deleteXxx`，返回类型用 `types/api.ts` 的 `ApiResponse<T>` |
| 样式 | 组件内 `<style scoped>`；颜色/间距/圆角只用 `tokens.css` 的 CSS 变量，不写死十六进制 |
| 类型 | `tsconfig` 开启 `strict`；禁止 `any`（用 `unknown` + 类型守卫）；DTO 与后端字段一一对应 |

### 1.3 设计令牌（tokens.css 核心变量）

```css
:root{
  --color-primary:#4F46E5;  --color-primary-bg:#EEF2FF;
  --color-teal:#0D9488;     --color-teal-bg:#F0FDFA;
  --color-success:#16A34A;  --color-warn:#D97706;
  --color-danger:#DC2626;   --color-info:#2563EB;
  --color-text:#1E293B;     --color-text-2:#64748B; --color-text-3:#94A3B8;
  --color-bg:#F4F6FA;       --color-surface:#FFFFFF;
  --color-border:#E3E8F0;   --color-border-2:#EEF1F6;
  --radius:12px; --radius-sm:8px;
  --shadow:0 1px 3px rgba(16,24,40,.06);
  --font-family:"PingFang SC","Microsoft YaHei","Segoe UI",system-ui,sans-serif;
  --font-mono:ui-monospace,Consolas,monospace;
}
```

> **三区状态色语义**（全平台统一，不得混用）：候选区 = 主色/灰（不可信）；评审区 = 警告橙（待签核）；生产区 = 成功绿（冻结只读）。

### 1.4 路由设计

| 路径 | 页面组件 | 所需角色 | 对应 UI 界面 |
|---|---|---|---|
| `/` | `DashboardView` | 登录用户 | 工作台首页 |
| `/design-system` | `DesignSystemView` | 开发/管理员 | 设计规范（可隐藏） |
| `/modeling/:ontologyId` | `ModelingWorkbenchView` | Editor+ | 本体建模工作台 |
| `/modeling/:ontologyId/cq` | `CqCoverageView` | Editor+ | CQ 覆盖度 |
| `/modeling/:ontologyId/validation` | `ValidationPublishView` | Editor+ | 校验与发布中心 |
| `/data` | `DataCenterView` | 数据工程师 | 语义治理与数据中心 |
| `/knowledge` | `KnowledgeCenterView` | 知识运营 | 知识中心 |
| `/agent` | `AgentCenterView` | Agent 工程师 | Agent 与行动中心 |
| `/assembly` | `AssemblyCenterView` | 应用开发者 | 应用装配中心 |

**路由守卫** `router/guard.ts`：`beforeEach` 校验 token → 拉取用户角色 → 按 `meta.roles` 做界面级拦截；三区写权限在组件内二次校验（见 `usePermission`）。

---

## 第二部分 全局架构组件

### 2.1 组件树

```
App.vue
└─ DefaultLayout.vue                     # 主布局
   ├─ AppHeader.vue                      # 顶栏
   │  ├─ Breadcrumb.vue
   │  ├─ GlobalSearch.vue                # 全局搜索（本体/对象/CQ/文档）
   │  ├─ NotificationCenter.vue
   │  └─ UserMenu.vue
   ├─ AppSidebar.vue                     # 左侧导航
   │  └─ NavItem.vue                     # 递归：总览/四大中心/工作台/治理
   ├─ <router-view />                    # 页面槽
   └─ GlobalConfirm.vue                  # 全局破坏性操作确认框
```

### 2.2 组件明细

| 组件 | 职责 | Props | Emits | 依赖 |
|---|---|---|---|---|
| `DefaultLayout.vue` | 三区布局骨架，管理侧栏折叠、顶栏吸顶 | — | — | `useAppStore`（侧栏状态） |
| `AppHeader.vue` | 面包屑 + 全局搜索 + 通知 + 用户 | `title: string` | — | `useAuthStore` |
| `GlobalSearch.vue` | 跨实体搜索，防抖 + 下拉分组结果 | `placeholder?: string` | `select(result: SearchResult)` | `api/search.ts` |
| `NotificationCenter.vue` | 待办审批、校验失败、漂移告警入口 | — | `navigate(path)` | `useAppStore.notifications` |
| `AppSidebar.vue` | 菜单渲染，按角色过滤可见项 | `collapsed: boolean` | `toggle` | `useAuthStore.roles` |
| `NavItem.vue` | 单个菜单项，支持徽标与激活态 | `item: NavItemDTO; active: boolean` | `click` | — |
| `Breadcrumb.vue` | 根据路由生成面包屑 | `items: BreadcrumbItem[]` | — | Vue Router |
| `UserMenu.vue` | 用户下拉：个人信息/环境信息/退出 | `user: UserDTO` | `logout` | `useAuthStore` |
| `GlobalConfirm.vue` | 破坏性变更二次确认，展示影响面 | 由 `useDialog` 调用 | `confirm / cancel` | Element Plus `ElMessageBox` |

---

## 第三部分 基础组件层（base/）

> 对 Element Plus 的二次封装，统一设计令牌与交互。开发优先级最高，其他组件均依赖。

| 组件 | 封装对象 | 关键 Props | 说明 |
|---|---|---|---|
| `OntButton.vue` | `ElButton` | `type / size / loading / danger` | 增加 `danger` 语义（红色危险操作） |
| `OntTag.vue` | `ElTag` | `tone: 'g'\|'o'\|'r'\|'b'\|'p'\|'t'\|'gray'` | tone 映射到令牌色，统一三区/状态标签 |
| `OntCard.vue` | `ElCard` | `title / sub / padding / hoverable` | 统一卡片头样式与阴影 |
| `OntStatCard.vue` | — | `label / value / delta / tone / icon` | 首页指标卡（5 项指标复用） |
| `OntGauge.vue` | ECharts 环形图 | `value: number / label / color` | CQ 覆盖度、健康度仪表 |
| `OntScoreBar.vue` | — | `value: number / color / showLabel` | CQ 清单覆盖度进度条 |
| `OntSearchInput.vue` | `ElInput` | `modelValue / placeholder / debounce` | 带防抖的搜索框，双向绑定 |
| `OntTree.vue` | `ElTree` | `data / nodeKey / filterable` | 对象树/数据源树复用 |
| `OntTabs.vue` | `ElTabs` | `modelValue / items` | 工作台底部 tab 统一 |
| `OntDrawer.vue` | `ElDrawer` | `title / width / modelValue` | 详情抽屉 |
| `OntEmpty.vue` | `ElEmpty` | `description / action` | 空状态 |
| `OntTooltip.vue` | `ElTooltip` | `content / placement` | 提示，用于术语解释 |
| `OntIcon.vue` | — | `name: IconName / size` | 图标统一入口，SVG sprite |
| `OntCode.vue` | — | `code / language / copyable` | SPARQL/Cypher/operation_id 展示 |

---

## 第四部分 业务组件层（business/）

### 4.1 跨页面通用业务组件（common/）

| 组件 | 职责 | Props | Emits | UI 图对应 |
|---|---|---|---|---|
| `ZoneBadge.vue` | 三区状态标签（候选/评审/生产） | `zone: 'candidate'\|'review'\|'production'; version?: string` | — | 工作台三区切换、看板 |
| `ZoneSwitcher.vue` | 三区切换器 | `modelValue: Zone; zones?: Zone[]` | `update:modelValue` | 建模工作台顶部 |
| `ValidationGateCard.vue` | 单道校验闸结果卡 | `gate: ValidationGateDTO` | `view-detail` | 校验中心三道闸 |
| `ValidationResultList.vue` | 校验问题列表（警告/阻断） | `issues: ValidationIssue[]` | `locate(issue)` | 工作台底部校验 tab |
| `PublishChecklist.vue` | G1–G5 门禁清单 | `checks: GateCheckDTO[]` | — | 校验中心发布前检查 |
| `SourceRef.vue` | 来源引用角标，点击溯源 | `ref: SourceReferenceDTO` | `open` | 知识问答引用角标 |
| `LineageLink.vue` | 血缘链接展示 | `from / to / type` | — | 数据映射血缘 |
| `VersionDiff.vue` | 版本 diff 视图，破坏性变更标红 | `diff: DiffLine[]` | `select-line` | 校验中心版本 diff |
| `AiAssistantPanel.vue` | AI 助手面板（消息流 + 输入框） | `context: AiContextDTO; messages: AiMessageDTO[]` | `send(text)` | 工作台底部 AI 助手 |
| `AiMessage.vue` | 单条 AI/用户消息气泡 | `message: AiMessageDTO` | `cite-click` | AI 消息流 |
| `ConfidenceTag.vue` | 置信度标签 | `value: number` | — | AI 候选节点、候选卡 |
| `CandidateBadge.vue` | "候选/待确认"标识 | `source: string` | — | 画布 AI 候选节点 |
| `ObjectTree.vue` | 本体对象树（对象/链接/接口/函数/操作分组） | `ontologyId: string; selectedId?: string` | `select(node)` | 建模工作台左栏 |
| `PropertyPanel.vue` | 右侧属性面板（属性/共享属性/链接/约束） | `objectType: ObjectTypeDTO` | `edit-schema` | 建模工作台右栏 |
| `PropertyRow.vue` | 属性行（主键/类型/共享标识） | `property: PropertyDTO` | — | 属性面板内复用 |
| `MiniGraph.vue` | 小型邻域子图（2 跳） | `nodes / edges / focusId` | `node-click` | 知识中心邻域子图 |

### 4.2 建模域（modeling/）

| 组件 | 职责 | Props | Emits | 依赖 |
|---|---|---|---|---|
| `ModelingWorkbenchView.vue` | 页面容器：工具栏 + 三栏 + 底部工作台 | — | — | `useOntologyStore`, `useCanvasStore` |
| `ModelToolbar.vue` | 顶部工具栏（新建对象/链接/接口/操作、AI、导入导出、三区切换） | `zone: Zone` | `create(type)`, `ai-assist`, `zone-change` | `useOntologyStore` |
| `OntologyCanvas.vue` | **核心**：AntV X6 画布，节点/边渲染、拖拽、缩放、自动布局 | `nodes: GraphNode[]; edges: GraphEdge[]; readonly: boolean` | `node-select`, `edge-select`, `node-move`, `canvas-click` | `useCanvasStore`, X6 |
| `GraphNodeCard.vue` | X6 自定义节点：对象类型卡片（标题栏 + 属性列表） | 由 X6注册 | — | AntV X6 `registerNode` |
| `CanvasToolbar.vue` | 画布浮动工具栏（选择/平移/布局/缩放/适配） | — | `tool-click(tool)` | X6 API |
| `CanvasLegend.vue` | 图例（对象类型/关系/AI候选/文档来源） | — | — | — |

### 4.3 CQ 域（cq/）

| 组件 | 职责 | Props | Emits |
|---|---|---|---|
| `CqCoverageView.vue` | 页面容器：左侧清单 + 右侧详情 | — | — |
| `CqList.vue` | CQ 清单列表 | `items: CqDTO[]; selectedId?: string` | `select` |
| `CqItem.vue` | 单条 CQ（题型标签 + 覆盖度条） | `cq: CqDTO; active: boolean` | `click` |
| `CqDetailPanel.vue` | CQ 详情：SPARQL、覆盖路径、AI 建议 | `cq: CqDTO` | `adopt-suggestion` |
| `CqCoverageBar.vue` | 覆盖度进度条（复用 base/OntScoreBar） | `value: number` | — |

### 4.4 校验发布域（validation/）

| 组件 | 职责 | Props | Emits |
|---|---|---|---|
| `ValidationPublishView.vue` | 页面容器：三道闸 + 三区看板 + diff + 门禁 | — | — |
| `GatePanel.vue` | 三道闸容器 | `gates: ValidationGateDTO[]` | `revalidate` |
| `ZoneBoard.vue` | 三区隔离看板（三列卡片） | `candidates / reviews / production` | `open-item` |
| `ZoneCard.vue` | 单张候选/评审/生产卡片 | `item: ZoneItemDTO` | `click` |
| `DiffViewer.vue` | 版本 diff（复用 base/OntCode 风格） | `diff: DiffLine[]` | — |
| `ImpactPanel.vue` | 影响面评估（下游应用/MCP 工具数） | `impact: ImpactDTO` | — |

### 4.5 数据域（data/）

| 组件 | 职责 | Props | Emits |
|---|---|---|---|
| `DataCenterView.vue` | 页面容器：数据源列表 + 映射画布 + 样例预览 | — | — |
| `DataSourceList.vue` | 数据源列表（数据库/文件/API，只读标识） | `sources: DataSourceDTO[]; selectedId?` | `select` |
| `MappingCanvas.vue` | 字段→属性映射画布（左源字段、右目标属性） | `mappings: FieldMappingDTO[]` | `update-mapping` |
| `FieldMappingRow.vue` | 单条映射行（含箭头、主键/FK 标识） | `mapping: FieldMappingDTO` | `edit` |
| `SamplePreviewTable.vue` | 构建结果样例表格（含血缘） | `rows: ObjectInstanceDTO[]` | — |

### 4.6 知识域（knowledge/）

| 组件 | 职责 | Props | Emits |
|---|---|---|---|
| `KnowledgeCenterView.vue` | 页面容器：问答 + 来源引用 + 邻域子图 | — | — |
| `KnowledgeChat.vue` | 问答对话流 | `messages: ChatMessageDTO[]` | `ask(question)` |
| `ChatMessage.vue` | 单条消息（AI/用户），含来源角标 | `message: ChatMessageDTO` | `cite-click` |
| `SourceCitationPanel.vue` | 来源引用面板（可定位 offset） | `refs: SourceReferenceDTO[]` | `open-source` |
| `KnowledgeStats.vue` | 知识资产指标卡组 | `stats: KnowledgeStatsDTO` | — |

### 4.7 Agent 域（agent/）

| 组件 | 职责 | Props | Emits |
|---|---|---|---|
| `AgentCenterView.vue` | 页面容器：双 MCP + Action 契约 + 执行中心 | — | — |
| `McpPanel.vue` | 双 MCP 服务状态与工具清单 | `services: McpServiceDTO[]` | — |
| `McpToolItem.vue` | 单个 MCP 工具项 | `tool: McpToolDTO` | — |
| `ActionContractCard.vue` | Action 类型契约卡（参数/条件/副作用/授权） | `action: ActionTypeDTO` | `edit` |
| `ExecutionTable.vue` | 执行中心记录表（operation_id/状态/回执） | `records: ExecutionRecordDTO[]` | `retry`, `audit` |
| `OperationStatusTag.vue` | 行动状态标签（已执行/待审批/重试中/失败） | `status: OperationStatus` | — |

### 4.8 应用装配域（assembly/）

| 组件 | 职责 | Props | Emits |
|---|---|---|---|
| `AssemblyCenterView.vue` | 页面容器：装配栈 + 对话开发 + 开发包 | — | — |
| `AssemblyStack.vue` | 四层装配栈（UI规范/本体/底座/架构） | `layers: AssemblyLayerDTO[]` | `toggle-layer` |
| `AssemblyLayer.vue` | 单层装配卡 | `layer: AssemblyLayerDTO` | `config` |
| `ChatDevPanel.vue` | 对话式开发，显示会话源码目录 | `sessionId: string` | `generate(prompt)` |
| `ExportPackageCard.vue` | 开发包内容清单与导出 | `manifest: ExportManifestDTO` | `export` |

### 4.9 首页与规范页

| 页面组件 | 复用组件 | 说明 |
|---|---|---|
| `DashboardView.vue` | `OntStatCard` ×5、`CenterCard` ×4、`ActivityFeed`、`HealthGauge`、`OntNote` | 四大中心卡片点击跳对应路由 |
| `CenterCard.vue` | `OntIcon` + 流程标签 | 首页四大中心入口卡，可抽出到 business/common |
| `ActivityFeed.vue` | `OntTag` | 最近活动流 |
| `HealthGauge.vue` | `OntGauge` + 健康指标 | 语义健康度 |
| `DesignSystemView.vue` | 全部 base 组件 | 设计规范展示页，开发期可见 |

---

## 第五部分 核心组件深度设计

### 5.1 OntologyCanvas.vue（最复杂组件）

**技术**：AntV X6 2.x，`Graph` 实例在 `onMounted` 创建、`onBeforeUnmount` 销毁；节点用 `GraphNodeCard.vue` 注册为自定义节点。

```ts
// Props
const props = defineProps<{
  nodes: GraphNodeDTO[]
  edges: GraphEdgeDTO[]
  readonly?: boolean          // 生产区只读
  selectedId?: string         // 受控选中
  showCandidates?: boolean    // 是否显示 AI 候选节点
}>()

// Emits
const emit = defineEmits<{
  'node-select': [node: GraphNodeDTO]
  'edge-select': [edge: GraphEdgeDTO]
  'node-create': [position: { x: number; y: number }]
  'node-move': [id: string, position: { x: number; y: number }]
  'edge-create': [source: string, target: string]
  'canvas-click': []
}>()
```

**内部职责**：
1. 图实例管理：初始化/销毁、尺寸自适应（`ResizeObserver`）；
2. 数据同步：`watch([() => props.nodes, () => props.edges])` 调用 `graph.changeData()`，保留视口；
3. 自定义节点注册：对象类型卡（标题栏 + 属性列表 + 主键图标），AI 候选节点用虚线边框 + teal 色；
4. 交互：拖拽新增节点、连线吸附、框选、右键菜单（编辑/删除/设为候选）；
5. 布局：`graph.layout()` 支持 dagre / force，工具栏触发；
6. 只读模式：`readonly=true` 时禁用拖拽/连线/删除，仅保留选中与缩放；
7. 性能：节点 > 500 时开启虚拟渲染与按需加载邻域（对应方案"模块化取子图"）。

**状态归属**：视口/选中态放 `useCanvasStore`；节点数据由父级 `useOntologyStore` 提供，画布不持有业务数据副本。

### 5.2 AiAssistantPanel.vue

```ts
const props = defineProps<{
  context: { ontologyId: string; scope: 'modeling'|'cq'|'knowledge' }
  messages: AiMessageDTO[]
  loading?: boolean
}>()
const emit = defineEmits<{
  send: [text: string]
  'adopt-candidate': [candidateId: string]
  'open-source': [ref: SourceReferenceDTO]
}>()
```

**内部职责**：消息列表自动滚动到底；输入区 Enter 发送 / Shift+Enter 换行；消息内 `ConfidenceTag` 与"采纳/忽略/查看依据"操作按钮；流式输出用 `useAiChat` 的 SSE 接口逐字追加。

### 5.3 FieldMappingRow.vue

```ts
const props = defineProps<{
  mapping: FieldMappingDTO   // sourceField, sourceType, targetProp, isPk, isFk, validated
}>()
const emit = defineEmits<{
  'update:targetProp': [value: string]
  'preview': []
}>()
```

**内部职责**：左侧源字段（可拖拽）、中间箭头（普通映射 `→` / 外键 ⇢）、右侧目标属性下拉（选项来自当前对象类型的属性列表）；主键/外键标识；一致性校验未通过时标红并 tooltip 显示原因。

---

## 第六部分 Pinia Store 设计

> 原则：Store 只放跨页面/跨组件的共享状态与业务逻辑；单组件内部状态用 `ref`。跨 Store 调用在 composable 中编排。

### 6.1 store 清单与职责

| Store | 核心 State | Getters | Actions | 服务页面 |
|---|---|---|---|---|
| `useAppStore` | `sidebarCollapsed`, `notifications`, `currentZone`, `theme` | `unreadCount` | `toggleSidebar`, `fetchNotifications`, `setZone` | 全局 |
| `useAuthStore` | `token`, `user`, `roles`, `permissions` | `isEditor`, `can(action)` | `login`, `logout`, `fetchProfile` | 全局 |
| `useOntologyStore` | `currentOntology`, `objectTypes`, `linkTypes`, `interfaces`, `functions`, `actions`, `dirty` | `objectTypeById`, `flatNodes` | `load(ontologyId)`, `createObjectType`, `updateObjectType`, `proposeFromAi`, `saveDraft` | 建模/CQ/校验 |
| `useCanvasStore` | `selectedNodeId`, `viewport`, `layoutMode`, `showCandidates` | `selectedNode` | `select`, `setViewport`, `setLayout`, `fitView` | 建模工作台 |
| `useCqStore` | `cqs`, `selectedCqId`, `coverage` | `selectedCq`, `coverageByType` | `load`, `select`, `runCoverage`, `adoptSuggestion` | CQ 页 |
| `useValidationStore` | `gates`, `issues`, `zones`, `diff`, `checks` | `blockingIssues`, `canPublish` | `runValidation`, `loadZones`, `loadDiff`, `submitPublish`, `rollback` | 校验发布页 |
| `useDataSourceStore` | `sources`, `selectedSourceId`, `mappings`, `sampleRows` | `selectedSource`, `mappingValid` | `loadSources`, `select`, `updateMapping`, `runMapping`, `preview` | 数据中心 |
| `useKnowledgeStore` | `stats`, `messages`, `sourceRefs`, `graphData` | — | `ask`, `loadStats`, `openSource` | 知识中心 |
| `useAgentStore` | `mcpServices`, `actions`, `executions` | `runningExecutions` | `load`, `registerTool`, `retry`, `audit` | Agent 中心 |
| `useAssemblyStore` | `layers`, `messages`, `sessionId`, `manifest` | `allAssembled` | `toggleLayer`, `generate`, `exportPackage` | 装配中心 |
| `useAiChatStore` | `sessions`, `activeSessionId`, `streaming` | `activeMessages` | `sendStream`, `abort`, `clearSession` | 建模/知识/装配 |

### 6.2 关键 Getter 示例

```ts
// useValidationStore
const canPublish = computed(() =>
  gates.value.every(g => g.status !== 'blocked') &&
  checks.value.every(c => c.status !== 'blocked') &&
  !diff.value.some(l => l.kind === 'del')   // 破坏性变更需审批流，不在前端直接放行
)

// useOntologyStore
const flatNodes = computed(() => {
  const nodes: GraphNodeDTO[] = []
  for (const t of objectTypes.value) {
    nodes.push(toNode(t))
    if (showCandidates.value) nodes.push(...t.candidates.map(toCandidateNode))
  }
  return nodes
})
```

---

## 第七部分 Composables（逻辑复用层）

| Composable | 职责 | 被谁使用 |
|---|---|---|
| `usePermission.ts` | `can('edit:ontology')` / `canZoneWrite(zone)`，基于 `useAuthStore.permissions` | 所有含写操作的组件 |
| `useOntology.ts` | 封装 `useOntologyStore` + `useCanvasStore` 的联动（选中对象 → 加载属性 → 定位画布节点） | 建模工作台 |
| `useCanvas.ts` | 封装 X6 Graph 实例生命周期、事件绑定、布局切换 | `OntologyCanvas` |
| `useValidation.ts` | 触发校验 → 轮询结果 → 定位问题节点 | 校验页 + 工作台校验 tab |
| `useAiChat.ts` | SSE 流式请求、`onmessage` 追加、中止、错误重试 | `AiAssistantPanel`、`ChatDevPanel`、`KnowledgeChat` |
| `usePolling.ts` | 通用轮询（可配置间隔/最大次数/退避），用于长任务与校验进度 | 校验/执行中心 |
| `useSourceTrace.ts` | 解析 `source_id/chunk_id/offset` → 打开原文定位抽屉 | 知识中心、抽取结果 |
| `useZoneGuard.ts` | 切换区/发布前的权限与破坏性变更拦截 | `ZoneSwitcher`、发布按钮 |

---

## 第八部分 类型定义（types/）

> 与后端 DTO 一一对应，是前后端契约。以下为核心类型骨架。

```ts
// types/ontology.ts
type Zone = 'candidate' | 'review' | 'production'
type PropType = 'string' | 'decimal' | 'date' | 'enum' | 'boolean' | 'ref'

interface PropertyDTO {
  id: string
  apiName: string
  label: string
  dataType: PropType
  enumValues?: string[]
  isPrimaryKey?: boolean
  isShared?: boolean
  required?: boolean
  min?: number
  source?: string
}

interface ObjectTypeDTO {
  id: string
  apiName: string
  label: string
  properties: PropertyDTO[]
  links: LinkDTO[]
  constraints: ConstraintDTO[]
  candidates?: CandidateDTO[]   // AI 候选
  version: string
}

interface GraphNodeDTO {
  id: string
  label: string
  apiName: string
  kind: 'object' | 'candidate' | 'document'
  x: number; y: number
  properties: PropertyDTO[]
  confidence?: number
}

interface GraphEdgeDTO {
  id: string
  source: string
  target: string
  label: string
  cardinality: '1:1'|'1:N'|'N:N'
  kind?: 'normal' | 'destructive'
}

// types/cq.ts
interface CqDTO {
  id: string
  question: string
  type: 'single'|'multi'|'aggregate'|'constraint'
  coverage: number          // 0-100
  sparql?: string
  path: CqPathStep[]
  suggestion?: AiSuggestionDTO
}

// types/validation.ts
interface ValidationGateDTO {
  id: number
  name: string
  tool: string
  status: 'pass'|'warn'|'block'
  issues: ValidationIssue[]
  durationMs: number
}
interface DiffLineDTO { kind: 'ctx'|'add'|'del'; text: string }

// types/agent.ts
type OperationStatus = 'executed'|'pending'|'retrying'|'failed'|'unknown'
interface ExecutionRecordDTO {
  operationId: string
  actionName: string
  params: Record<string, unknown>
  status: OperationStatus
  receipt?: string
}

// types/api.ts
interface ApiResponse<T> { code: number; data: T; message: string; traceId?: string }
```

---

## 第九部分 API 对接层

### 9.1 api/ 文件与主要函数

| 文件 | 主要函数 | 后端端点（对应方案第十部分） |
|---|---|---|
| `ontology.ts` | `getOntologies`, `getObjectTypes`, `createObjectType`, `updateObjectType`, `publishOntology`, `rollback` | `/api/v1/ontologies`, `/api/v1/object-types`, `/api/v1/ontologies/{id}/versions` |
| `object.ts` | `getObject`, `queryObjects`, `traverseLinks` | `/api/v1/ontologies/{rid}/objects/{type}/{pk}` |
| `query.ts` | `runCypher`, `runSparql` | `/api/v1/query/cypher`, `/api/v1/query/sparql` |
| `cq.ts` | `getCqs`, `runCoverage`, `adoptSuggestion` | `/api/v1/cqs`, `/api/v1/cqs/{id}/coverage` |
| `validation.ts` | `runValidation`, `getZones`, `getDiff`, `submitPublish` | `/api/v1/validation`, `/api/v1/ontologies/{id}/publish` |
| `datasource.ts` | `listSources`, `testConnection`, `saveMapping`, `preview` | `/api/v1/datasources`, `/api/v1/mappings` |
| `knowledge.ts` | `ask`, `extract`, `getGraph`, `openSource` | `/api/v1/knowledge/ask`, `/search`, `/extract` |
| `action.ts` | `listActions`, `proposeAction`, `executeAction`, `getStatus` | `/api/v1/actions/{id}/propose`, `/execute`, `/status/{operationId}` |
| `ai.ts` | `chatStream`（SSE）, `generateCandidates`, `checkCoverage` | `/api/v1/ai/chat`, `/ai/generate` |

### 9.2 请求封装约定（`request.ts`）

- 统一 baseURL、超时、token 注入（`Authorization: Bearer`）；
- 响应拦截器：解包 `ApiResponse<T>`；业务错误码映射（未授权 → 登录页、禁止 → 无权限提示、校验失败 → toast）；
- SSE 单独用 `fetch` + `ReadableStream`，不走 axios；
- 所有写操作带 `Idempotency-Key`（对应方案 operation_id 幂等约定）。

---

## 第十部分 开发顺序（对应实施路线图）

| 阶段 | 交付组件 | 可演示能力 |
|---|---|---|
| **Phase 0**（POC） | `tokens.css`、`OntButton/Tag/Card/StatCard`、`DefaultLayout`+`AppHeader/Sidebar`、`OntologyCanvas` 最小版（静态节点+连线） | 画布渲染 10 类静态本体 |
| **Phase 1**（控制平面 MVP） | `ObjectTree`、`PropertyPanel`、`ModelToolbar`、`AiAssistantPanel`、`Cq*` 全套、`Validation*` 全套、`Zone*`、`useOntology/Canvas/Validation/Permission`、对应 Store | 建模→校验→CQ→发布闭环可用 |
| **Phase 2**（数据与知识） | `DataCenterView` 全套、`KnowledgeCenterView` 全套、`SourceRef`、`LineageLink`、`MiniGraph`、`useAiChat/Polling/SourceTrace` | 数据到对象、文档到知识的可追溯链路 |
| **Phase 3**（运行与应用） | `AgentCenterView` 全套、`AssemblyCenterView` 全套、`ExecutionTable`、`ChatDevPanel`、`ExportPackageCard`、`useZoneGuard` | Action 执行 + 应用装配与导出 |
| **Phase 4**（平台化） | `GlobalSearch`、`NotificationCenter`、`DesignSystemView`、语义漂移/覆盖缺口可视化、多租户界面适配 | 完整产品化 |

**优先级规则**：P0 = 其他组件的依赖（base 层 + 布局 + Store）；P1 = Phase 1~2 核心业务组件；P2 = Phase 3~4 增强组件。

---

## 第十一部分 验收与 Done 定义

1. **类型安全**：`tsc --noEmit` 零错误；无 `any`；Props/Emits 全部有类型声明。
2. **设计一致性**：组件内无硬编码颜色/间距；全部使用 `tokens.css` 变量；三区色语义正确。
3. **权限正确**：所有写操作经 `usePermission` 校验；生产区只读；破坏性变更有二次确认。
4. **可访问性**：交互元素有 `aria-label`；键盘可完成主要操作；焦点态可见。
5. **性能**：画布 500 节点下首屏 < 2s、交互无卡顿；列表分页/虚拟滚动；轮询可取消。
6. **可测试**：核心 composable 与 Store 有单测（Vitest）；组件有 Storybook 故事（至少 base 层全覆盖）。
7. **API 契约**：所有请求类型与后端 DTO 对齐；错误态/空态/加载态齐备。

---

## 附：组件数量统计

| 分层 | 数量 | 说明 |
|---|:---:|---|
| 布局 + 全局 | 9 | DefaultLayout、Header、Sidebar 等 |
| base 原子组件 | 16 | 对 Element Plus 二次封装 |
| common 业务通用 | 17 | 三区、校验、AI、溯源、画布通用件 |
| 建模域 | 6 | 含核心 OntologyCanvas |
| CQ / 校验 / 数据 / 知识 / Agent / 装配域 | 约 30 | 按界面分组 |
| 页面级 View | 9 | 对应 9 个界面 |
| composables | 8 | 逻辑复用 |
| Pinia stores | 11 | 按域拆分 |

> **分工建议**：base + 布局 1 人（P0，先行）；建模域 2 人（画布最复杂，需单独攻坚）；CQ/校验 1 人；数据/知识 1 人；Agent/装配 1 人；类型/API/Store 由架构负责人统一定义后并行开发。

---

> **免责声明**：本清单基于 UI/UE 原型与技术方案编制，组件粒度与命名可按团队习惯调整；实际开发请以接口联调结果为准。
