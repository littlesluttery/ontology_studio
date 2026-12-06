import type { OntologySpaceDTO } from './ontology'

export interface MetricDTO {
  label: string
  value: string
  unit?: string
  note?: string
}

export interface HealthDTO {
  coverage: number
  consistency: 'pass' | 'block'
  antiPatterns: number
  drift: 'normal' | 'warning'
  traceRate: string
  hint: string
}

export interface DashboardSummaryDTO {
  stats: {
    spaces: MetricDTO
    objectTypes: MetricDTO
    instances: MetricDTO
    cqCoverage: MetricDTO
    pendingApprovals: MetricDTO
  }
  live: {
    spaces: number
    objectTypes: number
    candidateTypes: number
    links: number
    cqs: number
    knowledgeDocs: number
    openNotifications: number
  }
  health: HealthDTO
  space: OntologySpaceDTO
}

export interface ActivityDTO {
  id: string
  kind: 'success' | 'warn' | 'info' | 'teal'
  title: string
  description: string
  at: string
}

export interface NotificationDTO {
  id: string
  kind: string
  title: string
  body: string
  path: string
  read: boolean
  at: string
}
