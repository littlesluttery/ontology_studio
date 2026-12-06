export type OperationStatus =
  | 'proposed'
  | 'pending'
  | 'approved'
  | 'executing'
  | 'executed'
  | 'retrying'
  | 'failed'
  | 'unknown'
  | 'rejected'

export interface McpToolDTO {
  id: string
  name: string
  displayName: string
  permission: string
  audited: boolean
  inputSchema: Record<string, unknown>
  description: string
  serviceId?: string
  serviceName?: string
}

export interface McpServiceDTO {
  id: string
  name: string
  scope: 'modeling' | 'business'
  status: string
  endpoint: string
  note: string
  toolCount: number
  tools: McpToolDTO[]
}

export interface ActionParamDTO {
  name: string
  type: string
  required?: boolean
  options?: string[]
}

export interface SubmissionCriterionDTO {
  template: string
  field: string
  operator: string
  value: string
  message?: string
}

export interface ActionTypeDTO {
  id: string
  apiName: string
  displayName: string
  description: string
  params: ActionParamDTO[]
  rules: unknown[]
  submissionCriteria: SubmissionCriterionDTO[]
  sideEffects: string[]
  permissions: Record<string, string[]>
  confirmationRequired: boolean
  riskLevel: 'low' | 'medium' | 'high'
  binding: Record<string, unknown>
  status: string
}

export interface ExecutionRecordDTO {
  id: string
  operationId: string
  actionId: string
  actionName: string
  params: Record<string, unknown>
  status: OperationStatus
  statusLabel: string
  receipt: string | null
  attempts: number
  approvedBy: string | null
  createdAt: string
  updatedAt: string
  audit: { at: string; event: string; detail?: string }[]
  reconcilable: boolean
}

export interface ExecutionListDTO {
  items: ExecutionRecordDTO[]
  total: number
  unknown: number
  byStatus: Record<string, number>
  rules: string[]
}

export interface CriteriaResultDTO {
  field: string
  status?: string
  operator?: string
  expected?: string
  actual?: string
  message?: string | null
}

export interface ProposeResultDTO {
  operationId: string
  status: OperationStatus
  statusLabel: string
  reused: boolean
  requiresApproval?: boolean
  criteria?: { evaluated: boolean; skipped: boolean; results: CriteriaResultDTO[] }
  action?: { id: string; apiName: string; confirmationRequired: boolean }
  record?: ExecutionRecordDTO
  message: string
}

export interface AuditLogDTO {
  id: string
  actor: string
  action: string
  target: string
  detail: string
  at: string
}
