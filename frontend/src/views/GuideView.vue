<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import OntButton from '@/components/base/OntButton.vue'
import OntIcon from '@/components/base/OntIcon.vue'
import OntTag from '@/components/base/OntTag.vue'

interface GuideTable {
  headers: string[]
  rows: string[][]
  caption?: string
}

interface GuideStep {
  id: string
  no: string
  title: string
  goal: string
  actions: string[]
  table?: GuideTable
  shots?: { src: string; caption: string }[]
  expects: string[]
  tips?: string[]
}

interface GuideModule {
  id: string
  name: string
  path: string
  summary: string
  features: string[]
  roles: string
}

const modules: GuideModule[] = [
  {
    id: 'dashboard',
    name: '工作台首页',
    path: '/',
    summary: '平台总览入口：先看全局指标与活动流，再进入四大中心。',
    features: [
      '指标卡：本体空间、对象/链接、知识文档、任务与告警等实时计数。',
      '四大中心快捷入口：建模与应用、数据接入、知识中心、Agent 与行动。',
      '活动流与语义健康度：最近变更、校验/发布记录与覆盖度概览。',
    ],
    roles: '全部登录角色',
  },
  {
    id: 'modeling',
    name: '本体建模工作台',
    path: '/modeling/:ontologyId',
    summary: '画布式建模主战场：对象类型、属性、链接都在这里增删改。',
    features: [
      'X6 画布 + 资源树 + 属性面板，支持拖拽布局与节点点选。',
      '候选区 / 评审区 / 生产区三区隔离，生产区只读，候选区改动不影响线上。',
      '顶部 ①→⑥ 建模流程条（CQ → 对象 → 属性 → 关系 → 校验 → 发布）可直接跳转。',
      'AI 助手可生成候选元素，产物只进候选区，需人工确认。',
      '支持新建、导入、导出本体，以及版本号与元数据维护。',
    ],
    roles: '本体 Owner / 本体 Editor',
  },
  {
    id: 'cq',
    name: 'CQ 覆盖度',
    path: '/modeling/:ontologyId/cq',
    summary: '用能力问题锁定建模边界，并把问题拆成路径做覆盖回归。',
    features: [
      '新建 CQ：问题文本、类型（SINGLE / MULTI / AGGREGATE / CONSTRAINT）、关联元素、来源需求。',
      '逐条评估：把问题拆成查询路径，逐跳判定命中、缺失或不支持。',
      '覆盖度是回归指标，模型发布后重新评估可对比前后差异。',
    ],
    roles: '本体 Owner / Editor / Reviewer',
  },
  {
    id: 'validation',
    name: '校验与发布中心',
    path: '/modeling/:ontologyId/validation',
    summary: '发布前的质量门禁与三区流转：语法、结构、逻辑三道闸。',
    features: [
      '三道闸：语法（Turtle / SHACL）、结构（主键、必填、关系闭环）、逻辑（继承环、disjoint）。',
      '问题可直接定位到对象类型或属性；阻断项必须修复，告警项不阻断。',
      '三区看板：候选区提交评审 → 评审区签核 → 发布到生产区。',
      '发布前自动备份、生成版本快照并跑 CQ 回归；支持版本回滚。',
    ],
    roles: 'Owner / Editor（提交）/ Reviewer（签核）',
  },
  {
    id: 'data',
    name: '数据接入与治理',
    path: '/data',
    summary: '只读接入真实数据，把来源字段映射到对象类型并物化实例。',
    features: [
      '登记数据源（database / file / REST），保存结构元数据与只读连接信息。',
      '表结构勘察、字段映射、物化预览与一致性校验（必填、主键覆盖）。',
      '运行映射构建对象实例与事实，保留字段级血缘，不写回来源库。',
      'CSV / Excel / 数据库示例数据可直接用于联调。',
    ],
    roles: '数据工程师 / Owner / Editor',
  },
  {
    id: 'knowledge',
    name: '知识中心',
    path: '/knowledge',
    summary: '文档入库、知识萃取、检索式问答与 GraphRAG，全部回答附来源。',
    features: [
      '上传 Markdown / TXT / CSV / JSON / Word(.docx) 或粘贴正文，自动分块并标注 offset。',
      '文档库支持编辑元数据（标题/版本/类型）与删除，删除同步清理来源片段。',
      '知识问答：检索式与 GraphRAG 双引擎，无依据时明确「不知道」而非编造。',
      '来源溯源抽屉：chunk、offset、置信度逐项可核验；支持知识萃取为候选。',
      '向量来源可切换本地确定性向量或模型网关 embedding，并支持一键重建。',
    ],
    roles: '知识运营 / Owner / Editor',
  },
  {
    id: 'agent',
    name: 'Agent 与行动中心',
    path: '/agent',
    summary: '把模型能力暴露为 MCP 工具与受控 Action，可提议、执行与对账。',
    features: [
      'MCP 服务与工具清单、健康状态与调用入口。',
      'Action 提议 / 执行 / 对账，高风险行动需审批或邮件二次确认。',
      '每次执行生成 operation_id 并写入审计，失败可回滚或重试。',
    ],
    roles: 'Agent 工程师 / Owner / Editor',
  },
  {
    id: 'assembly',
    name: '应用装配中心',
    path: '/assembly',
    summary: '按本体层 → 数据层 → UI 模型层 → 开发包层四层装配应用。',
    features: [
      '选择对象类型与操作，生成 UI 模型、页面骨架与接口契约。',
      '对话式生成前端代码，支持多语言模板。',
      '导出开发包（清单 + 代码），可直接交付前端团队。',
    ],
    roles: 'Owner / Editor',
  },
  {
    id: 'query',
    name: '受控查询控制台',
    path: '/query',
    summary: '只读 Cypher 子集查询：先校验、再执行，越权与写操作一律拒绝。',
    features: [
      '语法校验与执行计划预览，仅允许 MATCH / WHERE / RETURN / LIMIT。',
      '查询模板可载入改写，执行结果带字段级血缘。',
      '敏感字段按权限在服务端剔除，并记录查询审计。',
    ],
    roles: 'Owner / Editor / Reviewer / 数据工程师',
  },
  {
    id: 'governance',
    name: '语义治理中心',
    path: '/governance',
    summary: '统一语义资产：术语、接口契约、指标、对象集与冲突仲裁。',
    features: [
      '术语表与同义词维护，支撑跨系统语义对齐。',
      '接口契约与指标模型登记，管理对象集与口径。',
      '冲突检测与仲裁记录，全部变更写入审计链。',
    ],
    roles: 'Owner / Editor / Reviewer / 知识运营',
  },
  {
    id: 'platform-ops',
    name: '平台运维中心',
    path: '/platform-ops',
    summary: '运行监控、任务调度、访问控制、备份审计与模型网关。',
    features: [
      '指标与 Prometheus 抓取、任务与调度、事件与 Webhook、Skills 与 SDK。',
      '资源授权、字段级策略、备份恢复与审计链校验。',
      '模型网关：大模型 chat 与 embedding 双类型，均支持本地部署或现有大模型 API。',
      '知识库向量来源切换（本地 / 网关 embedding）与向量重建。',
    ],
    roles: 'Owner / Editor / Agent 工程师 / 数据工程师',
  },
  {
    id: 'guide',
    name: '使用指南',
    path: '/guide',
    summary: '本页：先按模块了解功能，再看端到端案例与验收清单。',
    features: [
      '模块功能总览：每个页面能做什么、需要什么角色。',
      '端到端使用案例：按真实按钮顺序从零跑通一次建模、发布、查询与知识问答。',
      '验收清单与常见问题，可直接作为交付自检与排障手册。',
    ],
    roles: '全部登录角色',
  },
]

