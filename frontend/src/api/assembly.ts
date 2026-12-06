import { apiGet, apiPatch, apiPost, downloadFile } from './request'
import type { ListResult } from '@/types/api'
import type {
  AssemblyMessageDTO,
  AssemblyStateDTO,
  ExportManifestDTO,
  GenerateResultDTO,
} from '@/types/assembly'

export function getAssemblyState(): Promise<AssemblyStateDTO> {
  return apiGet('/assembly/layers')
}

export function toggleLayer(layerId: string, payload: Record<string, unknown>): Promise<AssemblyStateDTO> {
  return apiPatch(`/assembly/layers/${layerId}`, payload)
}

export function getAssemblyMessages(): Promise<ListResult<AssemblyMessageDTO> & { sessionId: string }> {
  return apiGet('/assembly/messages')
}

export function generateCode(prompt: string, sessionId?: string): Promise<GenerateResultDTO> {
  return apiPost('/assembly/generate', { prompt, sessionId })
}

export function getManifest(): Promise<ExportManifestDTO> {
  return apiGet('/assembly/manifest')
}

export function exportPackage(): Promise<void> {
  return downloadFile('/assembly/export', 'contract-fulfillment-app.zip')
}
