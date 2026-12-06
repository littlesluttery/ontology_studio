import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

vi.mock('@/api/knowledge', () => ({
  ask: vi.fn(),
  extract: vi.fn(),
  getDocs: vi.fn(),
  getGraph: vi.fn(),
  getMessages: vi.fn(),
  getRefs: vi.fn(),
  getStats: vi.fn(),
  openSource: vi.fn(),
  uploadDoc: vi.fn(),
  searchKnowledge: vi.fn(),
}))

import { openSource } from '@/api/knowledge'
import { useSourceTrace } from '@/composables/useSourceTrace'
import type { SourceReferenceDTO } from '@/types/knowledge'

const ref: SourceReferenceDTO = {
  refId: 'ref-1',
  index: 1,
  label: '来源1',
  title: '采购管理办法',
  section: '3.2 合同履约',
  page: 'P12',
  chunkId: 'chunk-03',
  offsetStart: 1024,
  offsetEnd: 1180,
  snippet: '违约合同应在 5 个工作日内启动处置流程。',
  confidence: 0.94,
}

describe('useSourceTrace', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('open 后暴露 activeRef 并格式化为 chunk/offset 定位串', async () => {
    vi.mocked(openSource).mockResolvedValue(ref)
    const trace = useSourceTrace()
    await trace.open('ref-1')
    expect(trace.activeRef.value?.title).toBe('采购管理办法')
    expect(trace.offsetLabel(trace.activeRef.value)).toBe(
      '采购管理办法 · 3.2 合同履约 · P12 · chunk chunk-03 · offset 1024-1180',
    )
  })

  it('缺少原文片段时给出明确占位，而不是编造内容', () => {
    const trace = useSourceTrace()
    expect(trace.evidenceText({ ...ref, snippet: '' })).toBe('（原文片段未缓存）')
  })
})
