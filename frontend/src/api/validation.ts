import { apiGet, apiPost } from './request'
import type { ListResult } from '@/types/api'
import type {
  AntiPatternDTO,
  GateCheckDTO,
  ValidationRunDTO,
  ZoneBoardDTO,
} from '@/types/validation'

export function runValidation(spaceId?: string): Promise<ValidationRunDTO> {
  return apiPost('/validation/run', spaceId ? { spaceId } : {})
}

export function getLatestValidation(): Promise<ValidationRunDTO> {
  return apiGet('/validation/latest')
}

export function getAntiPatterns(): Promise<ListResult<AntiPatternDTO>> {
  return apiGet('/validation/anti-patterns')
}

export function getZones(spaceId: string): Promise<ZoneBoardDTO> {
  return apiGet(`/ontologies/${spaceId}/zones`)
}

export function promoteZoneItem(itemId: string): Promise<ZoneBoardDTO> {
  return apiPost(`/zone-items/${itemId}/promote`)
}

export function rejectZoneItem(itemId: string): Promise<ZoneBoardDTO> {
  return apiPost(`/zone-items/${itemId}/reject`)
}

export function approveZoneItem(itemId: string, note = ''): Promise<ZoneBoardDTO> {
  return apiPost(`/zone-items/${itemId}/approve`, { note })
}

export function returnZoneItem(itemId: string, note = ''): Promise<ZoneBoardDTO> {
  return apiPost(`/zone-items/${itemId}/return`, { note })
}

export function getGateChecks(spaceId: string): Promise<ListResult<GateCheckDTO>> {
  return apiGet(`/ontologies/${spaceId}/checks`)
}
