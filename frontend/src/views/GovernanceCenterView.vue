<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import OntButton from '@/components/base/OntButton.vue'
import OntTag from '@/components/base/OntTag.vue'
import OntEmpty from '@/components/base/OntEmpty.vue'
import OntTabs from '@/components/base/OntTabs.vue'
import { getObjectTypes } from '@/api/ontology'
import {
  createInterface,
  createObjectSet,
  deleteInterface,
  deleteObjectSet,
  deriveTermsFromModel,
  exportGovernanceBundle,
  listAlignments,
  listConflicts,
  listInterfaces,
  listMetrics,
  listObjectSets,
  listTerms,
  modelStages,
  runAlignment,
  runMetric,
  runObjectSet,
  runPipeline,
  runStage,
  resolveConflict,
  updateInterface,
  updateObjectSet,
  upsertMetric,
  upsertTerm,
  type AlignmentDTO,
  type ConflictDTO,
  type InterfaceDTO,
  type MetricDTO,
  type ObjectSetDTO,
  type StageDTO,
  type TermDTO,
} from '@/api/governance'
import type { ObjectTypeDTO } from '@/types/ontology'

const tab = ref('terms')
const loading = ref(false)
const exporting = ref(false)
const editingInterfaceId = ref('')
const editingMetricId = ref('')
const editingSetId = ref('')
const tabs = [
  { name: 'terms', label: '术语与语义' },
  { name: 'interfaces', label: '接口契约' },
  { name: 'stages', label: '十阶段生成' },
  { name: 'metrics', label: '指标模型' },
  { name: 'align', label: '对齐与冲突' },
  { name: 'objectsets', label: '对象集' },
]

const terms = ref<TermDTO[]>([])
const interfaces = ref<InterfaceDTO[]>([])
const stages = ref<StageDTO[]>([])
const stageCompleted = ref(0)
const metrics = ref<MetricDTO[]>([])
const objectSets = ref<ObjectSetDTO[]>([])
const conflicts = ref<ConflictDTO[]>([])
const alignments = ref<AlignmentDTO[]>([])
const types = ref<ObjectTypeDTO[]>([])

const termForm = reactive({ apiName: '', displayName: '', kind: 'term', aliases: '', description: '' })
const interfaceForm = reactive({ apiName: '', displayName: '', sharedProperties: '', implementations: '' })
const metricForm = reactive({ apiName: '', displayName: '', definition: '', sql: '', unit: 'count' })
const setForm = reactive({ name: '', objectTypeId: '', filters: '' })
const metricResult = ref<{ columns: string[]; rows: Record<string, unknown>[]; durationMs: number } | null>(null)
const setRows = ref<{ primaryKey: string; properties: Record<string, unknown> }[]>([])
const selectedType = ref('')

