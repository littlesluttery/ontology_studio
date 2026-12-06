<script setup lang="ts">
import { computed } from 'vue'
import type { Zone } from '@/types/ontology'

const props = withDefaults(
  defineProps<{
    modelValue: Zone
    zones?: Zone[]
    version?: string
    disabled?: boolean
  }>(),
  { zones: () => ['candidate', 'review', 'production'], disabled: false },
)

const emit = defineEmits<{
  'update:modelValue': [value: Zone]
  change: [value: Zone]
}>()

const labels: Record<Zone, string> = {
  candidate: '候选区',
  review: '评审区',
  production: '生产区',
}

const items = computed(() => props.zones)

function pick(zone: Zone): void {
  if (props.disabled) {
    return
  }
  emit('update:modelValue', zone)
  emit('change', zone)
}
</script>

<template>
  <div class="zones" role="tablist" aria-label="三区切换">
    <button
      v-for="zone in items"
      :key="zone"
      type="button"
      class="zone"
      role="tab"
      :aria-selected="modelValue === zone"
      :class="{ on: modelValue === zone, prod: zone === 'production' }"
      :disabled="disabled"
      @click="pick(zone)"
    >
      <span v-if="zone === 'production'" class="dot" />
      {{ labels[zone] }}<template v-if="zone === 'production' && version"> {{ version }}</template>
    </button>
  </div>
</template>

<style scoped>
.zones {
  display: flex;
  gap: 3px;
  background: var(--color-bg);
  padding: 3px;
  border-radius: 8px;
}
.zone {
  padding: 5px 11px;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 600;
  color: var(--color-text-2);
  cursor: pointer;
  border: none;
  background: transparent;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-family: inherit;
}
.zone.on {
  background: var(--color-surface);
  color: var(--color-primary);
  box-shadow: var(--shadow);
}
.zone.on.prod {
  color: var(--color-success);
}
.zone:disabled {
  cursor: not-allowed;
  opacity: 0.7;
}
.dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
  display: inline-block;
}
</style>
