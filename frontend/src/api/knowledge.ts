import { apiDelete, apiGet, apiPatch, apiPost } from './request'
import type { ListResult } from '@/types/api'
import type {
  ChatMessageDTO,
  ExtractResultDTO,
  KnowledgeDocDTO,
  KnowledgeStatsDTO,
  MiniGraphDTO,
  SourceReferenceDTO,
} from '@/types/knowledge'

export function getStats(): Promise<KnowledgeStatsDTO> {
  return apiGet('/knowledge/stats')
}

export function getDocs(): Promise<ListResult<KnowledgeDocDTO>> {
  return apiGet('/knowledge/docs')
}

export function uploadDocFile(
  file: File,
  meta: { title?: string; docVersion?: string } = {},
): Promise<{ id: string; title: string; status: string; chunkCount: number }> {
  const form = new FormData()
  form.append('file', file)
  if (meta.title) {
    form.append('title', meta.title)
  }
  if (meta.docVersion) {
    form.append('docVersion', meta.docVersion)
  }
  return apiPost('/knowledge/docs/upload', form)
}

export function uploadDoc(payload: Record<string, unknown>): Promise<{ id: string; title: string; status: string }> {
  return apiPost('/knowledge/docs', payload)
}

export function updateDoc(
  docId: string,
  payload: { title?: string; docVersion?: string; sourceType?: string },
): Promise<KnowledgeDocDTO> {
  return apiPatch(`/knowledge/docs/${docId}`, payload)
}

export function deleteDoc(docId: string): Promise<{ id: string; title: string; removedRefs: number }> {
  return apiDelete(`/knowledge/docs/${docId}`)
}

export function getMessages(): Promise<ListResult<ChatMessageDTO>> {
  return apiGet('/knowledge/messages')
}

export function ask(question: string): Promise<ChatMessageDTO> {
  return apiPost('/knowledge/ask', { question })
}

export interface GraphRagAnswerDTO {
  question: string
  mode: 'local' | 'global'
  answer: string
  tone: 'answer' | 'unknown'
  citations: { id: string; title: string; section: string; snippet: string }[]
  communityCount?: number
  map?: { community: string; summary: string; types: string[] }[]
}

export function askGraphRag(question: string, mode: 'auto' | 'local' | 'global' = 'auto'): Promise<GraphRagAnswerDTO> {
  return apiPost('/knowledge/graphrag', { question, mode })
}

export function getCommunities(): Promise<{
  communities: { id: string; summary: string; types: { label: string }[]; evidenceRefs: string[] }[]
  communityCount: number
  entityCount: number
}> {
  return apiGet('/knowledge/communities')
}

export function semanticSearch(query: string, topK = 5): Promise<{
  query: string
  items: { id: string; title: string; section: string; snippet: string; score: number }[]
  total: number
  method: string
}> {
  return apiPost('/knowledge/semantic-search', { query, topK })
}

export function getRefs(): Promise<ListResult<SourceReferenceDTO>> {
  return apiGet('/knowledge/refs')
}

export function openSource(refId: string): Promise<SourceReferenceDTO> {
  return apiGet(`/knowledge/refs/${refId}`)
}

export function getGraph(): Promise<MiniGraphDTO> {
  return apiGet('/knowledge/graph')
}

export function extract(docId: string): Promise<ExtractResultDTO> {
  return apiPost('/knowledge/extract', { docId })
}

export interface EmbeddingStatusDTO {
  source: 'local' | 'gateway'
  model: string
  totalRefs: number
  staleRefs: number
  needsRebuild: boolean
  stored: { source: string; dimensions: number; count: number }[]
  note: string
}

export function getEmbeddingStatus(): Promise<EmbeddingStatusDTO> {
  return apiGet('/knowledge/embeddings/status')
}

export function rebuildEmbeddings(): Promise<{
  updated: number
  total: number
  source: string
  model: string
  dimensions: number
  note: string
}> {
  return apiPost('/knowledge/embeddings/rebuild')
}

export function searchKnowledge(q: string): Promise<ListResult<SourceReferenceDTO> & { query: string }> {
  return apiGet('/knowledge/search', { q })
}
