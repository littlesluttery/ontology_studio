import { apiPost, getActiveRole, getToken } from './request'
import type {
  AiCandidateDTO,
  AiContextDTO,
  AiMessageDTO,
  AiStreamEvent,
} from '@/types/ai'
import type { ExtractResultDTO } from '@/types/knowledge'

export async function chatStream(
  messages: AiMessageDTO[],
  context: AiContextDTO,
  onDelta: (delta: string) => void,
  signal?: AbortSignal,
): Promise<AiMessageDTO | null> {
  const token = getToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    'X-Token': token,
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }
  const role = getActiveRole()
  if (role) {
    headers['X-Active-Role'] = role
  }
  const response = await fetch('/api/v1/ai/chat', {
    method: 'POST',
    headers,
    body: JSON.stringify({ messages, context }),
    signal,
  })
  if (!response.ok || !response.body) {
    throw new Error('AI 流式接口不可用（状态码 ' + response.status + '）')
  }
  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''
  let finalMessage: AiMessageDTO | null = null

  const consume = (block: string): void => {
    const dataLines = block
      .split(/\r?\n/)
      .filter((line) => line.startsWith('data:'))
      .map((line) => line.slice(5).trim())
    if (!dataLines.length) {
      return
    }
    try {
      const event = JSON.parse(dataLines.join('\n')) as AiStreamEvent
      if (event.delta) {
        onDelta(event.delta)
      }
      if (event.done && event.message) {
        finalMessage = event.message
      }
    } catch {
      // 忽略无法解析的心跳帧
    }
  }

  for (;;) {
    const { done, value } = await reader.read()
    if (done) {
      break
    }
    buffer += decoder.decode(value, { stream: true })
    const blocks = buffer.split('\n\n')
    buffer = blocks.pop() || ''
    blocks.forEach(consume)
  }
  if (buffer.trim()) {
    consume(buffer)
  }
  return finalMessage
}

export function generateCandidates(payload: { docId?: string; source?: string }): Promise<{
  candidates: ExtractResultDTO['candidates']
  addedZoneItems: string[]
  quality: ExtractResultDTO['quality']
  note: string
}> {
  return apiPost('/ai/generate', payload)
}

export function adoptCandidate(candidateId: string): Promise<{
  candidateId: string
  refId: string
  zone: string
  message: string
}> {
  return apiPost(`/ai/candidates/${candidateId}/adopt`)
}

export function ignoreCandidate(candidateId: string): Promise<{ candidateId: string; ignored: boolean }> {
  return apiPost(`/ai/candidates/${candidateId}/ignore`)
}

export function checkCoverage(): Promise<{
  coverage: number
  threshold: number
  byType: Record<string, { label: string; count: number; averageCoverage: number }>
  gaps: { cqId: string; question: string; coverage: number; missing: unknown[] }[]
  note: string
}> {
  return apiPost('/ai/check-coverage')
}

export interface CandidateAdoption {
  candidate: AiCandidateDTO
}
