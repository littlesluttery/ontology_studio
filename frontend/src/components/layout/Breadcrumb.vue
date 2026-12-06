<script setup lang="ts">
export interface BreadcrumbItem {
  label: string
  path?: string
}

defineProps<{ items: BreadcrumbItem[] }>()
</script>

<template>
  <nav class="crumb" aria-label="面包屑">
    <span class="brand-crumb">Ontology Studio</span>
    <template v-for="(item, index) in items" :key="index">
      <span class="sep">/</span>
      <router-link v-if="item.path && index < items.length - 1" :to="item.path" class="link">{{ item.label }}</router-link>
      <b v-else>{{ item.label }}</b>
    </template>
  </nav>
</template>

<style scoped>
.crumb {
  font-size: 13px;
  color: var(--color-text-2);
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  white-space: nowrap;
  overflow: hidden;
}
.brand-crumb {
  color: var(--color-text-3);
}
.sep {
  color: var(--color-border);
}
b {
  color: var(--color-text);
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
}
.link {
  color: var(--color-text-2);
}
.link:hover {
  color: var(--color-primary);
}
</style>
