<script setup lang="ts">
withDefaults(
  defineProps<{
    tone?: 'g' | 'o' | 'r' | 'b' | 'p' | 't' | 'gray'
    size?: 'default' | 'small'
  }>(),
  { tone: 'gray', size: 'default' },
)
</script>

<template>
  <span class="ont-tag" :class="[`tone-${tone}`, `size-${size}`]">
    <slot />
  </span>
</template>

<style scoped>
.ont-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 10px;
  font-weight: 600;
  line-height: 1.6;
  white-space: nowrap;
}
.tone-g {
  background: var(--color-success-bg);
  color: var(--color-success);
}
.tone-o {
  background: var(--color-warn-bg);
  color: var(--color-warn);
}
.tone-r {
  background: var(--color-danger-bg);
  color: var(--color-danger);
}
.tone-b {
  background: var(--color-info-bg);
  color: var(--color-info);
}
.tone-p {
  background: var(--color-primary-bg);
  color: var(--color-primary);
}
.tone-t {
  background: var(--color-teal-bg);
  color: var(--color-teal);
}
.tone-gray {
  background: var(--color-bg);
  color: var(--color-text-2);
}
.size-small {
  font-size: 9px;
  padding: 1px 6px;
}
</style>
