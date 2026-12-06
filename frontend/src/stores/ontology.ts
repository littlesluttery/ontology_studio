import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import {
  addProperty as apiAddProperty,
  createLinkType as apiCreateLink,
  createObjectType as apiCreateType,
  deleteObjectType as apiDeleteType,
  getActionTypes,
  getFunctions,
  getGraph,
  getInterfaces,
  getLinkTypes,
  getObjectTypes,
  getOntology,
  getResources,
  updateObjectType as apiUpdateType,
} from '@/api/ontology'
import type { ActionTypeDTO } from '@/types/agent'
import type {
  FunctionDTO,
  GraphEdgeDTO,
  GraphNodeDTO,
  GraphPayload,
  InterfaceDTO,
  LinkDTO,
  ObjectTypeDTO,
  OntologySpaceDTO,
  PropertyDTO,
  ResourceGroup,
} from '@/types/ontology'

function toNode(type: ObjectTypeDTO): GraphNodeDTO {
  const primary = type.properties.find((prop) => prop.isPrimaryKey)
  return {
    id: type.id,
    label: type.label,
    apiName: type.apiName,
    kind: 'object',
    status: type.status,
    x: type.x ?? 120,
    y: type.y ?? 120,
    properties: type.properties,
    propertyCount: type.properties.length,
    primaryKey: primary?.apiName ?? null,
  }
}

export const useOntologyStore = defineStore('ontology', () => {
  const ontologyId = ref('supply-chain')
  const currentOntology = ref<OntologySpaceDTO | null>(null)
  const objectTypes = ref<ObjectTypeDTO[]>([])
  const linkTypes = ref<LinkDTO[]>([])
  const interfaces = ref<InterfaceDTO[]>([])
  const functions = ref<FunctionDTO[]>([])
  const actions = ref<ActionTypeDTO[]>([])
  const resources = ref<ResourceGroup[]>([])
  const graphPayload = ref<GraphPayload>({ nodes: [], edges: [] })
  const selectedTypeId = ref<string>('')
  const loading = ref(false)
  const dirty = ref(false)
  const error = ref('')

  const productionTypes = computed(() => objectTypes.value.filter((type) => type.status !== 'candidate'))
  const candidateTypes = computed(() => objectTypes.value.filter((type) => type.status === 'candidate'))
  const selectedType = computed<ObjectTypeDTO | null>(
    () => objectTypes.value.find((type) => type.id === selectedTypeId.value) ?? null,
  )
  const objectTypeById = computed<Record<string, ObjectTypeDTO>>(() => {
    const map: Record<string, ObjectTypeDTO> = {}
    for (const type of objectTypes.value) {
      map[type.id] = type
    }
    return map
  })
  const flatNodes = computed<GraphNodeDTO[]>(() => productionTypes.value.map(toNode))
  const graphNodes = computed<GraphNodeDTO[]>(() => graphPayload.value.nodes)
  const graphEdges = computed<GraphEdgeDTO[]>(() => graphPayload.value.edges)

  function propertiesOf(typeId: string): PropertyDTO[] {
    return objectTypeById.value[typeId]?.properties ?? []
  }

  async function load(id = 'supply-chain'): Promise<void> {
    ontologyId.value = id
    loading.value = true
    error.value = ''
    try {
      const [space, types, links, iface, fns, acts, res, graph] = await Promise.all([
        getOntology(id),
        getObjectTypes(),
        getLinkTypes(),
        getInterfaces(),
        getFunctions(),
        getActionTypes(),
        getResources(id),
        getGraph(id, true),
      ])
      currentOntology.value = space
      objectTypes.value = types.items
      linkTypes.value = links.items
      interfaces.value = iface.items
      functions.value = fns.items
      actions.value = acts.items
      resources.value = res.groups
      graphPayload.value = graph
      if (!objectTypes.value.some((type) => type.id === selectedTypeId.value)) {
        selectedTypeId.value = productionTypes.value[0]?.id ?? ''
      }
    } catch (err) {
      error.value = err instanceof Error ? err.message : '本体加载失败'
    } finally {
      loading.value = false
    }
  }

  async function refreshGraph(): Promise<void> {
    graphPayload.value = await getGraph(ontologyId.value, true)
  }

  async function refreshResources(): Promise<void> {
    const res = await getResources(ontologyId.value)
    resources.value = res.groups
  }

  function selectType(typeId: string): void {
    selectedTypeId.value = typeId
  }

  async function createObjectType(payload: Record<string, unknown>): Promise<ObjectTypeDTO> {
    const created = await apiCreateType({ ...payload, x: payload.x ?? 260, y: payload.y ?? 420 })
    await load(ontologyId.value)
    selectedTypeId.value = created.id
    dirty.value = true
    return created
  }

  async function updateObjectType(typeId: string, payload: Record<string, unknown>): Promise<ObjectTypeDTO> {
    const updated = await apiUpdateType(typeId, payload)
    await load(ontologyId.value)
    dirty.value = true
    return updated
  }

  async function deleteObjectType(typeId: string): Promise<void> {
    await apiDeleteType(typeId)
    await load(ontologyId.value)
    dirty.value = true
  }

  async function addProperty(typeId: string, payload: Record<string, unknown>): Promise<ObjectTypeDTO> {
    const updated = await apiAddProperty(typeId, payload)
    await load(ontologyId.value)
    dirty.value = true
    return updated
  }

  async function addLink(payload: Record<string, unknown>): Promise<void> {
    await apiCreateLink(payload)
    await load(ontologyId.value)
    dirty.value = true
  }

  function markSaved(): void {
    dirty.value = false
  }

  return {
    ontologyId,
    currentOntology,
    objectTypes,
    linkTypes,
    interfaces,
    functions,
    actions,
    resources,
    graphPayload,
    graphNodes,
    graphEdges,
    selectedTypeId,
    productionTypes,
    candidateTypes,
    selectedType,
    objectTypeById,
    flatNodes,
    loading,
    dirty,
    error,
    load,
    refreshGraph,
    refreshResources,
    selectType,
    propertiesOf,
    createObjectType,
    updateObjectType,
    deleteObjectType,
    addProperty,
    addLink,
    markSaved,
  }
})
