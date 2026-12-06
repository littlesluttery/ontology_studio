<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useCanvas } from '@/composables/useCanvas'
import OntIcon from '@/components/base/OntIcon.vue'
import type { GraphEdgeDTO, GraphNodeDTO } from '@/types/ontology'

const props = withDefaults(
  defineProps<{
    nodes: GraphNodeDTO[]
    edges: GraphEdgeDTO[]
    selectedId?: string
    showCandidates?: boolean
  }>(),
  { selectedId: '', showCandidates: true },
)

const emit = defineEmits<{ select: [nodeId: string] }>()

const container = ref<HTMLDivElement | null>(null)
const { graph, create, fitView, zoom } = useCanvas()
let mounted = false

const NODE_W = 172
const NODE_H = 62

function styleOf(node: GraphNodeDTO): { fill: string; stroke: string; text: string; dash?: string } {
  if (node.kind === 'candidate' || node.status === 'candidate') {
    return { fill: '#EEF2FF', stroke: '#4F46E5', text: '#4338CA', dash: '5 3' }
  }
  if (node.status === 'review') {
    return { fill: '#FFFBEB', stroke: '#D97706', text: '#92400E', dash: '5 3' }
  }
  if (node.kind === 'document') {
    return { fill: '#F0FDFA', stroke: '#0D9488', text: '#0F766E' }
  }
  return { fill: '#FFFFFF', stroke: node.id === props.selectedId ? '#4F46E5' : '#CBD5E1', text: '#1E293B' }
}

function resetGraph(): void {
  const instance = graph.value
  if (!instance) {
    return
  }
  instance.clearCells()
  const visibleNodes = props.nodes.filter((node) => props.showCandidates || node.kind !== 'candidate')
  const visibleIds = new Set(visibleNodes.map((node) => node.id))

  visibleNodes.forEach((node) => {
    const style = styleOf(node)
    instance.addNode({
      id: node.id,
      x: node.x,
      y: node.y,
      width: NODE_W,
      height: NODE_H,
      attrs: {
        body: {
          fill: style.fill,
          stroke: style.stroke,
          strokeWidth: node.id === props.selectedId ? 2 : 1.4,
          strokeDasharray: style.dash,
          rx: 10,
          ry: 10,
        },
        label: {
          text: `${node.label}\n${node.apiName}`,
          fill: style.text,
          fontSize: 11,
          fontWeight: 600,
          lineHeight: 16,
        },
      },
    })
  })

  props.edges
    .filter((edge) => visibleIds.has(edge.source) && visibleIds.has(edge.target))
    .forEach((edge) => {
      instance.addEdge({
        source: edge.source,
        target: edge.target,
        attrs: {
          line: {
            stroke: edge.kind === 'destructive' ? '#DC2626' : '#94A3B8',
            strokeWidth: 1.4,
            strokeDasharray: edge.kind === 'destructive' ? '4 3' : undefined,
            targetMarker: { name: 'classic', size: 7 },
          },
        },
        labels: edge.label
          ? [{ attrs: { label: { text: edge.label, fill: '#64748B', fontSize: 9 } } }]
          : [],
      })
    })
}

let resizeObserver: ResizeObserver | null = null

onMounted(async () => {
  if (!container.value) {
    return
  }
  const instance = create(container.value)
  instance.on('node:click', ({ node }) => emit('select', node.id))
  instance.on('node:mouseenter', ({ node }) => {
    node.setAttrs({ body: { strokeWidth: 2 } })
  })
  instance.on('node:mouseleave', ({ node }) => {
    if (node.id !== props.selectedId) {
      node.setAttrs({ body: { strokeWidth: 1.4 } })
    }
  })
  mounted = true
  resetGraph()
  await nextTick()
  requestAnimationFrame(() => fitView())

  resizeObserver = new ResizeObserver(() => {
    requestAnimationFrame(() => fitView())
  })
  resizeObserver.observe(container.value)
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  resizeObserver = null
})

let fitted = false

watch(
  () => [props.nodes, props.edges, props.showCandidates],
  () => {
    if (!mounted) {
      return
    }
    resetGraph()
    if (!fitted && props.nodes.length) {
      fitted = true
      nextTick(() => requestAnimationFrame(() => fitView()))
    }
  },
  { deep: true },
)

watch(
  () => props.selectedId,
  (id, previous) => {
    const instance = graph.value
    if (!instance || id === previous) {
      return
    }
    const previousNode = props.nodes.find((node) => node.id === previous)
    if (previousNode) {
      instance.getCellById(previous)?.setAttrs({ body: { strokeWidth: 1.4, stroke: styleOf(previousNode).stroke } })
    }
    const node = props.nodes.find((item) => item.id === id)
    if (node) {
      instance.getCellById(id)?.setAttrs({ body: { strokeWidth: 2, stroke: '#4F46E5' } })
    }
  },
)

function zoomIn(): void {
  zoom(0.15)
}

function zoomOut(): void {
  zoom(-0.15)
}

function fit(): void {
  fitView()
}

defineExpose({ fit, zoomIn, zoomOut })
</script>

<template>
  <div class="canvas-wrap">
    <div ref="container" class="canvas" role="application" aria-label="本体关系画布" />
    <div class="tools">
      <button type="button" title="放大" aria-label="放大画布" @click="zoomIn">
        <OntIcon name="zoomIn" :size="14" />
      </button>
      <button type="button" title="缩小" aria-label="缩小画布" @click="zoomOut">
        <OntIcon name="zoomOut" :size="14" />
      </button>
      <button type="button" title="适配视图" aria-label="适配视图" @click="fit">
        <OntIcon name="fit" :size="14" />
      </button>
    </div>
    <div class="legend">
      <span class="lg"><i class="dot prod" />生产对象</span>
      <span class="lg"><i class="dot cand" />AI 候选</span>
      <span class="lg"><i class="line" />链接</span>
    </div>
  </div>
</template>

<style scoped>
.canvas-wrap {
  position: relative;
  flex: 1;
  min-height: 320px;
  background: var(--color-surface-2);
  border-radius: var(--radius-sm);
  overflow: hidden;
}
.canvas {
  width: 100%;
  height: 100%;
  min-height: 320px;
}
.tools {
  position: absolute;
  right: 12px;
  bottom: 12px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: 8px;
  box-shadow: var(--shadow);
  padding: 4px;
}
.tools button {
  border: none;
  background: transparent;
  color: var(--color-text-2);
  width: 26px;
  height: 26px;
  border-radius: 6px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
}
.tools button:hover {
  background: var(--color-bg);
  color: var(--color-primary);
}
.legend {
  position: absolute;
  left: 12px;
  bottom: 12px;
  display: flex;
  gap: 12px;
  background: rgba(255, 255, 255, 0.88);
  border: 1px solid var(--color-border-2);
  border-radius: 6px;
  padding: 4px 9px;
  font-size: 9.5px;
  color: var(--color-text-3);
}
.lg {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.dot {
  width: 8px;
  height: 8px;
  border-radius: 2px;
  display: inline-block;
}
.dot.prod {
  background: #fff;
  border: 1.5px solid #16a34a;
}
.dot.cand {
  background: var(--color-primary-bg);
  border: 1.5px dashed var(--color-primary);
}
.line {
  width: 12px;
  height: 0;
  border-top: 1.5px solid #94a3b8;
  display: inline-block;
}
</style>