const steps: GuideStep[] = [
  {
    id: 'step-1',
    no: '01',
    title: '从工作台进入建模工作台',
    goal: '确认服务可用、当前角色正确，并认识候选区 / 评审区 / 生产区三个区。',
    actions: [
      '浏览器打开平台地址（开发模式为 http://127.0.0.1:5173 ），右上角头像处确认当前角色为「本体 Owner」。',
      '在「工作台首页」点击卡片「业务建模与应用中心」，或点右上角「进入建模工作台」。',
      '看标题栏下方新增的「建模流程条」：① CQ 定义 → ② 对象类型 → ③ 属性 → ④ 关系 → ⑤ 校验闸 → ⑥ 发布，每一步会显示当前数量或状态，点一下就能跳到对应步骤。',
      '进入后看标题栏：左侧是本体名称与版本号，中间是「候选区 / 评审区 / 生产区」切换，右侧是新建、导入与 AI 生成入口。',
      '左侧「资源树」列出全部对象类型与链接类型，中间是 X6 画布，右侧是「属性面板 / AI 助手」。',
    ],
    shots: [
      { src: '/guide/01-home.png', caption: '工作台首页：指标卡、四大中心快捷入口、活动流与语义健康度' },
      {
        src: '/guide/02-modeling.png',
        caption: '建模工作台：顶部是 ①→⑥ 建模流程条（已完成变绿），左侧资源树，中间 X6 画布，右侧属性面板 / AI 助手',
      },
    ],
    expects: [
      '面包屑显示「公安案件侦查本体 · 本体建模工作台」。',
      '画布上能看到 4 个对象类型（案件 / 嫌疑人 / 警情 / 涉案物品）与 3 条链接（虚线表示仍在候选区）。',
    ],
    tips: [
      '本指南的示例空间「公安案件侦查本体」已预置在库中；若历史库中没有该空间，请在首页点「新建本体」创建同名空间后再进入。',
      '候选区只对具备 edit:model / approve:publish 的角色可见，Viewer 与 Discoverer 看不到候选内容，这是设计行为。',
    ],
  },
  {
    id: 'step-2',
    no: '02',
    title: '先写 CQ，再画模型',
    goal: '用能力问题（Competency Question）锁定建模边界，避免「先画图后找用途」。',
    actions: [
      '左侧菜单进入「CQ 覆盖度」。',
      '点右上角「+ 新建 CQ」，填写：问题文本、类型（SINGLE / MULTI / AGGREGATE / CONSTRAINT）、关联元素、来源需求。',
      '按下方清单录入 5 条公安业务问题，每条都要写清「谁、在什么条件下、要得到什么」。',
      '录完后点「评估选中 CQ」，系统会把问题拆成路径并逐跳判定覆盖状态。',
    ],
    table: {
      headers: ['类型', '公安业务问题', '来源需求'],
      rows: [
        ['SINGLE', '某辖区近 30 天发生的盗窃案件中，涉案金额超过 5 万元的案件有哪些？', '刑侦支队月度研判'],
        ['MULTI', '一名嫌疑人涉及哪些案件，以及这些案件中的涉案物品是什么？', '并案侦查'],
        ['AGGREGATE', '各辖区本季度案件数量与涉案金额合计是多少？', '治安形势分析'],
        ['CONSTRAINT', '同一案件关联的嫌疑人数量是否超过 5 人？', '专案管理规范'],
        ['SINGLE', '已转为案件的警情，其对应案件的办理状态如何？', '接处警闭环'],
      ],
      caption: '五条 CQ 覆盖单跳查询、多跳关系、聚合、约束与来源闭环',
    },
    shots: [{ src: '/guide/03-cq.png', caption: 'CQ 覆盖度：左侧 CQ 清单，右侧选中问题的路径与覆盖状态' }],
    expects: [
      'CQ 清单显示 5 条，顶部「CQ 总数 = 5」。',
      '此时覆盖度为 0%、路径多为「缺失」——因为对象类型还是候选状态，属正常中间态。',
    ],
    tips: ['覆盖度是回归测试指标，不是建模进度条；模型补齐并发布后重新评估才会升高。'],
  },
  {
    id: 'step-3',
    no: '03',
    title: '新建 4 个对象类型（进入候选区）',
    goal: '把业务实体落成对象类型：案件、嫌疑人、警情、涉案物品。',
    actions: [
      '回到「本体建模工作台」，点右上角「+ 新建对象类型」。',
      '弹窗内四个字段全部必填：类型 ID、API 名、显示名、复数名；描述建议写清「它回答哪条 CQ」。',
      '点「创建候选」。创建后元素只进候选区，不会直接影响生产区。',
      '按同一路径依次创建下表的 4 个类型。',
    ],
    table: {
      headers: ['类型 ID', 'API 名', '显示名', '复数名', '说明'],
      rows: [
        ['case', 'Case', '案件', '案件列表', '立案侦查的刑事案件，侦查业务核心对象'],
        ['suspect', 'Suspect', '嫌疑人', '嫌疑人列表', '与案件关联的自然人，含敏感字段'],
        ['incident', 'Incident', '警情', '警情列表', '110 接报记录，可转为案件'],
        ['evidence', 'Evidence', '涉案物品', '涉案物品列表', '扣押/提取/追缴物品，含估值'],
      ],
      caption: '命名规则：类型 ID 小写字母开头且仅含小写字母、数字、短横线；API 名为 PascalCase',
    },

    expects: [
      '画布上出现 4 个新建节点，边框为虚线（候选）；左侧资源树「候选」计数同步 +1。',
      '校验页「三区看板 · 候选区」出现「案件（候选）」等条目，等待提交评审。',
    ],
    tips: [
      '若提示「对象类型 ID 需为小写字母开头…」，检查 ID 是否含大写字母或下划线。',
      '若提示「对象类型 ID 或 API 名已存在」，换一个 ID 或直接删掉重复项后重建。',
    ],
  },
  {
    id: 'step-4',
    no: '04',
    title: '补齐属性，标好主键与敏感字段',
    goal: '让对象类型可被校验闸检查、可被数据映射、可被权限策略保护。',
    actions: [
      '在画布或资源树中点选「案件」，右侧切到「属性面板」。',
      '点「+ 添加属性」，填写属性 API（camelCase）、显示名、基础类型；按需打开「必填 / 主键 / 标题字段 / 敏感字段」开关。',
      '每个对象类型至少要有 1 个主键；标题字段用于对象卡片展示；身份证号、联系电话、涉案金额这类字段务必打开「敏感字段」。',
      '按下表补齐 4 个类型的关键属性。',
    ],
    table: {
      headers: ['对象类型', '属性 API', '显示名', '基础类型', '必填', '主键', '敏感'],
      rows: [
        ['案件', 'caseNo', '案件编号', 'string', '是', '是', '否'],
        ['案件', 'caseName', '案件名称', 'string', '是', '否', '否'],
        ['案件', 'occurredAt', '发案时间', 'date', '否', '否', '否'],
        ['案件', 'caseAmount', '涉案金额（元）', 'decimal', '否', '否', '是'],
        ['案件', 'district', '所属辖区', 'string', '否', '否', '否'],
        ['嫌疑人', 'suspectNo', '嫌疑人编号', 'string', '是', '是', '否'],
        ['嫌疑人', 'idCardNo', '身份证号', 'string', '否', '否', '是'],
        ['嫌疑人', 'phone', '联系电话', 'string', '否', '否', '是'],
        ['警情', 'incidentNo', '警情编号', 'string', '是', '是', '否'],
        ['警情', 'reportedAt', '接报时间', 'date', '否', '否', '否'],
        ['涉案物品', 'evidenceNo', '物品编号', 'string', '是', '是', '否'],
        ['涉案物品', 'estimatedValue', '估值（元）', 'decimal', '否', '否', '是'],
      ],
      caption: '基础类型可选 string / int / decimal / date / enum / boolean / ref / media',
    },
    expects: [
      '属性面板列出全部属性，主键属性带 key 标记，敏感属性带锁标记。',
      '后续校验闸的「结构闸」会检查主键唯一、必填项、关系闭环——这里没配好会在第 6 步被拦。',
    ],
    tips: ['敏感字段的生效链路是：无 read:sensitive 权限时，接口返回前直接剔除该字段，而不是前端隐藏。'],
  },
  {
    id: 'step-5',
    no: '05',
    title: '建立链接类型，把实体连成关系网',
    goal: '让「嫌疑人涉及哪些案件」这类多跳问题可被回答。',
    actions: [
      '建模工作台右上角点「新建资源」→ 选「链接类型」。',
      '填写 API 名（camelCase）、显示名，选择源对象类型与目标对象类型。',
      '基数选「一对多 ONE_MANY」；逆属性名必填，缺失会触发「无逆属性」反模式告警。',
      '按下表建立 3 条链接。',
    ],
    table: {
      headers: ['API 名', '显示名', '源 → 目标', '基数', '逆属性'],
      rows: [
        ['caseHasSuspect', '案件关联嫌疑人', '案件 → 嫌疑人', 'ONE_MANY', 'suspectsOfCase'],
        ['caseInvolvesEvidence', '案件涉及物品', '案件 → 涉案物品', 'ONE_MANY', 'evidencesOfCase'],
        ['incidentToCase', '警情转案件', '警情 → 案件', 'ONE_MANY', 'originIncident'],
      ],
      caption: '多对多 MANY_MANY 需要提供映射表，单机版建议先用一对多拆解',
    },
    expects: [
      '画布出现 3 条带箭头的虚线连接，箭头从源类型指向目标类型。',
      '左侧「链接类型」分组显示 3 条；校验页候选区同步新增 3 条链接候选。',
    ],
  },
  {
    id: 'step-6',
    no: '06',
    title: '运行三道校验闸',
    goal: '发布前把「语法、结构、逻辑」问题挡在门外。',
    actions: [
      '左侧进入「校验与发布」→ 点「运行三道闸」。',
      '语法闸：检查 Turtle 序列化与 SHACL 结构是否合法。',
      '结构闸：检查主键唯一、必填项、链接两端是否存在、关系是否闭环。',
      '逻辑闸：检查继承环、多对多缺映射表、disjoint 冲突等。',
      '若出现阻断项，点问题行可直接定位到对象类型或属性再修改。',
    ],
    shots: [{ src: '/guide/04-validation.png', caption: '校验与发布：三道闸结果、校验问题列表与三区看板（候选区 7 条待提交）' }],
    expects: [
      '「阻断问题 = 0」且「告警问题 = 0」，三张闸卡片状态为 pass。',
      '「校验时间」出现最近一次持久化时间；右侧三区看板仍能看到候选区条目。',
    ],
    tips: [
      '阻断项必须修复才能发布；告警项建议修复，不阻断。',
      '校验结果会落库并写入审计链，可反复运行，历史记录用于回归对比。',
    ],
  },
  {
    id: 'step-7',
    no: '07',
    title: '候选区 → 评审区 → 签核 → 发布版本',
    goal: '按三区隔离完成人工签核，把候选模型推入生产区。',
    actions: [
      '在「三区看板 · 候选区」的条目上点「提交评审」，确认后条目移入评审区。',
      '在「评审区」逐条点「签核通过」；签核人显示为当前用户，签核意见会写入审计。',
      '回到顶部点「发布到生产区」。系统会先自动备份数据库、写模型快照、跑一遍 CQ 回归，再生成新版本号。',
      '发布完成后在页面顶部查看版本号变化（示例从 v0.1 升到 v0.2）。',
    ],
    expects: [
      '候选区清空、评审区清空、生产区出现全部条目；候选节点在画布上变为实线。',
      '顶部版本号更新，审计链新增「发布」「签核」记录。',
    ],
    tips: [
      '发布被 409 拦截通常只有两个原因：仍有阻断闸，或评审区还有未签核条目。',
      '提交评审与签核需要 approve:publish 权限；只有 ontology-owner / ontology-reviewer 具备。',
    ],
  },
  {
    id: 'step-8',
    no: '08',
    title: '用受控查询验证模型',
    goal: '确认发布后的模型能被真实查询，且只能读、不能写。',
    actions: [
      '左侧进入「受控查询」，方言选 Cypher。',
      '输入查询后按 Ctrl+Enter 或点「校验查询」。',
      '首次只能做只读校验；校验通过后页面上会出现「执行」入口。',
      '依次验证：案件清单、按辖区过滤、按编号取单条。',
    ],
    table: {
      headers: ['目标', '查询语句'],
      rows: [
        ['案件清单', "MATCH (c:Case) RETURN c.caseNo, c.caseName, c.caseStatus, c.district LIMIT 50"],
        ['按辖区过滤', "MATCH (c:Case) WHERE c.district = '朝阳区' RETURN c.caseNo, c.caseName LIMIT 20"],
        ['按编号取单条', "MATCH (c:Case) WHERE c.caseNo = 'A2026-0001' RETURN c.caseNo, c.caseName, c.caseAmount"],
      ],
      caption: '仅支持 MATCH / WHERE / RETURN / LIMIT 子集，禁写子句一律拒绝',
    },
    shots: [{ src: '/guide/06-query.png', caption: '受控查询控制台：左边写查询，右边是校验结果与只读边界说明' }],
    expects: [
      '右侧出现「只读校验通过」，并列出编译后的执行计划与参数。',
      '尚未接入实例数据时返回 0 行，这是正确行为（不会伪造结果）。',
    ],
    tips: [
      '报「不支持多跳路径」时，把多跳拆成多次单跳查询，或用对象集/自定义函数承载。',
      '查询模板区列出的是当前空间的示例查询，可点「载入模板」直接改写。',
    ],
  },
  {
    id: 'step-9',
    no: '09',
    title: '接入真实数据并构建对象实例（可选）',
    goal: '把只读数据源映射到对象类型，让查询返回真实实例。',
    actions: [
      '左侧「建模主线」第 5 步「数据接入与治理」→ 点「登记数据源」，填写名称、类型（database / file / api）、方言（postgres / mysql / excel）与说明。',
      '数据源一律只读：只保存结构元数据与连接信息，不复制、不写回。',
      '点「一致性校验」，检查来源字段是否覆盖对象类型的必填属性与主键。',
      '点「运行映射构建」，按映射把来源数据写成对象实例与事实记录。',
      '构建完成后回到第 8 步重新查询，即可看到真实行。',
      '项目自带一套公安示例数据（CSV + 制度文档）放在 sample-data/police/ 目录，可直接用于本步骤练习。',
    ],
    shots: [{ src: '/guide/05-data.png', caption: '数据接入与治理：数据源、表结构勘察、物化预览、字段映射、血缘与一致性校验' }],
    expects: [
      '数据源卡片出现，字段映射表列出「来源字段 → 目标属性」的对应关系。',
      '构建后「实例数」大于 0，对象预览与查询都能返回数据，并带字段级血缘。',
    ],
    tips: [
      '映射前请先确认对象类型已发布到生产区，候选区模型不参与实例构建。',
      '当前版本提供映射结果展示与一致性校验，字段映射的图形化编辑仍在迭代；未配置映射时「运行映射构建」会明确提示缺失，不会伪造实例数据。',
    ],
  },
  {
    id: 'step-10',
    no: '10',
    title: '扩展：Agent 行动与四层装配（可选）',
    goal: '把模型变成可被 AI 与前端应用消费的运行时契约。',
    actions: [
      '「Agent 与行动中心」：注册 MCP 工具、对 Action 做提议 / 执行 / 对账；高风险 Action 需要审批或邮件二次确认。',
      '「应用装配中心」：按本体层 → 数据层 → UI 模型层 → 开发包层四层装配，再对话式生成代码。',
      '「语义治理中心」：维护术语表、接口契约、指标模型、对象集与冲突仲裁。',
      '「平台运维中心」：看指标与 Prometheus、任务与调度、备份恢复、审计链校验、资源授权与字段策略。',
    ],
    expects: [
      'Agent 中心能看到双 MCP 服务与工具清单；Action 执行留下 operation_id 与审计记录。',
      '装配中心导出的开发包包含清单文件与生成的前端代码，可直接交付开发。',
    ],
  },
]

