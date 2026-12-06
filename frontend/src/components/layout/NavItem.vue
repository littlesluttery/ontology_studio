<script setup lang="ts">
import OntIcon from '@/components/base/OntIcon.vue'
import type { NavItemDTO } from './nav'

defineProps<{
  item: NavItemDTO
  active: boolean
  collapsed?: boolean
}>()

const emit = defineEmits<{
  click: [item: NavItemDTO]
}>()
</script>

<template>
  <button
    class="nav-item"
    type="button"
    :class="{ active, 'is-collapsed': collapsed }"
    :aria-label="item.label"
    :title="collapsed ? item.label : undefined"
    @click="emit('click', item)"
  >
    <OntIcon class="ic" :name="item.icon" :size="17" />
    <span v-if="!collapsed" class="label">{{ item.label }}</span>
    <span v-if="!collapsed && item.step" class="step">{{ item.step }}</span>
    <span v-if="!collapsed && item.badge" class="badge">{{ item.badge }}</span>
  </button>
</template>

<style scoped>
.nav-item {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 9px 12px;
  border-radius: 8px;
  cursor: pointer;
  margin-bottom: 2px;
  color: #94a3b8;
  font-size: 13px;
  transition: 0.15s;
  border: none;
  width: 100%;
  text-align: left;
  background: transparent;
}
.nav-item:hover {
  background: rgba(255, 255, 255, 0.06);
  color: #e2e8f0;
}
.nav-item.active {
  background: var(--color-primary);
  color: #fff;
  box-shadow: 0 4px 12px rgba(79, 70, 229, 0.35);
}
.nav-item.is-collapsed {
  justify-content: center;
  padding: 9px 0;
}
.ic {
  flex: 0 0 17px;
  opacity: 0.9;
}
.label {
  flex: 1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.step {
  flex: 0 0 auto;
  min-width: 16px;
  height: 16px;
  border-radius: 5px;
  border: 1px solid rgba(255, 255, 255, 0.18);
  color: #cbd5e1;
  font-size: 9.5px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0 4px;
}
.nav-item.active .step {
  border-color: rgba(255, 255, 255, 0.55);
  color: #fff;
}
.badge {
  background: rgba(255, 255, 255, 0.14);
  border-radius: 10px;
  padding: 1px 7px;
  font-size: 10px;
}
.nav-item.active .badge {
  background: rgba(255, 255, 255, 0.25);
}
</style>
