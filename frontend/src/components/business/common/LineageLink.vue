<script setup lang="ts">
defineProps<{ from: string; to: string; type: string }>()
</script>

<template>
  <div class="lineage">
    <span class="from mono">{{ from }}</span>
    <span class="arrow" :title="type">{{ type === 'fk->link' ? '⇢' : '→' }}</span>
    <span class="to mono">{{ to }}</span>
    <span class="type">{{ type }}</span>
  </div>
</template>

<style scoped>
.lineage {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 8px;
  border-radius: 6px;
  background: var(--color-surface-2);
  border: 1px solid var(--color-border-2);
  font-size: 10.5px;
}
.from {
  color: var(--color-text-2);
}
.to {
  color: var(--color-primary);
  font-weight: 600;
}
.arrow {
  color: var(--color-primary);
}
.type {
  margin-left: auto;
  font-size: 9px;
  color: var(--color-text-3);
}
</style>
