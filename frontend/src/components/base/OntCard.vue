<script setup lang="ts">
withDefaults(
  defineProps<{
    title?: string
    sub?: string
    padding?: string
    hoverable?: boolean
    bordered?: boolean
  }>(),
  { padding: '0', hoverable: false, bordered: true },
)
</script>

<template>
  <section class="ont-card" :class="{ hoverable, bordered }">
    <header v-if="title || $slots.title || $slots.actions" class="card-h">
      <div class="head-main">
        <slot name="title">
          <h3>{{ title }}</h3>
        </slot>
        <span v-if="sub" class="sub">{{ sub }}</span>
      </div>
      <div v-if="$slots.actions" class="head-actions">
        <slot name="actions" />
      </div>
    </header>
    <div class="card-b" :style="{ padding }">
      <slot />
    </div>
    <footer v-if="$slots.footer" class="card-f">
      <slot name="footer" />
    </footer>
  </section>
</template>

<style scoped>
.ont-card {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.ont-card.bordered {
  overflow: hidden;
}
.ont-card.hoverable {
  transition: 0.18s;
  cursor: pointer;
}
.ont-card.hoverable:hover {
  transform: translateY(-3px);
  box-shadow: var(--shadow-md);
  border-color: var(--color-primary);
}
.card-h {
  padding: 14px 18px;
  border-bottom: 1px solid var(--color-border-2);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.head-main {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.card-h h3 {
  font-size: 13px;
  font-weight: 650;
}
.sub {
  font-size: 11px;
  color: var(--color-text-3);
}
.head-actions {
  display: flex;
  align-items: center;
  gap: 6px;
}
.card-b {
  padding: 18px;
  flex: 1;
  min-width: 0;
}
.card-f {
  border-top: 1px solid var(--color-border-2);
  padding: 12px 18px;
}
</style>