const checklist = [
  ['本体空间存在且角色为 Owner', '首页「本体空间」≥ 1，右上角角色正确'],
  ['对象类型 4 个', '画布 4 个节点，资源树计数一致'],
  ['每个类型有主键', '属性面板主键标记，结构闸无阻断'],
  ['敏感字段已标注', '身份证号 / 电话 / 金额带敏感标记'],
  ['链接 3 条且含逆属性', '画布 3 条箭头，无「缺逆属性」告警'],
  ['CQ 不少于 5 条', 'CQ 覆盖度页「CQ 总数 = 5」'],
  ['三道闸无阻断', '阻断 0、告警 0'],
  ['全部条目已签核', '评审区为空，签核人记录可见'],
  ['版本已发布', '顶部版本号 ≥ v0.2，生产区条目只读'],
  ['查询可校验通过', '受控查询返回「只读校验通过」'],
]

const faqs = [
  {
    q: '创建对象类型时报 422「API 名需大写字母开头、PascalCase」？',
    a: '类型 ID（小写字母 + 短横线）与 API 名（PascalCase）是两套命名规则：case / Case、suspect / Suspect。属性 API 名必须是 camelCase，如 caseNo。',
  },
  {
    q: '左侧看不到「候选」分组或候选卡片？',
    a: '候选区对 Viewer / Discoverer 角色隐藏。请在右上角头像处把角色切到「本体 Owner」或「本体 Editor」。',
  },
  {
    q: '点「发布到生产区」提示 409 被门禁拦截？',
    a: '两种原因：仍有阻断闸（先修问题再「运行三道闸」），或评审区还有未签核条目（逐条点「签核通过」）。',
  },
  {
    q: '页面能打开但处处报错、菜单只剩首页？',
    a: '后端没有启动。确认 http://127.0.0.1:8000/api/v1/health 返回 status=ok，再启动前端开发服务（vite 会把 /api 代理到 8000）。',
  },
  {
    q: '查询校验通过，但执行返回 0 行？',
    a: '模型已发布但没有对象实例。先在第 9 步接入数据源并「运行映射构建」，实例写入后重新查询即可。',
  },
]

