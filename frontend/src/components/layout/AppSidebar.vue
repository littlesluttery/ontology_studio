<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import NavItem from './NavItem.vue'
import { NAV_GROUPS, type NavItemDTO } from './nav'
import { useAppStore } from '@/stores/app'
import { useAuthStore } from '@/stores/auth'

const app = useAppStore()
const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const collapsed = computed(() => app.sidebarCollapsed)

const groups = computed(() =>
  NAV_GROUPS.map((group) => ({
    ...group,
    items: group.items.filter((item) => {
      if (!item.roles || !item.roles.length) {
        return true
      }
      return auth.roles.some((role) => item.roles?.includes(role))
    }),
  })).filter((group) => group.items.length > 0),
)

function isActive(item: NavItemDTO): boolean {
  if (item.path === '/') {
    return route.path === '/'
  }
  if (item.path === '/modeling/supply-chain') {
    return route.name === 'modeling' || route.name === 'canvas'
  }
  if (item.path === '/agent') {
    return route.path === '/agent'
  }
  return route.path === item.path
}

function open(item: NavItemDTO): void {
  if (route.fullPath !== item.path) {
    router.push(item.path)
  }
}
</script>

<template>
  <aside class="sidebar" :class="{ collapsed }" aria-label="主导航">
    <div class="brand">
      <div class="logo">Ω</div>
      <div v-if="!collapsed" class="brand-text">
        <b>Ontology Studio</b>
        <small>端到端本体建模平台</small>
      </div>
    </div>
    <nav class="nav">
      <template v-for="group in groups" :key="group.key">
        <div v-if="!collapsed" class="nav-label">{{ group.label }}</div>
        <NavItem
          v-for="item in group.items"
          :key="group.key + '-' + item.key"
          :item="item"
          :active="isActive(item)"
          :collapsed="collapsed"
          @click="open"
        />
      </template>
    </nav>
    <div class="side-foot">
      <div v-if="!collapsed" class="env"><span class="dot" />私有化环境 · 内网</div>
      <div v-if="!collapsed" class="ver">v1.0.0 · 数据不出内网</div>
      <button class="collapse" type="button" :aria-label="collapsed ? '展开侧栏' : '收起侧栏'" @click="app.toggleSidebar()">
        {{ collapsed ? '»' : '«' }}
      </button>
    </div>
  </aside>
</template>

<style scoped>
.sidebar {
  width: var(--sidebar-w);
  flex: 0 0 var(--sidebar-w);
  background: var(--color-sidebar);
  color: var(--color-sidebar-text);
  display: flex;
  flex-direction: column;
  position: sticky;
  top: 0;
  height: 100vh;
  transition: width 0.18s ease, flex-basis 0.18s ease;
  z-index: 30;
}
.sidebar.collapsed {
  width: var(--sidebar-w-collapsed);
  flex-basis: var(--sidebar-w-collapsed);
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 20px 20px 18px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  min-height: 78px;
}
.sidebar.collapsed .brand {
  padding: 20px 0;
  justify-content: center;
}
.logo {
  width: 34px;
  height: 34px;
  border-radius: 9px;
  background: linear-gradient(135deg, var(--color-primary), #7c3aed);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-weight: 800;
  font-size: 17px;
  box-shadow: 0 4px 12px rgba(79, 70, 229, 0.4);
  flex: 0 0 34px;
}
.brand-text {
  min-width: 0;
}
.brand b {
  color: #fff;
  font-size: 15px;
  display: block;
  letter-spacing: 0.3px;
  white-space: nowrap;
}
.brand small {
  color: #64748b;
  font-size: 10px;
  letter-spacing: 1px;
  white-space: nowrap;
}
.nav {
  padding: 12px 10px;
  flex: 1;
  overflow-y: auto;
}
.sidebar.collapsed .nav {
  padding: 12px 8px;
}
.nav-label {
  font-size: 10px;
  color: #64748b;
  letter-spacing: 1.5px;
  padding: 14px 12px 6px;
  text-transform: uppercase;
}
.side-foot {
  padding: 14px 16px;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
  font-size: 11px;
  color: #64748b;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.env {
  display: flex;
  align-items: center;
  gap: 7px;
  color: #34d399;
}
.dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: currentColor;
  display: inline-block;
}
.ver {
  font-size: 10px;
}
.collapse {
  margin-top: 8px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  background: transparent;
  color: #94a3b8;
  border-radius: 6px;
  font-size: 11px;
  padding: 4px 0;
  cursor: pointer;
  width: 100%;
}
.collapse:hover {
  background: rgba(255, 255, 255, 0.06);
  color: #e2e8f0;
}
@media (max-width: 1100px) {
  .sidebar {
    width: var(--sidebar-w-collapsed);
    flex-basis: var(--sidebar-w-collapsed);
  }
}
</style>
