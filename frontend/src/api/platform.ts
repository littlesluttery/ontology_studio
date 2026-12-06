import { apiDelete, apiGet, apiPost, apiPut } from './request'
import type { ListResult } from '@/types/api'

export interface MetricsDTO {
  counters: Record<string, number>
  derived: {
    avgLatencyMs: number
    errorRate: number
    instances: number
    facts: number
    jobsRunning: number
    events: number
    conflictsOpen: number
    spaces?: number
    objectTypes?: number
    links?: number
    knowledgeDocs?: number
    skills?: number
    mcpServices?: number
    mcpTools?: number
    mcpHealthy?: number
    pendingReviews?: number
    cqCoverageAvg?: number
    cqGapCount?: number
  }
  note: string
}

export interface JobDTO {
  id: string
  kind: string
  status: string
  stage?: string | null
  progress?: number
  error?: string | null
  createdAt?: string
  updatedAt?: string
  result?: Record<string, unknown> | null
}

export interface WebhookDTO {
  id: string
  url: string
  eventKinds: string[]
  active: boolean
  secretConfigured: boolean
  createdAt: string
}

export interface DeliveryDTO {
  id: string
  webhookId: string
  url: string
  eventId: string
  kind: string
  status: 'pending' | 'delivered' | 'dead'
  attempts: number
  httpStatus: number | null
  error: string | null
  createdAt: string
}

export interface SkillDTO {
  id: string
  apiName: string
  displayName: string
  objectTypeId: string
  operations: string[]
  status: string
  createdAt: string
}

export interface SchedulerDTO {
  running: boolean
  tickSeconds: number
  scheduled: number
  items: {
    datasourceId: string
    name: string
    intervalMinutes: number
    lastRunAt: string | null
    nextRunAt: string | null
  }[]
}

export interface GrantDTO {
  id: string
  resourceType: 'object-type' | 'link-type' | 'interface' | 'function' | 'action'
  resourceId: string
  principalType: 'role' | 'user'
  principalId: string
  access: 'viewer' | 'editor' | 'owner'
  grantedBy: string
  createdAt: string
}

export interface FieldPolicyDTO {
  id: string
  objectTypeId: string | null
  property: string
  label: string
  minPermission: string | null
  attrKey: string | null
  attrValue: string | null
  note: string | null
}

export interface ExecutionDTO {
  id: string
  operationId: string
  actionName: string
  status: string
  statusLabel: string
  approvedBy: string | null
  createdAt: string
}

export function listGrants(resourceType?: string): Promise<ListResult<GrantDTO>> {
  return apiGet('/grants', { resourceType })
}

export function createGrant(payload: Record<string, unknown>): Promise<GrantDTO> {
  return apiPost('/grants', payload)
}

export function revokeGrant(grantId: string): Promise<{ id: string; deleted: boolean }> {
  return apiDelete(`/grants/${grantId}`)
}

export function listFieldPolicies(objectTypeId?: string): Promise<ListResult<FieldPolicyDTO>> {
  return apiGet('/field-policies', { objectTypeId })
}

export function createFieldPolicy(payload: Record<string, unknown>): Promise<FieldPolicyDTO> {
  return apiPost('/field-policies', payload)
}

export function deleteFieldPolicy(policyId: string): Promise<{ id: string; deleted: boolean }> {
  return apiDelete(`/field-policies/${policyId}`)
}

export function listExecutions(status?: string): Promise<ListResult<ExecutionDTO>> {
  return apiGet('/agent/executions', { status })
}

export function approveExecution(operationId: string, note = ''): Promise<Record<string, unknown>> {
  return apiPost(`/executions/${operationId}/approve`, { note })
}

export function requestConfirmation(operationId: string, toEmail = ''): Promise<{
  tokenId: string
  expiresAt: string
  token?: string
  echo?: boolean
  sent?: boolean
}> {
  return apiPost(`/executions/${operationId}/confirm`, { toEmail })
}

export function confirmChannel(): Promise<{ emailConfigured: boolean; echoMode: boolean }> {
  return apiGet('/confirm-channel')
}

export function getMetrics(): Promise<MetricsDTO> {
  return apiGet('/metrics')
}

export function listJobs(kind?: string, limit = 50): Promise<ListResult<JobDTO>> {
  return apiGet('/jobs', { kind, limit })
}

export function cancelJob(jobId: string): Promise<JobDTO> {
  return apiPost(`/jobs/${jobId}/cancel`)
}

export function resumeJob(jobId: string): Promise<JobDTO> {
  return apiPost(`/jobs/${jobId}/resume`)
}

