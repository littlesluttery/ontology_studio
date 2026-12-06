<script setup lang="ts">
import { useRouter } from 'vue-router'
import OntIcon from '@/components/base/OntIcon.vue'

const props = withDefaults(
  defineProps<{
    icon: string
    tone: 'primary' | 'teal' | 'warn' | 'danger'
    title: string
    description: string
    flow: string[]
    path: string
  }>(),
  {},
)

const router = useRouter()

function open(): void {
  router.push(props.path)
}
</script>

<template>
  <article class="center-card" role="link" tabindex="0" :aria-label="title" @click="open" @keyup.enter="open">
    <div class="cico" :class="`tone-${tone}`">
      <OntIcon :name="icon" :size="21" />
    </div>
    <h4>{{ title }}</h4>
    <p>{{ description }}</p>
    <span class="arrow" aria-hidden="true">→</span>
    <div class="flow">
      <span v-for="step in flow" :key="step">{{ step }}</span>
    </div>
  </article>
</template>

<style scoped>
.center-card {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  padding: 18px;
  cursor: pointer;
  transition: 0.18s;
  position: relative;
  overflow: hidden;
}
.center-card:hover {
  transform: translateY(-3px);
  box-shadow: var(--shadow-md);
  border-color: var(--color-primary);
}
.cico {
  width: 42px;
  height: 42px;
  border-radius: 11px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 12px;
}
.tone-primary {
  background: var(--color-primary-bg);
  color: var(--color-primary);
}
.tone-teal {
  background: var(--color-teal-bg);
  color: var(--color-teal);
}
.tone-warn {
  background: var(--color-warn-bg);
  color: var(--color-warn);
}
.tone-danger {
  background: var(--color-danger-bg);
  color: var(--color-danger);
}
h4 {
  font-size: 14px;
  margin-bottom: 5px;
}
p {
  font-size: 11.5px;
  color: var(--color-text-2);
  line-height: 1.6;
}
.arrow {
  position: absolute;
  top: 18px;
  right: 18px;
  color: var(--color-text-3);
}
.flow {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
  margin-top: 12px;
}
.flow span {
  font-size: 10px;
  background: var(--color-bg);
  border: 1px solid var(--color-border-2);
  padding: 3px 7px;
  border-radius: 5px;
  color: var(--color-text-2);
}
</style>