function cell(value: unknown): string {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function sourceLabel(source: string): string {
  if (!source || source === 'manual') return '手工录入'
  const labels: Record<string, string> = { objectType: '对象类型', property: '属性', link: '链接' }
  const [prefix, kind] = source.split(':')
  return prefix === 'model' ? `建模 · ${labels[kind] || kind || '模型'}` : source
}

async function loadAll(): Promise<void> {
  loading.value = true
  try {
    const [termRes, ifaceRes, stageRes, metricRes, setRes, conflictRes, alignRes, typeRes] = await Promise.all([
      listTerms(), listInterfaces(), modelStages(), listMetrics(), listObjectSets(),
      listConflicts(), listAlignments(), getObjectTypes(),
    ])
    terms.value = termRes.items
    interfaces.value = ifaceRes.items
    stages.value = stageRes.stages
    stageCompleted.value = stageRes.completed
    metrics.value = metricRes.items
    objectSets.value = setRes.items
    conflicts.value = conflictRes.items
    alignments.value = alignRes.items
    types.value = typeRes.items
    if (!selectedType.value && types.value.length) selectedType.value = types.value[0].id
  } finally {
    loading.value = false
  }
}

async function saveTerm(): Promise<void> {
  if (!termForm.apiName) {
    ElMessage.warning('术语 API 名必填')
    return
  }
  await upsertTerm({
    apiName: termForm.apiName,
    displayName: termForm.displayName || termForm.apiName,
    kind: termForm.kind,
    aliases: termForm.aliases ? termForm.aliases.split(/[,，\s]+/).filter(Boolean) : [],
    description: termForm.description,
  })
  ElMessage.success('术语已保存（候选区）')
  termForm.apiName = ''
  termForm.displayName = ''
  await loadAll()
}

async function deriveTerms(): Promise<void> {
  loading.value = true
  try {
    const result = await deriveTermsFromModel()
    ElMessage.success(
      `已从建模结果带入：新增 ${result.created} / 更新 ${result.updated} / 跳过 ${result.skipped}，当前共 ${result.termTotal} 条`,
    )
    await loadAll()
  } finally {
    loading.value = false
  }
}

function editInterface(item: InterfaceDTO): void {
  editingInterfaceId.value = item.id
  interfaceForm.apiName = item.apiName
  interfaceForm.displayName = item.displayName
  interfaceForm.sharedProperties = item.sharedProperties.join(', ')
  interfaceForm.implementations = item.implementations.join(', ')
}

function resetInterfaceForm(): void {
  editingInterfaceId.value = ''
  interfaceForm.apiName = ''
  interfaceForm.displayName = ''
  interfaceForm.sharedProperties = ''
  interfaceForm.implementations = ''
}

async function saveInterface(): Promise<void> {
  if (!interfaceForm.apiName) {
    ElMessage.warning('接口 API 名必填（PascalCase）')
    return
  }
  const payload = {
    apiName: interfaceForm.apiName,
    displayName: interfaceForm.displayName || interfaceForm.apiName,
    sharedProperties: interfaceForm.sharedProperties.split(/[,，\s]+/).filter(Boolean),
    implementations: interfaceForm.implementations.split(/[,，\s]+/).filter(Boolean),
  }
  if (editingInterfaceId.value) {
    await updateInterface(editingInterfaceId.value, payload)
    ElMessage.success('接口契约已更新')
  } else {
    await createInterface(payload)
    ElMessage.success('接口契约已创建')
  }
  resetInterfaceForm()
  await loadAll()
}

async function executeStage(stage: string): Promise<void> {
  const result = await runStage(stage)
  ElMessage.success(`${stage} 阶段已生成（${result.status}）`)
  await loadAll()
}

async function executePipeline(): Promise<void> {
  const result = await runPipeline()
  ElMessage({ type: result.status === 'success' ? 'success' : 'warning',
    message: `十阶段执行：${result.status}` })
  await loadAll()
}

async function executeMetric(metric: MetricDTO): Promise<void> {
  const result = await runMetric(metric.id)
  metricResult.value = { columns: result.columns, rows: result.rows, durationMs: result.durationMs }
  ElMessage.success(`试算返回 ${result.total} 行，耗时 ${result.durationMs}ms`)
}

function editMetric(item: MetricDTO): void {
  editingMetricId.value = item.id
  metricForm.apiName = item.apiName
  metricForm.displayName = item.displayName
  metricForm.definition = item.definition || ''
  metricForm.sql = item.sql || ''
  metricForm.unit = item.unit || 'count'
}

function resetMetricForm(): void {
  editingMetricId.value = ''
  metricForm.apiName = ''
  metricForm.displayName = ''
  metricForm.definition = ''
  metricForm.sql = ''
  metricForm.unit = 'count'
}

async function saveMetric(): Promise<void> {
  if (!metricForm.apiName) {
    ElMessage.warning('指标 API 名必填')
    return
  }
  await upsertMetric({ ...metricForm, ...(editingMetricId.value ? { id: editingMetricId.value } : {}) })
  ElMessage.success(editingMetricId.value ? '指标已更新' : '指标已保存')
  resetMetricForm()
  await loadAll()
}

async function alignNow(): Promise<void> {
  const result = await runAlignment(selectedType.value)
  ElMessage.success(`对齐完成：${result.groups.length} 组，涉及 ${result.alignedMembers} 条实例`)
  await loadAll()
}

async function decide(conflict: ConflictDTO, source: string): Promise<void> {
  await resolveConflict(conflict.id, source)
  ElMessage.success('冲突已裁决')
  await loadAll()
}

function editSet(item: ObjectSetDTO): void {
  editingSetId.value = item.id
  setForm.name = item.name
  setForm.objectTypeId = item.objectTypeId
  setForm.filters = JSON.stringify(item.filters, null, 2)
}

function resetSetForm(): void {
  editingSetId.value = ''
  setForm.name = ''
  setForm.objectTypeId = ''
  setForm.filters = ''
}

async function saveSet(): Promise<void> {
  if (!setForm.name || !setForm.objectTypeId) {
    ElMessage.warning('对象集需要名称与对象类型')
    return
  }
  let filters: Record<string, unknown> = {}
  if (setForm.filters.trim()) {
    try {
      filters = JSON.parse(setForm.filters)
    } catch {
      ElMessage.error('筛选条件必须是 JSON 对象')
      return
    }
  }
  const payload = { name: setForm.name, objectTypeId: setForm.objectTypeId, filters }
  if (editingSetId.value) {
    await updateObjectSet(editingSetId.value, payload)
    ElMessage.success('对象集已更新')
  } else {
    await createObjectSet(payload)
    ElMessage.success('对象集已保存')
  }
  resetSetForm()
  await loadAll()
}

async function exportBundle(): Promise<void> {
  exporting.value = true
  try {
    await exportGovernanceBundle()
    ElMessage.success('治理文件已导出')
  } finally {
    exporting.value = false
  }
}

async function executeSet(item: ObjectSetDTO): Promise<void> {
  const result = await runObjectSet(item.id)
  setRows.value = result.items
  ElMessage.success(`对象集「${item.name}」返回 ${result.items.length} 条`)
}

async function removeSet(item: ObjectSetDTO): Promise<void> {
  await deleteObjectSet(item.id)
  ElMessage.success('对象集已删除')
  await loadAll()
}

async function removeInterface(item: InterfaceDTO): Promise<void> {
  await deleteInterface(item.id)
  if (editingInterfaceId.value === item.id) resetInterfaceForm()
  ElMessage.success('接口契约已删除')
  await loadAll()
}

onMounted(loadAll)
</script>

<template>
  <div class="gov-page">
    <header class="page-head">
      <div>
        <h1>语义治理中心</h1>
        <p>术语与参考数据、接口契约、十阶段模型生成、指标口径、实体对齐与冲突裁决、对象集复用</p>
      </div>
      <span class="inline">
        <OntButton size="small" plain :loading="exporting" @click="exportBundle">导出治理文件</OntButton>
        <OntButton size="small" icon="refresh" :loading="loading" @click="loadAll">刷新</OntButton>
      </span>
    </header>

    <OntTabs v-model="tab" :items="tabs">
      <template #terms>
        <section class="panel">
          <div class="panel-head">
            <span>术语 / 别名 / 枚举 / 参考数据 <em class="hint">建模结果可一键带入，手工术语不会被覆盖</em></span>
            <span class="head-actions">
              <OntButton size="small" plain :loading="loading" @click="deriveTerms">从建模结果带入</OntButton>
              <span class="mono">{{ terms.length }}</span>
            </span>
          </div>
          <div class="form-row">
            <input v-model="termForm.apiName" class="input" placeholder="apiName（camelCase）" />
            <input v-model="termForm.displayName" class="input" placeholder="显示名" />
            <select v-model="termForm.kind" class="input">
              <option value="term">term</option>
              <option value="alias">alias</option>
              <option value="enum">enum</option>
              <option value="referenceData">referenceData</option>
            </select>
            <input v-model="termForm.aliases" class="input" placeholder="别名（逗号分隔）" />
            <OntButton size="small" type="primary" @click="saveTerm">保存术语</OntButton>
          </div>
          <table v-if="terms.length" class="tbl">
            <thead><tr><th>API 名</th><th>显示名</th><th>类型</th><th>别名</th><th>来源</th><th>状态</th></tr></thead>
            <tbody>
              <tr v-for="item in terms" :key="item.id">
                <td class="mono">{{ item.apiName }}</td>
                <td>{{ item.displayName }}</td>
                <td><OntTag size="small" tone="b">{{ item.kind }}</OntTag></td>
                <td>{{ item.aliases.join('、') || '—' }}</td>
                <td><span class="mono sub">{{ sourceLabel(item.source) }}</span></td>
                <td><OntTag size="small" tone="o">{{ item.status }}</OntTag></td>
              </tr>
            </tbody>
          </table>
          <OntEmpty v-else compact description="尚无术语定义" />
        </section>
      </template>

      <template #interfaces>
        <section class="panel">
          <div class="panel-head">
            <span>接口契约（多态复用）<em class="hint">编辑后随治理文件导出</em></span>
            <span class="mono">{{ interfaces.length }}</span>
          </div>
          <div class="form-row">
            <input v-model="interfaceForm.apiName" class="input" placeholder="接口名（PascalCase）" :disabled="!!editingInterfaceId" />
            <input v-model="interfaceForm.displayName" class="input" placeholder="显示名" />
            <input v-model="interfaceForm.sharedProperties" class="input" placeholder="共享属性（逗号分隔）" />
            <input v-model="interfaceForm.implementations" class="input" placeholder="实现方类型 ID（逗号分隔）" />
            <OntButton size="small" type="primary" @click="saveInterface">{{ editingInterfaceId ? '更新接口' : '创建接口' }}</OntButton>
            <OntButton v-if="editingInterfaceId" size="small" plain @click="resetInterfaceForm">取消</OntButton>
          </div>
          <table v-if="interfaces.length" class="tbl">
            <thead><tr><th>接口</th><th>共享属性</th><th>实现方</th><th>状态</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="item in interfaces" :key="item.id">
                <td><b>{{ item.displayName }}</b><span class="mono sub">{{ item.apiName }}</span></td>
                <td class="mono">{{ item.sharedProperties.join(', ') || '—' }}</td>
                <td class="mono">{{ item.implementations.join(', ') || '—' }}</td>
                <td><OntTag size="small" tone="p">{{ item.status }}</OntTag></td>
                <td class="inline">
                  <OntButton size="small" plain @click="editInterface(item)">编辑</OntButton>
                  <OntButton size="small" type="danger" plain @click="removeInterface(item)">删除</OntButton>
                </td>
              </tr>
            </tbody>
          </table>
          <OntEmpty v-else compact description="尚无接口契约" />
        </section>
      </template>

      <template #stages>
        <section class="panel">
          <div class="panel-head">
            <span>十阶段模型生成（{{ stageCompleted }}/{{ stages.length }} 完成）</span>
            <OntButton size="small" type="primary" @click="executePipeline">全部执行</OntButton>
          </div>
          <div class="stage-grid">
            <div v-for="stage in stages" :key="stage.key" class="stage-card">
              <div class="stage-head">
                <b>{{ stage.label }}</b>
                <OntTag size="small" :tone="stage.status === 'success' ? 'g' : stage.status === 'failed' ? 'r' : 'gray'">
                  {{ stage.status }}
                </OntTag>
              </div>
              <div class="mono sub">{{ stage.key }} · {{ stage.jobId || '未执行' }}</div>
              <p class="stage-note">{{ cell(stage.result).slice(0, 90) }}</p>
              <OntButton size="small" plain @click="executeStage(stage.key)">生成当前阶段</OntButton>
            </div>
          </div>
        </section>
      </template>

      <template #metrics>
        <section class="panel">
          <div class="panel-head">
            <span>指标模型（口径 SQL 真实试算）<em class="hint">定义与 SQL 可编辑并导出</em></span>
            <span class="mono">{{ metrics.length }}</span>
          </div>
          <div class="form-row">
            <input v-model="metricForm.apiName" class="input" placeholder="apiName" :disabled="!!editingMetricId" />
            <input v-model="metricForm.displayName" class="input" placeholder="指标名" />
            <input v-model="metricForm.unit" class="input short" placeholder="单位" />
            <input v-model="metricForm.definition" class="input wide" placeholder="口径说明" />
            <input v-model="metricForm.sql" class="input wide" placeholder="SELECT ... FROM object_instance" />
            <OntButton size="small" type="primary" @click="saveMetric">{{ editingMetricId ? '更新指标' : '保存指标' }}</OntButton>
            <OntButton v-if="editingMetricId" size="small" plain @click="resetMetricForm">取消</OntButton>
          </div>
          <table v-if="metrics.length" class="tbl">
            <thead><tr><th>指标</th><th>口径 SQL</th><th>单位</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="item in metrics" :key="item.id">
                <td><b>{{ item.displayName }}</b><span class="mono sub">{{ item.apiName }}</span></td>
                <td class="mono sql">{{ item.sql || '未配置' }}</td>
                <td>{{ item.unit || '—' }}</td>
                <td class="inline">
                  <OntButton size="small" @click="executeMetric(item)">试算</OntButton>
                  <OntButton size="small" plain @click="editMetric(item)">编辑</OntButton>
                </td>
              </tr>
            </tbody>
          </table>
          <OntEmpty v-else compact description="尚无指标定义" />
          <div v-if="metricResult" class="result-block">
            <div class="mono sub">真实执行结果 · {{ metricResult.durationMs }}ms</div>
            <table class="tbl">
              <thead><tr><th v-for="col in metricResult.columns" :key="col">{{ col }}</th></tr></thead>
              <tbody>
                <tr v-for="(row, index) in metricResult.rows" :key="index">
                  <td v-for="col in metricResult.columns" :key="col" class="mono">{{ cell(row[col]) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </template>

      <template #align>
        <section class="panel">
          <div class="panel-head">
            <span>实体对齐与冲突裁决</span>
            <div class="inline">
              <select v-model="selectedType" class="input short">
                <option v-for="type in types" :key="type.id" :value="type.id">{{ type.displayName || type.label }}</option>
              </select>
              <OntButton size="small" type="primary" @click="alignNow">运行对齐</OntButton>
            </div>
          </div>
          <table v-if="alignments.length" class="tbl">
            <thead><tr><th>对象类型</th><th>规范主键</th><th>成员</th><th>相似度</th><th>方法</th></tr></thead>
            <tbody>
              <tr v-for="item in alignments" :key="item.id">
                <td class="mono">{{ item.objectTypeId }}</td>
                <td class="mono">{{ item.canonicalPk }}</td>
                <td class="mono">{{ item.memberPk }}（{{ item.memberSource || '未知来源' }}）</td>
                <td>{{ item.score }}</td>
                <td class="mono">{{ item.method }}</td>
              </tr>
            </tbody>
          </table>
          <OntEmpty v-else compact description="尚无对齐结果，选择对象类型后运行" />
          <div class="sub-head">冲突记录（来源优先级裁决）</div>
          <table v-if="conflicts.length" class="tbl">
            <thead><tr><th>对象</th><th>属性</th><th>候选值</th><th>裁决</th></tr></thead>
            <tbody>
              <tr v-for="item in conflicts" :key="item.id">
                <td class="mono">{{ item.objectTypeId }} / {{ item.pk }}</td>
                <td class="mono">{{ item.prop }}</td>
                <td class="mono">{{ item.values.map((v) => `${v.source}:${cell(v.value)}`).join(' | ') }}</td>
                <td>
                  <div v-if="item.status !== 'resolved'" class="inline">
                    <OntButton v-for="value in item.values" :key="value.source" size="small" plain
                               @click="decide(item, value.source)">{{ value.source }}</OntButton>
                  </div>
                  <OntTag v-else size="small" tone="g">{{ item.winner }}</OntTag>
                </td>
              </tr>
            </tbody>
          </table>
          <OntEmpty v-else compact description="暂无冲突记录" />
        </section>
      </template>

      <template #objectsets>
        <section class="panel">
          <div class="panel-head">
            <span>对象集（筛选条件可保存复用）<em class="hint">筛选条件可编辑并导出</em></span>
            <span class="mono">{{ objectSets.length }}</span>
          </div>
          <div class="form-row">
            <input v-model="setForm.name" class="input" placeholder="对象集名称" />
            <select v-model="setForm.objectTypeId" class="input">
              <option value="">选择对象类型</option>
              <option v-for="type in types" :key="type.id" :value="type.id">{{ type.displayName || type.label }}</option>
            </select>
            <input v-model="setForm.filters" class="input wide" placeholder='筛选 JSON，如 {"status":"active"}' />
            <OntButton size="small" type="primary" @click="saveSet">{{ editingSetId ? '更新对象集' : '保存对象集' }}</OntButton>
            <OntButton v-if="editingSetId" size="small" plain @click="resetSetForm">取消</OntButton>
          </div>
          <table v-if="objectSets.length" class="tbl">
            <thead><tr><th>名称</th><th>对象类型</th><th>筛选</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="item in objectSets" :key="item.id">
                <td><b>{{ item.name }}</b></td>
                <td class="mono">{{ item.objectTypeId }}</td>
                <td class="mono">{{ cell(item.filters) }}</td>
                <td class="inline">
                  <OntButton size="small" @click="executeSet(item)">运行</OntButton>
                  <OntButton size="small" plain @click="editSet(item)">编辑</OntButton>
                  <OntButton size="small" type="danger" plain @click="removeSet(item)">删除</OntButton>
                </td>
              </tr>
            </tbody>
          </table>
          <OntEmpty v-else compact description="尚无对象集" />
          <div v-if="setRows.length" class="result-block">
            <div class="mono sub">对象集结果 · {{ setRows.length }} 条</div>
            <table class="tbl">
              <tbody>
                <tr v-for="row in setRows" :key="row.primaryKey">
                  <td class="mono pk">{{ row.primaryKey }}</td>
                  <td class="mono">{{ cell(row.properties) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </template>
    </OntTabs>
  </div>
</template>

<style scoped>
.gov-page { padding: 18px 22px 28px; }
.page-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; margin-bottom: 14px; }
.page-head h1 { font-size: 18px; margin: 0 0 4px; color: var(--color-text-1); }
.page-head p { margin: 0; font-size: 11px; color: var(--color-text-3); }
.panel { border: 1px solid var(--color-border-2); border-radius: 10px; background: #fff; padding: 14px; margin-top: 12px; }
.panel-head { display: flex; justify-content: space-between; align-items: center; font-size: 12px; font-weight: 600; color: var(--color-text-1); margin-bottom: 10px; }
.panel-head .hint { font-size: 10px; font-style: normal; font-weight: 400; color: var(--color-text-3); margin-left: 8px; }
.head-actions { display: inline-flex; align-items: center; gap: 10px; }
.form-row { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
.input { height: 28px; padding: 0 8px; border: 1px solid var(--color-border-2); border-radius: 6px; font-size: 11px; background: #fff; min-width: 130px; }
.input.wide { flex: 1 1 260px; }
.input.short { min-width: 96px; }
.inline { display: inline-flex; gap: 6px; align-items: center; }
.tbl { width: 100%; border-collapse: collapse; font-size: 11px; }
.tbl th { text-align: left; padding: 6px 8px; color: var(--color-text-3); font-weight: 600; border-bottom: 1px solid var(--color-border-2); }
.tbl td { padding: 6px 8px; border-bottom: 1px dashed var(--color-border-2); color: var(--color-text-2); vertical-align: top; }
.mono { font-family: var(--font-mono, ui-monospace, monospace); font-size: 10px; }
.mono.sub { display: block; color: var(--color-text-3); margin-top: 2px; }
.tbl td.sql { max-width: 320px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.sub-head { margin: 16px 0 8px; font-size: 11px; font-weight: 600; color: var(--color-text-2); }
.stage-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
.stage-card { border: 1px solid var(--color-border-2); border-radius: 8px; padding: 10px; display: flex; flex-direction: column; gap: 6px; background: var(--color-bg-2, #fafafa); }
.stage-head { display: flex; justify-content: space-between; align-items: center; font-size: 11px; }
.stage-note { margin: 0; font-size: 10px; color: var(--color-text-3); line-height: 1.5; min-height: 30px; }
.result-block { margin-top: 12px; border-top: 1px dashed var(--color-border-2); padding-top: 10px; }
@media (max-width: 1200px) { .stage-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