const activeId = ref('modules')
const preview = ref('')
let observer: IntersectionObserver | null = null

function jump(id: string): void {
  activeId.value = id
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

onMounted(() => {
  const options: IntersectionObserverInit = { rootMargin: '-96px 0px -60% 0px', threshold: 0 }
  observer = new IntersectionObserver((entries) => {
    const visible = entries.find((entry) => entry.isIntersecting)
    if (visible?.target.id) {
      activeId.value = visible.target.id
    }
  }, options)
  const ids = ['modules', 'case', ...steps.map((step) => step.id), 'checklist', 'faq']
  for (const id of ids) {
    const el = document.getElementById(id)
    if (el) observer.observe(el)
  }
})

onBeforeUnmount(() => {
  observer?.disconnect()
  observer = null
})
</script>

<template>
  <div class="guide fade-in">
    <aside class="guide-nav">
      <div class="nav-title">本指南目录</div>
      <button type="button" class="nav-item" :class="{ active: activeId === 'modules' }" @click="jump('modules')">
        <span class="no">◎</span><span class="label">项目模块功能总览</span>
      </button>
      <button
        type="button"
        class="nav-item"
        :class="{ active: activeId === 'case' || activeId.startsWith('step-') }"
        @click="jump('case')"
      >
        <span class="no">▶</span><span class="label">端到端使用案例</span>
      </button>
      <button
        v-for="step in steps"
        :key="step.id"
        type="button"
        class="nav-item"
        :class="{ active: activeId === step.id }"
        @click="jump(step.id)"
      >
        <span class="no">{{ step.no }}</span>
        <span class="label">{{ step.title }}</span>
      </button>
      <div class="nav-extra">
        <button type="button" class="nav-item" :class="{ active: activeId === 'checklist' }" @click="jump('checklist')">
          <span class="no">✓</span><span class="label">验收清单</span>
        </button>
        <button type="button" class="nav-item" :class="{ active: activeId === 'faq' }" @click="jump('faq')">
          <span class="no">?</span><span class="label">常见问题</span>
        </button>
      </div>
    </aside>

    <main class="guide-body">
      <header class="hero">
        <div class="hero-tag">
          <OntTag size="small" tone="g">指南</OntTag>
          <span class="mono">v1.1 · 与平台 1.0.0 同步</span>
        </div>
        <h1>Ontology Studio 使用指南</h1>
        <p class="lede">
          先按页面逐个介绍项目各模块的功能与适用角色，建立全局认知；最后以公安侦查场景为例，
          按真实按钮顺序完整跑一遍端到端使用案例：写 CQ → 建对象类型 → 补属性 → 连关系 → 跑校验 → 三区签核 → 发布版本 → 查询与数据接入。
          案例约 30–40 分钟可跑通，截图取自本平台的公安案件侦查本体示例。
        </p>
        <div class="hero-meta">
          <div><b>示例空间</b><span>公安案件侦查本体（案件 / 嫌疑人 / 警情 / 涉案物品）</span></div>
          <div><b>所需角色</b><span>本体 Owner（ontology-owner）</span></div>
          <div><b>前置条件</b><span>后端 8000 与前端 5173 已启动，健康检查返回 ok</span></div>
        </div>
        <div class="hero-actions">
          <OntButton type="primary" icon="play" @click="jump('modules')">从模块总览开始</OntButton>
          <OntButton icon="validation" @click="jump('case')">直达端到端案例</OntButton>
        </div>
      </header>

      <section id="modules" class="step-card">
        <div class="step-head">
          <span class="step-no">◎</span>
          <div>
            <h2>项目模块功能总览</h2>
            <p class="step-goal">按页面顺序列出每个模块的职责、关键功能和适用角色；先建立全局认知，再看文末的端到端案例。</p>
          </div>
        </div>
        <div class="module-grid">
          <article v-for="module in modules" :key="module.id" class="module-card">
            <div class="m-head"><b>{{ module.name }}</b><span class="mono">{{ module.path }}</span></div>
            <p class="m-summary">{{ module.summary }}</p>
            <ul class="m-features">
              <li v-for="(feature, index) in module.features" :key="index">{{ feature }}</li>
            </ul>
            <div class="m-roles">适用角色：{{ module.roles }}</div>
          </article>
        </div>
      </section>

      <section id="case" class="case-banner">
        <div class="case-tag">
          <OntTag size="small" tone="b">端到端案例</OntTag>
          <span class="mono">公安案件侦查本体</span>
        </div>
        <h2>端到端使用案例：从空白空间到可查询的生产模型</h2>
        <p>
          下面 10 步按真实按钮顺序串起平台主流程：写 CQ → 建对象类型 → 补属性 → 连关系 → 跑校验 → 三区签核 →
          发布版本 → 受控查询 → 数据接入 → Agent / 装配扩展。第一次使用建议完整走一遍，完成后用「验收清单」自检。
        </p>
      </section>

      <section v-for="step in steps" :id="step.id" :key="step.id" class="step-card">
        <div class="step-head">
          <span class="step-no">{{ step.no }}</span>
          <div>
            <h2>{{ step.title }}</h2>
            <p class="step-goal">{{ step.goal }}</p>
          </div>
        </div>

        <h3>操作步骤</h3>
        <ol class="actions">
          <li v-for="(action, index) in step.actions" :key="index">{{ action }}</li>
        </ol>

        <figure v-if="step.table" class="shot">
          <table class="tbl">
            <thead>
              <tr><th v-for="head in step.table.headers" :key="head">{{ head }}</th></tr>
            </thead>
            <tbody>
              <tr v-for="(row, rowIndex) in step.table.rows" :key="rowIndex">
                <td v-for="(cell, cellIndex) in row" :key="cellIndex">{{ cell }}</td>
              </tr>
            </tbody>
          </table>
          <figcaption v-if="step.table.caption">{{ step.table.caption }}</figcaption>
        </figure>

        <figure v-for="(shot, shotIndex) in step.shots" :key="shotIndex" class="shot">
          <a :href="shot.src" target="_blank" rel="noreferrer">
            <img :src="shot.src" :alt="shot.caption" loading="lazy" @click.prevent="preview = shot.src" />
          </a>
          <figcaption>{{ shot.caption }}（点击可放大）</figcaption>
        </figure>

        <div class="expects">
          <div class="expects-title"><OntIcon name="check" :size="13" /> 完成后应该看到</div>
          <ul>
            <li v-for="(item, index) in step.expects" :key="index">{{ item }}</li>
          </ul>
        </div>

        <div v-if="step.tips?.length" class="tips">
          <div class="tips-title"><OntIcon name="warning" :size="13" /> 容易踩的坑</div>
          <ul>
            <li v-for="(item, index) in step.tips" :key="index">{{ item }}</li>
          </ul>
        </div>
      </section>

      <section id="checklist" class="step-card">
        <div class="step-head">
          <span class="step-no">✓</span>
          <div>
            <h2>验收清单</h2>
            <p class="step-goal">全部满足即代表本次端到端建模完成，可作为交付自检表。</p>
          </div>
        </div>
        <table class="tbl checklist">
          <thead><tr><th>验收项</th><th>判定依据</th></tr></thead>
          <tbody>
            <tr v-for="(row, index) in checklist" :key="index">
              <td>{{ row[0] }}</td>
              <td>{{ row[1] }}</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section id="faq" class="step-card">
        <div class="step-head">
          <span class="step-no">?</span>
          <div>
            <h2>常见问题</h2>
            <p class="step-goal">按现象排查，多数问题来自命名规则、角色权限与服务未启动。</p>
          </div>
        </div>
        <dl class="faq">
          <template v-for="(item, index) in faqs" :key="index">
            <dt>{{ item.q }}</dt>
            <dd>{{ item.a }}</dd>
          </template>
        </dl>
      </section>

      <footer class="guide-foot">
        <span>截图来自本平台的公安案件侦查本体示例，数据与界面会随版本迭代变化。</span>
        <span class="mono">Ontology Studio · 使用指南 v1.1</span>
      </footer>
    </main>

    <div v-if="preview" class="preview-mask" @click="preview = ''">
      <img :src="preview" alt="页面截图放大" />
    </div>
  </div>
</template>

<style scoped>
.guide {
  display: grid;
  grid-template-columns: 232px minmax(0, 1fr);
  gap: 24px;
  padding: 20px 26px 40px;
  align-items: start;
}
.guide-nav {
  position: sticky;
  top: calc(var(--header-h) + 16px);
  border: 1px solid var(--color-border-2);
  border-radius: 10px;
  background: #fff;
  padding: 12px 10px;
  max-height: calc(100vh - var(--header-h) - 48px);
  overflow-y: auto;
}
.nav-title {
  font-size: 11px;
  font-weight: 600;
  color: var(--color-text-3);
  padding: 4px 8px 10px;
  letter-spacing: 0.4px;
}
.nav-item {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  width: 100%;
  border: 0;
  background: transparent;
  border-radius: 6px;
  padding: 7px 8px;
  text-align: left;
  cursor: pointer;
  color: var(--color-text-2);
  font-family: inherit;
}
.nav-item:hover {
  background: var(--color-bg);
}
.nav-item.active {
  background: rgba(79, 70, 229, 0.08);
  color: var(--color-primary);
  font-weight: 600;
}
.nav-item .no {
  font-family: var(--font-mono, ui-monospace, monospace);
  font-size: 10px;
  color: var(--color-text-3);
  padding-top: 2px;
  min-width: 14px;
}
.nav-item.active .no {
  color: var(--color-primary);
}
.nav-item .label {
  font-size: 12px;
  line-height: 1.5;
}
.nav-extra {
  border-top: 1px dashed var(--color-border-2);
  margin-top: 8px;
  padding-top: 8px;
}
.guide-body {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.hero {
  border: 1px solid var(--color-border-2);
  border-radius: 12px;
  background: linear-gradient(135deg, rgba(79, 70, 229, 0.06), rgba(79, 70, 229, 0) 60%), #fff;
  padding: 22px 24px;
}
.hero-tag {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}
.hero-tag .mono {
  font-family: var(--font-mono, ui-monospace, monospace);
  font-size: 10px;
  color: var(--color-text-3);
}
.hero h1 {
  margin: 0 0 10px;
  font-size: 22px;
  color: var(--color-text-1);
}
.lede {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.9;
  color: var(--color-text-2);
  max-width: 900px;
}
.hero-meta {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin: 16px 0 4px;
}
.hero-meta > div {
  border: 1px dashed var(--color-border-2);
  border-radius: 8px;
  padding: 10px 12px;
  background: #fff;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.hero-meta b {
  font-size: 10px;
  color: var(--color-text-3);
  font-weight: 600;
}
.hero-meta span {
  font-size: 11.5px;
  color: var(--color-text-1);
  line-height: 1.6;
}
.hero-actions {
  display: flex;
  gap: 8px;
  margin-top: 14px;
}
.module-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin-top: 6px;
}
.module-card {
  border: 1px solid var(--color-border-2);
  border-radius: 10px;
  padding: 12px 14px;
  background: var(--color-surface-2, #fafafa);
}
.m-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}
.m-head b {
  font-size: 12.5px;
  color: var(--color-text-1);
}
.m-head .mono {
  font-family: var(--font-mono, ui-monospace, monospace);
  font-size: 9.5px;
  color: var(--color-text-3);
  white-space: nowrap;
}
.m-summary {
  margin: 7px 0;
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--color-text-2);
}
.m-features {
  margin: 0;
  padding-left: 16px;
  font-size: 11px;
  line-height: 1.8;
  color: var(--color-text-2);
}
.m-roles {
  margin-top: 8px;
  padding-top: 6px;
  border-top: 1px dashed var(--color-border-2);
  font-size: 10px;
  color: var(--color-text-3);
}
.case-banner {
  scroll-margin-top: calc(var(--header-h) + 16px);
  border: 1px solid var(--color-border-2);
  border-radius: 12px;
  background: linear-gradient(135deg, rgba(16, 185, 129, 0.07), rgba(79, 70, 229, 0.05) 65%), #fff;
  padding: 18px 22px;
}
.case-tag {
  display: flex;
  align-items: center;
  gap: 10px;
}
.case-tag .mono {
  font-family: var(--font-mono, ui-monospace, monospace);
  font-size: 10px;
  color: var(--color-text-3);
}
.case-banner h2 {
  margin: 8px 0;
  font-size: 16px;
  color: var(--color-text-1);
}
.case-banner p {
  margin: 0;
  font-size: 12px;
  line-height: 1.9;
  color: var(--color-text-2);
}
.step-card {
  border: 1px solid var(--color-border-2);
  border-radius: 12px;
  background: #fff;
  padding: 20px 24px 22px;
  scroll-margin-top: calc(var(--header-h) + 16px);
}
.step-head {
  display: flex;
  gap: 14px;
  align-items: flex-start;
  margin-bottom: 14px;
}
.step-no {
  flex: 0 0 34px;
  width: 34px;
  height: 34px;
  border-radius: 9px;
  background: rgba(79, 70, 229, 0.1);
  color: var(--color-primary);
  font-family: var(--font-mono, ui-monospace, monospace);
  font-size: 13px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.step-head h2 {
  margin: 0 0 4px;
  font-size: 15.5px;
  color: var(--color-text-1);
}
.step-goal {
  margin: 0;
  font-size: 11.5px;
  color: var(--color-text-3);
  line-height: 1.7;
}
.step-card h3 {
  margin: 16px 0 8px;
  font-size: 12px;
  color: var(--color-text-1);
  letter-spacing: 0.3px;
}
.actions {
  margin: 0;
  padding-left: 20px;
  font-size: 12px;
  line-height: 2;
  color: var(--color-text-2);
}
.actions > li::marker {
  color: var(--color-primary);
  font-weight: 700;
}
.shot {
  margin: 16px 0 0;
}
.shot img {
  width: 100%;
  border: 1px solid var(--color-border-2);
  border-radius: 8px;
  display: block;
  cursor: zoom-in;
  background: var(--color-bg);
}
.shot figcaption {
  margin-top: 8px;
  font-size: 10.5px;
  color: var(--color-text-3);
}
.tbl {
  width: 100%;
  border-collapse: collapse;
  font-size: 11.5px;
  margin-top: 4px;
}
.tbl th {
  text-align: left;
  padding: 7px 9px;
  background: var(--color-bg);
  color: var(--color-text-3);
  font-weight: 600;
  border-bottom: 1px solid var(--color-border-2);
  white-space: nowrap;
}
.tbl td {
  padding: 7px 9px;
  border-bottom: 1px dashed var(--color-border-2);
  color: var(--color-text-2);
  vertical-align: top;
  line-height: 1.7;
}
.tbl tbody tr:hover td {
  background: rgba(79, 70, 229, 0.03);
}
.expects,
.tips {
  margin-top: 14px;
  border-radius: 8px;
  padding: 12px 14px;
  border: 1px solid var(--color-border-2);
  background: var(--color-bg);
}
.expects {
  border-left: 3px solid #10b981;
}
.tips {
  border-left: 3px solid #f59e0b;
  background: var(--color-warn-bg, #fffbeb);
}
.expects-title,
.tips-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--color-text-1);
  margin-bottom: 6px;
}
.expects ul,
.tips ul {
  margin: 0;
  padding-left: 18px;
  font-size: 11.5px;
  line-height: 1.9;
  color: var(--color-text-2);
}
.checklist td:first-child {
  font-weight: 600;
  color: var(--color-text-1);
  white-space: nowrap;
}
.faq {
  margin: 4px 0 0;
}
.faq dt {
  font-size: 12px;
  font-weight: 600;
  color: var(--color-text-1);
  margin-top: 14px;
}
.faq dt:first-child {
  margin-top: 0;
}
.faq dd {
  margin: 6px 0 0;
  font-size: 11.5px;
  line-height: 1.9;
  color: var(--color-text-2);
  padding-left: 12px;
  border-left: 2px solid var(--color-border-2);
}
.guide-foot {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  font-size: 10.5px;
  color: var(--color-text-3);
  padding: 4px 4px 0;
  flex-wrap: wrap;
}
.preview-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.72);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 200;
  padding: 32px;
  cursor: zoom-out;
}
.preview-mask img {
  max-width: 100%;
  max-height: 100%;
  border-radius: 8px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.45);
}
@media (max-width: 1180px) {
  .guide {
    grid-template-columns: 1fr;
  }
  .guide-nav {
    position: static;
    max-height: none;
  }
  .hero-meta {
    grid-template-columns: 1fr;
  }
  .module-grid {
    grid-template-columns: 1fr;
  }
}
</style>
