export type Zone = 'candidate' | 'review' | 'production'

export type PropType = 'string' | 'int' | 'decimal' | 'date' | 'enum' | 'boolean' | 'ref' | 'media'

export type Cardinality = '1:1' | '1:N' | 'N:1' | 'N:M'

export interface PropertyDTO {
  id: string
  objectTypeId?: string
  apiName: string
  label: string
  displayName?: string
  dataType: PropType
  baseType?: string
  enumValues?: string[]
  isPrimaryKey?: boolean
  isTitleKey?: boolean
  isShared?: boolean
  required?: boolean
  min?: number | null
  max?: number | null
  source?: string | null
  description?: string | null
  sortOrder?: number
}

export interface ConstraintDTO {
  id: string
  objectTypeId: string
  kind: 'shacl' | 'owl'
  target: string
  rule: string
  message: string
  severity: 'error' | 'warning'
  status?: string
  meta?: Record<string, unknown>
}

export interface LinkDTO {
  id: string
  apiName: string
  label: string
  displayName?: string
  pluralName?: string
  sourceTypeId: string
  targetTypeId: string
  cardinality: 'ONE_ONE' | 'ONE_MANY' | 'MANY_ONE' | 'MANY_MANY'
  sourceKey?: string | null
  targetKey?: string | null
  mappingTableId?: string | null
  inverseApiName?: string | null
  description?: string | null
  status: string
}

export interface CandidateDTO {
  id: string
  apiName: string
  label: string
  confidence: number
  source: string
  properties?: string[]
}

export interface ObjectTypeDTO {
  id: string
  spaceId?: string
  apiName: string
  label: string
  displayName?: string
  pluralName?: string
  description?: string | null
  icon?: string
  groups?: string[]
  primaryKeyId?: string | null
  titleKeyId?: string | null
  backingDatasourceId?: string | null
  status: string
  x?: number
  y?: number
  properties: PropertyDTO[]
  links: LinkDTO[]
  constraints: ConstraintDTO[]
  propertyCount?: number
  version?: string | null
}

export interface GraphNodeDTO {
  id: string
  label: string
  apiName: string
  kind: 'object' | 'candidate' | 'document'
  status?: string
  x: number
  y: number
  properties: PropertyDTO[]
  confidence?: number | null
  propertyCount?: number
  primaryKey?: string | null
  meta?: string
}

export interface GraphEdgeDTO {
  id: string
  source: string
  target: string
  label: string
  cardinality: Cardinality
  kind?: 'normal' | 'destructive'
  status?: string
  apiName?: string
}

export interface GraphPayload {
  nodes: GraphNodeDTO[]
  edges: GraphEdgeDTO[]
}

export interface ResourceItem {
  id: string
  label: string
  apiName: string
  count?: number | string
  kind: string
}

export interface ResourceGroup {
  key: string
  label: string
  count: number
  items: ResourceItem[]
}

export interface OntologySpaceDTO {
  id: string
  name: string
  orgId: string
  visibility: 'private' | 'shared'
  ownerGroup: string
  version: string | null
  workingVersion: string | null
  description: string
  objectTypeCount: number
  linkTypeCount: number
  cqCoverage: number
  createdAt?: string
  updatedAt?: string
}

export interface InterfaceDTO {
  id: string
  apiName: string
  displayName: string
  description?: string | null
  sharedProperties: string[]
  interfaceLinks: unknown[]
  implementations: string[]
  status: string
}

export interface FunctionDTO {
  id: string
  apiName: string
  displayName: string
  language: string
  signature: string
  dependencies: string[]
  timeout: number
  deploymentMode: string
  description?: string | null
  status: string
}

export interface OntologyVersionDTO {
  id: string
  version: string
  snapshotUri: string
  diff: DiffLine[]
  breakingChanges: BreakingChange[]
  cqRegression: { total: number; passed: number; score: number }
  publishedBy: string | null
  publishedAt: string | null
  status: string
  note: string | null
}

export interface DiffLine {
  kind: 'ctx' | 'add' | 'del'
  text: string
}

export interface BreakingChange {
  text: string
  impact: string
  severity: string
}
