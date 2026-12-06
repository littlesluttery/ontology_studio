# 公安案件侦查示例数据（上传说明）

配套本体：**公安案件侦查本体**（对象类型 case / suspect / incident / evidence，链接 3 条，CQ 5 条）。
本目录文件可直接在页面「数据接入与治理」与「知识中心」上传，不需要改代码、不需要写库。

## 一、目录结构

```
sample-data/police/
├─ data/
│  ├─ cases.csv        案件 12 条（主键 caseNo）
│  ├─ suspects.csv     嫌疑人 10 条（主键 suspectNo）
│  ├─ incidents.csv    警情 10 条（主键 incidentNo）
│  └─ evidences.csv    涉案物品 12 条（主键 evidenceNo）
└─ knowledge/
   ├─ 01-受案立案工作规范.md
   ├─ 02-并案侦查与串并分析指引.md
   ├─ 03-涉案财物管理规定.md
   └─ 04-110接处警与警情转案规范.md
```

CSV 采用 UTF-8 编码，首行字段名与对象类型属性 API 名一一对应，因此「自动映射」可直接命中；中文仅出现在数据值里。

## 二、字段对应关系

| 文件 | CSV 字段 | 对象类型属性 | 类型 | 说明 |
| --- | --- | --- | --- | --- |
| cases.csv | caseNo | 案件编号 | string | 主键，形如 A2026-0001 |
| cases.csv | caseName | 案件名称 | string | 时间 + 地点 + 对象 |
| cases.csv | caseCategory | 案件类别 | string | 入室盗窃 / 电信诈骗 / 抢夺 … |
| cases.csv | occurredAt | 发案时间 | date | YYYY-MM-DD |
| cases.csv | caseAmount | 涉案金额（元） | decimal | 敏感字段 |
| cases.csv | caseStatus | 办理状态 | string | 侦查中 / 已破 / 已移送 / 待审批 |
| cases.csv | district | 所属辖区 | string | 朝阳区 / 海淀区 / 西城区 / 浦东新区 / 天河区 |
| suspects.csv | suspectNo | 嫌疑人编号 | string | 主键，S2026-0001 |
| suspects.csv | name | 姓名 | string | 标题字段 |
| suspects.csv | idCardNo | 身份证号 | string | 敏感字段 |
| suspects.csv | gender / age | 性别 / 年龄 | string / int | — |
| suspects.csv | riskLevel | 风险等级 | string | 高 / 中 / 低 |
| suspects.csv | phone | 联系电话 | string | 敏感字段 |
| incidents.csv | incidentNo | 警情编号 | string | 主键，I2026-0001 |
| incidents.csv | reportedAt | 接报时间 | date | YYYY-MM-DD |
| incidents.csv | incidentType | 警情类别 | string | 刑事类 / 治安类 / 举报类 |
| incidents.csv | address | 事发地址 | string | 含门牌号 |
| incidents.csv | district | 所属辖区 | string | 与案件口径一致 |
| evidences.csv | evidenceNo | 物品编号 | string | 主键，E2026-0001 |
| evidences.csv | evidenceName | 物品名称 | string | 标题字段 |
| evidences.csv | category | 物品类别 | string | 电子产品 / 作案工具 / 首饰珠宝 … |
| evidences.csv | estimatedValue | 估值（元） | decimal | 敏感字段 |
| evidences.csv | storageLocation | 存放位置 | string | 涉案财物保管室分区 |

## 三、在页面上传（数据）

对每个 CSV 重复以下步骤（4 个数据源）：

1. 左侧「建模主线 · 第 5 步 数据接入与治理」。
2. 点「登记数据源」→ 名称填「公安案件库」「公安嫌疑人库」「公安警情库」「公安涉案物品库」之一；类型选 **文件（Excel/CSV）**；方言填 `csv`；在「数据文件」处选择对应 CSV。
3. 点「保存」：系统创建数据源并立即解析文件，状态变为「已解析」，右侧出现表结构与字段列表。
4. 左侧数据源卡片上点「自动映射」→ 选择目标对象类型（案件 / 嫌疑人 / 警情 / 涉案物品）→「生成映射」，应生成与上表一致的字段映射（案件 7 条、嫌疑人 7 条、警情 5 条、涉案物品 5 条）。
5. 顶部对象类型下拉确认选到「案件」（或其他目标类型）→ 点「运行映射构建」，返回批次号与新增实例数。
6. 下方「实例浏览与关系遍历」出现真实对象实例，可点击查看属性、按 1 度/2 度展开关系。

> 说明：文件型数据源只读取上传文件的表结构与数据，写入的是本平台的对象实例，不会回写任何源系统；映射按列名匹配，列名与属性 API 名不一致时自动映射会跳过该列。

## 四、在页面上传（知识库）

1. 左侧「建模主线 · 第 6 步 知识中心」。
2. 点「上传文档」→ 选择 `knowledge/*.md`（浏览器会读取正文），标题自动取文件名，分块数按 800 字符估算。
3. 点「登记并解析」，左侧文档清单出现该文档，右侧可查看分块与来源引用。
4. 在问答框提问，例如：
   - 「立案审查期限是多久？」
   - 「串并需要满足哪些条件？」
   - 「涉案财物估值与鉴定结论不一致时以哪个为准？」
   - 「警情转为刑事案件后多少小时内补充案件信息？」
5. 回答附带来源引用（文档 + 分块 + 偏移），点引用可回看原文。

## 五、与 CQ 的对应关系

| CQ | 用到的数据文件 | 可验证的查询 |
| --- | --- | --- |
| 某辖区近 30 天盗窃案中涉案金额超 5 万元的案件 | cases.csv | 按 district + caseCategory + caseAmount 过滤 |
| 一名嫌疑人涉及哪些案件与涉案物品 | suspects.csv / cases.csv / evidences.csv | 按 suspectNo 检索并展开关联 |
| 各辖区本季度案件数量与金额合计 | cases.csv | 按 district 聚合 |
| 同一案件关联嫌疑人是否超过 5 人 | suspects.csv | 关系遍历计数 |
| 已转案警情的案件办理状态 | incidents.csv / cases.csv | 按 incidentNo 查案件状态 |

> 注：当前版本对象实例以单表映射构建，实体间关系可通过「关系遍历」按主键展开；跨表 FK 自动映射需链接类型配置 `source_key`，后续版本提供图形化配置。
