<script setup lang="ts">
export interface KeyValueItem {
  k: string
  v: string
  mono?: boolean
  tone?: 'primary' | 'warn' | 'success' | 'teal'
}

defineProps<{ items: KeyValueItem[] }>()
</script>

<template>
  <dl class="kv">
    <template v-for="item in items" :key="item.k">
      <dt class="k">{{ item.k }}</dt>
      <dd class="v" :class="[item.tone ? `tone-${item.tone}` : '', { mono: item.mono }]">{{ item.v }}</dd>
    </template>
  </dl>
</template>

<style scoped>
.kv {
  display: grid;
  grid-template-columns: 110px 1fr;
  gap: 9px 14px;
  font-size: 12px;
}
.k {
  color: var(--color-text-2);
}
.v {
  min-width: 0;
  word-break: break-word;
}
.mono {
  font-family: var(--font-mono);
  font-size: 10.5px;
}
.tone-primary {
  color: var(--color-primary);
}
.tone-warn {
  color: var(--color-warn);
}
.tone-success {
  color: var(--color-success);
}
.tone-teal {
  color: var(--color-teal);
}
</style>
