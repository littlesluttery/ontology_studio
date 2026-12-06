<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Breadcrumb, { type BreadcrumbItem } from './Breadcrumb.vue'
import NotificationCenter from './NotificationCenter.vue'
import UserMenu from './UserMenu.vue'
import OntIcon from '@/components/base/OntIcon.vue'
import { getOntology } from '@/api/ontology'
import { useAppStore } from '@/stores/app'
import { useOntologyStore } from '@/stores/ontology'

const route = useRoute()
const router = useRouter()
const app = useAppStore()
const ontology = useOntologyStore()

const spaceName = ref('')

watch(
  () => route.params.ontologyId as string | undefined,
  async (id) => {
    if (!id) {
      spaceName.value = ''
      return
    }
    if (ontology.currentOntology?.id === id) {
      spaceName.value = ontology.currentOntology.name
      return
    }
    try {
      const space = await getOntology(id)
      spaceName.value = space.name
    } catch {
      spaceName.value = ''
    }
  },
  { immediate: true },
)

const items = computed<BreadcrumbItem[]>(() => {
  const list: BreadcrumbItem[] = []
  const title = (route.meta.title as string) || '工作台首页'
  const modeling = ['modeling', 'cq', 'validation'].includes(String(route.name))
  const spaceId = (route.params.ontologyId as string) || 'supply-chain'
  if (modeling) {
    list.push({ label: spaceName.value || '本体空间', path: `/modeling/${spaceId}` })
  }
  list.push({ label: title })
  return list
})
</script>

<template>
  <header class="topbar">
    <Breadcrumb :items="items" />
    <button class="top-search" type="button" aria-label="打开全局搜索" @click="app.toggleSearch(true)">
      <OntIcon name="search" :size="14" />
      <span class="placeholder">搜索本体、对象、CQ、文档…</span>
      <span class="kbd">Ctrl K</span>
    </button>
    <button
      class="top-icon"
      type="button"
      title="使用指南：端到端本体建模"
      aria-label="打开使用指南"
      @click="router.push('/guide')"
    >
      <OntIcon name="document" :size="16" />
    </button>
    <NotificationCenter />
    <UserMenu />
  </header>
</template>

<style scoped>
.topbar {
  height: var(--header-h);
  background: var(--color-surface);
  border-bottom: 1px solid var(--color-border);
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 0 24px;
  position: sticky;
  top: 0;
  z-index: 20;
}
.top-search {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 8px;
  background: var(--color-bg);
  border: 1px solid var(--color-border);
  border-radius: 8px;
  padding: 7px 12px;
  width: 260px;
  color: var(--color-text-3);
  cursor: pointer;
  font-family: inherit;
}
.top-search:hover {
  border-color: var(--color-primary);
}
.top-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border-radius: 8px;
  border: 1px solid var(--color-border);
  background: var(--color-bg);
  color: var(--color-text-2);
  cursor: pointer;
}
.top-icon:hover {
  border-color: var(--color-primary);
  color: var(--color-primary);
}
.placeholder {
  font-size: 12px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  flex: 1;
  text-align: left;
}
.kbd {
  font-size: 9px;
  border: 1px solid var(--color-border);
  background: var(--color-surface);
  border-radius: 4px;
  padding: 1px 4px;
  white-space: nowrap;
}
@media (max-width: 900px) {
  .topbar {
    padding: 0 14px;
    gap: 10px;
  }
  .top-search {
    width: 150px;
  }
  .kbd {
    display: none;
  }
}
</style>
