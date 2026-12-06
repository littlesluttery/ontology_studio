import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { ElMessage } from 'element-plus'
import {
  approveZoneItem,
  getGateChecks,
  getZones,
  promoteZoneItem,
  rejectZoneItem,
  returnZoneItem,
  runValidation,
} from '@/api/validation'
import { getDiff, publishOntology, rollbackOntology } from '@/api/ontology'
import type {
  AntiPatternDTO,
  DiffPayload,
  GateCheckDTO,
  ValidationGateDTO,
  ValidationIssue,
  ZoneBoardDTO,
} from '@/types/validation'

export const useValidationStore = defineStore('validation', () => {
  const gates = ref<ValidationGateDTO[]>([])
  const issues = ref<ValidationIssue[]>([])
  const zones = ref<ZoneBoardDTO | null>(null)
  const diff = ref<DiffPayload | null>(null)
  const checks = ref<GateCheckDTO[]>([])
  const antiPatterns = ref<AntiPatternDTO[]>([])
  const verifiedAt = ref('')
  const loading = ref(false)
  const publishing = ref(false)
  const error = ref('')

  const blockingIssues = computed<ValidationIssue[]>(() => issues.value.filter((item) => item.level === 'block'))
  const warningIssues = computed<ValidationIssue[]>(() => issues.value.filter((item) => item.level === 'warn'))
  const pendingSignOff = computed(() =>
    (zones.value?.zones.review ?? []).filter((item) => !item.approvedBy),
  )
  const canPublish = computed(() => {
    const gatesOk = gates.value.every((gate) => gate.status !== 'block')
    const checksOk = checks.value.every((check) => check.status !== 'block')
    const noDestructive = !(diff.value?.lines ?? []).some((line) => line.kind === 'del')
    const signedOff = pendingSignOff.value.length === 0
    return gatesOk && checksOk && noDestructive && signedOff
  })
  const publishBlockedReason = computed(() => {
    const blockedGate = gates.value.find((gate) => gate.status === 'block')
    if (blockedGate) {
      const first = blockedGate.issues.find((issue) => issue.level === 'block')
      return `${blockedGate.name}未通过${first ? '：' + first.message : ''}`
    }
    const blockedCheck = checks.value.find((check) => check.status === 'block')
    if (blockedCheck) {
      return `${blockedCheck.label}未通过：${blockedCheck.note ?? ''}`
    }
    if ((diff.value?.lines ?? []).some((line) => line.kind === 'del')) {
      return '存在破坏性变更，必须走审批流，不能在前端直接放行'
    }
    if (pendingSignOff.value.length) {
      return `评审区仍有 ${pendingSignOff.value.length} 条未签核条目，请专家签核后再发布`
    }
    return ''
  })

  async function runValidationFor(spaceId = 'supply-chain'): Promise<void> {
    loading.value = true
    try {
      const result = await runValidation(spaceId)
      gates.value = result.gates
      issues.value = result.gates.flatMap((gate) => gate.issues)
      antiPatterns.value = result.antiPatterns
      verifiedAt.value = result.verifiedAt
      await loadChecks(spaceId)
      await loadZones(spaceId)
    } catch (err) {
      error.value = err instanceof Error ? err.message : '校验失败'
    } finally {
      loading.value = false
    }
  }

  async function loadLatest(): Promise<void> {
    loading.value = true
    try {
      const { getLatestValidation } = await import('@/api/validation')
      const result = await getLatestValidation()
      gates.value = result.gates
      issues.value = result.gates.flatMap((gate) => gate.issues)
      antiPatterns.value = result.antiPatterns
      verifiedAt.value = result.verifiedAt
    } finally {
      loading.value = false
    }
  }

  async function loadZones(spaceId = 'supply-chain'): Promise<void> {
    zones.value = await getZones(spaceId)
  }

  async function loadDiff(spaceId = 'supply-chain'): Promise<void> {
    diff.value = await getDiff(spaceId)
  }

  async function loadChecks(spaceId = 'supply-chain'): Promise<void> {
    const result = await getGateChecks(spaceId)
    checks.value = result.items
  }

  async function submitPublish(
    spaceId = 'supply-chain',
    approver = '治理委员会',
  ): Promise<{
    version: string
    versionId: string
    snapshotUri: string
    cqRegression: { total: number; passed: number; score: number }
    publishedAt: string
  }> {
    publishing.value = true
    try {
      const result = await publishOntology(spaceId, { approver })
      ElMessage.success(`已发布 ${result.version} 至生产区`)
      await loadChecks(spaceId)
      await loadZones(spaceId)
      await loadDiff(spaceId)
      return result
    } finally {
      publishing.value = false
    }
  }

  async function rollback(spaceId: string, version: string): Promise<void> {
    await rollbackOntology(spaceId, { version })
    ElMessage.success(`已回滚至 ${version}`)
  }

  async function promote(itemId: string): Promise<void> {
    zones.value = await promoteZoneItem(itemId)
  }

  async function reject(itemId: string): Promise<void> {
    zones.value = await rejectZoneItem(itemId)
  }

  async function approve(itemId: string, note = ''): Promise<void> {
    zones.value = await approveZoneItem(itemId, note)
  }

  async function returnToCandidate(itemId: string, note = ''): Promise<void> {
    zones.value = await returnZoneItem(itemId, note)
  }

  function locate(issue: ValidationIssue): void {
    ElMessage.info(issue.target ? `定位到：${issue.target}` : issue.message)
  }

  return {
    gates,
    issues,
    zones,
    diff,
    checks,
    antiPatterns,
    verifiedAt,
    loading,
    publishing,
    error,
    blockingIssues,
    warningIssues,
    pendingSignOff,
    canPublish,
    publishBlockedReason,
    runValidationFor,
    loadLatest,
    loadZones,
    loadDiff,
    loadChecks,
    submitPublish,
    rollback,
    promote,
    reject,
    approve,
    returnToCandidate,
    locate,
  }
})
