<script setup lang="ts">
import OntTag from '@/components/base/OntTag.vue'

defineProps<{ source: string }>()
</script>

<template>
  <OntTag tone="t" size="small">✦ 候选 · {{ source }}</OntTag>
</template>
