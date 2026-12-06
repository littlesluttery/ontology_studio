<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import OntButton from '@/components/base/OntButton.vue'
import OntTag from '@/components/base/OntTag.vue'
import OntStatCard from '@/components/base/OntStatCard.vue'
import OntEmpty from '@/components/base/OntEmpty.vue'
import OntDrawer from '@/components/base/OntDrawer.vue'
import OntCode from '@/components/base/OntCode.vue'
import ValidationGateCard from '@/components/business/common/ValidationGateCard.vue'
import ValidationResultList from '@/components/business/common/ValidationResultList.vue'
import PublishChecklist from '@/components/business/common/PublishChecklist.vue'
import VersionDiff from '@/components/business/common/VersionDiff.vue'
import { useValidationStore } from '@/stores/validation'
import { useZoneGuard } from '@/composables/useZoneGuard'
import { exportModel, getVersions } from '@/api/ontology'
import type { OntologyVersionDTO } from '@/types/ontology'
import type { ValidationGateDTO, ValidationIssue, ZoneItemDTO } from '@/types/validation'

const route = useRoute()
const router = useRouter()
const validation = useValidationStore()
const { guardPublish } = useZoneGuard()

const spaceId = computed(() => (route.params.ontologyId as string) || 'supply-chain')
const gateDrawer = ref(false)
const activeGate = ref<ValidationGateDTO | null>(null)
const publishing = ref(false)
const diffVersion = ref('working → production')
const versions = ref<OntologyVersionDTO[]>([])
const versionsLoading = ref(false)
const rollingBack = ref('')

const zoneColumns = computed(() => {
  const zones = validation.zones?.zones
  return [
    { key: 'candidate' as const, label: '候选区', hint: 'AI / 抽取产物，未经校验', tone: 'p' as const },
    { key: 'review' as const, label: '评审区', hint: '过三闸，待专家签核', tone: 'o' as const },
    { key: 'production' as const, label: '生产区', hint: '冻结只读，下游依赖', tone: 'g' as const },
  ].map((column) => ({ ...column, items: zones?.[column.key] ?? [] }))
})

const impact = computed(() => validation.diff?.impact ?? null)
const lines = computed(() => validation.diff?.lines ?? [])
const breakingChanges = computed(() => validation.diff?.breakingChanges ?? [])

const gateIssueCount = computed(() => ({
  block: validation.blockingIssues.length,
  warn: validation.warningIssues.length,
}))

function versionTone(status: string): 'g' | 'o' | 'gray' {
  if (status === 'production') return 'g'
  if (status === 'review') return 'o'
  return 'gray'
}

function versionLabel(status: string): string {
  if (status === 'production') return '生产区快照'
  if (status === 'review') return '评审区版本'
  if (status === 'archived') return '已归档'
  return status
}

function scorePercent(score: number): string {
  return `${Math.round((score || 0) * 100)}%`
}

function canRollback(version: OntologyVersionDTO): boolean {
  return version.status === 'production' && version.version !== validation.diff?.fromVersion
}

async function loadVersions(): Promise<void> {
  versionsLoading.value = true
  try {
    const result = await getVersions(spaceId.value)
    versions.value = result.items
  } finally {
    versionsLoading.value = false
  }
}

onMounted(async () => {
  await Promise.all([
    validation.loadLatest(),
    validation.loadChecks(spaceId.value),
    validation.loadZones(spaceId.value),
    validation.loadDiff(spaceId.value),
    loadVersions(),
  ])
})

async function runValidation(): Promise<void> {
  await validation.runValidationFor(spaceId.value)
  ElMessage.success(`三道校验闸已执行：阻断 ${validation.blockingIssues.length} · 警告 ${validation.warningIssues.length}`)
}

function openGate(gate: ValidationGateDTO): void {
  activeGate.value = gate
  gateDrawer.value = true
}

function locate(issue: ValidationIssue): void {
  validation.locate(issue)
  if (issue.target) {
    router.push('/modeling/supply-chain')
  }
}

