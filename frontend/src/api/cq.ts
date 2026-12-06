import { apiGet, apiPost, apiPatch, apiDelete } from './request'
import type { CqCoverageGapDTO, CqDTO, CqListDTO, CqProposalDTO } from '@/types/cq'

export function getCqs(): Promise<CqListDTO> {
  return apiGet('/cqs')
}

export function getCq(cqId: string): Promise<CqDTO> {
  return apiGet(`/cqs/${cqId}`)
}

export function createCq(payload: Record<string, unknown>): Promise<CqDTO> {
  return apiPost('/cqs', payload)
}

export function updateCq(cqId: string, payload: Record<string, unknown>): Promise<CqDTO> {
  return apiPatch(`/cqs/${cqId}`, payload)
}

export function deleteCq(cqId: string): Promise<{ id: string; deleted: boolean }> {
  return apiDelete(`/cqs/${cqId}`)
}

export function runCoverage(cqId: string): Promise<CqDTO & { gap: unknown[] }> {
  return apiPost(`/cqs/${cqId}/coverage`)
}

export function adoptSuggestion(cqId: string): Promise<CqDTO> {
  return apiPost(`/cqs/${cqId}/adopt-suggestion`)
}

export function generateCqs(context = ''): Promise<{
  proposals: CqProposalDTO[]
  context: string
  note: string
}> {
  return apiPost('/cqs/generate', { context })
}

export function checkCoverage(): Promise<{
  coverage: number
  threshold: number
  byType: Record<string, { label: string; count: number; averageCoverage: number }>
  gaps: CqCoverageGapDTO[]
  note: string
}> {
  return apiPost('/ai/check-coverage', {})
}
