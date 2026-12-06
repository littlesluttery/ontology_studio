<script setup lang="ts">
import { computed } from 'vue'
import OntTag from '@/components/base/OntTag.vue'
import type { Zone } from '@/types/ontology'

const props = defineProps<{ zone: Zone; version?: string; showDot?: boolean }>()

const tone = computed<'p' | 'o' | 'g'>(() => {
  if (props.zone === 'candidate') return 'p'
  if (props.zone === 'review') return 'o'
  return 'g'
})

const label = computed(() => {
  if (props.zone === 'candidate') return '候选区'
  if (props.zone === 'review') return '评审区'
  return '生产区'
})
</script>

<template>
  <OntTag :tone="tone">
    <span v-if="showDot" class="dot" />
    {{ label }}<template v-if="version"> {{ version }}</template>
    <slot />
  </OntTag>
</template>

<style scoped>
.dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
  display: inline-block;
}
</style>
