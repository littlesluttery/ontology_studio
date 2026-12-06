<script setup lang="ts">
import { computed } from 'vue'
import OntTag from '@/components/base/OntTag.vue'

const props = withDefaults(defineProps<{ value: number; label?: string; decimals?: number }>(), {
  label: '置信度',
  decimals: 2,
})

const tone = computed<'g' | 'o' | 'r'>(() => {
  if (props.value >= 0.85) return 'g'
  if (props.value >= 0.7) return 'o'
  return 'r'
})
</script>

<template>
  <OntTag :tone="tone" size="small">{{ label }} {{ value.toFixed(decimals) }}</OntTag>
</template>
