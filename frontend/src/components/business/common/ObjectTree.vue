<script setup lang="ts">
import { computed, ref } from 'vue'
import OntIcon from '@/components/base/OntIcon.vue'
import OntEmpty from '@/components/base/OntEmpty.vue'
import OntSearchInput from '@/components/base/OntSearchInput.vue'
import { useOntologyStore } from '@/stores/ontology'
import type { ResourceItem } from '@/types/ontology'

defineProps<{ ontologyId: string; selectedId?: string }>()

const emit = defineEmits<{ select: [node: ResourceItem] }>()

const ontology = useOntologyStore()
const keyword = ref('')

const ICONS: Record<string, { icon: string; color: string }> = {
  object: { icon: 'object', color: 'var(--color-primary)' },
  candidate: { icon: 'candidate', color: 'var(--color-teal)' },
  link: { icon: 'link', color: 'var(--color-teal)' },
  interface: { icon: 'interface', color: 'var(--color-warn)' },
  function: { icon: 'function', color: 'var(--color-info)' },
  action: { icon: 'action', color: 'var(--color-danger)' },
}

const groups = computed(() =>
  ontology.resources
    .map((group) => ({
      ...group,
      items: group.items.filter((item) => {
        if (!keyword.value) {
          return true
        }
        return (
          item.label.toLowerCase().includes(keyword.value.toLowerCase()) ||
          item.apiName.toLowerCase().includes(keyword.value.toLowerCase())
        )
      }),
    }))
    .filter((group) => group.items.length > 0),
)

function meta(item: ResourceItem): { icon: string; color: string } {
  return ICONS[item.kind] ?? ICONS.object
}
</script>

<template>
  <div class="object-tree">
    <OntSearchInput v-model="keyword" placeholder="搜索对象类型…" size="small" aria-label="搜索模型资源" />
    <div v-for="group in groups" :key="group.key" class="group">
      <div class="group-head">
        <span>{{ group.label }}</span>
        <span>{{ group.count }}</span>
      </div>
      <button
        v-for="item in group.items"
        :key="group.key + '-' + item.id"
        type="button"
        class="tree-item"
        :class="{ sel: selectedId === item.id || ontology.selectedTypeId === item.id }"
        @click="emit('select', item)"
      >
        <OntIcon class="ic" :name="meta(item).icon" :size="14" :style="{ color: meta(item).color }" />
        <span class="label">{{ item.label }}</span>
        <span v-if="item.count !== undefined" class="n">{{ item.count }}</span>
      </button>
    </div>
    <OntEmpty v-if="!groups.length" compact :description="keyword ? '没有匹配的模型资源' : '本体空间暂无资源'" />
  </div>
</template>

<style scoped>
.object-tree {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.group {
  margin-top: 4px;
}
.group-head {
  font-size: 10px;
  color: var(--color-text-3);
  font-weight: 700;
  letter-spacing: 0.6px;
  padding: 9px 6px 5px;
  display: flex;
  justify-content: space-between;
  text-transform: uppercase;
}
.tree-item {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 6px 8px;
  border-radius: 6px;
  font-size: 11.5px;
  cursor: pointer;
  color: var(--color-text);
  border: none;
  background: transparent;
  width: 100%;
  text-align: left;
  font-family: inherit;
}
.tree-item:hover {
  background: var(--color-bg);
}
.tree-item.sel {
  background: var(--color-primary-bg);
  color: var(--color-primary);
  font-weight: 600;
}
.ic {
  flex: 0 0 14px;
  opacity: 0.75;
}
.label {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.n {
  margin-left: auto;
  color: var(--color-text-3);
  font-size: 10px;
}
</style>
