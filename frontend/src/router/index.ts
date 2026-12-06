import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import { getToken } from '@/api/request'

const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/LoginView.vue'),
    meta: { title: '登录 · Ontology Studio', public: true },
  },
  {
    path: '/',
    name: 'dashboard',
    component: () => import('@/views/DashboardView.vue'),
    meta: { title: '工作台首页' },
  },
  {
    path: '/modeling/:ontologyId',
    name: 'modeling',
    component: () => import('@/views/ModelingWorkbenchView.vue'),
    meta: { title: '本体建模工作台', roles: ['ontology-owner', 'ontology-editor'] },
  },
  {
    path: '/modeling/:ontologyId/cq',
    name: 'cq',
    component: () => import('@/views/CqCoverageView.vue'),
    meta: { title: 'CQ 覆盖度', roles: ['ontology-owner', 'ontology-editor', 'ontology-reviewer'] },
  },
  {
    path: '/modeling/:ontologyId/validation',
    name: 'validation',
    component: () => import('@/views/ValidationPublishView.vue'),
    meta: { title: '校验与发布中心', roles: ['ontology-owner', 'ontology-editor', 'ontology-reviewer'] },
  },
  {
    path: '/data',
    name: 'data',
    component: () => import('@/views/DataCenterView.vue'),
    meta: { title: '数据接入与治理', roles: ['data-engineer', 'ontology-owner', 'ontology-editor'] },
  },
  {
    path: '/knowledge',
    name: 'knowledge',
    component: () => import('@/views/KnowledgeCenterView.vue'),
    meta: { title: '知识中心', roles: ['knowledge-operator', 'ontology-owner', 'ontology-editor'] },
  },
  {
    path: '/agent',
    name: 'agent',
    component: () => import('@/views/AgentCenterView.vue'),
    meta: { title: 'Agent 与行动中心', roles: ['agent-engineer', 'ontology-owner', 'ontology-editor'] },
  },
  {
    path: '/assembly',
    name: 'assembly',
    component: () => import('@/views/AssemblyCenterView.vue'),
    meta: { title: '应用装配中心', roles: ['ontology-owner', 'ontology-editor'] },
  },
  {
    path: '/query',
    name: 'query',
    component: () => import('@/views/QueryConsoleView.vue'),
    meta: { title: '受控查询控制台', roles: ['ontology-owner', 'ontology-editor', 'ontology-reviewer', 'data-engineer'] },
  },
  {
    path: '/governance',
    name: 'governance',
    component: () => import('@/views/GovernanceCenterView.vue'),
    meta: { title: '语义治理中心', roles: ['ontology-owner', 'ontology-editor', 'ontology-reviewer', 'knowledge-operator'] },
  },
  {
    path: '/platform-ops',
    name: 'platform-ops',
    component: () => import('@/views/PlatformOpsView.vue'),
    meta: { title: '平台运维中心', roles: ['ontology-owner', 'ontology-editor', 'agent-engineer', 'data-engineer'] },
  },
  {
    path: '/guide',
    name: 'guide',
    component: () => import('@/views/GuideView.vue'),
    meta: { title: '使用指南 · 端到端本体建模' },
  },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

export const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach(async (to) => {
  if (to.name === 'login') {
    return true
  }
  if (!getToken()) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  const auth = useAuthStore()
  await auth.fetchProfile()
  const required = (to.meta.roles as string[] | undefined) ?? []
  if (required.length) {
    const allowed = auth.roles.some((role) => required.includes(role))
    if (!allowed) {
      ElMessage.error('当前角色无此界面权限，已返回工作台首页')
      return { name: 'dashboard' }
    }
  }
  return true
})
