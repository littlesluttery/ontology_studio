<script setup lang="ts">
import type { DiffLine } from '@/types/ontology'

defineProps<{ diff: DiffLine[]; compact?: boolean }>()

const emit = defineEmits<{ 'select-line': [line: DiffLine, index: number] }>()
</script>

<template>
  <div class="diff" :class="{ compact }">
    <button
      v-for="(line, index) in diff"
      :key="index"
      type="button"
      class="diff-line"
      :class="line.kind"
      @click="emit('select-line', line, index)"
    >
      {{ line.text }}
    </button>
    <div v-if="!diff.length" class="empty">无版本差异</div>
  </div>
</template>

<style scoped>
.diff {
  font-family: var(--font-mono);
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.diff-line {
  font-family: var(--font-mono);
  font-size: 10.5px;
  padding: 3px 10px;
  border-radius: 4px;
  white-space: pre-wrap;
  text-align: left;
  border: none;
  background: transparent;
  cursor: pointer;
  color: var(--color-text-3);
}
.diff-line.del {
  background: var(--color-danger-bg);
  color: #b91c1c;
}
.diff-line.add {
  background: var(--color-success-bg);
  color: #15803d;
}
.diff-line:hover {
  filter: brightness(0.97);
}
.compact .diff-line {
  font-size: 10px;
  padding: 2px 8px;
}
.empty {
  font-size: 11px;
  color: var(--color-text-3);
  padding: 8px;
}
</style>
