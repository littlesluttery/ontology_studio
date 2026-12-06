<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import OntIcon from './OntIcon.vue'

const props = withDefaults(
  defineProps<{
    modelValue: string
    placeholder?: string
    debounce?: number
    size?: 'default' | 'small'
    clearable?: boolean
    ariaLabel?: string
  }>(),
  { placeholder: '搜索…', debounce: 300, size: 'default', clearable: true, ariaLabel: '搜索' },
)

const emit = defineEmits<{
  'update:modelValue': [value: string]
  search: [value: string]
}>()

const inner = ref(props.modelValue)
let timer: ReturnType<typeof setTimeout> | null = null

watch(
  () => props.modelValue,
  (value) => {
    if (value !== inner.value) {
      inner.value = value
    }
  },
)

function onInput(value: string): void {
  inner.value = value
  emit('update:modelValue', value)
  if (timer) {
    clearTimeout(timer)
  }
  timer = setTimeout(() => emit('search', value), props.debounce)
}

onBeforeUnmount(() => {
  if (timer) {
    clearTimeout(timer)
  }
})
</script>

<template>
  <div class="search" :class="size">
    <OntIcon name="search" :size="13" class="ic" />
    <input
      :value="inner"
      :placeholder="placeholder"
      :aria-label="ariaLabel"
      type="search"
      @input="onInput(($event.target as HTMLInputElement).value)"
      @keyup.enter="emit('search', inner)"
    />
    <button
      v-if="clearable && inner"
      class="clear"
      type="button"
      aria-label="清空搜索"
      @click="onInput('')"
    >
      ×
    </button>
  </div>
</template>

<style scoped>
.search {
  display: flex;
  align-items: center;
  gap: 6px;
  background: var(--color-bg);
  border: 1px solid var(--color-border);
  border-radius: 8px;
  padding: 7px 10px;
  color: var(--color-text-3);
  transition: 0.15s;
}
.search:focus-within {
  border-color: var(--color-primary);
  background: var(--color-surface);
}
.search.small {
  padding: 5px 8px;
  border-radius: 7px;
}
.search input {
  border: none;
  background: transparent;
  outline: none;
  font-size: 11.5px;
  width: 100%;
  font-family: inherit;
  color: var(--color-text);
}
.search.small input {
  font-size: 11px;
}
.clear {
  border: none;
  background: transparent;
  color: var(--color-text-3);
  cursor: pointer;
  font-size: 13px;
  line-height: 1;
  padding: 0 2px;
}
.ic {
  flex: 0 0 13px;
}
</style>
