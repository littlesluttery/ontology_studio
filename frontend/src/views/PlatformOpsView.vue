<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import OntButton from '@/components/base/OntButton.vue'
import OntTag from '@/components/base/OntTag.vue'
import OntEmpty from '@/components/base/OntEmpty.vue'
import OntTabs from '@/components/base/OntTabs.vue'
import { listSources } from '@/api/datasource'
import { getEmbeddingStatus, rebuildEmbeddings, type EmbeddingStatusDTO } from '@/api/knowledge'
import { getObjectTypes } from '@/api/ontology'
import {
  approveExecution,
  auditTail,
  cancelJob,
  confirmChannel,
  createBackup,
  createFieldPolicy,
  createGrant,
  deleteFieldPolicy,
  listExecutions,
  listFieldPolicies,
  listGrants,
  requestConfirmation,
  revokeGrant,
  type ExecutionDTO,
  type FieldPolicyDTO,
  type GrantDTO,
  gatewayComplete,
  gatewayConfig,
  gatewayEmbeddings,
  generateSdk,
  getMetrics,
  listBackups,
  listDeliveries,
  listEvents,
  listJobs,
  listSkills,
  listWebhooks,
  probeGateway,
  publishSkill,
  redeliver,
  restoreBackup,
  resumeJob,
  saveGateway,
  schedulerStatus,
  startScheduler,
  stopScheduler,
  submitRefresh,
  upsertWebhook,
  verifyAudit,
  type DeliveryDTO,
  type GatewayConfigDTO,
  type GatewayKind,
  type GatewayModelDTO,
  type GatewayProvider,
  type JobDTO,
  type MetricsDTO,
  type SchedulerDTO,
  type SkillDTO,
  type WebhookDTO,
} from '@/api/platform'
import type { DataSourceDTO } from '@/types/data'
import type { ObjectTypeDTO } from '@/types/ontology'

type GwModelForm = GatewayModelDTO & { apiKey?: string }

const tab = ref('metrics')
const tabs = [
  { name: 'metrics', label: '运行监控' },
  { name: 'jobs', label: '任务与调度' },
  { name: 'events', label: '事件与 Webhook' },
  { name: 'skills', label: 'Skills 与 SDK' },
  { name: 'access', label: '访问控制' },
  { name: 'backup', label: '备份与审计' },
  { name: 'gateway', label: '模型网关' },
]

const metrics = ref<MetricsDTO | null>(null)
const jobs = ref<JobDTO[]>([])
const schedulers = ref<SchedulerDTO | null>(null)
const events = ref<Record<string, unknown>[]>([])
const webhooks = ref<WebhookDTO[]>([])
const deliveries = ref<DeliveryDTO[]>([])
const skills = ref<SkillDTO[]>([])
const backups = ref<{ name: string; sizeBytes: number; createdAt: string }[]>([])
const audit = ref<{ ok: boolean; entries: number; brokenAt: number | null } | null>(null)
const auditRows = ref<Record<string, unknown>[]>([])
const sdkCode = ref('')
const gateway = ref<GatewayConfigDTO | null>(null)
const gatewayAnswer = ref('')
const sources = ref<DataSourceDTO[]>([])
const types = ref<ObjectTypeDTO[]>([])
const grants = ref<GrantDTO[]>([])
const policies = ref<FieldPolicyDTO[]>([])
const pendingRuns = ref<ExecutionDTO[]>([])
const confirmState = ref<{ emailConfigured: boolean; echoMode: boolean } | null>(null)
const confirmEcho = ref('')
const confirmEmail = ref('')

const refreshForm = reactive({ datasourceId: '' })
const hookForm = reactive({ url: '', eventKinds: 'objects.built,model.published' })
const skillForm = reactive({ objectTypeId: '', operations: 'getObject,searchObjects' })
const grantForm = reactive({
  resourceType: 'object-type', resourceId: '', principalType: 'role',
  principalId: 'ontology-viewer', access: 'viewer',
})
const policyForm = reactive({ objectTypeId: '', property: '', label: 'financial', minPermission: 'read:sensitive' })
let defaultsApplied = false
const sdkLang = ref('python')
const gwModels = ref<GwModelForm[]>([])
const gwDefaults = reactive({ chat: '', embedding: '' })
const gwForm = reactive({
  name: '',
  kind: 'chat' as GatewayKind,
  provider: 'local' as GatewayProvider,
  baseUrl: '',
  model: '',
  apiKey: '',
})
const gwPrompt = ref('')
const gwEmbedText = ref('知识库向量自测：合同违约责任如何认定？')
const gwEmbedResult = ref<{ model: string; provider: string; dimensions: number; preview: number[] } | null>(null)
const gwProbing = ref(false)
const gwSource = ref<'local' | 'gateway'>('local')
const gwEmbedStatus = ref<EmbeddingStatusDTO | null>(null)
const gwRebuilding = ref(false)
let gwSynced = false
const gwChatNames = computed(() => gwModels.value.filter((m) => m.kind === 'chat').map((m) => m.name))
const gwEmbeddingNames = computed(() => gwModels.value.filter((m) => m.kind === 'embedding').map((m) => m.name))

function syncGatewayModels(config: GatewayConfigDTO, force = false): void {
  if (gwSynced && !force) {
    return
  }
  gwModels.value = config.models.map((m) => ({ ...m, apiKey: '' }))
  gwDefaults.chat = config.defaultModel || config.chatModels[0] || ''
  gwDefaults.embedding = config.defaultEmbedding || config.embeddingModels[0] || ''
  gwSource.value = config.embeddingSource || 'local'
  gwSynced = true
}

