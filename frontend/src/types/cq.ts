export type CqType = 'SINGLE' | 'MULTI' | 'AGGREGATE' | 'CONSTRAINT'

export interface CqPathStep {
  label: string
  detail: string
  status: 'ok' | 'partial' | 'missing'
  weight?: number
}

export interface AiSuggestionDTO {
  text: string
  expectedCoverage: number
  source?: string
}

export interface CqDTO {
  id: string
  question: string
  questionText?: string
  type: CqType
  typeLabel?: string
  linkedElements: string[]
  coverage: number
  sparql?: string | null
  path: CqPathStep[]
  suggestion?: AiSuggestionDTO | null
  sourceRequirement?: string | null
  createdAt?: string
}

export interface CqListDTO {
  items: CqDTO[]
  total: number
  coverage: number
  byType: Record<CqType, { label: string; count: number; averageCoverage: number }>
  threshold: number
  lowCoverage: string[]
}

export interface CqProposalDTO {
  id: string
  question: string
  type: CqType
  linkedElements: string[]
  confidence: number
  rationale: string
}

export interface CqCoverageGapDTO {
  cqId: string
  question: string
  coverage: number
  missing: CqPathStep[]
  suggestion?: AiSuggestionDTO | null
}
