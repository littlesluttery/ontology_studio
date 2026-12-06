<script setup lang="ts">
import { computed } from 'vue'
import OntTag from '@/components/base/OntTag.vue'
import type { ValidationGateDTO } from '@/types/validation'

const props = defineProps<{ gate: ValidationGateDTO }>()

const emit = defineEmits<{
  'view-detail': [gate: ValidationGateDTO]
}>()

const statusTone = computed<'g' | 'o' | 'r'>(() => {
  if (props.gate.status === 'pass') return 'g'
  if (props.gate.status === 'warn') return 'o'
  return 'r'
})

const statusLabel = computed(() => {
  if (props.gate.status === 'pass') return '通过'
  if (props.gate.status === 'warn') {
    return `${props.gate.issues.filter((i) => i.level === 'warn').length} 警告`
  }
  return `${props.gate.issues.filter((i) => i.level === 'block').length} 阻断`
})

const duration = computed(() => `${(props.gate.durationMs / 1000).toFixed(1)}s`)
</script>

<template>
  <article class="gate-card">
    <div class="gh">
      <div class="gn" :class="`tone-${gate.status}`">{{ gate.id }}</div>
      <div>
        <div class="gt">{{ gate.name }}</div>
        <div class="gs">{{ gate.tool }}</div>
      </div>
      <OntTag :tone="statusTone" class="status">{{ statusLabel }}</OntTag>
    </div>
    <ul class="checks">
      <li v-for="check in gate.checks" :key="check.label">
        <span :class="check.ok ? 'ok' : 'bad'">{{ check.ok ? '✓' : '⚠' }}</span>
        {{ check.label }}
      </li>
      <li class="muted">耗时 {{ duration }}</li>
    </ul>
    <button class="detail" type="button" @click="emit('view-detail', gate)">查看问题明细 →</button>
  </article>
</template>

<style scoped>
.gate-card {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  padding: 16px 18px;
}
.gh {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-bottom: 12px;
}
.gn {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 12px;
}
.tone-pass {
  background: var(--color-info-bg);
  color: var(--color-info);
}
.tone-warn {
  background: var(--color-warn-bg);
  color: var(--color-warn);
}
.tone-block {
  background: var(--color-danger-bg);
  color: var(--color-danger);
}
.gt {
  font-size: 13px;
  font-weight: 650;
}
.gs {
  font-size: 10px;
  color: var(--color-text-3);
}
.status {
  margin-left: auto;
}
.checks {
  list-style: none;
  font-size: 11px;
  color: var(--color-text-2);
}
.checks li {
  padding: 4px 0;
  display: flex;
  gap: 7px;
  align-items: center;
}
.ok {
  color: var(--color-success);
}
.bad {
  color: var(--color-warn);
}
.muted {
  color: var(--color-text-3);
}
.detail {
  border: none;
  background: transparent;
  color: var(--color-primary);
  font-size: 10.5px;
  cursor: pointer;
  padding: 6px 0 0;
}
</style>
