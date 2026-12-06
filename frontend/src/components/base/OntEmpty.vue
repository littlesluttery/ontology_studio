<script setup lang="ts">
withDefaults(
  defineProps<{
    description?: string
    compact?: boolean
  }>(),
  { description: '暂无数据', compact: false },
)
</script>

<template>
  <div class="ont-empty" :class="{ compact }">
    <div class="glyph">Ω</div>
    <p class="desc">{{ description }}</p>
    <div v-if="$slots.action" class="action">
      <slot name="action" />
    </div>
  </div>
</template>

<style scoped>
.ont-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 36px 16px;
  color: var(--color-text-3);
  text-align: center;
}
.ont-empty.compact {
  padding: 18px 12px;
}
.glyph {
  width: 44px;
  height: 44px;
  border-radius: 12px;
  background: var(--color-bg);
  border: 1px dashed var(--color-border);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  color: var(--color-text-3);
  margin-bottom: 10px;
}
.desc {
  font-size: 11.5px;
  line-height: 1.7;
}
.action {
  margin-top: 12px;
}
</style>
