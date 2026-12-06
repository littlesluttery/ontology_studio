<script setup lang="ts">
import AppHeader from './AppHeader.vue'
import AppSidebar from './AppSidebar.vue'
import GlobalConfirm from './GlobalConfirm.vue'
import GlobalSearch from './GlobalSearch.vue'
import { useAppStore } from '@/stores/app'

const app = useAppStore()
</script>

<template>
  <div class="layout" :class="{ collapsed: app.sidebarCollapsed }">
    <AppSidebar />
    <div class="main">
      <AppHeader />
      <main class="content">
        <slot />
      </main>
      <footer class="foot">
        端到端本体建模平台 · UI/UE 设计图 | 依据技术方案 FR-1~FR-7 与四大中心设计 | 私有化内网 v1.0.0
      </footer>
    </div>
    <GlobalSearch />
    <GlobalConfirm />
  </div>
</template>

<style scoped>
.layout {
  display: flex;
  min-height: 100vh;
  background: var(--color-bg);
}
.main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.content {
  padding: 24px;
  flex: 1;
  min-width: 0;
}
.foot {
  padding: 18px 24px;
  text-align: center;
  color: var(--color-text-3);
  font-size: 10px;
  border-top: 1px solid var(--color-border);
}
@media (max-width: 900px) {
  .content {
    padding: 16px;
  }
}
</style>
