<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import OntButton from '@/components/base/OntButton.vue'
import OntTag from '@/components/base/OntTag.vue'
import OntStatCard from '@/components/base/OntStatCard.vue'
import OntTabs from '@/components/base/OntTabs.vue'
import OntEmpty from '@/components/base/OntEmpty.vue'
import { useAgentStore } from '@/stores/agent'
import type { ActionTypeDTO, ExecutionRecordDTO, McpToolDTO, OperationStatus, ProposeResultDTO } from '@/types/agent'

const agent = useAgentStore()

const tab = ref('exec')
const tabs = [
  { name: 'exec', label: '行动执行中心' },
  { name: 'tools', label: '双 MCP 工具' },
  { name: 'audit', label: '规则与审计' },
]

const selectedActionId = ref('')
const params = reactive<Record<string, string>>({})
const key = ref('')
const lastProposal = ref<ProposeResultDTO | null>(null)
const toolDialog = ref(false)
const toolForm = reactive({ serviceId: '', name: '', displayName: '', permission: 'read', description: '' })
const registering = ref(false)

const selectedAction = computed<ActionTypeDTO | null>(
  () => agent.actions.find((action) => action.id === selectedActionId.value) ?? null,
)

const statusTone = (status: OperationStatus): 'g' | 'o' | 'r' | 'gray' => {
  if (status === 'executed') return 'g'
  if (status === 'pending' || status === 'approved' || status === 'executing' || status === 'retrying') return 'o'
  if (status === 'failed' || status === 'unknown') return 'r'
  return 'gray'
}

const riskTone = (risk: ActionTypeDTO['riskLevel']): 'g' | 'o' | 'r' => {
  if (risk === 'high') return 'r'
  if (risk === 'medium') return 'o'
  return 'g'
}

onMounted(async () => {
  await agent.load()
  selectedActionId.value = agent.actions[0]?.id ?? ''
  resetParams(selectedAction.value)
})

function resetParams(action: ActionTypeDTO | null): void {
  for (const name of Object.keys(params)) {
    delete params[name]
  }
  for (const spec of action?.params ?? []) {
    params[spec.name] = spec.options?.[0] ?? ''
  }
}

function pickAction(actionId: string): void {
  selectedActionId.value = actionId
  resetParams(selectedAction.value)
  lastProposal.value = null
}

function validateParams(): boolean {
  for (const spec of selectedAction.value?.params ?? []) {
    if (spec.required && !params[spec.name]) {
      ElMessage.warning(`参数 ${spec.name} 必填`)
      return false
    }
  }
  return true
}

async function doPropose(): Promise<void> {
  if (!selectedAction.value || !validateParams()) {
    return
  }
  key.value = key.value || 'web-' + Date.now().toString(36)
  const result = await agent.propose(selectedAction.value.id, { ...params, idempotencyKey: key.value })
  lastProposal.value = result
  ElMessage.info(result.message)
}

async function doExecute(): Promise<void> {
  if (!selectedAction.value || !validateParams()) {
    return
  }
  const risk = selectedAction.value.riskLevel
  const confirmed = await ElMessageBox.confirm(
    `将执行「${selectedAction.value.displayName}」（风险 ${risk}），操作会先落盘获得 operation_id 并写入审计。`,
    '确认执行行动',
    { confirmButtonText: '确认执行', cancelButtonText: '取消', type: risk === 'high' ? 'error' : 'warning' },
  )
    .then(() => true)
    .catch(() => false)
  if (!confirmed) {
    return
  }
  key.value = key.value || 'web-' + Date.now().toString(36)
  const record = await agent.execute(selectedAction.value.id, { ...params, idempotencyKey: key.value }, key.value)
  ElMessage.success(`执行记录：${record.statusLabel}（attempts ${record.attempts}）`)
  key.value = ''
}

async function retry(record: ExecutionRecordDTO): Promise<void> {
  await agent.retry(record.operationId)
  ElMessage.success('重试已提交（复用同一 operation_id）')
}

async function reconcile(record: ExecutionRecordDTO): Promise<void> {
  await agent.reconcile(record.operationId)
  ElMessage.success('对账完成，未知状态以权威系统为准')
}

function formatParams(value: Record<string, unknown>): string {
  const entries = Object.entries(value).filter(([k]) => k !== 'idempotencyKey')
  if (!entries.length) {
    return '—'
  }
  return entries.map(([k, v]) => `${k}=${String(v)}`).join(' · ')
}

function openToolDialog(): void {
  Object.assign(toolForm, {
    serviceId: agent.mcpServices[0]?.id ?? '',
    name: '',
    displayName: '',
    permission: 'read',
    description: '',
  })
  toolDialog.value = true
}

