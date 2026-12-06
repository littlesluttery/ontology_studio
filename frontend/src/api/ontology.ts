import { apiGet, apiPost, apiPatch, apiDelete, downloadFile, apiRequest } from './request'
import type { ListResult } from '@/types/api'
import type {
  FunctionDTO,
  GraphPayload,
  InterfaceDTO,
  LinkDTO,
  ObjectTypeDTO,
  OntologySpaceDTO,
  OntologyVersionDTO,
  ResourceGroup,
} from '@/types/ontology'
import type { ActionTypeDTO } from '@/types/agent'
import type { DiffPayload, GateCheckDTO } from '@/types/validation'

export function getOntologies(): Promise<ListResult<OntologySpaceDTO>> {
  return apiGet('/ontologies')
}

export function getOntology(spaceId: string): Promise<OntologySpaceDTO> {
  return apiGet(`/ontologies/${spaceId}`)
}

export function createOntology(payload: Record<string, unknown>): Promise<OntologySpaceDTO> {
  return apiPost('/ontologies', payload)
}

export function getGraph(spaceId: string, candidates = true): Promise<GraphPayload> {
  return apiGet(`/ontologies/${spaceId}/graph`, { candidates })
}

export function getResources(spaceId: string): Promise<{ groups: ResourceGroup[] }> {
  return apiGet(`/ontologies/${spaceId}/resources`)
}

export function getObjectTypes(status?: string): Promise<ListResult<ObjectTypeDTO>> {
  return apiGet('/object-types', status ? { status } : undefined)
}

export function getObjectType(typeId: string): Promise<ObjectTypeDTO> {
  return apiGet(`/object-types/${typeId}`)
}

export function createObjectType(payload: Record<string, unknown>): Promise<ObjectTypeDTO> {
  return apiPost('/object-types', payload)
}

export function updateObjectType(typeId: string, payload: Record<string, unknown>): Promise<ObjectTypeDTO> {
  return apiPatch(`/object-types/${typeId}`, payload)
}

export function deleteObjectType(typeId: string): Promise<{ id: string; deleted: boolean }> {
  return apiDelete(`/object-types/${typeId}`)
}

export function addProperty(typeId: string, payload: Record<string, unknown>): Promise<ObjectTypeDTO> {
  return apiPost(`/object-types/${typeId}/properties`, payload)
}

export function updateProperty(propId: string, payload: Record<string, unknown>): Promise<ObjectTypeDTO> {
  return apiPatch(`/properties/${propId}`, payload)
}

export function deleteProperty(propId: string): Promise<ObjectTypeDTO> {
  return apiDelete(`/properties/${propId}`)
}

export function getLinkTypes(): Promise<ListResult<LinkDTO>> {
  return apiGet('/link-types')
}

export function createLinkType(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
  return apiPost('/link-types', payload)
}

export function updateLinkType(linkId: string, payload: Record<string, unknown>): Promise<Record<string, unknown>> {
  return apiPatch(`/link-types/${linkId}`, payload)
}

export function deleteLinkType(linkId: string): Promise<{ id: string; deleted: boolean }> {
  return apiDelete(`/link-types/${linkId}`)
}

export function getInterfaces(): Promise<ListResult<InterfaceDTO>> {
  return apiGet('/interfaces')
}

export function createInterface(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
  return apiPost('/interfaces', payload)
}

export function getFunctions(): Promise<ListResult<FunctionDTO>> {
  return apiGet('/functions')
}

export function createFunction(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
  return apiPost('/functions', payload)
}

export function getActionTypes(): Promise<ListResult<ActionTypeDTO>> {
  return apiGet('/actions')
}

export function createActionType(payload: Record<string, unknown>): Promise<ActionTypeDTO> {
  return apiPost('/actions', payload)
}

export function getVersions(spaceId: string): Promise<ListResult<OntologyVersionDTO>> {
  return apiGet(`/ontologies/${spaceId}/versions`)
}

export function getDiff(spaceId: string): Promise<DiffPayload> {
  return apiGet(`/ontologies/${spaceId}/diff`)
}

export function getGateChecks(): Promise<ListResult<GateCheckDTO>> {
  return apiGet('/gate-checks')
}

export function publishOntology(
  spaceId: string,
  payload: Record<string, unknown>,
): Promise<{
  version: string
  versionId: string
  snapshotUri: string
  cqRegression: { total: number; passed: number; score: number }
  publishedAt: string
}> {
  return apiPost(`/ontologies/${spaceId}/publish`, payload)
}

export function rollbackOntology(
  spaceId: string,
  payload: Record<string, unknown>,
): Promise<{ version: string; snapshotUri: string; rolledBackAt: string }> {
  return apiPost(`/ontologies/${spaceId}/rollback`, payload)
}

export async function exportModel(spaceId: string, format: 'ttl' | 'shacl' | 'json'): Promise<void> {
  if (format === 'json') {
    const data = await apiRequest<unknown>({ url: `/ontologies/${spaceId}/export`, method: 'get', params: { format } })
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
    const href = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = href
    anchor.download = `${spaceId}-model.json`
    anchor.click()
    URL.revokeObjectURL(href)
    return
  }
  await downloadFile(`/ontologies/${spaceId}/export`, `${spaceId}-${format}.ttl`, { format })
}

export function importModel(spaceId: string, model: unknown): Promise<Record<string, unknown>> {
  return apiPost(`/ontologies/${spaceId}/import`, { format: 'json', model })
}
