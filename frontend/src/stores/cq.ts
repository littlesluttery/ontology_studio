import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { adoptSuggestion as apiAdopt, generateCqs, getCqs, runCoverage as apiRunCoverage } from '@/api/cq'
import type { CqDTO, CqListDTO, CqProposalDTO } from '@/types/cq'

export const useCqStore = defineStore('cq', () => {
  const items = ref<CqDTO[]>([])
  const selectedCqId = ref<string>('cq-01')
  const coverage = ref(0)
  const threshold = ref(85)
  const byType = ref<CqListDTO['byType'] | null>(null)
  const lowCoverage = ref<string[]>([])
  const proposals = ref<CqProposalDTO[]>([])
  const loading = ref(false)
  const running = ref(false)
  const error = ref('')

  const selectedCq = computed<CqDTO | null>(
    () => items.value.find((item) => item.id === selectedCqId.value) ?? null,
  )
  const coverageByType = computed(() => byType.value)
  const belowThreshold = computed(() => items.value.filter((item) => item.coverage < threshold.value))

  async function load(): Promise<void> {
    loading.value = true
    try {
      const result = await getCqs()
      items.value = result.items
      coverage.value = result.coverage
      threshold.value = result.threshold
      byType.value = result.byType
      lowCoverage.value = result.lowCoverage
      if (!items.value.some((item) => item.id === selectedCqId.value)) {
        selectedCqId.value = items.value[0]?.id ?? ''
      }
    } catch (err) {
      error.value = err instanceof Error ? err.message : 'CQ 加载失败'
    } finally {
      loading.value = false
    }
  }

  function select(cqId: string): void {
    selectedCqId.value = cqId
  }

  async function runCoverage(cqId: string): Promise<CqDTO> {
    running.value = true
    try {
      const updated = await apiRunCoverage(cqId)
      items.value = items.value.map((item) => (item.id === cqId ? updated : item))
      const total = items.value.reduce((sum, item) => sum + item.coverage, 0)
      coverage.value = Math.round((total / Math.max(items.value.length, 1)) * 10) / 10
      return updated
    } finally {
      running.value = false
    }
  }

  async function adoptSuggestion(cqId: string): Promise<CqDTO> {
    const updated = await apiAdopt(cqId)
    items.value = items.value.map((item) => (item.id === cqId ? updated : item))
    return updated
  }

  async function generate(): Promise<CqProposalDTO[]> {
    const result = await generateCqs()
    proposals.value = result.proposals
    return result.proposals
  }

  return {
    items,
    selectedCqId,
    coverage,
    threshold,
    byType,
    lowCoverage,
    proposals,
    loading,
    running,
    error,
    selectedCq,
    coverageByType,
    belowThreshold,
    load,
    select,
    runCoverage,
    adoptSuggestion,
    generate,
  }
})
