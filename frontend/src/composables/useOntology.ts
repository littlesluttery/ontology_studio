import { computed } from 'vue'
import { useCanvasStore } from '@/stores/canvas'
import { useOntologyStore } from '@/stores/ontology'
import type { GraphNodeDTO, ObjectTypeDTO } from '@/types/ontology'

export function useOntology() {
  const ontology = useOntologyStore()
  const canvas = useCanvasStore()

  const selectedType = computed<ObjectTypeDTO | null>(() => ontology.selectedType)
  const selectedNode = computed<GraphNodeDTO | null>(() => canvas.selectedNode)
  const properties = computed(() => selectedType.value?.properties ?? [])
  const links = computed(() => selectedType.value?.links ?? [])
  const constraints = computed(() => selectedType.value?.constraints ?? [])

  function selectNode(nodeId: string): void {
    canvas.select(nodeId)
    const type = ontology.objectTypeById[nodeId]
    if (type) {
      ontology.selectType(nodeId)
    }
  }

  function selectType(typeId: string): void {
    ontology.selectType(typeId)
    canvas.selectedNodeId = typeId
  }

  function findTypeName(typeId: string): string {
    return ontology.objectTypeById[typeId]?.label ?? typeId
  }

  async function reload(): Promise<void> {
    await ontology.load(ontology.ontologyId)
  }

  return {
    ontology,
    canvas,
    selectedType,
    selectedNode,
    properties,
    links,
    constraints,
    selectNode,
    selectType,
    findTypeName,
    reload,
  }
}
