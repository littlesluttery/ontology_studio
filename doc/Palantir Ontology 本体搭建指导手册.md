# Palantir Foundry Ontology 本体搭建指导手册

> **文档来源**：Palantir 官方文档 [核心概念](https://www.palantir.com/docs/zh/foundry/ontology/core-concepts) 及其链接的各个子页面（Object 类型、属性、链接类型、操作类型、共享属性、函数、接口、Object 视图、权限、保存更改等）。
>
> **说明**：原文为 Palantir 使用 AIP 从英文机器翻译而来，官方标注"翻译准确性尚未经过验证"。本手册在整理时对术语做了统一（如 Ontology=本体、Object type=对象类型、Link type=链接类型、Action type=操作类型），操作步骤忠实于原文。
>
> **适用对象**：需要在 Foundry 中从零搭建本体的建模人员、数据工程师、Ontology 治理委员会成员。
>
> **整理日期**：2026-12-05

---

## 目录

- [第一部分：理解本体（概念基础）](#第一部分理解本体概念基础)
- [第二部分：搭建前的准备](#第二部分搭建前的准备)
- [第三部分：搭建流程总览](#第三部分搭建流程总览)
- [第四部分：逐步搭建操作指南](#第四部分逐步搭建操作指南)
  - [步骤 1：创建对象类型](#步骤-1创建对象类型)
  - [步骤 2：配置属性与共享属性](#步骤-2配置属性与共享属性)
  - [步骤 3：创建链接类型](#步骤-3创建链接类型)
  - [步骤 4：创建操作类型](#步骤-4创建操作类型)
  - [步骤 5：（可选）创建函数](#步骤-5可选创建函数)
  - [步骤 6：（可选）创建接口](#步骤-6可选创建接口)
  - [步骤 7：配置 Object 视图](#步骤-7配置-object-视图)
  - [步骤 8：保存更改到 Ontology](#步骤-8保存更改到-ontology)
- [第五部分：权限与治理](#第五部分权限与治理)
- [第六部分：命名与 ID 规范速查](#第六部分命名与-id-规范速查)
- [第七部分：故障排除](#第七部分故障排除)
- [第八部分：最佳实践清单](#第八部分最佳实践清单)
- [附录：官方文档链接汇总](#附录官方文档链接汇总)

---

## 第一部分：理解本体（概念基础）

### 1.1 什么是本体

**本体（Ontology）是对世界的分类。** 在 Foundry 中，本体是组织的**数字孪生体**，是一个丰富的**语义层**，位于集成到 Foundry 中的数字资产（数据集和模型）之上。

Foundry Ontology 通过将数据集和模型映射到**对象类型、属性、链接类型和操作类型**，创建一个组织世界的完整图景。

> 关键理解：本体不是抽象的数据模型，而是把每个本体概念**映射到组织的实际数据**，使这些数据资产能够驱动真实世界的应用程序。

### 1.2 四大核心构件

| 构件 | 定义 | 类比 |
|------|------|------|
| **Object 类型（对象类型）** | 定义一个真实世界实体或事件的模式（schema） | 数据集 |
| **属性（Property）** | 定义对象类型的特征 | 数据集的列 |
| **链接类型（Link type）** | 定义两个对象类型之间的关系 | 两个数据集之间的合并 |
| **操作类型（Action type）** | 定义如何修改对象类型（含副作用行为） | —— |

### 1.3 本体与数据集的概念对照

| 数据集 | Ontology |
|--------|----------|
| 数据集 | Object 类型 |
| 行 | Object |
| 列 | 属性 |
| 字段值 | 属性值 |
| 合并 | 链接类型 |

### 1.4 相关术语

- **Object（对象 / 对象实例）**：对象类型的单个实例，对应一个真实世界的实体或事件。例如 `Employee` 类型下的 "Melissa Chang"。
- **对象集（Object set）**：多个对象实例的集合。例如"所有资深员工"。
- **属性值（Property value）**：某个对象上某属性的具体值。例如员工 "Melissa Chang" 的 `员工编号` = "11502"。
- **链接（Link）**：两个对象之间某关系的单个实例。例如 "Melissa Chang → Acme, Inc." 是 `Employee → Employer` 链接类型的一个实例。
- **共享属性（Shared property）**：可在多个对象类型上复用的属性，用于一致性建模和集中管理元数据。
- **函数（Function）**：一段基于代码的逻辑，接受输入参数并返回输出，与本体原生集成。
- **接口（Interface）**：描述对象类型"形状"和功能的本体类型，提供多态性。
- **Object 视图（Object view）**：与特定 Object 相关的所有信息和工作流的中心枢纽。

---

## 第二部分：搭建前的准备

### 2.1 权限准备（重要）

本体资源的授权模型正在从**数据源衍生权限（传统）**迁移到 **Ontology 角色（新方法，将成默认）**。Ontology 角色尚未普遍提供给所有客户，需联系 Palantir 代表确认。

**Ontology 角色（四种）**：

| 角色 | 权限 |
|------|------|
| `Ontology Owner` | 可编辑本体资源，并完全控制其安全性与共享 |
| `Ontology Editor` | 可编辑本体资源 |
| `Ontology Viewer` | 可查看本体资源，但不能编辑 |
| `Ontology Discoverer` | 只能查看资源名称和元数据，不含模式（schema） |

> **最佳实践**：定义一个负责整个本体的可信用户组（即 **Ontology 治理委员会**），并为该组授予整个 Ontology 的 `Ontology Owner` 角色。
>
> 新创建的资源，创建者自动成为该资源的 `Ontology Owner`，其他所有用户默认为 `Ontology Viewer`。

### 2.2 数据准备

- 本体中的 Object 由**支持数据源（backing datasource）**填充属性值，因此需提前准备好数据集。
- 支持数据源**不能包含 `MapType` 或 `StructType` 列**。
- **一个数据源只能用于支持一个 Object 类型**（重复会报 `Phonograph2:DatasetAndBranchAlreadyRegistered` 错误）。
- 在指派主键前，**务必检查数据集中的重复值**——主键必须对每条记录唯一。

### 2.3 规划建议

搭建前先在纸面/白板上明确：
1. 有哪些核心业务实体（→ 对象类型）
2. 每个实体的关键特征（→ 属性，哪些可共享）
3. 实体之间的关系及基数（→ 链接类型）
4. 用户需要对实体做哪些操作（→ 操作类型）
5. 需要哪些代码逻辑（→ 函数）
6. 哪些对象类型有共同形状（→ 接口）

---

## 第三部分：搭建流程总览

```
准备数据源与权限
      ↓
① 创建对象类型（Object type）
      ↓
② 配置属性（Property）/ 共享属性（Shared property）
      ↓
③ 创建链接类型（Link type）
      ↓
④ 创建操作类型（Action type）
      ↓
⑤（可选）创建函数（Function）
      ↓
⑥（可选）创建接口（Interface）
      ↓
⑦ 配置 Object 视图
      ↓
⑧ 保存更改到 Ontology（Save changes）
```

> 注意：在 Ontology 管理器中的所有更改都是**本地暂存**状态，必须通过"保存"才会对他人可见并反映到应用中。

---

## 第四部分：逐步搭建操作指南

### 步骤 1：创建对象类型

有两种方式：**使用分步指导助手（推荐）** 或 **手动创建**。

#### 方式 A：使用助手创建（推荐）

1. 从主页标题选择 **新建 Object 类型** 按钮，出现 **创建新 Object 类型** 助手。

2. **选择支持数据源**
   - 若 Foundry 中已有数据，选择它：系统会自动填充元数据，并把每一列映射为一个属性（可在下一步丢弃不需要的属性）。
   - 若没有现有数据源，可选择"无数据源继续"：系统会提示选择一个位置保存空数据集（Object Storage v1 下此选项不可用）。
   - 由于 Object 的权限由其支持数据源的位置决定，需注意位置选择。

3. **填写 Object 类型元数据**
   - **显示名称**：用户应用中显示的名称。
   - **复数显示名称**：显示多个对象时的名称。
   - **描述**：说明文字（会出现在 Object Explorer 搜索结果中）。
   - **图标**：自定义图标和颜色。
   - **组**：选择该类型是否属于某个组（用于组织/筛选对象类型）。

4. **创建属性**
   - 每个对象类型**至少需要一个属性**（因为需要主键）。
   - 若选了现有数据源，列会被自动映射，可在此步丢弃。
   - 需要高级配置的属性类型（如媒体 media）不能在助手中生成，需退出后添加。

5. **配置主键和标题键**
   - **标题键**：作为对象显示名称的属性。例如选 `full name` 作为 `Employee` 的标题键，则显示 "Melissa Chang"。
   - **主键**：唯一标识每个实例的属性。支持数据源中每行必须有不同值。例如用 `employee ID` 标识唯一员工。
   - **主键必须确定性**：应定义为单列或多列的函数，避免编号行或随机键，否则在搭建运行之间主键变化会导致编辑丢失、链接消失。
   - Object Storage v2 下重复主键会导致 Funnel 批处理管道错误、搭建失败；v1（Phonograph）虽显示成功，但可能造成意外更改。

6. **（可选）生成操作**
   - Object Storage v1 下此步不可用。
   - 可生成一组标准操作来编辑该类型对象，并指派可运行的用户/组。

7. **完成**：选择 **创建**（此时仅暂存，未保存），随后按[步骤 8](#步骤-8保存更改到-ontology)保存。

#### 方式 B：手动创建

若在助手完成前退出（点到"创建"），会进入概览页，此时可手动补全：

1. **添加元数据**：显示名称、复数显示名称、**别名**（搜索关键词）、描述、**组**、**ID**、图标、支持数据源。
2. **添加组**：从现有组添加、输入名称新建、或移除。组可在 Ontology 管理器搜索栏和 Object Explorer 主页中搜索/筛选。
3. **添加支持数据源**：在概览页属性部分选"新建"进入属性编辑器 → "添加支持数据源"。
4. **添加新属性**：属性编辑器右侧"属性"窗格选"添加"。
5. **映射属性到数据**（三种方式）：
   - 将列映射为**新属性**：左侧数据源窗格悬停列 → "添加为新属性"。
   - 将列映射到**现有属性**：悬停未映射列 → "添加为新属性"，若已有匹配属性 ID 则自动映射。
   - 将属性映射到列：右侧属性窗格悬停属性 → "映射到列" → 选择列。
   - 批量：数据源名称旁"将所有未映射列添加为新属性"。
6. **配置主键和标题键**：在属性编辑器中选择属性，勾选"主键"/"标题键"选项。
   - 更改主键时系统会提示删除所有现有编辑（编辑永久附加到主键值）。

#### 创建后：配置 API 名称

新对象类型和属性会自动从显示名称推断 API 名称，可修改：

- 对象类型 API 名称 → 概览页编辑；属性 API 名称 → 属性编辑器编辑。
- 详见[第六部分命名规范](#第六部分命名与-id-规范速查)。

---

### 步骤 2：配置属性与共享属性

#### 2.1 属性基础

- **属性**是对现实世界实体或事件特征的模式定义。
- 例：`Employee` 类型可有 `员工编号`、`起始日期`、`角色` 等属性；某员工对应的属性值为 "11502"、"2016年10月9日"、"软件工程师"。

#### 2.2 共享属性（Shared properties）

> 注意：共享属性并非在所有 Foundry 注册中可用，需联系 Foundry 代表。

**定义**：可在 Ontology 中用于多个对象类型的属性。

**作用**：
- 实现对象类型之间的一致性数据建模。
- 集中管理属性元数据（虽然元数据共享，但底层 Object 数据不共享）。

**示例**：`Employee` 和 `Contractor` 都有 `start date` 属性。创建一个 `start date` 共享属性并用于两者，即可在一处更新元数据，不必逐个对象类型修改。

**标识**：对象的共享属性在其名称旁显示一个**地球图标**。

**权限**：更改共享属性需对该共享属性有 `Ontology Editor` 权限，并对要添加它的对象类型有 `Ontology Editor` 权限。

---

### 步骤 3：创建链接类型

#### 3.1 入口（两种方式）

- 主页标题的链接类型卡片 → **新建链接类型**；或
- 导航到目标 Object 类型 → 概览页的链接类型图 → **创建新链接类型**。

> 注意：**不支持跨不同 Ontology 的对象类型之间的链接**，这种情况应使用共享 Ontology。链接也可以存在于同一类型的两个对象之间（如 `Direct Report ↔ Manager`）。

#### 3.2 配置项（保存前必须完成）

1. **ID**
   - 唯一标识符，主要用于在配置应用时引用该链接。
   - 只能包含小写字母、数字、短划线；**首字符必须是小写字母**。
   - **一旦保存不可更改**。

2. **Object 类型**：选择要链接到起始对象类型的对象类型。

3. **基数（Cardinality）**——共四种：

   | 基数 | 含义 |
   |------|------|
   | 一对一 | 一个 A 链接到一个 B（仅表示预期关系，不强制一对一映射） |
   | 一对多 | 一个 A 可以链接到多个 B |
   | 多对一 | 多个 A 可以链接到一个 B |
   | 多对多 | 一个 A 可链接多个 B，一个 B 也可链接多个 A |

   - 多对多基数需上传一个包含两侧对象主键所有链接组合的**支持数据源**。
   - 多对多且需要用户编辑/回写链接时，必须有支持数据源。

4. **键（Key）**
   - 一对一 / 一对多：一侧的**外键属性**必须引用另一侧的**主键属性**。例如 `Flight` 上的 `assigned aircraft ID`（外键）匹配 `Aircraft` 的 `Aircraft ID`（主键）时建立链接。
   - 多对多：选择链接类型支持数据源中映射到两侧对象主键的列。
   - 若主键属性的基本类型与数据源中映射列的类型不同，会报错阻止保存。

5. **显示名称**：填写每一侧的显示名称。例：`Flight` 侧指向 `Aircraft`，可命名为 `Assigned Aircraft`。

6. **复数显示名称**：基数为"多"的一侧还需填复数显示名称。例：从 `Aircraft` 到 `Flight` 的链接，复数名可设为 `Scheduled Flights`。

7. **API 名称**：代码中引用链接类型时使用。
   - 必须以小写字符开头、仅含字母数字、使用驼峰命名法（camelCase）。
   - 在与同一对象类型关联的所有链接类型中必须唯一。
   - 例：链接类型 `Aircraft` 侧 API 名为 `assignedAircraft`，则 `Flight.assignedAircraft.get()` 返回链接的 Aircraft 对象。

配置完成后按[步骤 8](#步骤-8保存更改到-ontology)保存。

#### 3.3 故障排除

- 若报 `Phonograph2:DatasetAndBranchAlreadyRegistered`：该支持数据源已被本体中其他链接类型使用，无法重复使用。

---

### 步骤 4：创建操作类型

**操作（Action）** 是基于用户定义逻辑、更改一个或多个对象属性的**单一事务**。操作类型定义用户可一次性执行的一组更改/编辑，以及提交时的**副作用行为**。

**完整示例**：创建 `指派员工` 操作类型，定义如何更改某 `Employee` 的 `角色` 属性值：
- 要求参数定义，让用户以标准化形式输入新角色；
- 包含自动创建 `Employee` 与新 `Manager` 之间链接的规则；
- 包含通知副作用（通知旧经理和新经理）；
- 验证授权员工（如 HR）才能执行。

#### 4.1 前置条件

- 要让用户执行操作，需额外配置编辑权限（见 [allow-editing](https://www.palantir.com/docs/zh/foundry/object-link-types/allow-editing/)）。
- Object Storage V1（Phonograph）：必须创建**数据输出数据集**。
- Object Storage V2：用户必须通过**切换按钮启用编辑**。

#### 4.2 入门教程：创建一个"更改工单优先级"操作

官方教程使用一个 `Demo Ticket` 对象类型（属性：`Ticket ID`、`Title`、`Status`、`Priority`），目标是把优先级改为 `P0`/`P1`/`P2`，且仅允许状态为 `Open` 的工单。

1. **新建操作类型**：Ontology 管理器 → 左侧边栏 **操作类型** → 右上角 **新建操作类型**。

2. **配置基本规则**：输入**显示名称** → 选择 **更改对象** 选项并设为 **修改** → 选择 `Demo Ticket` 对象类型 → 点 **添加属性** 添加 `Priority` → 点右下角 **创建**。

3. **补充配置**：在 **概览** 选项卡添加**描述**；在 **规则** 选项卡添加要修改的其他属性。

4. **编辑参数（表单选项卡）**
   - 规则会自动创建 `Ticket` 和 `Priority` 参数。
   - 选 `Priority` 参数，把约束从"用户输入"改为"多选"，添加 `P0`、`P1`、`P2` 作为选项。

5. **添加提交条件**
   - 侧边栏 **安全性和提交条件** 选项卡 → 提交条件部分 → **执行** 中选 **条件**。
   - 用 **参数** 条件模板：对 `Ticket` 参数的 `Ticket Status` 属性设条件，操作符"等于"，值 `Open`。
   - 添加**失败消息**，让用户知道操作为何失败。

6. **将操作添加到 Object 视图**
   - 进入 `Demo Ticket One` → 编辑对象视图 → 顶部添加新微件 → 选 **操作** 微件。
   - 侧边栏 **添加项目** → 从 Ontology 管理器复制**操作 RID** 粘贴到操作 RID 字段 → 标签命名"更改工单优先级"。
   - 配置表单：在 **默认值** 下 **添加项目** → 输入 `Ticket` 参数的参数 ID（如 `ticket`）→ 值类型选 **环境变量** → 选 **当前对象** → 显示选项改为 **隐藏**（防止用户改其他工单）。

7. **应用操作**：访问开放工单 → 点"更改工单优先级"按钮 → 表单出现（显示提交条件约束）→ 选优先级 → 提交 → 对象视图更新。对已关闭工单则会被提交条件拦截。

#### 4.3 用户编辑与数据源更新的冲突解决

当同一对象实例同时从输入数据源和用户编辑收到数据时，需通过冲突解决策略处理：

- 策略 1：**应用用户编辑**（默认）
- 策略 2：**应用最近值**（有限测试版）

详见 [object-edits/how-edits-applied](https://www.palantir.com/docs/zh/foundry/object-edits/how-edits-applied/)。

---

### 步骤 5：（可选）创建函数

**函数**使代码作者能编写在操作环境（如仪表盘和应用）中快速执行的逻辑，支持决策过程，逻辑在服务器端隔离环境中执行。

函数对基于 Foundry Ontology 编写逻辑提供**一流支持**：支持读取各对象类型的属性、遍历链接、灵活进行本体编辑。

**常见用例**：
- 返回对象集或变量值供 Workshop 使用。
- 在 Workshop 派生列中显示变换值。
- 聚合对象类型值显示为 Workshop 图表。
- 通过**函数支持操作**表达对 Ontology 的复杂编辑（更新多个对象）。
- 在后端运行逻辑返回信息给 Slate 前端。
- 在 Quiver 中计算自定义指标/聚合。
- 通过**外部函数**查询外部系统丰富本体对象。

**支持语言**：TypeScript、Python（Beta）。

**语言功能支持对照（节选）**：

| 功能 | TypeScript | Python |
|------|:---:|:---:|
| Ontology Object 访问 / 编辑 | ✅ | ✅ |
| Workshop 中查询 | ✅ | ✅ |
| Pipeline Builder 中使用 | ❌ | ✅ |
| 模型内嵌函数 | ✅ | ❌ |
| 语义搜索 | ✅ | ❌ |
| 外部 API 调用 | ✅ | ❌ |
| 无服务器执行 | ✅ | ✅ |
| 部署执行 | ❌ | ✅ |
| API 网关调用 / Marketplace | ✅ | ❌ |

**超时限制**：无服务器函数和部署函数均为总计 60 秒墙钟时间（无服务器含 30 秒 CPU + 30 秒网络延迟缓冲）。

**入门**：[TypeScript 入门](https://www.palantir.com/docs/zh/foundry/functions/getting-started/) / [Python 入门](https://www.palantir.com/docs/zh/foundry/functions/python-getting-started/)。

> 注意：函数的更改只能在**函数库**中进行，不能在 Ontology 管理器中进行（可从管理器中的函数实体视图导航到函数库）。

---

### 步骤 6：（可选）创建接口

> 接口处于**测试阶段**，平台支持程度不一。

**接口（Interface）** 是描述对象类型"形状"及功能的 Ontology 类型，提供对象类型的**多态性**，允许对具有共同形状的对象类型进行一致的建模和交互。

**组成**：共享属性、接口链接类型、元数据。一个接口可由多个对象类型实现，接口之间可相互扩展（组合性）。

#### 对象类型 vs 接口

| | 对象类型 | 接口 |
|--|---------|------|
| 性质 | 具体 | 抽象 |
| 架构 | 共享/本地属性定义 | 仅共享属性定义 |
| 数据源 | 由数据集支持 | 不由数据集支持 |
| 实例化 | 可实例化为对象 | 不可实例化 |
| 视觉 | 实线图标 | 虚线图标 |

#### 两种概念类型

- **功能接口**：代表一种独特功能并促进复用。例如 `Schedulable Resource` 接口，实现它的对象类型可以是 `Employee`、`Conference room`、`Equipment`。
- **抽象对象接口**：代表多个共享共同属性和链接的对象类型的"超类型"。例如 `Employee` 接口含 `Name`、`Email`、`Start Date` 属性和 `Lead/Manager` 链接，由 `Full Time Employee`、`Intern`、`Contractor` 实现。

**示例**：`Facility` 抽象接口含 `Latitude`、`Longitude`、`Facility Identifier` 三个共享属性，应用于 `Runway` 和 `Airport` 对象类型。应用可用接口属性与任何实现者交互；新增 `Weather Station` 时无需改代码。

**权限**：通过 Ontology 角色设置。

**支持情况**：
- ✅ 已支持：Ontology Manager（定义/编辑/实现）、Marketplace（打包安装）。
- 🔧 开发中：Ontology SDK（因语言而异）、Object Set Service、Actions（以接口为输入）。
- ❌ 尚未支持：Functions。

**开始使用**：[创建接口](https://www.palantir.com/docs/zh/foundry/interfaces/create-interface/) / [扩展接口](https://www.palantir.com/docs/zh/foundry/interfaces/extend-interface/) / [实现接口](https://www.palantir.com/docs/zh/foundry/interfaces/implement-interface/)。

---

### 步骤 7：配置 Object 视图

**Object 视图**是与特定 Object 相关的所有信息和工作流的**中心枢纽**，包括：
- 关于对象的关键信息（如机场名称、城市、位置）
- 链接的对象
- 相关指标
- 分析、仪表盘和应用程序
- 工作流的链接（如飞机延误操作工作流程）
- 时间线（如到达和出发航班）

在[步骤 4](#步骤-4创建操作类型)中我们已经演示了如何把"操作"微件添加到 Object 视图。配置完成后需**保存并发布对象视图**。

---

### 步骤 8：保存更改到 Ontology

在 Ontology 管理器中所做的任何更改都以**工作（暂存）状态**本地存储。要让更改对他人可见并反映到应用中，必须保存：

1. 从应用程序右上角标题选择 **保存**。
2. 打开 **审核编辑** 对话框，审核所有更改。
3. 选择 **保存**，更新 Ontology。

#### 处理错误和警告

- 若 **保存** 按钮变灰：滚动查看行内错误消息，或在 **审核编辑** 对话框顶部 **错误** 选项卡查看。
- **错误必须处理**才能保存；**警告**不阻止保存（在"警告"选项卡查看）。
- 可用快捷方式导航到需编辑的资源再保存。
- 对函数的更改只能在函数库中进行。

#### 处理更新和合并冲突

- 若开始编辑后 Ontology 被其他用户保存，"保存"按钮可能变灰 → 在审核编辑对话框顶部选 **更新**，合并他人更改。
- 出现合并冲突时，可选择保留 Ontology 最新版本，或用自己工作状态的更改覆盖。

#### 放弃更改

- 单个资源：审核编辑对话框中悬停条目 → 回收站图标。
- 全部：右上角标题 **放弃**，或审核编辑对话框底部 **放弃**。

#### 响应破坏性更改警告

对对象类型及其属性的编辑可能对依赖它们的应用产生破坏性影响；若对象类型启用了数据输出，编辑时要格外小心以免删除编辑历史。阅读警告后需**输入编辑的实体名称**才能继续保存。

#### 保存失败

若后台服务出错，会弹出 toast 消息，末尾打印错误名（前缀 `OntologyMetadata:` 或 `Phonograph2:`）。可在文档中搜索该错误名查看解决方法。

---

## 第五部分：权限与治理

### 5.1 两种授权模型

| 模型 | 说明 | 状态 |
|------|------|------|
| **Ontology 角色**（新） | 直接应用于每个 Ontology 资源，与支持数据源无关 | 新改进方案，将成默认；尚未普遍提供 |
| **数据源衍生权限**（传统） | 依赖对象类型的支持数据源权限，创建 1:1 依赖；对象类型必须有支持数据集 | 未来支持会减少并最终移除 |

> **建议尽快迁移到 Ontology 角色**，以明确"配置本体资源"与"搭建支持数据管道"的职责分工。

### 5.2 各资源的编辑权限（Ontology 角色模型）

- **对象类型及其属性**：需对对象类型有 `Ontology Editor`；若要映射数据源/列到属性，还需对数据源有 `Viewer`。
- **共享属性**：需对共享属性有 `Ontology Editor`，并对要添加的对象类型有 `Ontology Editor`。
- **链接类型**：对两侧引用的对象类型有 `Ontology Viewer`，对链接类型本身有 `Ontology Editor`；若涉及合并表更改，还需对合并表数据源有 `Viewer`。
- **操作类型**：至少对操作类型有 `Editor`（直接或从 Ontology 层级继承），并对操作可生成编辑的所有对象类型有 `Ontology Editor`（含创建/修改/删除规则引用的对象类型、链接规则连接的端点对象类型、函数支持操作中编辑的对象类型、操作日志对象类型）。

### 5.3 数据源衍生权限（传统）要点

- 查看：对支持数据源有 `Viewer` 权限即可查看对应对象/链接类型。
- 编辑对象类型：需对支持数据源有 `Editor`。
- 编辑链接类型：需对支持数据源有 `Editor`，对两侧对象类型的数据源有 `Viewer`。
- 修改操作类型：需是 `Ontology管理员` 组成员；运行操作需对所有编辑的对象类型有 `Viewer`。
- 在 Ontology 管理器做任何更改：必须是 `Ontology管理员` 组成员。
- **删除支持数据集**：若对象类型的支持数据集被永久删除，该对象类型成为"孤立"，用户失去所有编辑权限，Ontology 会自动删除孤立对象类型。

---

## 第六部分：命名与 ID 规范速查

### 6.1 必填字段（保存校验）

**对象类型**：ID、显示名称、复数显示名称、支持数据源、API 名称。

**属性**：属性 ID、属性显示名称、支持列、属性 API 名称、标题键、主键。

### 6.2 ID 规则

| 项目 | 规则 |
|------|------|
| **对象类型 ID** | 小写字母、数字、破折号；以字母开头；所有对象类型中唯一 |
| **属性类型 ID** | 大小写字母、数字、破折号、下划线；以字母开头；同类型内唯一 |
| **链接类型 ID** | 小写字母、数字、短划线；首字符必须是小写字母；保存后不可更改 |

> ⚠️ ID 一旦保存并在应用中被引用，任何更改都会破坏应用。

### 6.3 API 名称规则

| 项目 | 规则 |
|------|------|
| **对象类型 API 名称** | 大写字母开头；仅字母数字；PascalCase（如 `ThisExampleName`）；所有对象类型中唯一 |
| **属性 API 名称** | 小写字母开头；仅字母数字；camelCase（如 `thisExampleName`）；同类型内唯一；有效 Unicode |
| **链接类型 API 名称** | 小写字符开头；仅字母数字；camelCase；与同一对象类型关联的所有链接类型中唯一 |

**保留关键字**（不可用于 API 名称）：
`ontology`、`object`、`property`、`link`、`relation`、`rid`、`primaryKey`、`typeId`、`ontologyObject`

---

## 第七部分：故障排除

| 错误 / 现象 | 原因 | 解决办法 |
|-------------|------|----------|
| `Phonograph2:DatasetAndBranchAlreadyRegistered` | 支持数据源已被本体中另一对象类型/链接类型使用 | 换用未被占用的数据源；一个数据源只能支持一个对象类型 |
| Object Storage v2 搭建失败 | 重复主键导致 Funnel 批处理管道错误 | 确保主键对每条记录唯一，指派前检查重复 |
| Object Storage v1 更新显示成功但结果异常 | 重复主键造成意外更改 | 检查主键唯一性 |
| 编辑丢失、链接消失 | 主键非确定性，搭建间变化 | 将主键定义为单列/多列的函数，避免行号或随机键 |
| 主键类型与链接数据源列类型不符 | 多对多链接映射类型不同 | 统一主键属性与数据源列的基本类型 |
| 保存按钮变灰 | 存在错误或他人已保存更改 | 查看"错误"选项卡；点"更新"合并他人更改 |
| 无法编辑某资源 | 权限不足 | 检查 Ontology 角色 / 数据源权限 |
| 属性类型（如媒体）无法在助手中生成 | 需高级配置 | 退出助手后在属性编辑器中添加 |
| 对象类型变"孤立"被自动删除 | 支持数据集被永久删除 | 避免删除仍在使用的支持数据集 |

---

## 第八部分：最佳实践清单

1. **先规划再动手**：先画清对象、属性、关系、动作，不要边建边想。
2. **主键必须唯一且确定性**：用业务键或列的函数，杜绝行号/随机键；指派前查重。
3. **一数据源一对象类型**：避免复用导致注册冲突。
4. **优先用指导助手创建对象类型**，复杂属性（媒体等）再手动补。
5. **复用共享属性**：多处出现的同名字段（如 `start date`）建成共享属性，集中维护元数据。
6. **善用组（Group）** 组织对象类型，便于搜索与筛选。
7. **尽早迁移到 Ontology 角色**，建立 Ontology 治理委员会并授予 `Ontology Owner`。
8. **用提交条件和失败消息**约束操作，保证数据质量与用户体验。
9. **把操作挂到 Object 视图**，让用户在实际工作流中触达。
10. **接口用于多态复用**：功能接口/抽象对象接口减少重复建模；注意 Functions 暂不支持接口。
11. **每次改动后显式保存**，关注错误/警告和破坏性更改提示。
12. **ID 与 API 名称一次定好**：保存后不可随意更改，否则破坏应用。

---

## 附录：官方文档链接汇总

### 概念类
- [核心概念](https://www.palantir.com/docs/zh/foundry/ontology/core-concepts/)
- [Ontologies 概述](https://www.palantir.com/docs/zh/foundry/ontologies/ontologies-overview)
- [Object 类型概览](https://www.palantir.com/docs/zh/foundry/object-link-types/object-types-overview/)
- [属性概览](https://www.palantir.com/docs/zh/foundry/object-link-types/properties-overview/)
- [共享属性概览](https://www.palantir.com/docs/zh/foundry/object-link-types/shared-property-overview/)
- [链接类型概览](https://www.palantir.com/docs/zh/foundry/object-link-types/link-types-overview/)
- [操作类型概览](https://www.palantir.com/docs/zh/foundry/action-types/overview/)
- [函数概览](https://www.palantir.com/docs/zh/foundry/functions/overview/)
- [接口概览](https://www.palantir.com/docs/zh/foundry/interfaces/interface-overview/)
- [Object 视图概览](https://www.palantir.com/docs/zh/foundry/object-views/overview/)

### 操作类
- [创建 Object 类型](https://www.palantir.com/docs/zh/foundry/object-link-types/create-object-type/)
- [创建链接类型](https://www.palantir.com/docs/zh/foundry/object-link-types/create-link-type/)
- [操作类型入门](https://www.palantir.com/docs/zh/foundry/action-types/getting-started/)
- [保存对 Ontology 的更改](https://www.palantir.com/docs/zh/foundry/ontology-manager/save-changes/)
- [创建接口](https://www.palantir.com/docs/zh/foundry/interfaces/create-interface/)
- [扩展接口](https://www.palantir.com/docs/zh/foundry/interfaces/extend-interface/)
- [实现接口](https://www.palantir.com/docs/zh/foundry/interfaces/implement-interface/)
- [函数 TypeScript 入门](https://www.palantir.com/docs/zh/foundry/functions/getting-started/)
- [函数 Python 入门](https://www.palantir.com/docs/zh/foundry/functions/python-getting-started/)

### 权限与治理
- [Ontology 权限](https://www.palantir.com/docs/zh/foundry/ontologies/ontology-permissions/)
- [迁移到 Ontology 角色](https://www.palantir.com/docs/zh/foundry/ontology-manager/ontology-roles-migration/)
- [允许编辑数据](https://www.palantir.com/docs/zh/foundry/object-link-types/allow-editing/)
- [操作权限](https://www.palantir.com/docs/zh/foundry/action-types/permissions/)

### 参考
- [API 名称与 API 对象/链接](https://www.palantir.com/docs/zh/foundry/functions/api-objects-links/)
- [用户编辑如何应用 / 冲突解决](https://www.palantir.com/docs/zh/foundry/object-edits/how-edits-applied/)
- [操作日志](https://www.palantir.com/docs/zh/foundry/action-types/action-log/)

---

> **免责声明**：本手册基于 Palantir 公开文档的机器翻译整理，文档内容可能随产品版本更新而变化，具体操作请以 Palantir 官方最新文档为准。部分功能（如共享属性、Ontology 角色、接口）可能需联系 Palantir 代表开通。
