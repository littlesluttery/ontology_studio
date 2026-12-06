<script setup lang="ts">
import OntIcon from './OntIcon.vue'

withDefaults(
  defineProps<{
    label: string
    value: string | number
    delta?: string
    tone?: 'primary' | 'teal' | 'warn' | 'danger' | 'info' | 'success'
    icon?: string
    warn?: boolean
  }>(),
  { tone: 'primary', warn: false },
)
</script>

<template>
  <div class="stat-card">
    <div class="lbl">
      <span>{{ label }}</span>
      <span v-if="icon" class="icbox" :class="`tone-${tone}`">
        <OntIcon :name="icon" :size="15" />
      </span>
    </div>
    <div class="num">{{ value }}</div>
    <div v-if="delta" class="delta" :class="{ warn }">{{ delta }}</div>
  </div>
</template>

<style scoped>
.stat-card {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  padding: 16px 18px;
  min-width: 0;
}
.lbl {
  font-size: 11px;
  color: var(--color-text-2);
  display: flex;
  align-items: center;
  gap: 6px;
}
.num {
  font-size: 26px;
  font-weight: 750;
  margin-top: 8px;
  letter-spacing: -1px;
  line-height: 1.15;
}
.delta {
  font-size: 11px;
  margin-top: 4px;
  color: var(--color-success);
}
.delta.warn {
  color: var(--color-warn);
}
.icbox {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-left: auto;
}
.tone-primary {
  background: var(--color-primary-bg);
  color: var(--color-primary);
}
.tone-teal {
  background: var(--color-teal-bg);
  color: var(--color-teal);
}
.tone-warn {
  background: var(--color-warn-bg);
  color: var(--color-warn);
}
.tone-danger {
  background: var(--color-danger-bg);
  color: var(--color-danger);
}
.tone-info {
  background: var(--color-info-bg);
  color: var(--color-info);
}
.tone-success {
  background: var(--color-success-bg);
  color: var(--color-success);
}
</style>