function addGatewayModel(): void {
  const name = gwForm.name.trim()
  if (!name) {
    ElMessage.warning('模型名称必填（如 chat-local / embed-api）')
    return
  }
  if (gwModels.value.some((m) => m.name === name)) {
    ElMessage.warning(`模型名称「${name}」已存在`)
    return
  }
  if (!gwForm.baseUrl.trim()) {
    ElMessage.warning('模型地址必填')
    return
  }
  if (!gwForm.model.trim()) {
    ElMessage.warning('模型名必填（如 qwen2.5 / text-embedding-3-small）')
    return
  }
  gwModels.value = [...gwModels.value, {
    name,
    kind: gwForm.kind,
    provider: gwForm.provider,
    baseUrl: gwForm.baseUrl.trim().replace(/\/+$/, ''),
    model: gwForm.model.trim(),
    apiKeyConfigured: false,
    timeoutSeconds: 30,
    fallback: false,
    apiKey: gwForm.apiKey.trim(),
  }]
  if (gwForm.kind === 'chat' && !gwDefaults.chat) {
    gwDefaults.chat = name
  }
  if (gwForm.kind === 'embedding' && !gwDefaults.embedding) {
    gwDefaults.embedding = name
  }
  gwForm.name = ''
  gwForm.model = ''
  gwForm.apiKey = ''
}

function removeGatewayModel(name: string): void {
  gwModels.value = gwModels.value.filter((m) => m.name !== name)
  if (gwDefaults.chat === name) {
    gwDefaults.chat = gwModels.value.find((m) => m.kind === 'chat')?.name ?? ''
  }
  if (gwDefaults.embedding === name) {
    gwDefaults.embedding = gwModels.value.find((m) => m.kind === 'embedding')?.name ?? ''
  }
}

