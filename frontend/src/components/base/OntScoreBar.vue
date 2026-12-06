<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    value: number
    color?: string
    showLabel?: boolean
    height?: number
  }>(),
  { showLabel: true, height: 6 },
)

const resolvedColor = computed(() => {
  if (props.color) {
    return props.color
  }
  if (props.value < 60) {
    return 'var(--color-danger)'
  }
  if (props.value < 80) {
    return 'var(--color-warn)'
  }
  return 'var(--color-success)'
})

const width = computed(() => `${Math.max(0, Math.min(100, props.value))}%`)
</script>

<template>
  <div class="score-wrap">
    <div class="score-bar" :style="{ height: `${height}px` }" role="progressbar" :aria-valuenow="value" aria-valuemin="0" aria-valuemax="100">
      <i :style="{ width, background: resolvedColor }" />
    </div>
    <b v-if="showLabel" class="label" :style="{ color: resolvedColor }">{{ Math.round(value) }}%</b>
  </div>
</template>

<style scoped>
.score-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
  min-width: 0;
}
.label {
  font-size: 10px;
  flex: 0 0 auto;
}
</style>
