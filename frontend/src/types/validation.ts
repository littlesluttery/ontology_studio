import type { DiffLine, BreakingChange } from './ontology'

export type GateStatus = 'pass' | 'warn' | 'block'

export interface ValidationIssue {
  id: string
  level: 'block' | 'warn'
  code: string
  message: string
  target: string
  hint?: string
}

export interface GateCheckItem {
  label: string
  ok: boolean
}

export interface ValidationGateDTO {
  id: number
  name: string
  tool: string
  status: GateStatus
  issues: ValidationIssue[]
  checks: GateCheckItem[]
  durationMs: number
  lineCount?: number
}

export interface AntiPatternDTO {
  type: string
  label: string
  target: string
  detail: string
  severity: 'warning' | 'error'
}

export interface ValidationRunDTO {
  spaceId: string
  gates: ValidationGateDTO[]
  blockingCount: number
  warningCount: number
  durationMs: number
  verifiedAt: string
  antiPatterns: AntiPatternDTO[]
}

export type ZoneKind = 'object' | 'link' | 'changeset' | 'version' | 'interface'

export interface ZoneItemDTO {
  id: string
  zone: 'candidate' | 'review' | 'production'
  kind: ZoneKind
  title: string
  meta: string[]
  refId?: string | null
  detail?: string | null
  approvedBy?: string | null
  approvedAt?: string | null
  signNote?: string | null
}

export interface ZoneBoardDTO {
  zones: Record<'candidate' | 'review' | 'production', ZoneItemDTO[]>
  counts: Record<'candidate' | 'review' | 'production', number>
  rule: string
}

export interface GateCheckDTO {
  id: string
  code: string
  label: string
  status: GateStatus | 'wait'
  note?: string | null
}

export interface ImpactDTO {
  downstreamApps: number
  mcpTools: number
  cqRegressions: number
  agentRegressions: number
  message: string
}

export interface DiffPayload {
  fromVersion: string | null
  toVersion: string | null
  lines: DiffLine[]
  breakingChanges: BreakingChange[]
  impact: ImpactDTO
}

export interface PublishResultDTO {
  version: string
  versionId: string
  snapshotUri: string
  cqRegression: { total: number; passed: number; score: number }
  breakingChanges: BreakingChange[]
  publishedAt: string
}
