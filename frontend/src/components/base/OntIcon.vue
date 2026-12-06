<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(defineProps<{ name: string; size?: number | string; strokeWidth?: number }>(), {
  size: 16,
  strokeWidth: 2,
})

const PATHS: Record<string, string[]> = {
  dashboard: ['M3 3h7v7H3z', 'M14 3h7v7h-7z', 'M3 14h7v7H3z', 'M14 14h7v7h-7z'],
  palette: ['M12 3a9 9 0 1 0 0 18h1a2 2 0 0 0 0-4h-2a2 2 0 0 1 0-4h3a4 4 0 0 0 4-4 6 6 0 0 0-6-6z', 'M7.5 8h.01', 'M11 6h.01', 'M6 12h.01'],
  model: ['M12 2l9 5-9 5-9-5 9-5z', 'M3 12l9 5 9-5', 'M3 17l9 5 9-5'],
  data: ['M12 3c4.4 0 8 1.3 8 3s-3.6 3-8 3-8-1.3-8-3 3.6-3 8-3z', 'M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6', 'M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3'],
  knowledge: ['M4 19.5A2.5 2.5 0 0 1 6.5 17H20', 'M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z'],
  agent: ['M4 8h16v12H4z', 'M9 14h.01', 'M15 14h.01', 'M12 8V4', 'M9 4h6'],
  canvas: ['M12 2l9 5-9 5-9-5 9-5z', 'M3 12l9 5 9-5', 'M3 17l9 5 9-5'],
  assembly: ['M3 3h7v7H3z', 'M14 3h7v7h-7z', 'M3 14h7v7H3z', 'M14 14h7v7h-7z', 'M10 6.5h4', 'M6.5 10v4', 'M17.5 10v4', 'M10 17.5h4'],
  cq: ['M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z', 'M9.5 9a2.5 2.5 0 1 1 4 2c-.9.7-1.5 1.3-1.5 2.5', 'M12 17h.01'],
  validation: ['M20 6L9 17l-5-5'],
  shield: ['M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'],
  settings: ['M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z', 'M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-2.8 2.8-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.6v.2h-4v-.2a1.7 1.7 0 0 0-1-1.6 1.7 1.7 0 0 0-1.9.3l-.1.1L4.2 17l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.6-1H3v-4h.2a1.7 1.7 0 0 0 1.6-1 1.7 1.7 0 0 0-.3-1.9L4.2 7 7 4.2l.1.1a1.7 1.7 0 0 0 1.9.3A1.7 1.7 0 0 0 10 3V3h4v.2a1.7 1.7 0 0 0 1 1.6 1.7 1.7 0 0 0 1.9-.3l.1-.1L19.8 7l-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.6 1h.2v4h-.2a1.7 1.7 0 0 0-1.6 1z'],
  search: ['M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14z', 'M21 21l-4.3-4.3'],
  bell: ['M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9', 'M10 21h4'],
  plus: ['M12 5v14', 'M5 12h14'],
  sparkles: ['M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3z', 'M18 15l.9 2.1L21 18l-2.1.9L18 21l-.9-2.1L15 18l2.1-.9L18 15z'],
  chevronRight: ['M9 6l6 6-6 6'],
  arrowRight: ['M5 12h14', 'M13 6l6 6-6 6'],
  edit: ['M12 20h9', 'M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4 12.5-12.5z'],
  trash: ['M3 6h18', 'M8 6V4h8v2', 'M19 6l-1 14H6L5 6', 'M10 11v6', 'M14 11v6'],
  close: ['M18 6L6 18', 'M6 6l12 12'],
  check: ['M20 6L9 17l-5-5'],
  warning: ['M12 3l9 17H3l9-17z', 'M12 9v5', 'M12 17h.01'],
  refresh: ['M21 12a9 9 0 1 1-3-6.7', 'M21 3v6h-6'],
  download: ['M12 3v12', 'M7 10l5 5 5-5', 'M4 21h16'],
  upload: ['M12 21V9', 'M7 14l5-5 5 5', 'M4 3h16'],
  link: ['M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-1 1', 'M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l1-1'],
  interface: ['M12 3l4 4-4 4-4-4 4-4z', 'M4 12l4 4-4 4-4-4 4-4z', 'M20 12l4 4-4 4-4-4 4-4z'],
  function: ['M6 20c2 0 3-1.5 3-4V8c0-2.5 1-4 3-4', 'M5 10h7'],
  action: ['M13 2L4 14h6l-1 8 9-12h-6l1-8z'],
  object: ['M4 4h16v16H4z', 'M8 4v16', 'M4 8h4'],
  candidate: ['M12 3l2 5 5 2-5 2-2 5-2-5-5-2 5-2 2-5z'],
  document: ['M6 2h9l5 5v15H6z', 'M15 2v5h5'],
  contract: ['M6 2h9l5 5v15H6z', 'M9 12h7', 'M9 16h7', 'M9 8h3'],
  supplier: ['M4 21V9l8-5 8 5v12', 'M9 21v-6h6v6'],
  order: ['M5 3h14v18l-3-2-2 2-2-2-2 2-3-2z', 'M9 8h6', 'M9 12h6'],
  material: ['M3 7l9-4 9 4-9 4-9-4z', 'M3 7v10l9 4 9-4V7'],
  delivery: ['M3 6h11v9H3z', 'M14 9h4l3 3v3h-7z', 'M6 18a2 2 0 1 0 0-4 2 2 0 0 0 0 4z', 'M18 18a2 2 0 1 0 0-4 2 2 0 0 0 0 4z'],
  breach: ['M12 3l9 17H3l9-17z', 'M12 9v5', 'M12 17h.01'],
  hand: ['M8 13V5a1.5 1.5 0 0 1 3 0v6', 'M11 11V4a1.5 1.5 0 0 1 3 0v7', 'M14 11V6a1.5 1.5 0 0 1 3 0v8a7 7 0 0 1-7 7h-2a7 7 0 0 1-7-7v-3a1.5 1.5 0 0 1 3 0'],
  cursor: ['M5 3l14 8-6 1-3 6-5-15z'],
  zoomIn: ['M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14z', 'M21 21l-4.3-4.3', 'M11 8v6', 'M8 11h6'],
  zoomOut: ['M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14z', 'M21 21l-4.3-4.3', 'M8 11h6'],
  fit: ['M8 3H3v5', 'M16 3h5v5', 'M21 16v5h-5', 'M3 16v5h5'],
  layout: ['M4 4h6v16H4z', 'M14 4h6v7h-6z', 'M14 15h6v5h-6z'],
  play: ['M6 4l14 8-14 8V4z'],
  pause: ['M7 4h4v16H7z', 'M13 4h4v16h-4z'],
  clock: ['M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z', 'M12 7v5l3 2'],
  key: ['M12 3a5 5 0 1 0 1.5 9.8L21 20v-3h-2v-2h-2l-2.2-2.2A5 5 0 0 0 12 3z'],
  eye: ['M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z', 'M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z'],
  lock: ['M6 10h12v11H6z', 'M9 10V7a3 3 0 0 1 6 0v3'],
  sync: ['M21 12a9 9 0 0 1-9 9 9 9 0 0 1-7.6-4.2', 'M3 12a9 9 0 0 1 9-9 9 9 0 0 1 7.6 4.2', 'M3 4v5h5', 'M21 20v-5h-5'],
  external: ['M14 3h7v7', 'M10 14L21 3', 'M21 14v7H3V3h7'],
  zone: ['M4 4h7v7H4z', 'M13 4h7v7h-7z', 'M4 13h7v7H4z', 'M13 13h7v7h-7z'],
  filter: ['M3 5h18l-7 8v6l-4-2v-4L3 5z'],
  user: ['M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z', 'M4 21a8 8 0 0 1 16 0'],
}

const paths = computed(() => PATHS[props.name] ?? PATHS.object)
const sizeValue = computed(() => (typeof props.size === 'number' ? `${props.size}px` : props.size))
</script>

<template>
  <svg
    class="ont-icon"
    :width="sizeValue"
    :height="sizeValue"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    :stroke-width="strokeWidth"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >
    <path v-for="(d, index) in paths" :key="index" :d="d" />
  </svg>
</template>

<style scoped>
.ont-icon {
  display: inline-block;
  flex: 0 0 auto;
  vertical-align: middle;
}
</style>