async function promote(item: ZoneItemDTO): Promise<void> {
  const confirmed = await ElMessageBox.confirm(
    `将「${item.title}」提交评审区？评审区仍需专家签核，不会直接进入生产区。`,
    '提交评审',
    { confirmButtonText: '提交评审', cancelButtonText: '取消', type: 'info' },
  )
    .then(() => true)
    .catch(() => false)
  if (!confirmed) {
    return
  }
  await validation.promote(item.id)
  ElMessage.success('已提交评审区')
}

async function approve(item: ZoneItemDTO): Promise<void> {
  const note = await ElMessageBox.prompt(
    `签核「${item.title}」？签核后该条目随发布写入生产区，签核人与意见写入审计，不可代签。`,
    '专家签核',
    { confirmButtonText: '签核通过', cancelButtonText: '取消', inputPlaceholder: '签核意见（可选）', type: 'warning' },
  )
    .then((result) => result.value)
    .catch(() => null)
  if (note === null) {
    return
  }
  await validation.approve(item.id, note || '')
  ElMessage.success('已签核，条目将在下次发布时写入生产区')
}

async function returnToCandidate(item: ZoneItemDTO): Promise<void> {
  const confirmed = await ElMessageBox.confirm(
    `将「${item.title}」退回候选区？引用对象状态会回退为候选，已签核记录清空。`,
    '退回候选',
    { confirmButtonText: '确认退回', cancelButtonText: '取消', type: 'warning' },
  )
    .then(() => true)
    .catch(() => false)
  if (!confirmed) {
    return
  }
  await validation.returnToCandidate(item.id)
  ElMessage.info('已退回候选区')
}

async function reject(item: ZoneItemDTO): Promise<void> {
  const confirmed = await ElMessageBox.confirm(`忽略候选「${item.title}」？对应候选对象类型会被删除，操作会写入审计。`, '忽略候选', {
    confirmButtonText: '确认忽略',
    cancelButtonText: '取消',
    type: 'warning',
  })
    .then(() => true)
    .catch(() => false)
  if (!confirmed) {
    return
  }
  await validation.reject(item.id)
  ElMessage.info('候选已忽略')
}

async function publish(): Promise<void> {
  const allowed = await guardPublish()
  if (!allowed) {
    return
  }
  publishing.value = true
  try {
    const result = await validation.submitPublish(spaceId.value, '治理委员会')
    ElMessage.success(`已发布 ${result.version}，快照 ${result.snapshotUri}`)
    await Promise.all([validation.loadZones(spaceId.value), validation.loadDiff(spaceId.value), loadVersions()])
  } finally {
    publishing.value = false
  }
}

async function rollbackTo(version: OntologyVersionDTO): Promise<void> {
  const confirmed = await ElMessageBox.confirm(
    `回滚到 ${version.version}？生产区指针将切回该快照，下游应用与 Agent 需重新验证；操作写入审计且不可撤销。`,
    '回滚生产版本',
    { confirmButtonText: '确认回滚', cancelButtonText: '取消', type: 'error' },
  )
    .then(() => true)
    .catch(() => false)
  if (!confirmed) {
    return
  }
  rollingBack.value = version.version
  try {
    await validation.rollback(spaceId.value, version.version)
    await Promise.all([loadVersions(), validation.loadDiff(spaceId.value), validation.loadZones(spaceId.value)])
  } finally {
    rollingBack.value = ''
  }
}

async function exportAs(format: string): Promise<void> {
  try {
    await exportModel(spaceId.value, format as 'ttl' | 'shacl' | 'json')
    ElMessage.success(`模型已导出：${format.toUpperCase()}`)
  } catch {
    // 拦截器已提示错误，避免未处理的 Promise 拒绝
  }
}

function pickDiffLine(): void {
  ElMessage.info('版本差异行不可直接编辑；请在建模工作台修改后重新校验')
}
</script>

