import { apiGet, apiPost } from './request'
import type { ListResult } from '@/types/api'

export interface ObjectInstanceDTO {
  objectTypeId: string
  objectType: string
  primaryKey: string
  properties: Record<string, unknown>
  source: string
  buildBatch: string
  confidence: number
}

export interface ObjectQueryDTO {
  objectType: { id: string; apiName: string }
  items: ObjectInstanceDTO[]
  total: number
  limit: number
  offset: number
}

export interface ObjectFactDTO {
  predicate: string
  object: unknown
  sourceId: string | null
  chunkId: string | null
  confidence: number
  txnTime: string
}

export interface ObjectLinkDTO {
  linkApiName: string
  direction: 'outgoing' | 'incoming'
  targetTypeId?: string
  targetLabel?: string
  sourceTypeId?: string
  sourceLabel?: string
}

export interface ObjectDetailDTO {
  objectType: { id: string; apiName: string; displayName: string }
  primaryKey: string
  properties: Record<string, unknown>
  maskedProperties: string[]
  facts: ObjectFactDTO[]
  links: ObjectLinkDTO[]
  provenance: { sourceId: string; buildBatch: string; confidence: number; builtAt: string }
}

export function getObject(objectTypeId: string, primaryKey: string): Promise<ObjectDetailDTO> {
  return apiGet(`/objects/${objectTypeId}/${primaryKey}`)
}

export function queryObjects(payload: {
  objectTypeId: string
  filters?: Record<string, unknown>
  limit?: number
  offset?: number
}): Promise<ObjectQueryDTO> {
  return apiPost('/objects/query', payload)
}

export function traverseLinks(
  objectTypeId: string,
  primaryKey: string,
  linkApi?: string,
  depth = 1,
): Promise<{
  root: { id: string; type: string; label: string }
  nodes: { id: string; type: string; label: string; depth: number }[]
  edges: { source: string; target: string; label: string }[]
  hopLimit: number
  note: string
}> {
  return apiGet(`/objects/${objectTypeId}/${primaryKey}/links`, { linkApi, depth })
}

export type { ListResult }
