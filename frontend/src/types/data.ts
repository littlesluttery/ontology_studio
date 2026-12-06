export type DataSourceKind = 'database' | 'file' | 'rest' | 'storage'

export interface DataSourceDTO {
  id: string
  name: string
  kind: DataSourceKind
  dialect: string
  status: 'connected' | 'parsed' | 'pending' | 'failed'
  readonly: boolean
  config: Record<string, unknown>
  note: string
  tableCount: number
  mappingCount: number
}

export interface FieldMappingDTO {
  id: string
  datasourceId: string
  objectTypeId: string
  sourceTable: string
  sourceField: string
  sourceType: string
  targetProp: string
  mappingKind: 'property' | 'link'
  isPk: boolean
  isFk: boolean
  validated: boolean
  message?: string | null
}

export interface MappingIssue {
  level: 'block' | 'warn'
  target?: string
  message: string
}

export interface MappingValidationDTO {
  valid: boolean
  issues: MappingIssue[]
  summary: string
}

export interface LineageItem {
  from: string
  to: string
  type: string
  datasourceId: string
}

export interface SamplePreviewDTO {
  objectType: { id: string; apiName: string; displayName: string }
  columns: string[]
  rows: Record<string, unknown>[]
  maskedProperties: string[]
  lineage: LineageItem[]
  total: number
}

export interface MappingRunResultDTO {
  batch: string
  datasourceId: string
  objectTypeId?: string | null
  mappings: number
  createdObjects: number
  updatedObjects: number
  route: string
  routeNote: string
  startedAt: string
  finishedAt: string
  validation: MappingValidationDTO
}

export interface ConnectionTestDTO {
  sourceId: string
  status: string
  latencyMs: number
  readonly: boolean
  tables: string[]
  message: string
}
