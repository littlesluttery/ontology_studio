import type { SourceReferenceDTO } from './knowledge'

export interface AiCitationDTO extends SourceReferenceDTO {
  index: number
}

export interface AiCandidatePropertyDTO {
  apiName: string
  dataType: string
  required?: boolean
  enumValues?: string[]
}

export interface AiCandidateDTO {
  id: string
  apiName: string
  label: string
  confidence: number
  properties: AiCandidatePropertyDTO[]
  source: string
  zone: string
  citations: AiCitationDTO[]
}

export interface AiMessageDTO {
  id: string
  role: 'user' | 'ai'
  content: string
  scope?: string
  candidate?: AiCandidateDTO | null
  citations?: AiCitationDTO[]
  disclaimer?: string
  createdAt?: string
  streaming?: boolean
}

export interface AiContextDTO {
  ontologyId: string
  scope: 'modeling' | 'cq' | 'knowledge' | 'assembly'
}

export interface AiStreamEvent {
  delta?: string
  done?: boolean
  message?: AiMessageDTO
}