<template>
  <div class="fade-in">
    <div class="page-head">
      <div>
        <h1>校验与发布中心</h1>
        <p>语法闸 → 结构闸 → 逻辑闸 串行执行；阻断必须修复，告警不阻断；发布即生成不可变快照</p>
      </div>
      <div class="actions">
        <OntButton icon="refresh" :loading="validation.loading" @click="runValidation">运行三道闸</OntButton>
        <el-dropdown trigger="click" @command="exportAs">
          <OntButton icon="download">导出模型</OntButton>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="ttl">Turtle 模型（.ttl）</el-dropdown-item>
              <el-dropdown-item command="shacl">SHACL 约束（.ttl）</el-dropdown-item>
              <el-dropdown-item command="json">内部 JSON 资产</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <OntButton type="primary" icon="shield" :loading="publishing" :disabled="!validation.canPublish" @click="publish">
          发布到生产区
        </OntButton>
        <OntButton @click="router.push(`/modeling/${spaceId}/cq`)">查看 CQ 回归</OntButton>
      </div>
    </div>

    <div class="stat-grid">
      <OntStatCard label="阻断问题" :value="gateIssueCount.block" delta="必须修复后才可发布" icon="warning" tone="danger" warn />
      <OntStatCard label="告警问题" :value="gateIssueCount.warn" delta="不阻断发布，建议修复" icon="validation" tone="warn" />
      <OntStatCard label="校验耗时" :value="(validation.gates.reduce((sum, gate) => sum + gate.durationMs, 0) / 1000).toFixed(1) + 's'" delta="三闸串行" icon="clock" tone="info" />
      <OntStatCard label="校验时间" :value="validation.verifiedAt || '—'" delta="最近一次持久化结果" icon="sync" tone="primary" />
    </div>

    <div v-if="!validation.canPublish" class="publish-block">
      <b>发布门禁未通过</b>
      <span>{{ validation.publishBlockedReason || '存在阻断问题，请先修复或走审批流' }}</span>
    </div>

    <div class="sec-title" style="margin-top: 18px">三道校验闸</div>
    <div class="gate-grid">
      <ValidationGateCard v-for="gate in validation.gates" :key="gate.id" :gate="gate" @view-detail="openGate" />
      <OntEmpty v-if="!validation.gates.length" description="尚未运行校验，点击右上角「运行三道闸」" class="gate-empty" />
    </div>

    <div class="two-col">
      <section class="panel">
        <div class="panel-head">
          <span>校验问题</span>
          <span class="mono">{{ validation.issues.length }} 项</span>
        </div>
        <div class="panel-body">
          <ValidationResultList :issues="validation.issues" @locate="locate" />
        </div>
      </section>

      <section class="panel">
        <div class="panel-head">
          <span>三区看板</span>
          <div class="head-tags">
            <OntTag v-if="validation.pendingSignOff.length" tone="o" size="small">待签核 {{ validation.pendingSignOff.length }}</OntTag>
            <span class="rule">{{ validation.zones?.rule }}</span>
          </div>
        </div>
        <div class="zones">
          <div v-for="column in zoneColumns" :key="column.key" class="zone-col">
            <div class="zone-head">
              <OntTag :tone="column.tone" size="small">{{ column.label }}</OntTag>
              <span class="count">{{ column.items.length }}</span>
            </div>
            <div class="zone-hint">{{ column.hint }}</div>
            <div class="zone-items">
              <article v-for="item in column.items" :key="item.id" class="zone-item">
                <div class="zi-title">{{ item.title }}</div>
                <div class="zi-meta">
                  <span class="mono">{{ item.kind }}</span>
                  <span v-for="tag in item.meta" :key="tag" class="zi-tag">{{ tag }}</span>
                </div>
                <div v-if="item.zone === 'candidate'" class="zi-actions">
                  <button type="button" class="link" @click="promote(item)">提交评审</button>
                  <button type="button" class="link danger" @click="reject(item)">忽略</button>
                </div>
                <div v-else-if="item.zone === 'review'" class="zi-actions">
                  <span v-if="item.approvedBy" class="zi-signed">✓ 已签核 · {{ item.approvedBy }}</span>
                  <template v-else>
                    <button type="button" class="link" @click="approve(item)">签核通过</button>
                    <button type="button" class="link danger" @click="returnToCandidate(item)">退回</button>
                  </template>
                </div>
                <div v-else-if="item.zone === 'production'" class="zi-lock">冻结只读</div>
              </article>
              <OntEmpty v-if="!column.items.length" compact description="暂无条目" />
            </div>
          </div>
        </div>
      </section>
    </div>

    <div class="two-col lower">
      <section class="panel">
        <div class="panel-head">
          <span>发布门禁 G1–G5</span>
          <span class="mono">CI 写入生产区</span>
        </div>
        <div class="panel-body">
          <PublishChecklist :checks="validation.checks" />
        </div>
      </section>

      <section class="panel">
        <div class="panel-head">
          <span>版本差异</span>
          <span class="mono">{{ diffVersion }}</span>
        </div>
        <div class="panel-body">
          <VersionDiff :diff="lines" @select-line="pickDiffLine" />
          <div v-if="breakingChanges.length" class="breaking">
            <b>破坏性变更 {{ breakingChanges.length }} 项</b>
            <div v-for="change in breakingChanges" :key="change.text" class="bc-row">
              <OntTag tone="r" size="small">{{ change.severity }}</OntTag>
              <span>{{ change.text }}</span>
              <span class="bc-impact">{{ change.impact }}</span>
            </div>
          </div>
        </div>
      </section>
    </div>

    <section class="panel" style="margin-top: 14px">
      <div class="panel-head">
        <span>版本历史与回滚</span>
        <span class="mono">{{ versions.length }} 个快照 · 仅生产区版本可回滚</span>
      </div>
      <div class="panel-body versions">
        <div
          v-for="version in versions"
          :key="version.id"
          class="version-row"
          :class="{ current: version.version === validation.diff?.fromVersion }"
        >
          <div class="v-main">
            <div class="v-head">
              <b class="mono">{{ version.version }}</b>
              <OntTag :tone="versionTone(version.status)" size="small">{{ versionLabel(version.status) }}</OntTag>
              <OntTag v-if="version.version === validation.diff?.fromVersion" tone="g" size="small">当前生产</OntTag>
            </div>
            <div class="v-meta">
              <span>{{ version.publishedBy || '未签核' }}</span>
              <span>{{ version.publishedAt || '—' }}</span>
              <span class="mono uri">{{ version.snapshotUri }}</span>
            </div>
            <div v-if="version.note" class="v-note">{{ version.note }}</div>
            <details v-if="version.breakingChanges.length" class="v-detail">
              <summary>破坏性变更 {{ version.breakingChanges.length }} 项</summary>
              <div v-for="change in version.breakingChanges" :key="change.text" class="v-change">
                <OntTag tone="r" size="small">{{ change.severity }}</OntTag>
                <span>{{ change.text }}</span>
                <span class="v-impact">{{ change.impact }}</span>
              </div>
            </details>
          </div>
          <div class="v-side">
            <span class="v-cq">CQ {{ version.cqRegression.passed }}/{{ version.cqRegression.total }} · {{ scorePercent(version.cqRegression.score) }}</span>
            <OntButton
              size="small"
              :disabled="!canRollback(version)"
              :loading="rollingBack === version.version"
              @click="rollbackTo(version)"
            >
              回滚到此版本
            </OntButton>
          </div>
        </div>
        <OntEmpty v-if="!versions.length" :description="versionsLoading ? '正在加载版本历史…' : '尚无已发布快照，发布后在此回滚'" />
      </div>
    </section>

    <div class="two-col lower">
      <section class="panel">
        <div class="panel-head">
          <span>影响面评估</span>
          <span class="mono">发布前必须可知</span>
        </div>
        <div class="panel-body">
          <div v-if="impact" class="impact">
            <div class="imp"><b>{{ impact.downstreamApps }}</b><span>下游应用</span></div>
            <div class="imp"><b>{{ impact.mcpTools }}</b><span>MCP 工具</span></div>
            <div class="imp"><b>{{ impact.cqRegressions }}</b><span>CQ 回归</span></div>
            <div class="imp"><b>{{ impact.agentRegressions }}</b><span>Agent 回归</span></div>
            <p class="imp-note">{{ impact.message }}</p>
          </div>
          <OntEmpty v-else compact description="尚未加载影响面" />
        </div>
      </section>

      <section class="panel">
        <div class="panel-head">
          <span>语义反模式</span>
          <span class="mono">{{ validation.antiPatterns.length }} 项</span>
        </div>
        <div class="panel-body">
          <div v-for="pattern in validation.antiPatterns" :key="pattern.type + pattern.target" class="anti">
            <OntTag :tone="pattern.severity === 'error' ? 'r' : 'o'" size="small">{{ pattern.label }}</OntTag>
            <span class="anti-target">{{ pattern.target }}</span>
            <span class="anti-detail">{{ pattern.detail }}</span>
          </div>
          <OntEmpty v-if="!validation.antiPatterns.length" compact description="未发现反模式" />
        </div>
      </section>
    </div>

    <OntDrawer v-model="gateDrawer" :title="activeGate ? `${activeGate.name} · 问题明细` : '问题明细'" :width="520">
      <template v-if="activeGate">
        <div class="gate-detail-head">
          <OntTag :tone="activeGate.status === 'pass' ? 'g' : activeGate.status === 'warn' ? 'o' : 'r'" size="small">
            {{ activeGate.status }}
          </OntTag>
          <span class="mono">{{ activeGate.tool }} · {{ (activeGate.durationMs / 1000).toFixed(1) }}s</span>
        </div>
        <ValidationResultList :issues="activeGate.issues" @locate="locate" />
        <div class="sub-label">闸门检查项</div>
        <div v-for="check in activeGate.checks" :key="check.label" class="check-row">
          <span :class="check.ok ? 'ok' : 'bad'">{{ check.ok ? '✓' : '⚠' }}</span>{{ check.label }}
        </div>
        <div v-if="activeGate.lineCount" class="sub-label">Turtle 序列化行数</div>
        <OntCode v-if="activeGate.lineCount" :code="`# ${activeGate.name} 校验 ${activeGate.lineCount} 行 Turtle\n# ${activeGate.tool}`" language="turtle" />
      </template>
    </OntDrawer>
  </div>
