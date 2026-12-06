<script setup lang="ts">
import { ref } from 'vue'
import type { ElTree } from 'element-plus'

export interface OntTreeNode {
  id: string
  label: string
  icon?: string
  count?: number | string
  kind?: string
  children?: OntTreeNode[]
}

const props = withDefaults(
  defineProps<{
    data: OntTreeNode[]
    nodeKey?: string
    filterable?: boolean
    defaultExpandAll?: boolean
    selectedKey?: string
    ariaLabel?: string
  }>(),
  { nodeKey: 'id', filterable: true, defaultExpandAll: true, selectedKey: '' , ariaLabel: '资源树' },
)

const emit = defineEmits<{
  select: [node: OntTreeNode]
}>()

const treeRef = ref<InstanceType<typeof ElTree> | null>(null)
const filterText = ref('')

function filter(value: string): void {
  filterText.value = value
  treeRef.value?.filter(value)
}

function filterNode(value: string, data: unknown): boolean {
  if (!value) {
    return true
  }
  const node = data as OntTreeNode
  return node.label.toLowerCase().includes(value.toLowerCase())
}

function onClick(data: unknown): void {
  emit('select', data as OntTreeNode)
}
</script>

<template>
  <div class="ont-tree">
    <div v-if="filterable" class="tree-search">
      <input v-model="filterText" :placeholder="`在${ariaLabel}中筛选…`" :aria-label="ariaLabel" @input="filter(filterText)" />
    </div>
    <el-tree
      ref="treeRef"
      :data="props.data"
      :node-key="nodeKey"
      :default-expand-all="defaultExpandAll"
      :current-node-key="selectedKey"
      :expand-on-click-node="false"
      highlight-current
      :filter-node-method="filterNode"
      class="tree"
      @node-click="onClick"
    >
      <template #default="{ data }">
        <div class="tree-node">
          <span class="label">{{ (data as OntTreeNode).label }}</span>
          <span v-if="(data as OntTreeNode).count !== undefined" class="count">{{ (data as OntTreeNode).count }}</span>
        </div>
      </template>
    </el-tree>
  </div>
</template>

<style scoped>
.tree-search {
  margin: 2px 4px 8px;
}
.tree-search input {
  width: 100%;
  border: 1px solid var(--color-border);
  background: var(--color-bg);
  border-radius: 7px;
  padding: 6px 9px;
  font-size: 11px;
  outline: none;
  font-family: inherit;
}
.tree-search input:focus {
  border-color: var(--color-primary);
}
.tree-node {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  min-width: 0;
  font-size: 11.5px;
}
.label {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.count {
  color: var(--color-text-3);
  font-size: 10px;
}
:deep(.el-tree) {
  background: transparent;
}
:deep(.el-tree-node__content) {
  border-radius: 6px;
  height: 30px;
}
:deep(.el-tree-node__content:hover) {
  background: var(--color-bg);
}
:deep(.el-tree-node.is-current > .el-tree-node__content) {
  background: var(--color-primary-bg);
  color: var(--color-primary);
  font-weight: 600;
}
:deep(.el-tree-node__expand-icon) {
  color: var(--color-text-3);
}
</style>
