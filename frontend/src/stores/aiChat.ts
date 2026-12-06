import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { ElMessage } from 'element-plus'
import { adoptCandidate, chatStream, ignoreCandidate } from '@/api/ai'
import type { AiContextDTO, AiMessageDTO } from '@/types/ai'

type Scope = AiContextDTO['scope']

export const useAiChatStore = defineStore('aiChat', () => {
  const sessions = ref<Record<Scope, AiMessageDTO[]>>({
    modeling: [
      {
        id: 'seed-modeling-1',
        role: 'ai',
        content:
          '检测到「合同」与「采购管理办法」存在 governed_by 规则来源关系。依据文档第 3.2 节，建议新增对象类型「付款条件」（属性：账期、比例、触发条件），是否纳入候选区？',
        citations: [],
        createdAt: '2026-12-05 09:58:00',
      },
    ],
    cq: [],
    knowledge: [],
    assembly: [],
  })
  const activeScope = ref<Scope>('modeling')
  const streaming = ref(false)
  const error = ref('')
  let controller: AbortController | null = null

  const activeMessages = computed<AiMessageDTO[]>(() => sessions.value[activeScope.value] ?? [])
  const streamingScope = computed(() => activeScope.value)

  function setScope(scope: Scope): void {
    activeScope.value = scope
  }

  function push(scope: Scope, message: AiMessageDTO): void {
    sessions.value = {
      ...sessions.value,
      [scope]: [...(sessions.value[scope] ?? []), message],
    }
  }

  function patch(scope: Scope, id: string, patchValue: Partial<AiMessageDTO>): void {
    sessions.value = {
      ...sessions.value,
      [scope]: (sessions.value[scope] ?? []).map((message) =>
        message.id === id ? { ...message, ...patchValue } : message,
      ),
    }
  }

  async function sendStream(text: string, context: AiContextDTO): Promise<void> {
    const scope = context.scope
    const content = text.trim()
    if (!content || streaming.value) {
      return
    }
    streaming.value = true
    error.value = ''
    const userMessage: AiMessageDTO = {
      id: 'ai-user-' + Date.now(),
      role: 'user',
      content,
      createdAt: new Date().toISOString(),
    }
    const placeholderId = 'ai-stream-' + Date.now()
    push(scope, userMessage)
    push(scope, { id: placeholderId, role: 'ai', content: '', streaming: true, createdAt: new Date().toISOString() })
    controller = new AbortController()
    try {
      const history = [...(sessions.value[scope] ?? [])].filter((message) => message.id !== placeholderId)
      const finalMessage = await chatStream(history, context, (delta) => {
        const current = (sessions.value[scope] ?? []).find((message) => message.id === placeholderId)
        patch(scope, placeholderId, { content: (current?.content ?? '') + delta })
      }, controller.signal)
      if (finalMessage) {
        patch(scope, placeholderId, { ...finalMessage, streaming: false })
      } else {
        patch(scope, placeholderId, { streaming: false })
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'AI 对话失败'
      error.value = message
      patch(scope, placeholderId, {
        streaming: false,
        content: 'AI 服务当前不可用（私有化环境下需本地模型网关在线）。可先使用「候选生成」「覆盖度分析」等确定性能力。',
      })
      ElMessage.warning(message)
    } finally {
      streaming.value = false
      controller = null
    }
  }

  function abort(): void {
    controller?.abort()
    controller = null
    streaming.value = false
  }

  function clearSession(scope: Scope = activeScope.value): void {
    sessions.value = { ...sessions.value, [scope]: [] }
  }

  async function adopt(candidateId: string): Promise<void> {
    const result = await adoptCandidate(candidateId)
    ElMessage.success(result.message)
  }

  async function ignore(candidateId: string): Promise<void> {
    await ignoreCandidate(candidateId)
    ElMessage.info('候选已忽略')
  }

  return {
    sessions,
    activeScope,
    streaming,
    streamingScope,
    error,
    activeMessages,
    setScope,
    sendStream,
    abort,
    clearSession,
    adopt,
    ignore,
  }
})
