<script setup lang="ts">
import { computed } from 'vue'
import type { MiniGraphEdge, MiniGraphNode } from '@/types/knowledge'

const props = withDefaults(
  defineProps<{
    nodes: MiniGraphNode[]
    edges: MiniGraphEdge[]
    focusId?: string
    width?: number
    height?: number
  }>(),
  { focusId: '', width: 320, height: 170 },
)

const emit = defineEmits<{ 'node-click': [node: MiniGraphNode] }>()

interface PositionedNode extends MiniGraphNode {
  cx: number
  cy: number
  r: number
}

const TONE_COLOR: Record<MiniGraphNode['tone'], { fill: string; stroke: string }> = {
  primary: { fill: '#EEF2FF', stroke: '#4F46E5' },
  teal: { fill: '#F0FDFA', stroke: '#0D9488' },
  warn: { fill: '#FFFBEB', stroke: '#D97706' },
}

const positioned = computed<PositionedNode[]>(() => {
  const centerX = props.width / 2
  const centerY = props.height / 2
  const focusIndex = Math.max(props.nodes.findIndex((node) => node.focus || node.id === props.focusId), 0)
  const focus = props.nodes[focusIndex]
  const others = props.nodes.filter((_, index) => index !== focusIndex)
  const result: PositionedNode[] = []
  if (focus) {
    result.push({ ...focus, cx: centerX, cy: centerY, r: 23 })
  }
  others.forEach((node, index) => {
    const angle = (Math.PI * 2 * index) / Math.max(others.length, 1) - Math.PI / 2
    result.push({
      ...node,
      cx: centerX + Math.cos(angle) * (props.width * 0.34),
      cy: centerY + Math.sin(angle) * (props.height * 0.33),
      r: index % 2 === 0 ? 20 : 18,
    })
  })
  return result
})

const positions = computed<Record<string, PositionedNode>>(() => {
  const map: Record<string, PositionedNode> = {}
  for (const node of positioned.value) {
    map[node.id] = node
  }
  return map
})

const lines = computed(() =>
  props.edges
    .map((edge) => {
      const source = positions.value[edge.source]
      const target = positions.value[edge.target]
      if (!source || !target) {
        return null
      }
      return { ...edge, x1: source.cx, y1: source.cy, x2: target.cx, y2: target.cy }
    })
    .filter((item): item is { source: string; target: string; label: string; x1: number; y1: number; x2: number; y2: number } => item !== null),
)
</script>

<template>
  <svg :width="width" :height="height" :viewBox="`0 0 ${width} ${height}`" class="mini-graph" role="img" aria-label="知识图谱邻域子图">
    <line
      v-for="line in lines"
      :key="line.source + '-' + line.target"
      :x1="line.x1"
      :y1="line.y1"
      :x2="line.x2"
      :y2="line.y2"
      stroke="#CBD5E1"
      stroke-width="1.5"
    />
    <g
      v-for="node in positioned"
      :key="node.id"
      class="node"
      tabindex="0"
      role="button"
      :aria-label="node.label"
      @click="emit('node-click', node)"
      @keyup.enter="emit('node-click', node)"
    >
      <circle
        :cx="node.cx"
        :cy="node.cy"
        :r="node.r"
        :fill="TONE_COLOR[node.tone].fill"
        :stroke="TONE_COLOR[node.tone].stroke"
        :stroke-width="node.focus ? 2 : 1.5"
      />
      <text
        :x="node.cx"
        :y="node.cy + 3"
        text-anchor="middle"
        :font-size="node.focus ? 9.5 : 8"
        :fill="TONE_COLOR[node.tone].stroke"
        font-weight="700"
      >
        {{ node.label }}
      </text>
    </g>
  </svg>
</template>

<style scoped>
.mini-graph {
  max-width: 100%;
  height: auto;
  display: block;
  margin: 0 auto;
}
.node {
  cursor: pointer;
}
.node:hover circle {
  filter: brightness(0.96);
}
.node:focus {
  outline: none;
}
.node:focus circle {
  stroke-width: 3;
}
</style>
