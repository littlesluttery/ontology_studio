import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import {
  getLineage,
  getMappings,
  getPreview,
  getTables,
  listSources,
  runMapping as apiRunMapping,
  testConnection,
  updateMapping as apiUpdateMapping,
  validateMappings,
} from '@/api/datasource'
import { getObjectTypes } from '@/api/ontology'
import type {
  DataSourceDTO,
  FieldMappingDTO,
  LineageItem,
  MappingRunResultDTO,
  MappingValidationDTO,
  SamplePreviewDTO,
} from '@/types/data'

type TableMeta = { name: string; fields: { name: string; type: string; nullable?: boolean; fk?: string }[] }

export const useDataSourceStore = defineStore('datasource', () => {
  const sources = ref<DataSourceDTO[]>([])
  const selectedSourceId = ref<string>('')
  const mappings = ref<FieldMappingDTO[]>([])
  const tables = ref<TableMeta[]>([])
  const sample = ref<SamplePreviewDTO | null>(null)
  const lineage = ref<LineageItem[]>([])
  const validation = ref<MappingValidationDTO | null>(null)
  const notice = ref('')
  const loading = ref(false)
  const running = ref(false)
  const error = ref('')

  const selectedSource = computed<DataSourceDTO | null>(
    () => sources.value.find((item) => item.id === selectedSourceId.value) ?? null,
  )
  const mappingValid = computed<boolean>(() => validation.value?.valid ?? false)
  const objectTypes = ref<{ id: string; displayName: string }[]>([])
  const activeObjectTypeId = ref('')
  const activeMappings = computed(() => mappings.value.filter((item) => item.objectTypeId === activeObjectTypeId.value))

  async function loadObjectTypes(): Promise<void> {
    const result = await getObjectTypes()
    objectTypes.value = result.items.map((item) => ({ id: item.id, displayName: item.displayName }))
    if (!activeObjectTypeId.value || !objectTypes.value.some((item) => item.id === activeObjectTypeId.value)) {
      activeObjectTypeId.value =
        (objectTypes.value.find((item) => item.id === 'case') ?? objectTypes.value[0])?.id ?? ''
    }
  }

  function setActiveObjectType(objectTypeId: string): void {
    activeObjectTypeId.value = objectTypeId
  }

  async function loadSources(): Promise<void> {
    loading.value = true
    try {
      const result = await listSources()
      sources.value = result.items
      notice.value = result.notice
      error.value = ''
      if (!sources.value.some((item) => item.id === selectedSourceId.value)) {
        selectedSourceId.value = sources.value[0]?.id ?? ''
        if (!selectedSourceId.value) clearDetail()
      }
    } catch (err) {
      error.value = err instanceof Error ? err.message : '数据源加载失败'
    } finally {
      loading.value = false
    }
  }

  async function select(sourceId: string): Promise<void> {
    selectedSourceId.value = sourceId
    await loadDetail()
  }

  function clearDetail(): void {
    tables.value = []
    mappings.value = []
    sample.value = null
    lineage.value = []
    validation.value = null
  }

  async function loadDetail(objectTypeId?: string): Promise<void> {
    if (!selectedSourceId.value) {
      clearDetail()
      return
    }
    const target = objectTypeId || activeObjectTypeId.value
    const [meta, mappingResult, validationResult] = await Promise.all([
      getTables(selectedSourceId.value),
      getMappings({ datasourceId: selectedSourceId.value }),
      validateMappings(selectedSourceId.value),
    ])
    tables.value = meta.tables
    mappings.value = mappingResult.items
    validation.value = validationResult
    if (!target) {
      sample.value = null
      lineage.value = []
      return
    }
    const [previewResult, lineageResult] = await Promise.all([getPreview(target), getLineage(target)])
    sample.value = previewResult
    lineage.value = lineageResult.items
  }

  async function updateMapping(mappingId: string, payload: Record<string, unknown>): Promise<void> {
    const result = await apiUpdateMapping(mappingId, payload)
    validation.value = result.validation
    mappings.value = await getMappings({ datasourceId: selectedSourceId.value }).then((res) => res.items)
  }

  async function validate(): Promise<MappingValidationDTO> {
    const result = await validateMappings(selectedSourceId.value)
    validation.value = result
    return result
  }

  async function runMapping(objectTypeId?: string): Promise<MappingRunResultDTO> {
    const target = objectTypeId || activeObjectTypeId.value
    if (!target) {
      throw new Error('请先选择要构建的对象类型')
    }
    running.value = true
    try {
      const result = await apiRunMapping({ datasourceId: selectedSourceId.value, objectTypeId: target })
      validation.value = result.validation
      const previewResult = await getPreview(target)
      sample.value = previewResult
      return result
    } finally {
      running.value = false
    }
  }

  async function connect(sourceId: string): Promise<void> {
    await testConnection(sourceId)
    await loadSources()
  }

  return {
    sources,
    selectedSourceId,
    mappings,
    activeMappings,
    objectTypes,
    activeObjectTypeId,
    loadObjectTypes,
    setActiveObjectType,
    tables,
    sample,
    lineage,
    validation,
    notice,
    loading,
    running,
    error,
    selectedSource,
    mappingValid,
    loadSources,
    select,
    loadDetail,
    updateMapping,
    validate,
    runMapping,
    connect,
  }
})
