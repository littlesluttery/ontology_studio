import { apiDelete, apiGet, apiPost, apiPut } from './request'
import type { ListResult } from '@/types/api'
import type {
  ConnectionTestDTO,
  DataSourceDTO,
  FieldMappingDTO,
  LineageItem,
  MappingRunResultDTO,
  MappingValidationDTO,
  SamplePreviewDTO,
} from '@/types/data'

export function listSources(): Promise<ListResult<DataSourceDTO> & { notice: string }> {
  return apiGet('/datasources')
}

export function createSource(payload: Record<string, unknown>): Promise<DataSourceDTO> {
  return apiPost('/datasources', payload)
}

export function updateSource(sourceId: string, payload: Record<string, unknown>): Promise<DataSourceDTO> {
  return apiPut(`/datasources/${sourceId}`, payload)
}

export function testConnection(sourceId: string): Promise<ConnectionTestDTO> {
  return apiPost(`/datasources/${sourceId}/test`)
}

export function deleteSource(sourceId: string): Promise<{
  id: string
  deleted: boolean
  removedInstances: number
  removedFacts: number
}> {
  return apiDelete(`/datasources/${sourceId}`)
}

export function uploadSourceFile(sourceId: string, file: File): Promise<DataSourceDTO & { connection: ConnectionTestDTO }> {
  const form = new FormData()
  form.append('file', file)
  return apiPost(`/datasources/${sourceId}/upload`, form)
}

export function automap(sourceId: string, objectTypeId: string, table?: string): Promise<{
  created: string[]
  count: number
  mappings: FieldMappingDTO[]
  validation: MappingValidationDTO
}> {
  return apiPost(`/datasources/${sourceId}/automap`, null, { params: { objectTypeId, table } })
}

export function getTables(sourceId: string): Promise<{
  sourceId: string
  readonly: boolean
  notice: string
  tables: { name: string; fields: { name: string; type: string; nullable?: boolean; fk?: string }[] }[]
}> {
  return apiGet(`/datasources/${sourceId}/tables`)
}

export function getMappings(params: { datasourceId?: string; objectTypeId?: string }): Promise<ListResult<FieldMappingDTO>> {
  return apiGet('/mappings', params)
}

export function createMapping(payload: {
  datasourceId: string
  objectTypeId: string
  sourceTable: string
  sourceField: string
  targetProp: string
  mappingKind?: 'property' | 'link'
  isPk?: boolean
  isFk?: boolean
}): Promise<{ mapping: FieldMappingDTO; validation: MappingValidationDTO }> {
  return apiPost('/mappings', payload)
}

export function deleteMapping(mappingId: string): Promise<{
  id: string
  deleted: boolean
  validation: MappingValidationDTO
}> {
  return apiDelete(`/mappings/${mappingId}`)
}

export function updateMapping(mappingId: string, payload: Record<string, unknown>): Promise<{
  mapping: FieldMappingDTO
  validation: MappingValidationDTO
}> {
  return apiPut(`/mappings/${mappingId}`, payload)
}

export function validateMappings(datasourceId: string): Promise<MappingValidationDTO> {
  return apiPost('/mappings/validate', { datasourceId })
}

export function runMapping(payload: { datasourceId?: string; objectTypeId?: string }): Promise<MappingRunResultDTO> {
  return apiPost('/mappings/run', payload)
}

export function getPreview(objectTypeId: string, limit = 5): Promise<SamplePreviewDTO> {
  return apiGet('/objects/preview', { objectTypeId, limit })
}

export function getLineage(objectTypeId: string): Promise<{ items: LineageItem[] }> {
  return apiGet('/objects/lineage', { objectTypeId })
}
