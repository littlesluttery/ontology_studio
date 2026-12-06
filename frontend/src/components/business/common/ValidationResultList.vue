<script setup lang="ts">
import OntTag from '@/components/base/OntTag.vue'
import OntEmpty from '@/components/base/OntEmpty.vue'
import type { ValidationIssue } from '@/types/validation'

defineProps<{ issues: ValidationIssue[] }>()

const emit = defineEmits<{
  locate: [issue: ValidationIssue]
}>()
</script>

<template>
  <div class="list">
    <button
      v-for="issue in issues"
      :key="issue.id"
      type="button"
      class="issue"
      :class="issue.level"
      @click="emit('locate', issue)"
    >
      <OntTag :tone="issue.level === 'block' ? 'r' : 'o'" size="small">
        {{ issue.level === 'block' ? '阻断' : '警告' }}
      </OntTag>
      <div class="text">
        <b>{{ issue.message }}</b>
        <span v-if="issue.target" class="target mono">{{ issue.target }}</span>
        <span v-if="issue.hint" class="hint">{{ issue.hint }}</span>
      </div>
      <span class="code mono">{{ issue.code }}</span>
    </button>
    <OntEmpty v-if="!issues.length" compact description="校验问题为零；仍建议运行 CQ 回归后再发布" />
  </div>
</template>

<style scoped>
.list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.issue {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  width: 100%;
  text-align: left;
  border: 1px solid var(--color-border-2);
  background: var(--color-surface-2);
  border-radius: 8px;
  padding: 8px 10px;
  cursor: pointer;
  font-family: inherit;
}
.issue:hover {
  border-color: var(--color-primary);
}
.issue.block {
  border-left: 3px solid var(--color-danger);
}
.issue.warn {
  border-left: 3px solid var(--color-warn);
}
.text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.text b {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--color-text);
}
.target {
  font-size: 10px;
  color: var(--color-text-3);
}
.hint {
  font-size: 10px;
  color: var(--color-text-2);
}
.code {
  font-size: 9px;
  color: var(--color-text-3);
  white-space: nowrap;
}
</style>
