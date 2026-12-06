export interface SourceReferenceDTO {
  refId: string
  index: number
  docId: string
  title: string
  section: string
  page: string
  chunkId: string
  offsetStart: number
  offsetEnd: number
  snippet: string
  confidence: number
  label: string
}

export type ChatRole = 'user' | 'ai'

export interface ChatMessageDTO {
  id: string
  role: ChatRole
  content: string
  citations: SourceReferenceDTO[]
  status: string
  createdAt: string
  tone?: 'answer' | 'unknown'
  note?: string
  scope?: string
}

export interface KnowledgeStatsDTO {
  documents: { value: string; label: string; note: string }
  entities: { value: string; label: string; note: string }
  traceRate: { value: string; label: string; note: string }
  communities: { value: string; label: string; note: string }
  rawDocs: number
  graphNodes: number
  graphEdges: number
}

export interface KnowledgeDocDTO {
  id: string
  title: string
  docVersion: string
  sourceType: string
  chunkCount: number
  status: string
  uploadedAt: string
}

export interface MiniGraphNode {
  id: string
  label: string
  tone: 'primary' | 'teal' | 'warn'
  focus?: boolean
}

export interface MiniGraphEdge {
  source: string
  target: string
  label: string
}

export interface MiniGraphDTO {
  nodes: MiniGraphNode[]
  edges: MiniGraphEdge[]
  hops: number
  nodeCount: number
  note: string
}

export interface ExtractCandidateDTO {
  id: string
  kind: 'object' | 'link'
  apiName: string
  label: string
  confidence: number
  properties?: string[]
  source: SourceReferenceDTO | null
  evidence?: string
}

export interface ExtractResultDTO {
  docId: string
  docTitle: string
  zone: string
  candidates: ExtractCandidateDTO[]
  quality: { precision: number; recall: number; f1: number; traceRate: number }
  note: string
}
