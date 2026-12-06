export interface NavItemDTO {
  key: string
  label: string
  path: string
  icon: string
  badge?: string
  /** 建模主线步骤序号，侧栏会渲染成流程圆标 */
  step?: number
  roles?: string[]
}

export interface NavGroupDTO {
  key: string
  label: string
  items: NavItemDTO[]
}

/**
 * 导航顺序即建模顺序：建模工作台 → CQ → 校验发布 → 受控查询 → 数据接入 → 知识。
 * 同一路径只保留一个入口（原「本体画布」并入「业务建模工作台」，「MCP 契约与审计」并入「Agent 与行动中心」）。
 */
export const NAV_GROUPS: NavGroupDTO[] = [
  {
    key: 'overview',
    label: '总览',
    items: [
      { key: 'dashboard', label: '工作台首页', path: '/', icon: 'dashboard' },
    ],
  },
  {
    key: 'modeling',
    label: '建模主线 · 按流程推进',
    items: [
      {
        key: 'modeling',
        label: '业务建模工作台',
        path: '/modeling/supply-chain',
        icon: 'model',
        step: 1,
        roles: ['ontology-owner', 'ontology-editor'],
      },
      {
        key: 'cq',
        label: 'CQ 覆盖度',
        path: '/modeling/supply-chain/cq',
        icon: 'cq',
        step: 2,
        roles: ['ontology-owner', 'ontology-editor', 'ontology-reviewer'],
      },
      {
        key: 'validation',
        label: '校验与发布',
        path: '/modeling/supply-chain/validation',
        icon: 'validation',
        step: 3,
        roles: ['ontology-owner', 'ontology-editor', 'ontology-reviewer'],
      },
      {
        key: 'query',
        label: '受控查询',
        path: '/query',
        icon: 'function',
        step: 4,
        roles: ['ontology-owner', 'ontology-editor', 'ontology-reviewer', 'data-engineer'],
      },
      {
        key: 'data',
        label: '数据接入与治理',
        path: '/data',
        icon: 'data',
        step: 5,
        roles: ['data-engineer', 'ontology-owner', 'ontology-editor'],
      },
      {
        key: 'knowledge',
        label: '知识中心',
        path: '/knowledge',
        icon: 'knowledge',
        step: 6,
        roles: ['knowledge-operator', 'ontology-owner', 'ontology-editor'],
      },
    ],
  },
  {
    key: 'apps',
    label: '应用与行动',
    items: [
      {
        key: 'agent',
        label: 'Agent 与行动中心',
        path: '/agent',
        icon: 'agent',
        roles: ['agent-engineer', 'ontology-owner', 'ontology-editor'],
      },
      {
        key: 'assembly',
        label: '应用装配中心',
        path: '/assembly',
        icon: 'assembly',
        roles: ['ontology-owner', 'ontology-editor'],
      },
    ],
  },
  {
    key: 'governance',
    label: '治理与运维',
    items: [
      {
        key: 'governance',
        label: '语义治理中心',
        path: '/governance',
        icon: 'shield',
        roles: ['ontology-owner', 'ontology-editor', 'ontology-reviewer', 'knowledge-operator'],
      },
      {
        key: 'platform-ops',
        label: '平台运维中心',
        path: '/platform-ops',
        icon: 'dashboard',
        roles: ['ontology-owner', 'ontology-editor', 'agent-engineer', 'data-engineer'],
      },
    ],
  },
]
