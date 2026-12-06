import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { useOntologyStore } from './ontology'

export type LayoutMode = 'dagre' | 'force' | 'manual'

export const useCanvasStore = defineStore('canvas', () => {
  const selectedNodeId = ref<string>('')
  const hoverNodeId = ref<string>('')
  const viewport = ref({ x: 0, y: 0, zoom: 1 })
  const layoutMode = ref<LayoutMode>('dagre')
  const showCandidates = ref(true)
  const fitRequest = ref(0)
  const layoutRequest = ref(0)

  const selectedNode = computed(() => {
    const ontology = useOntologyStore()
    return ontology.graphNodes.find((node) => node.id === selectedNodeId.value) ?? null
  })

  function select(nodeId: string): void {
    selectedNodeId.value = nodeId
    hoverNodeId.value = nodeId
    const ontology = useOntologyStore()
    if (ontology.objectTypeById[nodeId]) {
      ontology.selectType(nodeId)
    }
  }

  function setViewport(next: { x: number; y: number; zoom: number }): void {
    viewport.value = next
  }

  function setLayout(mode: LayoutMode): void {
    layoutMode.value = mode
    layoutRequest.value += 1
  }

  function fitView(): void {
    fitRequest.value += 1
  }

  function toggleCandidates(): void {
    showCandidates.value = !showCandidates.value
  }

  return {
    selectedNodeId,
    hoverNodeId,
    viewport,
    layoutMode,
    showCandidates,
    fitRequest,
    layoutRequest,
    selectedNode,
    select,
    setViewport,
    setLayout,
    fitView,
    toggleCandidates,
  }
})