export function submitRefresh(datasourceId: string): Promise<Record<string, unknown>> {
  return apiPost('/jobs/refresh', { datasourceId })
}

export function schedulerStatus(): Promise<SchedulerDTO> {
  return apiGet('/scheduler')
}

export function startScheduler(): Promise<SchedulerDTO> {
  return apiPost('/scheduler/start')
}

export function stopScheduler(): Promise<{ running: boolean }> {
  return apiPost('/scheduler/stop')
}

export function listEvents(kind?: string, limit = 100): Promise<ListResult<Record<string, unknown>>> {
  return apiGet('/events', { kind, limit })
}

export function emitEvent(kind: string, target: string, payload: Record<string, unknown>): Promise<Record<string, unknown>> {
  return apiPost('/events', { kind, target, payload })
}

export function listWebhooks(): Promise<ListResult<WebhookDTO>> {
  return apiGet('/webhooks')
}

export function upsertWebhook(payload: Record<string, unknown>): Promise<WebhookDTO & { secret?: string; signatureScheme?: string }> {
  return apiPost('/webhooks', payload)
}

export function listDeliveries(status?: string): Promise<ListResult<DeliveryDTO>> {
  return apiGet('/webhooks/deliveries', { status })
}

export function redeliver(deliveryId: string): Promise<Record<string, unknown>> {
  return apiPost(`/webhooks/deliveries/${deliveryId}/redeliver`)
}

export function listSkills(): Promise<ListResult<SkillDTO>> {
  return apiGet('/skills')
}

export function publishSkill(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
  return apiPost('/skills', payload)
}

export function generateSdk(language = 'python'): Promise<{
  language: string
  files: Record<string, string>
  objectTypes: number
  note: string
}> {
  return apiGet('/sdk', { language })
}

export function listBackups(): Promise<ListResult<{ name: string; sizeBytes: number; createdAt: string }>> {
  return apiGet('/backups')
}

export function createBackup(): Promise<{ name: string; sizeBytes: number }> {
  return apiPost('/backups')
}

export function restoreBackup(name: string): Promise<Record<string, unknown>> {
  return apiPost(`/backups/${name}/restore`)
}

export function verifyAudit(): Promise<{ ok: boolean; entries: number; brokenAt: number | null }> {
  return apiGet('/audit/verify')
}

export function auditTail(limit = 50): Promise<ListResult<Record<string, unknown>>> {
  return apiGet('/audit/tail', { limit })
}

export function invokeFunction(functionId: string, inputs: Record<string, unknown>): Promise<Record<string, unknown>> {
  return apiPost(`/functions/${functionId}/invoke`, { inputs })
}

export function testAction(actionId: string, payload: Record<string, unknown>): Promise<Record<string, unknown>> {
  return apiPost(`/actions/${actionId}/test`, payload)
}

export type GatewayKind = 'chat' | 'embedding'
export type GatewayProvider = 'local' | 'api'

export interface GatewayModelDTO {
  name: string
  kind: GatewayKind
  provider: GatewayProvider
  baseUrl: string
  model: string
  apiKeyConfigured: boolean
  timeoutSeconds: number
  fallback: boolean
}

export interface GatewayConfigDTO {
  enabled: boolean
  defaultModel: string | null
  defaultEmbedding: string | null
  embeddingSource: 'local' | 'gateway'
  models: GatewayModelDTO[]
  chatModels: string[]
  embeddingModels: string[]
  counts: { chat: number; embedding: number }
  note?: string
}

export function gatewayConfig(): Promise<GatewayConfigDTO> {
  return apiGet('/ai/gateway')
}

export function saveGateway(payload: Record<string, unknown>): Promise<GatewayConfigDTO> {
  return apiPut('/ai/gateway', payload)
}

export function probeGateway(): Promise<{
  status: string
  items: {
    name: string
    kind: GatewayKind
    provider: GatewayProvider
    status: string
    latencyMs?: number
    dimensions?: number
    error?: string
  }[]
  counts?: { chat: number; embedding: number }
}> {
  return apiPost('/ai/gateway/probe')
}

export function gatewayComplete(prompt: string): Promise<{
  model: string
  kind: 'chat'
  provider: GatewayProvider
  text: string
  durationMs: number
}> {
  return apiPost('/ai/gateway/complete', { prompt })
}

export function gatewayEmbeddings(input: string | string[], model?: string): Promise<{
  model: string
  kind: 'embedding'
  provider: GatewayProvider
  count: number
  dimensions: number
  vectors: number[][]
  durationMs: number
}> {
  return apiPost('/ai/gateway/embeddings', { input, model })
}
