import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

vi.mock('@/api/validation', () => ({
  getGateChecks: vi.fn(),
  getZones: vi.fn(),
  promoteZoneItem: vi.fn(),
  rejectZoneItem: vi.fn(),
  approveZoneItem: vi.fn(),
  returnZoneItem: vi.fn(),
  runValidation: vi.fn(),
}))

vi.mock('@/api/ontology', () => ({
  getDiff: vi.fn(),
  publishOntology: vi.fn(),
  rollbackOntology: vi.fn(),
}))

import { useValidationStore } from '@/stores/validation'
import type { ZoneBoardDTO, ZoneItemDTO } from '@/types/validation'

function reviewItem(approvedBy?: string): ZoneItemDTO {
  return {
    id: 'zone-1',
    zone: 'review',
    kind: 'changeset',
    title: '合同 v2.4 变更集',
    meta: ['待签核'],
    approvedBy: approvedBy ?? null,
  }
}

function board(review: ZoneItemDTO[]): ZoneBoardDTO {
  return {
    zones: { candidate: [], review, production: [] },
    counts: { candidate: 0, review: review.length, production: 0 },
    rule: '候选 → 评审 → 生产',
  }
}

describe('validation store 发布门禁', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('三道闸与门禁通过时可发布', () => {
    const store = useValidationStore()
    store.gates = []
    store.checks = []
    store.diff = { lines: [] } as never
    store.zones = board([])
    expect(store.canPublish).toBe(true)
    expect(store.publishBlockedReason).toBe('')
  })

  it('存在阻断闸时禁止发布', () => {
    const store = useValidationStore()
    store.gates = [
      {
        id: 1,
        name: '逻辑闸',
        tool: 'owl-reasoner',
        status: 'block',
        durationMs: 12,
        issues: [
          {
            id: 'i-1',
            gateId: 1,
            level: 'block',
            code: 'DISJOINT',
            message: 'disjoint 冲突',
            target: 'Contract',
          },
        ],
        checks: [],
      },
    ]
    store.checks = []
    store.diff = { lines: [] } as never
    store.zones = board([])
    expect(store.canPublish).toBe(false)
    expect(store.publishBlockedReason).toContain('逻辑闸未通过')
  })

  it('评审区未签核条目阻断发布，签核后放行', () => {
    const store = useValidationStore()
    store.gates = []
    store.checks = []
    store.diff = { lines: [] } as never
    store.zones = board([reviewItem()])
    expect(store.canPublish).toBe(false)
    expect(store.pendingSignOff).toHaveLength(1)
    expect(store.publishBlockedReason).toContain('未签核')

    store.zones = board([reviewItem('legal-reviewer')])
    expect(store.canPublish).toBe(true)
    expect(store.pendingSignOff).toHaveLength(0)
  })
})