</template>

<style scoped>
.stat-grid {
  display: grid;
  gap: 14px;
  grid-template-columns: repeat(4, minmax(0, 1fr));
}
.publish-block {
  margin-top: 14px;
  background: var(--color-warn-bg);
  border: 1px solid #fde68a;
  border-radius: 9px;
  padding: 11px 14px;
  font-size: 11.5px;
  color: #92400e;
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}
.publish-block b {
  flex: 0 0 auto;
}
.gate-grid {
  display: grid;
  gap: 14px;
  grid-template-columns: repeat(3, minmax(0, 1fr));
}
.gate-empty {
  grid-column: 1 / -1;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
}
.two-col {
  display: grid;
  gap: 14px;
  grid-template-columns: 1fr 1.15fr;
  margin-top: 14px;
  align-items: start;
}
.two-col.lower {
  grid-template-columns: 1fr 1fr;
}
.panel {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  min-width: 0;
}
.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 13px 16px;
  border-bottom: 1px solid var(--color-border-2);
  font-size: 12px;
  font-weight: 700;
}
.panel-head .mono,
.rule {
  font-size: 9.5px;
  color: var(--color-text-3);
  font-weight: 400;
}
.panel-body {
  padding: 14px 16px;
}
.zones {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  padding: 12px;
}
.zone-col {
  background: var(--color-surface-2);
  border: 1px solid var(--color-border-2);
  border-radius: 9px;
  padding: 9px;
  min-height: 160px;
}
.zone-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.count {
  font-size: 10px;
  color: var(--color-text-3);
}
.zone-hint {
  margin-top: 5px;
  font-size: 9px;
  color: var(--color-text-3);
  line-height: 1.5;
  min-height: 27px;
}
.zone-items {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 4px;
}
.zone-item {
  background: var(--color-surface);
  border: 1px solid var(--color-border-2);
  border-radius: 7px;
  padding: 7px 8px;
}
.zi-title {
  font-size: 10.5px;
  font-weight: 600;
  line-height: 1.5;
}
.zi-meta {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
  margin-top: 3px;
  font-size: 8.5px;
  color: var(--color-text-3);
}
.zi-tag {
  background: var(--color-bg);
  border-radius: 4px;
  padding: 0 4px;
}
.zi-actions {
  display: flex;
  gap: 8px;
  margin-top: 5px;
}
.link {
  border: none;
  background: transparent;
  color: var(--color-primary);
  font-size: 9.5px;
  cursor: pointer;
  padding: 0;
  font-family: inherit;
}
.link.danger {
  color: var(--color-danger);
}
.zi-lock {
  margin-top: 5px;
  font-size: 9px;
  color: var(--color-success);
}
.zi-signed {
  font-size: 9px;
  color: var(--color-success);
  font-weight: 600;
}
.head-tags {
  display: flex;
  align-items: center;
  gap: 8px;
}
.breaking {
  margin-top: 12px;
  border-top: 1px solid var(--color-border-2);
  padding-top: 10px;
  font-size: 11px;
}
.bc-row {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-top: 6px;
  font-size: 10px;
}
.bc-impact {
  margin-left: auto;
  color: var(--color-text-3);
  font-size: 9px;
}
.impact {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}
.imp {
  background: var(--color-surface-2);
  border: 1px solid var(--color-border-2);
  border-radius: 8px;
  padding: 10px;
  text-align: center;
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.imp b {
  font-size: 18px;
  color: var(--color-primary);
}
.imp span {
  font-size: 9.5px;
  color: var(--color-text-3);
}
.imp-note {
  grid-column: 1 / -1;
  font-size: 10px;
  color: var(--color-text-2);
  line-height: 1.6;
}
.anti {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 5px 0;
  border-bottom: 1px solid var(--color-border-2);
  font-size: 10.5px;
}
.anti:last-child {
  border: none;
}
.anti-target {
  color: var(--color-text);
  font-weight: 600;
}
.anti-detail {
  margin-left: auto;
  color: var(--color-text-3);
  font-size: 9.5px;
  text-align: right;
}
.versions {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 340px;
  overflow-y: auto;
}
.version-row {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  background: var(--color-surface-2);
  border: 1px solid var(--color-border-2);
  border-radius: 8px;
  padding: 9px 12px;
}
.version-row.current {
  background: var(--color-success-bg);
  border-color: #bbf7d0;
}
.v-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.v-head {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  font-size: 11.5px;
}
.v-meta {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 9.5px;
  color: var(--color-text-3);
}
.v-meta .uri {
  font-size: 9px;
}
.v-note {
  font-size: 10px;
  color: var(--color-text-2);
}
.v-detail {
  margin-top: 3px;
  font-size: 9.5px;
  color: var(--color-text-2);
}
.v-detail summary {
  cursor: pointer;
  color: var(--color-text-3);
}
.v-change {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 3px 0;
  border-top: 1px dashed var(--color-border-2);
}
.v-impact {
  margin-left: auto;
  font-size: 9px;
  color: var(--color-text-3);
}
.v-side {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 6px;
  flex: 0 0 auto;
}
.v-cq {
  font-size: 9px;
  color: var(--color-text-3);
  white-space: nowrap;
}
.gate-detail-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}
.gate-detail-head .mono {
  font-size: 10px;
  color: var(--color-text-3);
}
.sub-label {
  font-size: 10px;
  letter-spacing: 0.8px;
  color: var(--color-text-3);
  font-weight: 700;
  text-transform: uppercase;
  margin: 16px 0 7px;
}
.check-row {
  display: flex;
  gap: 7px;
  font-size: 11px;
  padding: 3px 0;
}
.ok {
  color: var(--color-success);
}
.bad {
  color: var(--color-warn);
}
@media (max-width: 1280px) {
  .stat-grid,
  .gate-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .two-col,
  .two-col.lower {
    grid-template-columns: 1fr;
  }
}
@media (max-width: 760px) {
  .stat-grid,
  .gate-grid,
  .zones {
    grid-template-columns: 1fr;
  }
}
</style>
