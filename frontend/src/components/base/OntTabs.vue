<script setup lang="ts">
export interface TabItem {
  name: string
  label: string
  badge?: string | number
}

withDefaults(
  defineProps<{
    modelValue: string
    items: TabItem[]
    small?: boolean
  }>(),
  { small: false },
)

const emit = defineEmits<{
  'update:modelValue': [value: string]
  change: [value: string]
}>()

function onChange(value: string | number): void {
  emit('update:modelValue', String(value))
  emit('change', String(value))
}
</script>

<template>
  <el-tabs
    :model-value="modelValue"
    class="ont-tabs"
    :class="{ small }"
    @update:model-value="onChange"
  >
    <el-tab-pane v-for="item in items" :key="item.name" :name="item.name">
      <template #label>
        <span class="tab-label">
          {{ item.label }}
          <span v-if="item.badge !== undefined && item.badge !== ''" class="badge">{{ item.badge }}</span>
        </span>
      </template>
      <slot :name="item.name" />
    </el-tab-pane>
  </el-tabs>
</template>

<style scoped>
.ont-tabs :deep(.el-tabs__nav-wrap::after) {
  height: 1px;
  background: var(--color-border-2);
}
.ont-tabs :deep(.el-tabs__item) {
  font-size: 12px;
  height: 40px;
  color: var(--color-text-2);
}
.ont-tabs :deep(.el-tabs__item.is-active) {
  color: var(--color-primary);
  font-weight: 600;
}
.ont-tabs.small :deep(.el-tabs__item) {
  height: 32px;
  font-size: 11px;
}
.tab-label {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.badge {
  background: var(--color-warn-bg);
  color: var(--color-warn);
  border-radius: 10px;
  padding: 0 6px;
  font-size: 9px;
  font-weight: 700;
}
</style>
