import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

vi.mock('@/api/cq', () => ({
  getCqs: vi.fn(),
  runCoverage: vi.fn(),
  adoptSuggestion: vi.fn(),
  generateCqs: vi.fn(),
}))

import { getCqs, runCoverage } from '@/api/cq'
import { useCqStore } from '@/stores/cq'
import type { CqDTO, CqListDTO } from '@/types/cq'

function cq(id: string, coverage: number): CqDTO {
  return { id, question: `问题 ${id}`, type: 'SINGLE', linkedElements: [], coverage, path: [] }
}

function list(items: CqDTO[]): CqListDTO {
  return {
    items,
    total: items.length,
    coverage: Math.round(items.reduce((sum, item) => sum + item.coverage, 0) / Math.max(items.length, 1)),
    byType: {
      SINGLE: { label: '单跳事实', count: items.length, averageCoverage: 0 },
      MULTI: { label: '多跳关系', count: 0, averageCoverage: 0 },
      AGGREGATE: { label: '聚合指标', count: 0, averageCoverage: 0 },
      CONSTRAINT: { label: '约束校验', count: 0, averageCoverage: 0 },
    },
    threshold: 85,
    lowCoverage: [],
  }
}

describe('cq store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('load 填充清单、阈值并选中首条', async () => {
    vi.mocked(getCqs).mockResolvedValue(list([cq('cq-01', 92), cq('cq-02', 61)]))
    const store = useCqStore()
    await store.load()
    expect(store.items).toHaveLength(2)
    expect(store.threshold).toBe(85)
    expect(store.selectedCq?.id).toBe('cq-01')
    expect(store.belowThreshold.map((item) => item.id)).toEqual(['cq-02'])
  })

  it('runCoverage 更新单条并重算整体覆盖度', async () => {
    vi.mocked(getCqs).mockResolvedValue(list([cq('cq-01', 60), cq('cq-02', 80)]))
    vi.mocked(runCoverage).mockResolvedValue(cq('cq-02', 100))
    const store = useCqStore()
    await store.load()
    const updated = await store.runCoverage('cq-02')
    expect(updated.coverage).toBe(100)
    expect(store.items[1].coverage).toBe(100)
    expect(store.coverage).toBe(80)
  })

  it('load 保留仍存在的选中项', async () => {
    vi.mocked(getCqs).mockResolvedValue(list([cq('cq-01', 90), cq('cq-02', 88)]))
    const store = useCqStore()
    store.select('cq-02')
    await store.load()
    expect(store.selectedCqId).toBe('cq-02')
  })
})
