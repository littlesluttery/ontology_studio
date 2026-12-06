<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { searchAll } from '@/api/dashboard'
import OntIcon from '@/components/base/OntIcon.vue'
import OntTag from '@/components/base/OntTag.vue'
import OntEmpty from '@/components/base/OntEmpty.vue'
import { useAppStore } from '@/stores/app'
import type { SearchGroup, SearchResult } from '@/types/api'

const app = useAppStore()
const router = useRouter()

const keyword = ref('')
const groups = ref<SearchGroup[]>([])
const loading = ref(false)
const inputRef = ref<HTMLInputElement | null>(null)
let timer: ReturnType<typeof setTimeout> | null = null

const kindTone: Record<string, 'p' | 'o' | 't' | 'r'> = {
  objectType: 'p',
  cq: 'o',
  document: 't',
  action: 'r',
}

async function run(value: string): Promise<void> {
  const text = value.trim()
  if (!text) {
    groups.value = []
    return
  }
  loading.value = true
  try {
    const result = await searchAll(text)
    groups.value = result.groups
  } finally {
    loading.value = false
  }
}

watch(keyword, (value) => {
  if (timer) {
    clearTimeout(timer)
  }
  timer = setTimeout(() => run(value), 280)
})

function close(): void {
  app.toggleSearch(false)
  keyword.value = ''
  groups.value = []
}

function select(item: SearchResult): void {
  router.push(item.path)
  close()
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    close()
  }
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault()
    app.toggleSearch(true)
  }
}

watch(
  () => app.globalSearchOpen,
  async (open) => {
    if (open) {
      await nextTick()
      inputRef.value?.focus()
    }
  },
)

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  if (timer) {
    clearTimeout(timer)
  }
})
</script>

<template>
  <div v-if="app.globalSearchOpen" class="overlay" role="dialog" aria-label="全局搜索" @click.self="close">
    <div class="panel">
      <div class="input-row">
        <OntIcon name="search" :size="16" />
        <input ref="inputRef" v-model="keyword" placeholder="搜索本体、对象类型、CQ、知识文档、Action…" aria-label="全局搜索输入" />
        <button class="close" type="button" aria-label="关闭搜索" @click="close">Esc</button>
      </div>
      <div class="results">
        <div v-if="loading" class="loading">检索中…</div>
        <template v-else-if="groups.length">
          <div v-for="group in groups" :key="group.label" class="group">
            <div class="group-label">{{ group.label }}</div>
            <button v-for="item in group.items" :key="item.id" type="button" class="result" @click="select(item)">
              <OntTag :tone="kindTone[item.kind] ?? 'gray'" size="small">{{ item.kind }}</OntTag>
              <div class="text">
                <b>{{ item.title }}</b>
                <span>{{ item.subtitle }}</span>
              </div>
              <OntIcon name="arrowRight" :size="13" class="arrow" />
            </button>
          </div>
        </template>
        <OntEmpty v-else :description="keyword ? '没有匹配结果，试试对象类型名或 CQ 关键词' : '输入关键词开始检索：对象类型 / CQ / 知识文档 / Action'" />
      </div>
      <div class="foot">
        <span>跨实体搜索 · 结果按类型分组</span>
        <span>Esc 关闭</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.overlay {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.42);
  backdrop-filter: blur(2px);
  z-index: 100;
  display: flex;
  align-items: flex-start;
  justify-content: center;
  padding-top: 12vh;
}
.panel {
  width: min(640px, 92vw);
  background: var(--color-surface);
  border-radius: 14px;
  box-shadow: 0 24px 60px rgba(15, 23, 42, 0.28);
  overflow: hidden;
}
.input-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 18px;
  border-bottom: 1px solid var(--color-border-2);
  color: var(--color-text-3);
}
.input-row input {
  flex: 1;
  border: none;
  outline: none;
  font-size: 14px;
  font-family: inherit;
  color: var(--color-text);
}
.close {
  border: 1px solid var(--color-border);
  background: var(--color-bg);
  border-radius: 6px;
  font-size: 10px;
  color: var(--color-text-2);
  padding: 2px 7px;
  cursor: pointer;
}
.results {
  max-height: 52vh;
  overflow-y: auto;
  padding: 10px 8px;
}
.loading {
  padding: 18px;
  text-align: center;
  font-size: 11px;
  color: var(--color-text-3);
}
.group-label {
  font-size: 10px;
  color: var(--color-text-3);
  text-transform: uppercase;
  letter-spacing: 1px;
  font-weight: 700;
  padding: 8px 12px 4px;
}
.result {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 10px;
  border: none;
  background: transparent;
  padding: 9px 12px;
  border-radius: 8px;
  cursor: pointer;
  text-align: left;
}
.result:hover {
  background: var(--color-primary-bg);
}
.text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.text b {
  font-size: 12px;
  font-weight: 600;
  color: var(--color-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.text span {
  font-size: 10px;
  color: var(--color-text-3);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.arrow {
  color: var(--color-text-3);
}
.foot {
  display: flex;
  justify-content: space-between;
  padding: 8px 18px;
  border-top: 1px solid var(--color-border-2);
  font-size: 10px;
  color: var(--color-text-3);
}
</style>
