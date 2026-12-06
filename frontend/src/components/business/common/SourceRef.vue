<script setup lang="ts">
import { computed } from 'vue'
import type { SourceReferenceDTO } from '@/types/knowledge'

const props = defineProps<{ source: SourceReferenceDTO; compact?: boolean }>()

const emit = defineEmits<{ open: [source: SourceReferenceDTO] }>()

const label = computed(() => props.source.label || `来源${props.source.index}`)
</script>

<template>
  <button
    type="button"
    class="cite"
    :class="{ compact }"
    :title="`${source.title} · ${source.section} · ${source.page}`"
    :aria-label="`查看来源依据：${source.title} ${source.section}`"
    @click.stop="emit('open', source)"
  >
    {{ label }}
  </button>
</template>

<style scoped>
.cite {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  background: var(--color-teal-bg);
  color: var(--color-teal);
  border: none;
  border-radius: 5px;
  padding: 1px 6px;
  font-size: 10px;
  margin: 0 2px;
  cursor: pointer;
  font-family: inherit;
}
.cite:hover {
  background: #ccfbf1;
}
.cite.compact {
  font-size: 9px;
  padding: 0 4px;
}
</style>