async function submitTool(): Promise<void> {
  if (!toolForm.serviceId || !toolForm.name.trim()) {
    ElMessage.warning('所属服务与工具名必填')
    return
  }
  registering.value = true
  try {
    await agent.registerTool({ ...toolForm, audited: true })
    ElMessage.success('MCP 工具已注册（声明权限范围与审计钩子）')
    toolDialog.value = false
  } finally {
    registering.value = false
  }
}

function schemaText(tool: McpToolDTO): string {
  return JSON.stringify(tool.inputSchema, null, 2)
}
</script>

<template>
  <div class="fade-in">
    <div class="page-head">
      <div>
        <h1>Agent 与行动中心</h1>
        <p>本体作为世界模型；双 MCP 工具契约；Action 执行中心 + 幂等 + 审计对账</p>
      </div>
      <div class="actions">
        <OntButton icon="plus" @click="openToolDialog">注册 MCP 工具</OntButton>
        <OntButton type="primary" icon="refresh" :loading="agent.loading" @click="agent.load">刷新执行记录</OntButton>
      </div>
    </div>

    <div class="stat-grid">
      <OntStatCard label="MCP 服务" :value="agent.mcpServices.length" delta="建模 MCP / 业务 MCP 分离授权" icon="agent" tone="primary" />
      <OntStatCard label="工具契约" :value="agent.tools.length" delta="全部声明输入输出与审计" icon="function" tone="teal" />
      <OntStatCard label="行动类型" :value="agent.actions.length" delta="含提交条件与副作用" icon="action" tone="info" />
      <OntStatCard label="未知 / 重试" :value="agent.unknownCount" delta="不假装成功，走对账" icon="warning" :tone="agent.unknownCount ? 'warn' : 'success'" :warn="agent.unknownCount > 0" />
    </div>

    <div class="note" style="margin-top: 14px">
      <b>权限边界</b>
      {{ agent.boundary || '「改模型」与「用模型」分开授权；所有工具声明类型化输入输出、权限范围与审计钩子。' }}
    </div>

    <OntTabs v-model="tab" :items="tabs" class="agent-tabs">
      <template #exec>
        <div class="exec-grid">
          <section class="panel action-panel">
            <div class="panel-head">
              <span>行动提议与执行</span>
              <span class="mono">{{ agent.actions.length }} actions</span>
            </div>
            <div class="panel-body">
              <div class="action-list">
                <button
                  v-for="action in agent.actions"
                  :key="action.id"
                  type="button"
                  class="action-item"
                  :class="{ sel: action.id === selectedActionId }"
                  @click="pickAction(action.id)"
                >
                  <div class="a-head">
                    <b>{{ action.displayName }}</b>
                    <OntTag :tone="riskTone(action.riskLevel)" size="small">{{ action.riskLevel }}</OntTag>
                  </div>
                  <div class="a-api mono">{{ action.apiName }}</div>
                </button>
                <OntEmpty v-if="!agent.actions.length" compact description="暂无操作类型" />
              </div>

              <template v-if="selectedAction">
                <div class="sub-label">参数（类型化契约）</div>
                <div class="form">
                  <div v-for="spec in selectedAction.params" :key="spec.name" class="field">
                    <label>
                      {{ spec.name }}<span v-if="spec.required" class="req">*</span>
                      <span class="ftype">{{ spec.type }}</span>
                    </label>
                    <el-select v-if="spec.options?.length" v-model="params[spec.name]" size="small" style="width: 100%">
                      <el-option v-for="option in spec.options" :key="option" :label="option" :value="option" />
                    </el-select>
                    <el-input v-else v-model="params[spec.name]" size="small" :placeholder="spec.type" />
                  </div>
                  <div v-if="!selectedAction.params.length" class="muted">该行动无参数</div>
                </div>

                <div class="sub-label">副作用与提交条件</div>
                <div class="effects">
                  <OntTag v-for="effect in selectedAction.sideEffects" :key="effect" tone="o" size="small">{{ effect }}</OntTag>
                  <span v-if="!selectedAction.sideEffects.length" class="muted">无外部副作用</span>
                </div>
                <div class="criteria">
                  <div v-for="(criterion, index) in selectedAction.submissionCriteria" :key="index" class="criterion">
                    <span class="mono">{{ criterion.field }} {{ criterion.operator }} {{ criterion.value }}</span>
                    <span class="c-msg">{{ criterion.message }}</span>
                  </div>
                  <OntEmpty v-if="!selectedAction.submissionCriteria.length" compact description="无提交条件约束" />
                </div>

                <div class="exec-actions">
                  <OntButton size="small" @click="doPropose">提议（落盘 operation_id）</OntButton>
                  <OntButton size="small" type="primary" :loading="agent.executing" @click="doExecute">执行行动</OntButton>
                  <span class="mono key">幂等键 {{ key || '执行时生成' }}</span>
                </div>

                <div v-if="lastProposal" class="proposal">
                  <div class="pr-head">
                    <OntTag :tone="statusTone(lastProposal.status)" size="small">{{ lastProposal.statusLabel }}</OntTag>
                    <span class="mono">{{ lastProposal.operationId }}</span>
                    <OntTag v-if="lastProposal.reused" tone="t" size="small">幂等复用</OntTag>
                  </div>
                  <p>{{ lastProposal.message }}</p>
                  <div v-if="lastProposal.criteria && lastProposal.criteria.results.length" class="pr-criteria">
                    <div v-for="(item, index) in lastProposal.criteria.results" :key="index" class="pr-row">
                      <span class="mono">{{ item.field }}</span>
                      <span>{{ item.expected }} / {{ item.actual }}</span>
                      <span :class="item.status === 'pass' ? 'ok' : 'bad'">{{ item.status ?? '未评估' }}</span>
                    </div>
                  </div>
                </div>
              </template>
            </div>
          </section>

          <section class="panel exec-list-panel">
            <div class="panel-head">
              <span>执行记录</span>
              <span class="mono">{{ agent.executions.length }} · 未知 {{ agent.unknownCount }}</span>
            </div>
            <div class="panel-body exec-list">
              <article v-for="record in agent.executions" :key="record.id" class="exec-item">
                <div class="e-head">
                  <b>{{ record.actionName }}</b>
                  <OntTag :tone="statusTone(record.status)" size="small">{{ record.statusLabel }}</OntTag>
                </div>
                <div class="e-meta mono">
                  {{ record.operationId }} · attempts {{ record.attempts }}
                  <span v-if="record.approvedBy"> · 审批 {{ record.approvedBy }}</span>
                </div>
                <div class="e-params">{{ formatParams(record.params) }}</div>
                <div class="e-foot">
                  <span class="e-time">{{ record.updatedAt }}</span>
                  <span v-if="record.receipt" class="e-receipt mono">{{ record.receipt }}</span>
                  <div class="e-actions">
                    <button v-if="record.status === 'failed' || record.status === 'unknown' || record.status === 'retrying'" type="button" class="link" @click="retry(record)">重试</button>
                    <button v-if="record.reconcilable" type="button" class="link" @click="reconcile(record)">对账</button>
                  </div>
                </div>
              </article>
              <OntEmpty v-if="!agent.executions.length" compact description="暂无执行记录；先提议一个行动" />
            </div>
          </section>
        </div>
      </template>

      <template #tools>
        <div class="service-grid">
          <section v-for="service in agent.mcpServices" :key="service.id" class="panel">
            <div class="panel-head">
              <span>{{ service.name }}</span>
              <OntTag :tone="service.scope === 'modeling' ? 'p' : 't'" size="small">{{ service.scope }} MCP</OntTag>
            </div>
            <div class="panel-body">
              <div class="svc-meta">
                <span class="mono">{{ service.endpoint }}</span>
                <OntTag :tone="service.status === 'online' ? 'g' : 'o'" size="small">{{ service.status }}</OntTag>
                <span class="mono">{{ service.toolCount }} tools</span>
              </div>
              <p class="svc-note">{{ service.note }}</p>
              <details v-for="tool in service.tools" :key="tool.id" class="tool">
                <summary>
                  <b>{{ tool.displayName }}</b>
                  <span class="mono tname">{{ tool.name }}</span>
                  <OntTag tone="gray" size="small">{{ tool.permission }}</OntTag>
                  <OntTag v-if="tool.audited" tone="g" size="small">已审计</OntTag>
                </summary>
                <div class="tool-body">
                  <p>{{ tool.description }}</p>
                  <pre class="schema mono">{{ schemaText(tool) }}</pre>
                </div>
              </details>
              <OntEmpty v-if="!service.tools.length" compact description="该服务尚未注册工具" />
            </div>
          </section>
          <OntEmpty v-if="!agent.mcpServices.length" description="暂无 MCP 服务" />
        </div>
      </template>

      <template #audit>
        <div class="audit-grid">
          <section class="panel">
            <div class="panel-head">
              <span>执行铁律</span>
              <span class="mono">{{ agent.rules.length }} 条</span>
            </div>
            <div class="panel-body">
              <div v-for="(rule, index) in agent.rules" :key="index" class="rule-row">
                <span class="idx">{{ index + 1 }}</span>
                <span>{{ rule }}</span>
              </div>
              <OntEmpty v-if="!agent.rules.length" compact description="暂无规则" />
            </div>
          </section>

          <section class="panel">
            <div class="panel-head">
              <span>审计事件（按执行记录）</span>
              <span class="mono">{{ agent.executions.length }} 条记录</span>
            </div>
            <div class="panel-body audit-list">
              <div v-for="record in agent.executions" :key="record.id" class="audit-item">
                <div class="au-head">
                  <b>{{ record.actionName }}</b>
                  <OntTag :tone="statusTone(record.status)" size="small">{{ record.statusLabel }}</OntTag>
                </div>
                <div v-for="(event, index) in record.audit" :key="index" class="au-row">
                  <span class="au-time mono">{{ event.at }}</span>
                  <span class="au-event">{{ event.event }}</span>
                  <span class="au-detail">{{ event.detail }}</span>
                </div>
                <div v-if="!record.audit.length" class="muted">暂无审计事件</div>
              </div>
              <OntEmpty v-if="!agent.executions.length" compact description="暂无审计记录" />
            </div>
          </section>
        </div>
      </template>
    </OntTabs>

    <el-dialog v-model="toolDialog" title="注册 MCP 工具" width="520px">
      <el-form label-width="92px" label-position="left">
        <el-form-item label="所属服务" required>
          <el-select v-model="toolForm.serviceId" style="width: 100%">
            <el-option v-for="service in agent.mcpServices" :key="service.id" :label="`${service.name}（${service.scope}）`" :value="service.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="工具名" required>
          <el-input v-model="toolForm.name" placeholder="如：queryContracts" />
        </el-form-item>
        <el-form-item label="显示名">
          <el-input v-model="toolForm.displayName" placeholder="如：合同对象集查询" />
        </el-form-item>
        <el-form-item label="权限范围">
          <el-select v-model="toolForm.permission" style="width: 100%">
            <el-option label="read（只读）" value="read" />
            <el-option label="write（写业务系统）" value="write" />
            <el-option label="model:write（改模型）" value="model:write" />
          </el-select>
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="toolForm.description" type="textarea" :rows="2" placeholder="声明输入输出、权限范围与审计钩子" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="toolDialog = false">取消</el-button>
        <el-button type="primary" :loading="registering" @click="submitTool">注册</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.stat-grid {
  display: grid;
  gap: 14px;
  grid-template-columns: repeat(4, minmax(0, 1fr));
}
.agent-tabs {
  margin-top: 16px;
}
.exec-grid {
  display: grid;
  grid-template-columns: 380px minmax(0, 1fr);
  gap: 14px;
  align-items: start;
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
  gap: 8px;
  padding: 12px 15px;
  border-bottom: 1px solid var(--color-border-2);
  font-size: 11.5px;
  font-weight: 700;
}
.panel-head .mono {
  font-size: 9.5px;
  color: var(--color-text-3);
  font-weight: 400;
}
.panel-body {
  padding: 12px 14px;
}
.action-list {
  display: flex;
  flex-direction: column;
  gap: 5px;
  max-height: 220px;
  overflow-y: auto;
}
.action-item {
  text-align: left;
  border: 1px solid var(--color-border-2);
  background: var(--color-surface-2);
  border-radius: 7px;
  padding: 7px 9px;
  cursor: pointer;
  font-family: inherit;
}
.action-item:hover {
  border-color: var(--color-primary);
}
.action-item.sel {
  background: var(--color-primary-bg);
  border-color: #c7d2fe;
}
.a-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  font-size: 11px;
}
.a-api {
  font-size: 9px;
  color: var(--color-text-3);
  margin-top: 2px;
}
.sub-label {
  font-size: 9.5px;
  letter-spacing: 0.7px;
  color: var(--color-text-3);
  font-weight: 700;
  text-transform: uppercase;
  margin: 14px 0 6px;
}
.form {
  display: grid;
  gap: 8px;
}
.field {
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.field label {
  font-size: 10px;
  color: var(--color-text-2);
  display: flex;
  gap: 4px;
  align-items: center;
}
.req {
  color: var(--color-danger);
}
.ftype {
  margin-left: auto;
  font-size: 8.5px;
  color: var(--color-text-3);
}
.effects {
  display: flex;
  gap: 5px;
  flex-wrap: wrap;
}
.criteria {
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.criterion {
  display: flex;
  flex-direction: column;
  gap: 1px;
  background: var(--color-surface-2);
  border: 1px solid var(--color-border-2);
  border-radius: 6px;
  padding: 5px 8px;
  font-size: 9.5px;
}
.c-msg {
  color: var(--color-text-3);
}
.exec-actions {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  margin-top: 14px;
  padding-top: 10px;
  border-top: 1px solid var(--color-border-2);
}
.key {
  font-size: 8.5px;
  color: var(--color-text-3);
  margin-left: auto;
}
.proposal {
  margin-top: 10px;
  background: var(--color-teal-bg);
  border: 1px dashed var(--color-teal);
  border-radius: 8px;
  padding: 9px 11px;
  font-size: 10.5px;
}
.pr-head {
  display: flex;
  align-items: center;
  gap: 7px;
}
.pr-head .mono {
  font-size: 9px;
  color: var(--color-text-3);
}
.proposal p {
  margin-top: 5px;
  line-height: 1.6;
}
.pr-criteria {
  margin-top: 6px;
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.pr-row {
  display: flex;
  gap: 8px;
  font-size: 9.5px;
}
.pr-row .mono {
  color: var(--color-text-2);
}
.pr-row .ok {
  color: var(--color-success);
  margin-left: auto;
}
.pr-row .bad {
  color: var(--color-warn);
  margin-left: auto;
}
.exec-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 620px;
  overflow-y: auto;
}
.exec-item {
  border: 1px solid var(--color-border-2);
  border-radius: 8px;
  padding: 9px 11px;
  background: var(--color-surface-2);
}
.e-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 11.5px;
}
.e-meta {
  font-size: 9px;
  color: var(--color-text-3);
  margin-top: 3px;
}
.e-params {
  font-size: 10px;
  color: var(--color-text-2);
  margin-top: 3px;
  word-break: break-all;
}
.e-foot {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 5px;
  font-size: 9px;
  color: var(--color-text-3);
  flex-wrap: wrap;
}
.e-receipt {
  font-size: 8.5px;
  color: var(--color-success);
}
.e-actions {
  margin-left: auto;
  display: flex;
  gap: 8px;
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
.service-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  align-items: start;
}
.svc-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 9.5px;
  color: var(--color-text-3);
  flex-wrap: wrap;
}
.svc-note {
  font-size: 10px;
  color: var(--color-text-2);
  margin: 7px 0 9px;
  line-height: 1.6;
}
.tool {
  border: 1px solid var(--color-border-2);
  border-radius: 7px;
  margin-bottom: 6px;
  overflow: hidden;
}
.tool summary {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 7px 9px;
  background: var(--color-surface-2);
  cursor: pointer;
  font-size: 10.5px;
  list-style: none;
}
.tool summary::-webkit-details-marker {
  display: none;
}
.tname {
  font-size: 9px;
  color: var(--color-text-3);
  margin-right: auto;
}
.tool-body {
  padding: 8px 10px;
  font-size: 10px;
  color: var(--color-text-2);
}
.schema {
  margin-top: 6px;
  background: #0f172a;
  color: #a5f3fc;
  border-radius: 6px;
  padding: 8px 10px;
  font-size: 9px;
  overflow-x: auto;
  max-height: 180px;
}
.audit-grid {
  display: grid;
  grid-template-columns: 360px minmax(0, 1fr);
  gap: 14px;
  align-items: start;
}
.rule-row {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  padding: 7px 0;
  border-bottom: 1px solid var(--color-border-2);
  font-size: 11px;
}
.rule-row .idx {
  width: 18px;
  height: 18px;
  border-radius: 5px;
  background: var(--color-primary-bg);
  color: var(--color-primary);
  font-size: 9px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 18px;
}
.audit-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 520px;
  overflow-y: auto;
}
.audit-item {
  border: 1px solid var(--color-border-2);
  border-radius: 8px;
  padding: 9px 11px;
}
.au-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 11px;
  margin-bottom: 5px;
}
.au-row {
  display: flex;
  gap: 8px;
  font-size: 9.5px;
  padding: 3px 0;
  border-top: 1px dashed var(--color-border-2);
}
.au-time {
  color: var(--color-text-3);
  flex: 0 0 118px;
}
.au-event {
  color: var(--color-text);
  font-weight: 600;
}
.au-detail {
  margin-left: auto;
  color: var(--color-text-3);
  text-align: right;
}
.muted {
  font-size: 10px;
  color: var(--color-text-3);
}
.ok {
  color: var(--color-success);
}
.bad {
  color: var(--color-warn);
}
@media (max-width: 1200px) {
  .stat-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .exec-grid,
  .audit-grid,
  .service-grid {
    grid-template-columns: 1fr;
  }
}
</style>