function cell(value: unknown): string {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function kb(size: number): string {
  return `${(size / 1024).toFixed(1)} KB`
}

async function loadAll(): Promise<void> {
  const [metricRes, jobRes, schedRes, eventRes, hookRes, deliveryRes, skillRes, backupRes,
    auditRes, tailRes, gwRes, sourceRes, typeRes, grantRes, policyRes, runRes, channelRes] = await Promise.all([
    getMetrics(), listJobs(undefined, 30), schedulerStatus(), listEvents(undefined, 50),
    listWebhooks(), listDeliveries(), listSkills(), listBackups(), verifyAudit(), auditTail(20),
    gatewayConfig(), listSources(), getObjectTypes(), listGrants(), listFieldPolicies(),
    listExecutions('pending'), confirmChannel(),
  ])
  metrics.value = metricRes
  jobs.value = jobRes.items
  schedulers.value = schedRes
  events.value = eventRes.items
  webhooks.value = hookRes.items
  deliveries.value = deliveryRes.items
  skills.value = skillRes.items
  backups.value = backupRes.items
  audit.value = auditRes
  auditRows.value = tailRes.items
  gateway.value = gwRes
  syncGatewayModels(gwRes)
  sources.value = sourceRes.items
  types.value = typeRes.items
  grants.value = grantRes.items
  policies.value = policyRes.items
  pendingRuns.value = runRes.items
  confirmState.value = channelRes
  if (!defaultsApplied && types.value.length) {
    if (!refreshForm.datasourceId && sources.value.length) refreshForm.datasourceId = sources.value[0].id
    if (!skillForm.objectTypeId) skillForm.objectTypeId = types.value[0].id
    if (!policyForm.objectTypeId) policyForm.objectTypeId = types.value[0].id
    if (!grantForm.resourceId) grantForm.resourceId = types.value[0].id
    defaultsApplied = true
  }
  try {
    gwEmbedStatus.value = await getEmbeddingStatus()
  } catch {
    gwEmbedStatus.value = null
  }
}

async function refresh(): Promise<void> {
  if (!refreshForm.datasourceId) {
    ElMessage.warning('请选择数据源')
    return
  }
  const result = await submitRefresh(refreshForm.datasourceId)
  ElMessage.success(`刷新任务 ${cell(result.jobId)}：${cell(result.status)}`)
  await loadAll()
}

async function cancel(job: JobDTO): Promise<void> {
  await cancelJob(job.id)
  ElMessage.success('任务已取消')
  await loadAll()
}

async function resume(job: JobDTO): Promise<void> {
  await resumeJob(job.id)
  ElMessage.success('已从检查点续跑')
  await loadAll()
}

async function toggleScheduler(run: boolean): Promise<void> {
  if (run) {
    await startScheduler()
  } else {
    await stopScheduler()
  }
  ElMessage.success(run ? '调度器已启动' : '调度器已停止')
  await loadAll()
}

function rec(record: unknown, key: string): unknown {
  if (!record || typeof record !== 'object') return undefined
  return (record as Record<string, unknown>)[key]
}

async function saveHook(): Promise<void> {
  if (!hookForm.url) {
    ElMessage.warning('Webhook 地址必填')
    return
  }
  const result = await upsertWebhook({
    url: hookForm.url,
    eventKinds: hookForm.eventKinds.split(/[,，\s]+/).filter(Boolean),
  })
  ElMessage.success(result.secret ? `已保存，签名密钥：${result.secret}` : 'Webhook 已保存')
  hookForm.url = ''
  await loadAll()
}

async function resend(item: DeliveryDTO): Promise<void> {
  await redeliver(item.id)
  ElMessage.success('已重新投递')
  await loadAll()
}

async function saveSkill(): Promise<void> {
  if (!skillForm.objectTypeId) {
    ElMessage.warning('请选择对象类型')
    return
  }
  await publishSkill({
    objectTypeId: skillForm.objectTypeId,
    operations: skillForm.operations.split(/[,，\s]+/).filter(Boolean),
  })
  ElMessage.success('Skill 已发布')
  await loadAll()
}

async function loadSdk(): Promise<void> {
  const result = await generateSdk(sdkLang.value)
  sdkCode.value = Object.values(result.files)[0] || ''
  ElMessage.success(`已生成 ${result.language} SDK（${result.objectTypes} 个对象类型）`)
}

async function backupNow(): Promise<void> {
  const result = await createBackup()
  ElMessage.success(`备份 ${result.name}（${kb(result.sizeBytes)}）`)
  await loadAll()
}

async function restore(name: string): Promise<void> {
  const result = await restoreBackup(name)
  ElMessage.success(`已恢复 ${name}，实例数 ${cell((result.counts as Record<string, number>).object_instance)}`)
  await loadAll()
}

async function checkAudit(): Promise<void> {
  audit.value = await verifyAudit()
  ElMessage[audit.value.ok ? 'success' : 'error'](audit.value.ok ? '审计链完整' : '审计链断链')
}

async function saveGatewayConfig(): Promise<void> {
  if (!gwModels.value.length) {
    ElMessage.warning('请先登记至少一个大模型（chat）或向量模型（embedding）')
    return
  }
  if (gwChatNames.value.length && !gwDefaults.chat) {
    ElMessage.warning('请选择默认大模型')
    return
  }
  if (gwEmbeddingNames.value.length && !gwDefaults.embedding) {
    ElMessage.warning('请选择默认向量模型')
    return
  }
  if (gwSource.value === 'gateway' && !gwEmbeddingNames.value.length) {
    ElMessage.warning('选择网关 embedding 前，请先登记 embedding 模型')
    return
  }
  const saved = await saveGateway({
    enabled: true,
    defaultModel: gwDefaults.chat || null,
    defaultEmbedding: gwDefaults.embedding || null,
    embeddingSource: gwSource.value,
    models: gwModels.value.map((model) => ({
      name: model.name,
      kind: model.kind,
      provider: model.provider,
      baseUrl: model.baseUrl,
      model: model.model,
      timeoutSeconds: model.timeoutSeconds,
      fallback: model.fallback,
      ...(model.apiKey ? { apiKey: model.apiKey } : {}),
    })),
  })
  gateway.value = saved
  syncGatewayModels(saved, true)
  ElMessage.success('模型网关配置已保存')
  try {
    gwEmbedStatus.value = await getEmbeddingStatus()
  } catch {
    gwEmbedStatus.value = null
  }
}

async function probe(): Promise<void> {
  gwProbing.value = true
  try {
    const result = await probeGateway()
    const connected = result.items.filter((item) => item.status === 'connected')
    const detail = result.items
      .map((item) => `${item.name}(${item.kind}${item.dimensions ? `/${item.dimensions}维` : ''})=${item.status}`)
      .join('，')
    ElMessage[connected.length ? 'success' : 'warning'](`探测结果：${detail || result.status}`)
  } finally {
    gwProbing.value = false
  }
}

async function ask(): Promise<void> {
  if (!gwPrompt.value) return
  const result = await gatewayComplete(gwPrompt.value)
  gatewayAnswer.value = result.text
}

async function testEmbedding(): Promise<void> {
  if (!gwEmbedText.value.trim()) {
    ElMessage.warning('请输入要向量化的测试文本')
    return
  }
  if (!gwEmbeddingNames.value.length) {
    ElMessage.warning('尚未登记 embedding 模型，请先添加并保存')
    return
  }
  const result = await gatewayEmbeddings(gwEmbedText.value.trim(), gwDefaults.embedding || undefined)
  gwEmbedResult.value = {
    model: result.model,
    provider: result.provider,
    dimensions: result.dimensions,
    preview: result.vectors[0]?.slice(0, 8) ?? [],
  }
  ElMessage.success(`embedding 调用成功：${result.model}，${result.dimensions} 维`)
}

async function rebuildVectors(): Promise<void> {
  const status = gwEmbedStatus.value
  const label = gwSource.value === 'gateway' ? `网关 embedding（${gwDefaults.embedding || '默认模型'}）` : '本地确定性向量'
  try {
    await ElMessageBox.confirm(
      `将把 ${status?.totalRefs ?? 0} 条来源片段按「${label}」重新向量化，期间问答结果可能暂时不一致。`,
      '重建知识库向量',
      { type: 'warning', confirmButtonText: '开始重建', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  gwRebuilding.value = true
  try {
    const result = await rebuildEmbeddings()
    ElMessage.success(`已重建 ${result.updated} 条片段（${result.source} / ${result.dimensions} 维）`)
    try {
      gwEmbedStatus.value = await getEmbeddingStatus()
    } catch {
      gwEmbedStatus.value = null
    }
  } finally {
    gwRebuilding.value = false
  }
}

async function saveGrant(): Promise<void> {
  if (!grantForm.resourceId) {
    ElMessage.warning('请填写资源 ID')
    return
  }
  await createGrant({ ...grantForm })
  ElMessage.success('资源授权已保存')
  await loadAll()
}

async function removeGrant(item: GrantDTO): Promise<void> {
  await revokeGrant(item.id)
  ElMessage.success('授权已撤销')
  await loadAll()
}

async function savePolicy(): Promise<void> {
  if (!policyForm.property || !policyForm.label) {
    ElMessage.warning('属性与标签必填')
    return
  }
  await createFieldPolicy({ ...policyForm })
  ElMessage.success('字段策略已保存')
  policyForm.property = ''
  await loadAll()
}

async function removePolicy(item: FieldPolicyDTO): Promise<void> {
  await deleteFieldPolicy(item.id)
  ElMessage.success('字段策略已删除')
  await loadAll()
}

async function approveRun(item: ExecutionDTO): Promise<void> {
  await approveExecution(item.operationId, '运维中心审批')
  ElMessage.success('行动已审批')
  await loadAll()
}

async function askConfirm(item: ExecutionDTO): Promise<void> {
  const result = await requestConfirmation(item.operationId, confirmEmail.value)
  confirmEcho.value = result.token ? `确认令牌：${result.token}` : `确认邮件已发送（${result.expiresAt} 过期）`
  ElMessage.success(result.echo ? '离线模式：令牌已回显' : '确认邮件已发送')
  await loadAll()
}

onMounted(loadAll)
</script>

<template>
  <div class="ops-page">
    <header class="page-head">
      <div>
        <h1>平台运维中心</h1>
        <p>运行指标、长任务与调度、事件与 Webhook 投递、Skills/SDK、访问控制与行动审批、备份恢复、独立审计、模型网关</p>
      </div>
      <OntButton size="small" icon="refresh" @click="loadAll">刷新</OntButton>
    </header>

    <OntTabs v-model="tab" :items="tabs">
      <template #metrics>
        <div v-if="metrics" class="stat-grid">
          <div class="stat"><span>平均时延</span><b>{{ metrics.derived.avgLatencyMs }} ms</b></div>
          <div class="stat"><span>5xx 错误率</span><b>{{ metrics.derived.errorRate }}%</b></div>
          <div class="stat"><span>对象实例</span><b>{{ metrics.derived.instances }}</b></div>
          <div class="stat"><span>事实记录</span><b>{{ metrics.derived.facts }}</b></div>
          <div class="stat"><span>运行中任务</span><b>{{ metrics.derived.jobsRunning }}</b></div>
          <div class="stat"><span>未决冲突</span><b>{{ metrics.derived.conflictsOpen }}</b></div>
          <div class="stat"><span>对象类型 / 链接</span><b>{{ metrics.derived.objectTypes }} / {{ metrics.derived.links }}</b></div>
          <div class="stat"><span>MCP 健康</span><b>{{ metrics.derived.mcpHealthy }} / {{ metrics.derived.mcpServices }}</b></div>
          <div class="stat"><span>CQ 平均覆盖度</span><b>{{ metrics.derived.cqCoverageAvg }}%</b></div>
          <div class="stat"><span>覆盖缺口 CQ</span><b>{{ metrics.derived.cqGapCount }}</b></div>
        </div>
        <section class="panel">
          <div class="panel-head"><span>进程内计数器（Prometheus 文本可抓取）</span>
            <a class="link mono" href="/api/v1/metrics/prometheus" target="_blank" rel="noreferrer">/metrics/prometheus</a>
          </div>
          <div class="counter-grid">
            <div v-for="(value, key) in metrics?.counters || {}" :key="key" class="counter">
              <span class="mono">{{ key }}</span><b>{{ value }}</b>
            </div>
          </div>
          <p class="note">{{ metrics?.note }}</p>
        </section>
      </template>

      <template #jobs>
        <section class="panel">
          <div class="panel-head">
            <span>调度器（增量刷新）</span>
            <div class="inline">
              <OntTag size="small" :tone="schedulers?.running ? 'g' : 'gray'">
                {{ schedulers?.running ? '运行中' : '已停止' }}
              </OntTag>
              <OntButton size="small" :disabled="schedulers?.running" @click="toggleScheduler(true)">启动</OntButton>
              <OntButton size="small" :disabled="!schedulers?.running" @click="toggleScheduler(false)">停止</OntButton>
            </div>
          </div>
          <table v-if="schedulers?.items.length" class="tbl">
            <thead><tr><th>数据源</th><th>间隔（分钟）</th><th>上次</th><th>下次</th></tr></thead>
            <tbody>
              <tr v-for="item in schedulers.items" :key="item.datasourceId">
                <td>{{ item.name }}<span class="mono sub">{{ item.datasourceId }}</span></td>
                <td>{{ item.intervalMinutes }}</td>
                <td class="mono">{{ item.lastRunAt || '—' }}</td>
                <td class="mono">{{ item.nextRunAt || '待首次执行' }}</td>
              </tr>
            </tbody>
          </table>
          <OntEmpty v-else compact description="没有数据源声明 config.schedule.intervalMinutes" />
          <div class="form-row">
            <select v-model="refreshForm.datasourceId" class="input">
              <option v-for="source in sources" :key="source.id" :value="source.id">{{ source.name }}</option>
            </select>
            <OntButton size="small" type="primary" @click="refresh">提交增量刷新</OntButton>
          </div>
        </section>

        <section class="panel">
          <div class="panel-head"><span>任务列表</span><span class="mono">{{ jobs.length }}</span></div>
          <table v-if="jobs.length" class="tbl">
            <thead><tr><th>任务</th><th>类型</th><th>状态</th><th>进度</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="job in jobs" :key="job.id">
                <td class="mono">{{ job.id }}<span class="mono sub">{{ job.stage || job.createdAt || '' }}</span></td>
                <td>{{ job.kind }}</td>
                <td><OntTag size="small" :tone="job.status === 'success' ? 'g' : job.status === 'failed' ? 'r' : 'o'">{{ job.status }}</OntTag></td>
                <td>{{ Math.round((job.progress || 0) * 100) }}%</td>
                <td class="inline">
                  <OntButton size="small" plain @click="resume(job)">续跑</OntButton>
                  <OntButton size="small" type="danger" plain @click="cancel(job)">取消</OntButton>
                </td>
              </tr>
            </tbody>
          </table>
          <OntEmpty v-else compact description="暂无任务" />
        </section>
      </template>

      <template #events>
        <section class="panel">
          <div class="panel-head"><span>Webhook 订阅（HMAC-SHA256 签名）</span><span class="mono">{{ webhooks.length }}</span></div>
          <div class="form-row">
            <input v-model="hookForm.url" class="input wide" placeholder="https://内网地址/hook" />
            <input v-model="hookForm.eventKinds" class="input wide" placeholder="事件类型，逗号分隔（留空=全部）" />
            <OntButton size="small" type="primary" @click="saveHook">保存</OntButton>
          </div>
          <table v-if="webhooks.length" class="tbl">
            <thead><tr><th>地址</th><th>事件</th><th>密钥</th><th>状态</th></tr></thead>
            <tbody>
              <tr v-for="hook in webhooks" :key="hook.id">
                <td class="mono">{{ hook.url }}</td>
                <td class="mono">{{ hook.eventKinds.join(', ') || '全部' }}</td>
                <td><OntTag size="small" :tone="hook.secretConfigured ? 'g' : 'r'">{{ hook.secretConfigured ? '已配置' : '缺失' }}</OntTag></td>
                <td>{{ hook.active ? '启用' : '停用' }}</td>
              </tr>
            </tbody>
          </table>
          <OntEmpty v-else compact description="尚无 Webhook" />
        </section>

        <section class="panel">
          <div class="panel-head"><span>投递记录（失败自动重试，最终进入死信）</span><span class="mono">{{ deliveries.length }}</span></div>
          <table v-if="deliveries.length" class="tbl">
            <thead><tr><th>事件</th><th>地址</th><th>状态</th><th>尝试</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="item in deliveries" :key="item.id">
                <td class="mono">{{ item.kind }}<span class="mono sub">{{ item.createdAt }}</span></td>
                <td class="mono">{{ item.url }}</td>
                <td><OntTag size="small" :tone="item.status === 'delivered' ? 'g' : item.status === 'dead' ? 'r' : 'o'">{{ item.status }}</OntTag>
                  <span v-if="item.error" class="mono sub">{{ item.error }}</span></td>
                <td>{{ item.attempts }}</td>
                <td><OntButton size="small" plain @click="resend(item)">重投</OntButton></td>
              </tr>
            </tbody>
          </table>
          <OntEmpty v-else compact description="尚无投递记录" />
        </section>

        <section class="panel">
          <div class="panel-head"><span>领域事件</span><span class="mono">{{ events.length }}</span></div>
          <table v-if="events.length" class="tbl">
            <thead><tr><th>类型</th><th>对象</th><th>载荷</th><th>时间</th></tr></thead>
            <tbody>
              <tr v-for="(event, index) in events" :key="index">
                <td>{{ cell(event.kind) }}</td>
                <td class="mono">{{ cell(event.target) }}</td>
                <td class="mono">{{ cell(event.payload).slice(0, 80) }}</td>
                <td class="mono">{{ cell(event.createdAt) }}</td>
              </tr>
            </tbody>
          </table>
          <OntEmpty v-else compact description="尚无事件" />
        </section>
      </template>

      <template #skills>
        <section class="panel">
          <div class="panel-head"><span>本体发布为 Skills</span><span class="mono">{{ skills.length }}</span></div>
          <div class="form-row">
            <select v-model="skillForm.objectTypeId" class="input">
              <option v-for="type in types" :key="type.id" :value="type.id">{{ type.displayName || type.label }}</option>
            </select>
            <input v-model="skillForm.operations" class="input wide" placeholder="getObject,searchObjects,aggregate" />
            <OntButton size="small" type="primary" @click="saveSkill">发布 Skill</OntButton>
          </div>
          <table v-if="skills.length" class="tbl">
            <thead><tr><th>Skill</th><th>对象类型</th><th>操作</th><th>状态</th></tr></thead>
            <tbody>
              <tr v-for="skill in skills" :key="skill.id">
                <td><b>{{ skill.displayName }}</b><span class="mono sub">{{ skill.apiName }}</span></td>
                <td class="mono">{{ skill.objectTypeId }}</td>
                <td class="mono">{{ skill.operations.join(', ') }}</td>
                <td><OntTag size="small" tone="g">{{ skill.status }}</OntTag></td>
              </tr>
            </tbody>
          </table>
          <OntEmpty v-else compact description="尚未发布 Skill" />
        </section>

        <section class="panel">
          <div class="panel-head">
            <span>SDK 生成（类型来自当前模型）</span>
            <div class="inline">
              <select v-model="sdkLang" class="input short">
                <option value="python">python</option>
                <option value="typescript">typescript</option>
                <option value="java">java</option>
              </select>
              <OntButton size="small" type="primary" @click="loadSdk">生成</OntButton>
            </div>
          </div>
          <pre v-if="sdkCode" class="code">{{ sdkCode }}</pre>
          <OntEmpty v-else compact description="选择语言后生成 SDK 源码" />
        </section>
      </template>

      <template #access>
        <section class="panel">
          <div class="panel-head"><span>资源授权（资源 × 主体 × 访问级别）</span><span class="mono">{{ grants.length }}</span></div>
          <div class="form-row">
            <select v-model="grantForm.resourceType" class="input short">
              <option value="object-type">对象类型</option>
              <option value="link-type">关系类型</option>
              <option value="interface">接口</option>
              <option value="function">函数</option>
              <option value="action">Action</option>
            </select>
            <select v-if="grantForm.resourceType === 'object-type'" v-model="grantForm.resourceId" class="input">
              <option v-for="type in types" :key="type.id" :value="type.id">{{ type.displayName || type.label }}</option>
            </select>
            <input v-else v-model="grantForm.resourceId" class="input" placeholder="资源 ID" />
            <select v-model="grantForm.principalType" class="input short">
              <option value="role">角色</option>
              <option value="user">用户</option>
            </select>
            <input v-model="grantForm.principalId" class="input" placeholder="主体 ID（如 ontology-viewer）" />
            <select v-model="grantForm.access" class="input short">
              <option value="viewer">viewer</option>
              <option value="editor">editor</option>
              <option value="owner">owner</option>
            </select>
            <OntButton size="small" type="primary" @click="saveGrant">授权</OntButton>
          </div>
          <table v-if="grants.length" class="tbl">
            <thead><tr><th>资源</th><th>主体</th><th>级别</th><th>授予人</th><th>时间</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="item in grants" :key="item.id">
                <td class="mono">{{ item.resourceType }}:{{ item.resourceId }}</td>
                <td class="mono">{{ item.principalType }}={{ item.principalId }}</td>
                <td><OntTag size="small" :tone="item.access === 'owner' ? 'g' : item.access === 'editor' ? 'o' : 'gray'">{{ item.access }}</OntTag></td>
                <td>{{ item.grantedBy }}</td>
                <td class="mono">{{ item.createdAt }}</td>
                <td><OntButton size="small" type="danger" plain @click="removeGrant(item)">撤销</OntButton></td>
              </tr>
            </tbody>
          </table>
          <OntEmpty v-else compact description="尚无资源授权" />
          <p class="note">同一资源 + 主体重复授权会覆盖访问级别，授权与撤销均写入独立审计链。</p>
        </section>

        <section class="panel">
          <div class="panel-head"><span>字段级策略（敏感标签 + 最低权限）</span><span class="mono">{{ policies.length }}</span></div>
          <div class="form-row">
            <select v-model="policyForm.objectTypeId" class="input">
              <option value="">全局（所有类型）</option>
              <option v-for="type in types" :key="type.id" :value="type.id">{{ type.displayName || type.label }}</option>
            </select>
            <input v-model="policyForm.property" class="input" placeholder="属性 apiName（* 表示全部字段）" />
            <input v-model="policyForm.label" class="input short" placeholder="标签，如 financial" />
            <select v-model="policyForm.minPermission" class="input">
              <option value="">不限权限</option>
              <option value="read:sensitive">read:sensitive</option>
              <option value="manage:access">manage:access</option>
              <option value="execute:action">execute:action</option>
              <option value="approve:publish">approve:publish</option>
            </select>
            <OntButton size="small" type="primary" @click="savePolicy">保存策略</OntButton>
          </div>
          <table v-if="policies.length" class="tbl">
            <thead><tr><th>对象类型</th><th>属性</th><th>标签</th><th>最低权限</th><th>备注</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="item in policies" :key="item.id">
                <td class="mono">{{ item.objectTypeId || '全局' }}</td>
                <td class="mono">{{ item.property }}</td>
                <td><OntTag size="small" tone="o">{{ item.label }}</OntTag></td>
                <td class="mono">{{ item.minPermission || '—' }}</td>
                <td class="mono">{{ item.note || item.attrKey || '—' }}</td>
                <td><OntButton size="small" type="danger" plain @click="removePolicy(item)">删除</OntButton></td>
              </tr>
            </tbody>
          </table>
          <OntEmpty v-else compact description="尚无字段策略；未命中策略时按 isSensitive + read:sensitive 规则生效" />
        </section>

        <section class="panel">
          <div class="panel-head">
            <span>行动审批与二次确认</span>
            <div class="inline">
              <OntTag size="small" :tone="confirmState?.emailConfigured ? 'g' : 'gray'">
                {{ confirmState?.emailConfigured ? '邮件通道已配置' : '邮件通道未配置' }}
              </OntTag>
              <OntTag size="small" :tone="confirmState?.echoMode ? 'o' : 'gray'">
                {{ confirmState?.echoMode ? 'Echo 回显模式' : '正常投递' }}
              </OntTag>
            </div>
          </div>
          <div class="form-row">
            <input v-model="confirmEmail" class="input wide" placeholder="确认邮件接收人（echo 模式可留空）" />
          </div>
          <table v-if="pendingRuns.length" class="tbl">
            <thead><tr><th>行动</th><th>operationId</th><th>状态</th><th>发起时间</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="item in pendingRuns" :key="item.id">
                <td>{{ item.actionName }}</td>
                <td class="mono">{{ item.operationId }}</td>
                <td><OntTag size="small" tone="o">{{ item.statusLabel || item.status }}</OntTag></td>
                <td class="mono">{{ item.createdAt }}</td>
                <td class="inline">
                  <OntButton size="small" type="primary" plain @click="approveRun(item)">审批通过</OntButton>
                  <OntButton size="small" plain @click="askConfirm(item)">请求确认</OntButton>
                </td>
              </tr>
            </tbody>
          </table>
          <OntEmpty v-else compact description="没有待审批的行动执行" />
          <p v-if="confirmEcho" class="note mono">{{ confirmEcho }}</p>
          <p class="note">未配置 SMTP 时请求确认会返回 409；echo 模式仅用于离线联调，令牌直接回显，审批通过需 execute:action 或 approve:publish 权限。</p>
        </section>
      </template>

      <template #backup>
        <section class="panel">
          <div class="panel-head"><span>数据库备份（VACUUM INTO 一致性快照）</span>
            <OntButton size="small" type="primary" @click="backupNow">立即备份</OntButton>
          </div>
          <table v-if="backups.length" class="tbl">
            <thead><tr><th>文件</th><th>大小</th><th>时间</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="item in backups" :key="item.name">
                <td class="mono">{{ item.name }}</td>
                <td>{{ kb(item.sizeBytes) }}</td>
                <td class="mono">{{ item.createdAt }}</td>
                <td><OntButton size="small" type="danger" plain @click="restore(item.name)">恢复</OntButton></td>
              </tr>
            </tbody>
          </table>
          <OntEmpty v-else compact description="尚无备份" />
          <p class="note">恢复前会自动生成 pre-restore 快照；恢复需要 approve:publish 权限。</p>
        </section>

        <section class="panel">
          <div class="panel-head">
            <span>独立审计链</span>
            <div class="inline">
              <OntTag size="small" :tone="audit?.ok ? 'g' : 'r'">
                {{ audit ? (audit.ok ? '链完整' : `断链于第 ${audit.brokenAt} 条`) : '未校验' }}
              </OntTag>
              <span class="mono">共 {{ audit?.entries || 0 }} 条</span>
              <OntButton size="small" @click="checkAudit">重新校验</OntButton>
            </div>
          </div>
          <table v-if="auditRows.length" class="tbl">
            <thead><tr><th>序号</th><th>操作</th><th>目标</th><th>时间</th></tr></thead>
            <tbody>
              <tr v-for="row in auditRows" :key="String(row.seq)">
                <td class="mono">{{ row.seq }}</td>
                <td>{{ cell(rec(row.record, 'action')) }}</td>
                <td class="mono">{{ cell(rec(row.record, 'target')) }}</td>
                <td class="mono">{{ cell(row.at) }}</td>
              </tr>
            </tbody>
          </table>
          <OntEmpty v-else compact description="审计日志尚无记录" />
        </section>
      </template>

      <template #gateway>
        <section class="panel">
          <div class="panel-head">
            <span>模型网关（OpenAI 兼容：大模型 chat + 向量 embedding）</span>
            <div class="inline">
              <OntTag size="small" :tone="gateway?.enabled ? 'g' : 'gray'">{{ gateway?.enabled ? '已启用' : '未启用' }}</OntTag>
              <OntTag size="small" tone="b">chat {{ gateway?.counts?.chat ?? 0 }}</OntTag>
              <OntTag size="small" tone="teal">embedding {{ gateway?.counts?.embedding ?? 0 }}</OntTag>
              <OntButton size="small" :loading="gwProbing" @click="probe">连接探测</OntButton>
            </div>
          </div>
          <div class="form-row">
            <input v-model="gwForm.name" class="input short" placeholder="名称（如 chat-local）" />
            <select v-model="gwForm.kind" class="input short">
              <option value="chat">大模型 chat</option>
              <option value="embedding">向量 embedding</option>
            </select>
            <select v-model="gwForm.provider" class="input short">
              <option value="local">本地部署</option>
              <option value="api">现有大模型 API</option>
            </select>
            <input
              v-model="gwForm.baseUrl"
              class="input wide"
              :placeholder="gwForm.provider === 'local' ? 'http://127.0.0.1:11434/v1' : 'https://api.deepseek.com/v1'"
            />
            <input v-model="gwForm.model" class="input" placeholder="模型名（qwen2.5 / text-embedding-3-small）" />
            <input v-model="gwForm.apiKey" class="input" placeholder="API Key（本地可空）" />
            <OntButton size="small" @click="addGatewayModel">加入清单</OntButton>
          </div>
          <p class="form-hint">
            chat 与 embedding、本地部署与现有 API 均按 OpenAI 兼容协议对接：chat 调 /chat/completions，embedding 调 /embeddings；
            API Key 留空表示沿用已保存密钥。
          </p>
          <table v-if="gwModels.length" class="tbl">
            <thead>
              <tr><th>名称</th><th>类型</th><th>部署</th><th>地址</th><th>模型</th><th>密钥</th><th>操作</th></tr>
            </thead>
            <tbody>
              <tr v-for="model in gwModels" :key="model.name">
                <td>{{ model.name }}</td>
                <td>
                  <OntTag size="small" :tone="model.kind === 'chat' ? 'b' : 'teal'">
                    {{ model.kind === 'chat' ? '大模型' : 'embedding' }}
                  </OntTag>
                </td>
                <td>
                  <OntTag size="small" :tone="model.provider === 'local' ? 'g' : 'o'">
                    {{ model.provider === 'local' ? '本地' : 'API' }}
                  </OntTag>
                </td>
                <td class="mono">{{ model.baseUrl }}</td>
                <td class="mono">{{ model.model }}</td>
                <td>
                  <OntTag size="small" :tone="model.apiKey || model.apiKeyConfigured ? 'g' : 'gray'">
                    {{ model.apiKey ? '待更新' : model.apiKeyConfigured ? '已配置' : '无' }}
                  </OntTag>
                </td>
                <td><span class="link danger" @click="removeGatewayModel(model.name)">移除</span></td>
              </tr>
            </tbody>
          </table>
          <OntEmpty v-else compact description="尚未登记模型；chat 与 embedding 均支持本地服务与现有大模型 API" />
          <div v-if="gwModels.length" class="form-row">
            <label class="inline">默认大模型
              <select v-model="gwDefaults.chat" class="input short">
                <option value="">未选择</option>
                <option v-for="name in gwChatNames" :key="name" :value="name">{{ name }}</option>
              </select>
            </label>
            <label class="inline">默认向量模型
              <select v-model="gwDefaults.embedding" class="input short">
                <option value="">未选择</option>
                <option v-for="name in gwEmbeddingNames" :key="name" :value="name">{{ name }}</option>
              </select>
            </label>
            <label class="inline">知识库向量来源
              <select v-model="gwSource" class="input">
                <option value="local">本地确定性向量（256 维）</option>
                <option value="gateway" :disabled="!gwEmbeddingNames.length">网关 embedding 模型</option>
              </select>
            </label>
            <OntButton size="small" type="primary" @click="saveGatewayConfig">保存配置</OntButton>
          </div>
          <div class="form-row">
            <span class="mono">
              向量状态：{{ gwEmbedStatus?.source ?? gwSource }} / {{ gwEmbedStatus?.model ?? '—' }} · 片段 {{ gwEmbedStatus?.totalRefs ?? 0 }} 条
            </span>
            <OntTag size="small" :tone="gwEmbedStatus?.needsRebuild ? 'o' : 'g'">
              {{ gwEmbedStatus?.needsRebuild ? `需重建 ${gwEmbedStatus.staleRefs} 条` : '向量一致' }}
            </OntTag>
            <OntButton size="small" :loading="gwRebuilding" :disabled="!gwEmbedStatus?.totalRefs" @click="rebuildVectors">重建向量</OntButton>
          </div>
          <p class="form-hint">{{ gwEmbedStatus?.note || '切换向量来源后请保存配置并重建，问答将按新向量检索。' }}</p>
          <div class="form-row">
            <input v-model="gwPrompt" class="input wide" placeholder="向大模型提一个问题（需已配置并连通）" />
            <OntButton size="small" @click="ask">调用 chat</OntButton>
          </div>
          <pre v-if="gatewayAnswer" class="code">{{ gatewayAnswer }}</pre>
          <div class="form-row">
            <input v-model="gwEmbedText" class="input wide" placeholder="向量自测文本" />
            <OntButton size="small" @click="testEmbedding">调用 embedding</OntButton>
          </div>
          <pre v-if="gwEmbedResult" class="code">{{ gwEmbedResult.model }}（{{ gwEmbedResult.provider }}）→ {{ gwEmbedResult.dimensions }} 维，前 8 维：{{ gwEmbedResult.preview.join(', ') }}</pre>
        </section>
      </template>
    </OntTabs>
  </div>
</template>

<style scoped>
.ops-page { padding: 18px 22px 28px; }
.page-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; margin-bottom: 14px; }
.page-head h1 { font-size: 18px; margin: 0 0 4px; color: var(--color-text-1); }
.page-head p { margin: 0; font-size: 11px; color: var(--color-text-3); }
.stat-grid { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 10px; margin-top: 12px; }
.stat { border: 1px solid var(--color-border-2); border-radius: 10px; padding: 12px; background: #fff; display: flex; flex-direction: column; gap: 6px; }
.stat span { font-size: 10px; color: var(--color-text-3); }
.stat b { font-size: 18px; color: var(--color-text-1); }
.panel { border: 1px solid var(--color-border-2); border-radius: 10px; background: #fff; padding: 14px; margin-top: 12px; }
.panel-head { display: flex; justify-content: space-between; align-items: center; font-size: 12px; font-weight: 600; color: var(--color-text-1); margin-bottom: 10px; gap: 10px; flex-wrap: wrap; }
.form-row { display: flex; flex-wrap: wrap; gap: 8px; margin: 10px 0; }
.input { height: 28px; padding: 0 8px; border: 1px solid var(--color-border-2); border-radius: 6px; font-size: 11px; background: #fff; min-width: 130px; }
.input.wide { flex: 1 1 240px; }
.input.short { min-width: 96px; }
.inline { display: inline-flex; gap: 6px; align-items: center; }
.tbl { width: 100%; border-collapse: collapse; font-size: 11px; }
.tbl th { text-align: left; padding: 6px 8px; color: var(--color-text-3); font-weight: 600; border-bottom: 1px solid var(--color-border-2); }
.tbl td { padding: 6px 8px; border-bottom: 1px dashed var(--color-border-2); color: var(--color-text-2); vertical-align: top; }
.mono { font-family: var(--font-mono, ui-monospace, monospace); font-size: 10px; }
.mono.sub { display: block; color: var(--color-text-3); margin-top: 2px; }
.counter-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; }
.counter { display: flex; justify-content: space-between; padding: 6px 8px; border: 1px dashed var(--color-border-2); border-radius: 6px; }
.note { font-size: 10px; color: var(--color-text-3); margin: 8px 0 0; }
.link { color: var(--color-primary); text-decoration: none; cursor: pointer; }
.link.danger { color: var(--color-danger, #ef4444); }
.form-hint { font-size: 10px; color: var(--color-text-3); margin: 4px 0 8px; line-height: 1.6; }
.form-row label.inline { gap: 4px; font-size: 10px; color: var(--color-text-3); }
.code { background: #0f172a; color: #e2e8f0; padding: 12px; border-radius: 8px; font-size: 10.5px; line-height: 1.6; overflow: auto; max-height: 320px; white-space: pre-wrap; }
@media (max-width: 1300px) { .stat-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
@media (max-width: 900px) { .stat-grid, .counter-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
