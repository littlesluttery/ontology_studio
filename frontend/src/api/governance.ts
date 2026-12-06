import { apiDelete, apiGet, apiPatch, apiPost, downloadFile } from './request'
import type { ListResult } from '@/types/api'

export interface TermDTO {
  id: string
  apiName: string
  displayName: string
  kind: 'term' | 'alias' | 'enum' | 'referenceData'
  aliases: string[]
  description: string | null
  referenceValues: unknown[]
  status: string
  source: string
}

export interface InterfaceDTO {
  id: string
  apiName: string
  displayName: string
  description: string | null
  sharedProperties: string[]
  interfaceLinks: unknown[]
  implementations: string[]
  status: string
}

export interface StageDTO {
  key: string
  label: string
  status: string
  progress: number
  jobId: string | null
  updatedAt: string | null
  result: Record<string, unknown>
}

export interface MetricDTO {
  id: string
  spaceId: string
  apiName: string
  displayName: string
  definition: string | null
  sql: string | null
  unit: string | null
  status: string
  createdAt: string
}

export interface ObjectSetDTO {
  id: string
  objectTypeId: string
  name: string
  filters: Record<string, unknown>
  columns: string[]
  createdBy: string
  createdAt: string
}

export interface ConflictDTO {
  id: string
  objectTypeId: string
  pk: string
  prop: string
  values: { source: string; value: unknown; priority?: number }[]
  winner: string
  status: string
  createdAt: string
}

export interface AlignmentDTO {
  id: string
  objectTypeId: string
  canonicalPk: string
  memberSource: string
  memberPk: string
  score: number
  method: string
  status: string
  createdAt: string
}

export function listTerms(): Promise<ListResult<TermDTO>> {
  return apiGet('/terms')
}

export function upsertTerm(payload: Record<string, unknown>): Promise<TermDTO> {
  return apiPost('/terms', payload)
}

export function deriveTermsFromModel(): Promise<{
  total: number
  created: number
  updated: number
  skipped: number
  byKind: Record<string, number>
  termTotal: number
}> {
  return apiPost('/terms/derive-from-model', {})
}

export function deleteTerm(termId: string): Promise<{ id: string; deleted: boolean }> {
  return apiDelete(`/terms/${termId}`)
}

export function listInterfaces(): Promise<ListResult<InterfaceDTO>> {
  return apiGet('/interface-defs')
}

export function createInterface(payload: Record<string, unknown>): Promise<InterfaceDTO> {
  return apiPost('/interface-defs', payload)
}

export function updateInterface(interfaceId: string, payload: Record<string, unknown>): Promise<InterfaceDTO> {
  return apiPatch(`/interface-defs/${interfaceId}`, payload)
}

export function deleteInterface(interfaceId: string): Promise<{ id: string; deleted: boolean }> {
  return apiDelete(`/interface-defs/${interfaceId}`)
}

export function polymorphicObjects(interfaceId: string, limit = 50): Promise<{
  interfaceId: string
  implementations: string[]
  items: { objectTypeId: string; objectType: string; primaryKey: string; properties: Record<string, unknown> }[]
  total: number
}> {
  return apiGet(`/interface-defs/${interfaceId}/objects`, { limit })
}

export function modelStages(): Promise<{ stages: StageDTO[]; completed: number; total: number }> {
  return apiGet('/model-stages')
}

export function runStage(stage: string): Promise<{ jobId: string; stage: string; status: string; result: Record<string, unknown> }> {
  return apiPost(`/model-stages/${stage}/run`)
}

export function runPipeline(): Promise<{ stages: { stage: string; status: string; message?: string }[]; status: string }> {
  return apiPost('/model-stages/run')
}

export function listMetrics(): Promise<ListResult<MetricDTO>> {
  return apiGet('/metric-defs')
}

export function upsertMetric(payload: Record<string, unknown>): Promise<MetricDTO> {
  return apiPost('/metric-defs', payload)
}

export function runMetric(metricId: string): Promise<{
  metric: { id: string; apiName: string; unit: string | null }
  columns: string[]
  rows: Record<string, unknown>[]
  total: number
  durationMs: number
  executed: boolean
}> {
  return apiPost(`/metric-defs/${metricId}/run`)
}

export function listObjectSets(): Promise<ListResult<ObjectSetDTO>> {
  return apiGet('/object-sets')
}

export function createObjectSet(payload: Record<string, unknown>): Promise<ObjectSetDTO> {
  return apiPost('/object-sets', payload)
}

export function updateObjectSet(setId: string, payload: Record<string, unknown>): Promise<ObjectSetDTO> {
  return apiPatch(`/object-sets/${setId}`, payload)
}

export function runObjectSet(setId: string, limit = 50): Promise<{
  objectSet: { id: string; name: string }
  items: { primaryKey: string; properties: Record<string, unknown> }[]
  total: number
}> {
  return apiPost(`/object-sets/${setId}/run`, null, { params: { limit } })
}

export function deleteObjectSet(setId: string): Promise<{ id: string; deleted: boolean }> {
  return apiDelete(`/object-sets/${setId}`)
}

export function runAlignment(objectTypeId: string, threshold = 0.86): Promise<{
  objectTypeId: string
  threshold: number
  groups: { canonical: string; members: string[]; score: number }[]
  alignedMembers: number
}> {
  return apiPost('/alignments/run', null, { params: { objectTypeId, threshold } })
}

export function listAlignments(objectTypeId?: string): Promise<ListResult<AlignmentDTO>> {
  return apiGet('/alignments', { objectTypeId })
}

export function listConflicts(status?: string): Promise<ListResult<ConflictDTO>> {
  return apiGet('/conflicts', { status })
}

export function resolveConflict(conflictId: string, winnerSource: string): Promise<Record<string, unknown>> {
  return apiPost(`/conflicts/${conflictId}/resolve`, { winnerSource })
}

export function objectQuality(objectTypeId: string): Promise<Record<string, unknown>> {
  return apiGet('/objects/quality', { objectTypeId })
}

export function importModelPackage(file: File, spaceId = 'supply-chain'): Promise<Record<string, unknown>> {
  const form = new FormData()
  form.append('file', file)
  return apiPost(`/ontologies/${spaceId}/package/import`, form)
}

export function exportGovernanceBundle(): Promise<void> {
  return downloadFile('/governance/export', 'ontology-governance.zip')
}
