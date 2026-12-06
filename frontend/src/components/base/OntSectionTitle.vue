<script setup lang="ts">
withDefaults(defineProps<{ label: string; hint?: string; sparse?: boolean }>(), { sparse: false })
</script>

<template>
  <div class="sec-row" :class="{ sparse }">
    <span class="sec-title">{{ label }}</span>
    <span v-if="hint" class="hint">{{ hint }}</span>
    <div v-if="$slots.default" class="extra">
      <slot />
    </div>
  </div>
</template>

<style scoped>
.sec-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 4px 0 12px;
}
.sec-row.sparse {
  margin: 16px 0 8px;
}
.sec-title {
  font-size: 11px;
  letter-spacing: 1px;
  color: var(--color-text-3);
  text-transform: uppercase;
  font-weight: 700;
}
.hint {
  font-size: 10px;
  color: var(--color-text-3);
}
.extra {
  margin-left: auto;
  display: flex;
  gap: 6px;
}
</style>
