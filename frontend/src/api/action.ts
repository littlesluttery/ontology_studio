import { apiGet, apiPost } from './request'
import type { ListResult } from '@/types/api'
import type {
  AuditLogDTO,
  ExecutionListDTO,
  ExecutionRecordDTO,
  McpServiceDTO,
  McpToolDTO,
  ProposeResultDTO,
} from '@/types/agent'

export function listExecutions(status?: string): Promise<ExecutionListDTO> {
  return apiGet('/agent/executions', status ? { status } : undefined)
}

export function proposeAction(actionId: string, payload: Record<string, unknown>): Promise<ProposeResultDTO> {
  return apiPost(`/actions/${actionId}/propose`, payload)
}

export function executeAction(
  actionId: string,
  payload: Record<string, unknown>,
  idempotencyKey?: string,
): Promise<ExecutionRecordDTO & { message: string; idempotent: boolean }> {
  return apiPost(`/actions/${actionId}/execute`, payload, {
    headers: idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : undefined,
  })
}

export function getOperationStatus(operationId: string): Promise<ExecutionRecordDTO> {
  return apiGet(`/actions/status/${operationId}`)
}

export function retryExecution(operationId: string): Promise<ExecutionRecordDTO & { message: string }> {
  return apiPost(`/executions/${operationId}/retry`)
}

export function reconcileExecution(operationId: string): Promise<ExecutionRecordDTO & { message: string }> {
  return apiPost(`/executions/${operationId}/reconcile`)
}

export function getExecutionAudit(operationId: string): Promise<{
  operationId: string
  events: { at: string; event: string; detail?: string }[]
  logs: AuditLogDTO[]
}> {
  return apiGet(`/executions/${operationId}/audit`)
}

export function listAuditLogs(limit = 50): Promise<ListResult<AuditLogDTO>> {
  return apiGet('/audit-logs', { limit })
}

export function getMcpServices(): Promise<ListResult<McpServiceDTO> & { boundary: string }> {
  return apiGet('/agent/mcp-services')
}

export function listMcpTools(): Promise<ListResult<McpToolDTO>> {
  return apiGet('/agent/tools')
}

export function registerMcpTool(payload: Record<string, unknown>): Promise<{ id: string; name: string }> {
  return apiPost('/agent/tools', payload)
}
