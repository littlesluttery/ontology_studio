<script setup lang="ts">
import { computed } from 'vue'
import type { GateCheckDTO } from '@/types/validation'

const props = defineProps<{ checks: GateCheckDTO[] }>()

const items = computed(() => props.checks)

function icon(status: GateCheckDTO['status']): string {
  if (status === 'pass') return '✓'
  if (status === 'block') return '✕'
  if (status === 'warn') return '⚠'
  return '○'
}

function tone(status: GateCheckDTO['status']): string {
  if (status === 'pass') return 'ok'
  if (status === 'block') return 'bad'
  if (status === 'warn') return 'warn'
  return 'wait'
}
</script>

<template>
  <div class="checklist">
    <div v-for="check in items" :key="check.id" class="row">
      <span class="icon" :class="tone(check.status)">{{ icon(check.status) }}</span>
      <div class="text">
        <b>{{ check.code }} {{ check.label }}</b>
        <span v-if="check.note">{{ check.note }}</span>
      </div>
    </div>
    <div v-if="!items.length" class="row wait">
      <span class="icon wait">○</span>
      <div class="text"><b>尚未加载门禁 G1–G5</b></div>
    </div>
  </div>
</template>

<style scoped>
.checklist {
  font-size: 11.5px;
  line-height: 2.1;
}
.row {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  padding: 3px 0;
}
.icon {
  width: 14px;
  flex: 0 0 14px;
  text-align: center;
}
.ok {
  color: var(--color-success);
}
.bad {
  color: var(--color-danger);
}
.warn {
  color: var(--color-warn);
}
.wait {
  color: var(--color-text-3);
}
.text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.text b {
  font-weight: 600;
}
.text span {
  font-size: 10px;
  color: var(--color-text-3);
}
</style>
