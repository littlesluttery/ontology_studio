import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import {
  executeAction,
  getMcpServices,
  listExecutions,
  listMcpTools,
  proposeAction,
  reconcileExecution,
  registerMcpTool,
  retryExecution,
} from '@/api/action'
import { getActionTypes } from '@/api/ontology'
import type {
  ActionTypeDTO,
  ExecutionRecordDTO,
  McpServiceDTO,
  McpToolDTO,
  ProposeResultDTO,
} from '@/types/agent'

export const useAgentStore = defineStore('agent', () => {
  const mcpServices = ref<McpServiceDTO[]>([])
  const tools = ref<McpToolDTO[]>([])
  const boundary = ref('')
  const actions = ref<ActionTypeDTO[]>([])
  const executions = ref<ExecutionRecordDTO[]>([])
  const rules = ref<string[]>([])
  const unknownCount = ref(0)
  const loading = ref(false)
  const executing = ref(false)
  const error = ref('')

  const runningExecutions = computed(() =>
    executions.value.filter((item) => ['retrying', 'executing', 'pending'].includes(item.status)),
  )

  async function load(): Promise<void> {
    loading.value = true
    try {
      const [services, toolList, actionList, executionList] = await Promise.all([
        getMcpServices(),
        listMcpTools(),
        getActionTypes(),
        listExecutions(),
      ])
      mcpServices.value = services.items
      boundary.value = services.boundary
      tools.value = toolList.items
      actions.value = actionList.items
      executions.value = executionList.items
      rules.value = executionList.rules
      unknownCount.value = executionList.unknown
    } catch (err) {
      error.value = err instanceof Error ? err.message : 'Agent 中心加载失败'
    } finally {
      loading.value = false
    }
  }

  async function refreshExecutions(): Promise<void> {
    const result = await listExecutions()
    executions.value = result.items
    rules.value = result.rules
    unknownCount.value = result.unknown
  }

  async function registerTool(payload: Record<string, unknown>): Promise<void> {
    await registerMcpTool(payload)
    await load()
  }

  async function propose(actionId: string, payload: Record<string, unknown>): Promise<ProposeResultDTO> {
    const result = await proposeAction(actionId, payload)
    await refreshExecutions()
    return result
  }

  async function execute(
    actionId: string,
    payload: Record<string, unknown>,
    idempotencyKey?: string,
  ): Promise<ExecutionRecordDTO> {
    executing.value = true
    try {
      const result = await executeAction(actionId, payload, idempotencyKey)
      await refreshExecutions()
      return result
    } finally {
      executing.value = false
    }
  }

  async function retry(operationId: string): Promise<void> {
    await retryExecution(operationId)
    await refreshExecutions()
  }

  async function reconcile(operationId: string): Promise<void> {
    await reconcileExecution(operationId)
    await refreshExecutions()
  }

  return {
    mcpServices,
    tools,
    boundary,
    actions,
    executions,
    rules,
    unknownCount,
    loading,
    executing,
    error,
    runningExecutions,
    load,
    refreshExecutions,
    registerTool,
    propose,
    execute,
    retry,
    reconcile,
  }
})
