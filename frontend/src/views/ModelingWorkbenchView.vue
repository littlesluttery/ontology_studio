<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import OntButton from '@/components/base/OntButton.vue'
import OntTag from '@/components/base/OntTag.vue'
import OntTabs from '@/components/base/OntTabs.vue'
import OntIcon from '@/components/base/OntIcon.vue'
import OntDrawer from '@/components/base/OntDrawer.vue'
import OntEmpty from '@/components/base/OntEmpty.vue'
import ZoneSwitcher from '@/components/business/common/ZoneSwitcher.vue'
import ZoneBadge from '@/components/business/common/ZoneBadge.vue'
import ObjectTree from '@/components/business/common/ObjectTree.vue'
import PropertyPanel from '@/components/business/common/PropertyPanel.vue'
import AiAssistantPanel from '@/components/business/common/AiAssistantPanel.vue'
import OntologyCanvas from '@/components/business/modeling/OntologyCanvas.vue'
import { useOntologyStore } from '@/stores/ontology'
import { useCanvasStore } from '@/stores/canvas'
import { useValidationStore } from '@/stores/validation'
import { useAppStore } from '@/stores/app'
import { useAiChat } from '@/composables/useAiChat'
import { useSourceTrace } from '@/composables/useSourceTrace'
import { useZoneGuard } from '@/composables/useZoneGuard'
import { generateCandidates } from '@/api/ai'
import { getCqs } from '@/api/cq'
import {
  createActionType,
  createFunction,
  createInterface,
  createLinkType,
  importModel,
} from '@/api/ontology'
import type { AiContextDTO } from '@/types/ai'
import type { ResourceItem, Zone } from '@/types/ontology'

const route = useRoute()
const router = useRouter()
const ontology = useOntologyStore()
const canvas = useCanvasStore()
const validation = useValidationStore()
const app = useAppStore()
const { guardZoneChange } = useZoneGuard()
const {
  activeRef: activeSource,
  drawerOpen: sourceDrawerOpen,
  open: openSource,
  offsetLabel,
  evidenceText,
} = useSourceTrace()

const { messages, loading: aiLoading, send, adopt, ignore } = useAiChat('modeling')

const aiContext = computed<AiContextDTO>(() => ({ ontologyId: ontology.ontologyId, scope: 'modeling' }))

const tabs = [
  { name: 'props', label: '属性面板' },
  { name: 'ai', label: 'AI 助手' },
]
const activeTab = ref('props')

const typeDialog = ref(false)
const typeForm = reactive({
  id: '',
  apiName: '',
  displayName: '',
  pluralName: '',
  description: '',
  status: 'candidate',
})
const creatingType = ref(false)

const propDialog = ref(false)
const propForm = reactive({
  apiName: '',
  displayName: '',
  baseType: 'string',
  required: false,
  isPrimaryKey: false,
  isTitleKey: false,
  sensitive: false,
})
const addingProp = ref(false)

type ResourceKind = 'link' | 'interface' | 'function' | 'action'
const resourceDialog = ref(false)
const resourceKind = ref<ResourceKind>('link')
const savingResource = ref(false)
const resourceForm = reactive({
  apiName: '',
  displayName: '',
  description: '',
  sourceTypeId: '',
  targetTypeId: '',
  cardinality: 'ONE_MANY',
  inverseApiName: '',
  language: 'typescript',
  signature: '',
  timeout: 60,
  paramsText: '[{"name":"contractId","type":"string","required":true}]',
  riskLevel: 'low',
  confirmationRequired: true,
  sideEffects: '',
  status: 'candidate',
})

const importDialog = ref(false)
const importText = ref('')
const importing = ref(false)

const RESOURCE_LABEL: Record<ResourceKind, string> = {
  link: '链接类型',
  interface: '接口',
  function: '函数',
  action: '操作类型',
}

const generating = ref(false)

const candidateCount = computed(() => ontology.candidateTypes.length)
const productionCount = computed(() => ontology.productionTypes.length)

const nodeStats = computed(() => ({
  nodes: ontology.graphNodes.length,
  edges: ontology.graphEdges.length,
}))

const cqTotal = ref(0)

async function loadAll(): Promise<void> {
  const id = (route.params.ontologyId as string) || 'supply-chain'
  await ontology.load(id)
  await Promise.all([validation.loadZones(id), validation.loadDiff(id), validation.loadLatest()])
  try {
    cqTotal.value = (await getCqs()).items.length
  } catch {
    cqTotal.value = 0
  }
}

const flowSteps = computed(() => {
  const types = ontology.objectTypes.length
  const props = ontology.objectTypes.reduce((sum, type) => sum + type.properties.length, 0)
  const links = ontology.linkTypes.length
  const verified = validation.gates.length > 0
  const blocked = validation.gates.some((gate) => gate.status === 'block')
  const published = ontology.objectTypes.some((type) => type.status === 'production')
  return [
    { key: 'cq', no: 1, label: 'CQ 定义', value: cqTotal.value ? `${cqTotal.value} 条` : '待录入', done: cqTotal.value > 0, danger: false },
    { key: 'types', no: 2, label: '对象类型', value: types ? `${types} 个` : '待创建', done: types > 0, danger: false },
    { key: 'props', no: 3, label: '属性', value: props ? `${props} 个` : '待补齐', done: props > 0, danger: false },
    { key: 'links', no: 4, label: '关系', value: links ? `${links} 条` : '待建立', done: links > 0, danger: false },
    {
      key: 'validation',
      no: 5,
      label: '校验闸',
      value: verified ? (blocked ? '有阻断' : '已通过') : '未运行',
      done: verified && !blocked,
      danger: verified && blocked,
    },
    { key: 'publish', no: 6, label: '发布', value: published ? '已发布' : '未发布', done: published, danger: false },
  ]
})

function goFlowStep(key: string): void {
  const id = ontology.ontologyId
  if (key === 'cq') {
    router.push(`/modeling/${id}/cq`)
    return
  }
  if (key === 'types') {
    openTypeDialog()
    return
  }
  if (key === 'props') {
    if (ontology.selectedType) {
      openPropDialog()
    } else {
      ElMessage.info('先在画布或资源树里选中一个对象类型')
    }
    return
  }
  if (key === 'links') {
    openResource('link')
    return
  }
  router.push(`/modeling/${id}/validation`)
}

onMounted(loadAll)

async function onZoneChange(zone: Zone): Promise<void> {
  const allowed = await guardZoneChange(zone)
  if (!allowed) {
    return
  }
  app.setZone(zone)
}

function onTreeSelect(item: ResourceItem): void {
  if (item.kind === 'object' || item.kind === 'candidate') {
    canvas.select(item.id)
    return
  }
  ElMessage.info(`${item.label}（${item.kind}）在建模工作台右侧资源中以只读方式展示`)
}

function onCanvasSelect(nodeId: string): void {
  canvas.select(nodeId)
}

function openTypeDialog(): void {
  Object.assign(typeForm, { id: '', apiName: '', displayName: '', pluralName: '', description: '', status: 'candidate' })
  typeDialog.value = true
}

async function submitType(): Promise<void> {
  if (!typeForm.id || !typeForm.apiName || !typeForm.displayName || !typeForm.pluralName) {
    ElMessage.warning('对象类型 ID、API 名、显示名、复数名均为必填')
    return
  }
  creatingType.value = true
  try {
    const created = await ontology.createObjectType({ ...typeForm })
    ElMessage.success(`已创建候选对象类型：${created.displayName}`)
    typeDialog.value = false
    await validation.loadZones(ontology.ontologyId)
    canvas.select(created.id)
  } finally {
    creatingType.value = false
  }
}

function openPropDialog(): void {
  Object.assign(propForm, {
    apiName: '',
    displayName: '',
    baseType: 'string',
    required: false,
    isPrimaryKey: false,
    isTitleKey: false,
    sensitive: false,
  })
  propDialog.value = true
}

async function submitProp(): Promise<void> {
  const type = ontology.selectedType
  if (!type) {
    return
  }
  if (!propForm.apiName) {
    ElMessage.warning('属性 API 名必填')
    return
  }
  addingProp.value = true
  try {
    await ontology.addProperty(type.id, { ...propForm, displayName: propForm.displayName || propForm.apiName })
    ElMessage.success('属性已添加到当前对象类型')
    propDialog.value = false
  } finally {
    addingProp.value = false
  }
}

function openResource(kind: string): void {
  resourceKind.value = kind as ResourceKind
  Object.assign(resourceForm, {
    apiName: '',
    displayName: '',
    description: '',
    sourceTypeId: ontology.objectTypes[0]?.id ?? '',
    targetTypeId: ontology.objectTypes[1]?.id ?? ontology.objectTypes[0]?.id ?? '',
    cardinality: 'ONE_MANY',
    inverseApiName: '',
    language: 'typescript',
    signature: '',
    timeout: 60,
    paramsText: '[{"name":"contractId","type":"string","required":true}]',
    riskLevel: 'low',
    confirmationRequired: true,
    sideEffects: '',
    status: 'candidate',
  })
  resourceDialog.value = true
}

async function submitResource(): Promise<void> {
  if (!resourceForm.apiName.trim()) {
    ElMessage.warning('资源 API 名必填')
    return
  }
  if (resourceKind.value === 'link' && (!resourceForm.sourceTypeId || !resourceForm.targetTypeId)) {
    ElMessage.warning('链接必须选择源对象类型与目标对象类型')
    return
  }
  savingResource.value = true
  try {
    if (resourceKind.value === 'link') {
      await createLinkType({
        apiName: resourceForm.apiName,
        displayName: resourceForm.displayName || resourceForm.apiName,
        sourceTypeId: resourceForm.sourceTypeId,
        targetTypeId: resourceForm.targetTypeId,
        cardinality: resourceForm.cardinality,
        inverseApiName: resourceForm.inverseApiName || undefined,
        description: resourceForm.description || undefined,
        status: 'candidate',
      })
    } else if (resourceKind.value === 'interface') {
      await createInterface({
        apiName: resourceForm.apiName,
        displayName: resourceForm.displayName || resourceForm.apiName,
        description: resourceForm.description || undefined,
        sharedProperties: [],
        interfaceLinks: [],
        implementations: [],
        status: 'candidate',
      })
    } else if (resourceKind.value === 'function') {
      await createFunction({
        apiName: resourceForm.apiName,
        displayName: resourceForm.displayName || resourceForm.apiName,
        language: resourceForm.language,
        signature: resourceForm.signature || undefined,
        timeout: Number(resourceForm.timeout) || 60,
        description: resourceForm.description || undefined,
        status: 'candidate',
      })
    } else {
      let params: unknown
      try {
        params = JSON.parse(resourceForm.paramsText)
      } catch {
        ElMessage.warning('操作参数必须是合法 JSON 数组')
        return
      }
      if (!Array.isArray(params) || !params.length) {
        ElMessage.warning('操作必须至少声明一个参数')
        return
      }
      await createActionType({
        apiName: resourceForm.apiName,
        displayName: resourceForm.displayName || resourceForm.apiName,
        description: resourceForm.description || undefined,
        params,
        submissionCriteria: [],
        sideEffects: resourceForm.sideEffects
          .split(/[,，\n]/)
          .map((item) => item.trim())
          .filter(Boolean),
        permissions: {},
        confirmationRequired: resourceForm.confirmationRequired,
        riskLevel: resourceForm.riskLevel,
        status: 'candidate',
      })
    }
    ElMessage.success(`${RESOURCE_LABEL[resourceKind.value]}已创建，进入候选区`)
    resourceDialog.value = false
    await Promise.all([ontology.load(ontology.ontologyId), validation.loadZones(ontology.ontologyId)])
  } finally {
    savingResource.value = false
  }
}

function openImport(): void {
  importText.value = ''
  importDialog.value = true
}

async function onImportFile(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (file) {
    importText.value = await file.text()
  }
  input.value = ''
}

async function submitImport(): Promise<void> {
  if (!importText.value.trim()) {
    ElMessage.warning('请粘贴或选择模型 JSON')
    return
  }
  let model: unknown
  try {
    model = JSON.parse(importText.value)
  } catch {
    ElMessage.warning('模型 JSON 解析失败，请检查格式')
    return
  }
  importing.value = true
  try {
    await importModel(ontology.ontologyId, model)
    ElMessage.success('模型资产已导入候选区，需过三闸与签核才能进入生产区')
    importDialog.value = false
    await Promise.all([ontology.load(ontology.ontologyId), validation.loadZones(ontology.ontologyId)])
  } finally {
    importing.value = false
  }
}

async function runGenerate(): Promise<void> {
  generating.value = true
  try {
    const result = await generateCandidates({ source: '建模工作台' })
    ElMessage.success(`已生成 ${result.candidates.length} 个候选，仅进入候选区`)
    await Promise.all([ontology.load(ontology.ontologyId), validation.loadZones(ontology.ontologyId)])
  } finally {
    generating.value = false
  }
}

async function onAdopt(candidateId: string): Promise<void> {
  await adopt(candidateId)
  await Promise.all([ontology.load(ontology.ontologyId), validation.loadZones(ontology.ontologyId)])
}

async function onIgnore(candidateId: string): Promise<void> {
  await ignore(candidateId)
  await ontology.load(ontology.ontologyId)
}

async function onOpenSource(refId: string): Promise<void> {
  await openSource(refId)
}
</script>

<template>
  <div class="workbench fade-in">
    <div class="wb-head">
      <div class="wb-title">
        <h1>{{ ontology.currentOntology?.name ?? '本体空间' }}</h1>
        <span class="mono ver">{{ ontology.currentOntology?.workingVersion ?? 'working' }}</span>
        <ZoneBadge :zone="app.currentZone" :version="ontology.currentOntology?.version ?? undefined" show-dot />
        <OntTag tone="gray">候选 {{ candidateCount }} · 生产 {{ productionCount }}</OntTag>
      </div>
      <div class="wb-actions">
        <ZoneSwitcher :model-value="app.currentZone" @change="onZoneChange" />
        <OntButton size="small" icon="sparkles" :loading="generating" @click="runGenerate">AI 生成候选</OntButton>
        <OntButton size="small" icon="plus" @click="openTypeDialog">新建对象类型</OntButton>
        <el-dropdown trigger="click" @command="openResource">
          <OntButton size="small">新建资源</OntButton>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="link">链接类型</el-dropdown-item>
              <el-dropdown-item command="interface">接口</el-dropdown-item>
              <el-dropdown-item command="function">函数</el-dropdown-item>
              <el-dropdown-item command="action">操作类型</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <OntButton size="small" icon="upload" @click="openImport">导入模型</OntButton>
      </div>
    </div>

    <div class="flow-bar">
      <div class="flow-track">
        <template v-for="(item, index) in flowSteps" :key="item.key">
          <button
            type="button"
            class="flow-step"
            :class="{ done: item.done, danger: item.danger }"
            @click="goFlowStep(item.key)"
          >
            <span class="flow-no">{{ item.no }}</span>
            <span class="flow-text">
              <b>{{ item.label }}</b>
              <small>{{ item.value }}</small>
            </span>
          </button>
          <span v-if="index < flowSteps.length - 1" class="flow-arrow">→</span>
        </template>
      </div>
      <span class="flow-hint">先写 CQ，再建类型、补属性、连关系，最后跑校验闸并三区签核发布</span>
    </div>

    <div class="wb-body">
      <aside class="col tree">
        <div class="col-head">
          <span>模型资源</span>
          <span class="mono">{{ ontology.resources.length }} 组</span>
        </div>
        <div class="col-scroll">
          <ObjectTree :ontology-id="ontology.ontologyId" :selected-id="canvas.selectedNodeId" @select="onTreeSelect" />
        </div>
        <div class="tree-foot">
          <OntIcon name="shield" :size="11" />
          生产区只读；候选与评审产物需人工确认
        </div>
      </aside>

      <section class="col canvas-col">
        <div class="canvas-bar">
          <div class="cb-left">
            <OntTag tone="p" size="small">画布 · {{ nodeStats.nodes }} 节点</OntTag>
            <OntTag tone="t" size="small">{{ nodeStats.edges }} 条链接</OntTag>
            <span class="hint">节点为真实业务对象，候选以虚线标识</span>
          </div>
          <div class="cb-right">
            <button type="button" class="mini" :class="{ on: canvas.showCandidates }" @click="canvas.toggleCandidates()">
              {{ canvas.showCandidates ? '隐藏候选' : '显示候选' }}
            </button>
            <button type="button" class="mini" @click="canvas.fitView()">适配视图</button>
          </div>
        </div>
        <OntologyCanvas
          :nodes="ontology.graphNodes"
          :edges="ontology.graphEdges"
          :selected-id="canvas.selectedNodeId"
          :show-candidates="canvas.showCandidates"
          @select="onCanvasSelect"
        />
        <div class="canvas-foot">
          <span>当前选中：<b>{{ ontology.selectedType?.displayName ?? '未选择' }}</b></span>
          <span class="mono">{{ ontology.selectedType?.apiName }}</span>
          <span class="rule">规则：模型输出只进候选区 → 过三闸进评审区 → 签核后写入生产区</span>
        </div>
      </section>

      <aside class="col inspector">
        <OntTabs v-model="activeTab" :items="tabs" small class="insp-tabs">
          <template #props>
            <div class="insp-body">
              <PropertyPanel :object-type="ontology.selectedType" @edit-schema="openPropDialog" />
              <OntEmpty v-if="ontology.loading" compact description="正在加载模型…" />
            </div>
          </template>
          <template #ai>
            <div class="ai-body">
              <AiAssistantPanel
                :context="aiContext"
                :messages="messages"
                :loading="aiLoading"
                @send="send"
                @adopt-candidate="onAdopt"
                @ignore-candidate="onIgnore"
                @open-source="onOpenSource($event.refId)"
              />
            </div>
          </template>
        </OntTabs>
      </aside>
    </div>

    <el-dialog v-model="typeDialog" title="新建对象类型（进入候选区）" width="520px">
      <el-form label-width="96px" label-position="left">
        <el-form-item label="类型 ID" required>
          <el-input v-model="typeForm.id" placeholder="如：payment-term（小写字母与短横线）" />
        </el-form-item>
        <el-form-item label="API 名" required>
          <el-input v-model="typeForm.apiName" placeholder="如：PaymentTerm（PascalCase）" />
        </el-form-item>
        <el-form-item label="显示名" required>
          <el-input v-model="typeForm.displayName" placeholder="如：付款条件" />
        </el-form-item>
        <el-form-item label="复数名" required>
          <el-input v-model="typeForm.pluralName" placeholder="如：付款条件列表" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="typeForm.description" type="textarea" :rows="3" placeholder="先写清它要回答的 CQ，再倒推属性与关系" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="typeDialog = false">取消</el-button>
        <el-button type="primary" :loading="creatingType" @click="submitType">创建候选</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="propDialog" title="新增属性" width="460px">
      <el-form label-width="90px" label-position="left">
        <el-form-item label="属性 API" required>
          <el-input v-model="propForm.apiName" placeholder="如：termDays（camelCase）" />
        </el-form-item>
        <el-form-item label="显示名">
          <el-input v-model="propForm.displayName" placeholder="如：账期天数" />
        </el-form-item>
        <el-form-item label="基础类型">
          <el-select v-model="propForm.baseType" style="width: 100%">
            <el-option v-for="t in ['string', 'int', 'decimal', 'date', 'enum', 'boolean', 'ref', 'media']" :key="t" :label="t" :value="t" />
          </el-select>
        </el-form-item>
        <el-form-item label="必填">
          <el-switch v-model="propForm.required" />
        </el-form-item>
        <el-form-item label="主键">
          <el-switch v-model="propForm.isPrimaryKey" />
          <span class="form-hint">每个对象类型应有且仅有一个主键</span>
        </el-form-item>
        <el-form-item label="标题字段">
          <el-switch v-model="propForm.isTitleKey" />
          <span class="form-hint">用于对象卡片与关联展示</span>
        </el-form-item>
        <el-form-item label="敏感字段">
          <el-switch v-model="propForm.sensitive" />
          <span class="form-hint">无 read:sensitive 权限时从结果中剔除</span>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="propDialog = false">取消</el-button>
        <el-button type="primary" :loading="addingProp" @click="submitProp">添加</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="resourceDialog" :title="`新建${RESOURCE_LABEL[resourceKind]}（候选区）`" width="560px">
      <el-form label-width="100px" label-position="left">
        <el-form-item label="API 名" required>
          <el-input v-model="resourceForm.apiName" :placeholder="resourceKind === 'link' ? 'hasOwner（camelCase）' : 'queryContracts'" />
        </el-form-item>
        <el-form-item label="显示名">
          <el-input v-model="resourceForm.displayName" placeholder="面向业务人员的名称" />
        </el-form-item>
        <template v-if="resourceKind === 'link'">
          <el-form-item label="源对象类型" required>
            <el-select v-model="resourceForm.sourceTypeId" style="width: 100%">
              <el-option
                v-for="type in ontology.objectTypes"
                :key="type.id"
                :label="`${type.displayName ?? type.label}（${type.status}）`"
                :value="type.id"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="目标对象类型" required>
            <el-select v-model="resourceForm.targetTypeId" style="width: 100%">
              <el-option
                v-for="type in ontology.objectTypes"
                :key="type.id"
                :label="`${type.displayName ?? type.label}（${type.status}）`"
                :value="type.id"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="基数">
            <el-select v-model="resourceForm.cardinality" style="width: 100%">
              <el-option label="一对一 ONE_ONE" value="ONE_ONE" />
              <el-option label="一对多 ONE_MANY" value="ONE_MANY" />
              <el-option label="多对一 MANY_ONE" value="MANY_ONE" />
              <el-option label="多对多 MANY_MANY（需映射表）" value="MANY_MANY" />
            </el-select>
          </el-form-item>
          <el-form-item label="逆属性">
            <el-input v-model="resourceForm.inverseApiName" placeholder="如：ownedBy；缺省会触发反模式告警" />
          </el-form-item>
        </template>
        <template v-else-if="resourceKind === 'function'">
          <el-form-item label="语言">
            <el-select v-model="resourceForm.language" style="width: 100%">
              <el-option label="TypeScript" value="typescript" />
              <el-option label="Python" value="python" />
            </el-select>
          </el-form-item>
          <el-form-item label="签名">
            <el-input v-model="resourceForm.signature" placeholder="如：(contractId: string) => Promise<boolean>" />
          </el-form-item>
          <el-form-item label="超时（秒）">
            <el-input v-model.number="resourceForm.timeout" type="number" />
          </el-form-item>
        </template>
        <template v-else-if="resourceKind === 'action'">
          <el-form-item label="参数契约" required>
            <el-input
              v-model="resourceForm.paramsText"
              type="textarea"
              :rows="4"
              placeholder='[{"name":"contractId","type":"string","required":true}]'
            />
          </el-form-item>
          <el-form-item label="风险等级">
            <el-select v-model="resourceForm.riskLevel" style="width: 100%">
              <el-option label="低（low）" value="low" />
              <el-option label="中（medium）" value="medium" />
              <el-option label="高（high，必须二次确认）" value="high" />
            </el-select>
          </el-form-item>
          <el-form-item label="二次确认">
            <el-switch v-model="resourceForm.confirmationRequired" />
          </el-form-item>
          <el-form-item label="副作用">
            <el-input v-model="resourceForm.sideEffects" placeholder="逗号分隔，如：终止合同, 通知法务" />
          </el-form-item>
        </template>
        <el-form-item label="描述">
          <el-input v-model="resourceForm.description" type="textarea" :rows="2" placeholder="说明业务含义、使用边界与审计要求" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="resourceDialog = false">取消</el-button>
        <el-button type="primary" :loading="savingResource" @click="submitResource">创建候选</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="importDialog" title="导入模型资产（进入候选区）" width="620px">
      <div class="note" style="margin-bottom: 10px">
        支持平台内部 JSON 资产；TTL / SHACL 请先在 Protégé 校验。导入产物只进候选区，仍需三闸与专家签核。
      </div>
      <input type="file" accept=".json,application/json" class="file-input" @change="onImportFile" />
      <el-input
        v-model="importText"
        type="textarea"
        :rows="10"
        placeholder='{"objectTypes":[{"apiName":"Contract", ...}],"linkTypes":[...],"cqs":[...]}'
      />
      <template #footer>
        <el-button @click="importDialog = false">取消</el-button>
        <el-button type="primary" :loading="importing" @click="submitImport">导入候选区</el-button>
      </template>
    </el-dialog>

    <OntDrawer v-model="sourceDrawerOpen" title="原文依据（来源溯源）" :width="480">
      <template v-if="activeSource">
        <div class="src-head">
          <b>{{ activeSource.title }}</b>
          <OntTag tone="t" size="small">置信度 {{ activeSource.confidence.toFixed(2) }}</OntTag>
        </div>
        <div class="src-meta mono">{{ offsetLabel(activeSource) }}</div>
        <blockquote class="snippet">{{ evidenceText(activeSource) }}</blockquote>
        <div class="src-hint">
          片段定位：doc {{ activeSource.docId }} / chunk {{ activeSource.chunkId }} / offset
          {{ activeSource.offsetStart }}-{{ activeSource.offsetEnd }}
        </div>
      </template>
      <OntEmpty v-else description="尚未选择来源引用" />
    </OntDrawer>
  </div>
</template>

<style scoped>
.form-hint {
  margin-left: 8px;
  font-size: 10px;
  color: var(--color-text-3);
}
.flow-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  border: 1px solid var(--color-border-2);
  border-radius: 10px;
  background: linear-gradient(90deg, rgba(79, 70, 229, 0.05), rgba(79, 70, 229, 0) 55%), #fff;
  padding: 8px 12px;
  margin-bottom: 12px;
}
.flow-track {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.flow-step {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  border: 1px solid var(--color-border-2);
  background: #fff;
  border-radius: 8px;
  padding: 5px 9px;
  cursor: pointer;
  font-family: inherit;
}
.flow-step:hover {
  border-color: var(--color-primary);
}
.flow-step.done {
  border-color: rgba(16, 185, 129, 0.45);
  background: rgba(16, 185, 129, 0.06);
}
.flow-step.danger {
  border-color: rgba(239, 68, 68, 0.5);
  background: rgba(239, 68, 68, 0.06);
}
.flow-no {
  width: 17px;
  height: 17px;
  border-radius: 5px;
  background: var(--color-bg);
  color: var(--color-text-3);
  font-size: 9.5px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.flow-step.done .flow-no {
  background: #10b981;
  color: #fff;
}
.flow-step.danger .flow-no {
  background: #ef4444;
  color: #fff;
}
.flow-text {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  line-height: 1.25;
}
.flow-text b {
  font-size: 11px;
  font-weight: 600;
  color: var(--color-text-1);
}
.flow-text small {
  font-size: 9.5px;
  color: var(--color-text-3);
}
.flow-arrow {
  color: var(--color-text-3);
  font-size: 10px;
}
.flow-hint {
  font-size: 10px;
  color: var(--color-text-3);
}
.workbench {
  display: flex;
  flex-direction: column;
  height: calc(100vh - var(--header-h) - 200px);
  min-height: 600px;
}
.wb-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 14px;
}
.wb-title {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.wb-title h1 {
  font-size: 19px;
  font-weight: 700;
  letter-spacing: -0.3px;
}
.ver {
  font-size: 10px;
  color: var(--color-text-3);
}
.wb-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.wb-body {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: 232px minmax(0, 1fr) 330px;
  gap: 12px;
}
.col {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.col-head {
  padding: 12px 14px;
  border-bottom: 1px solid var(--color-border-2);
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11px;
  font-weight: 700;
  color: var(--color-text-2);
}
.col-head .mono {
  color: var(--color-text-3);
  font-size: 10px;
  font-weight: 400;
}
.col-scroll {
  flex: 1;
  overflow-y: auto;
  padding: 8px 10px;
}
.tree-foot {
  border-top: 1px solid var(--color-border-2);
  padding: 9px 12px;
  font-size: 9.5px;
  color: var(--color-text-3);
  display: flex;
  gap: 5px;
  align-items: center;
}
.canvas-col {
  padding: 0;
}
.canvas-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 12px;
  border-bottom: 1px solid var(--color-border-2);
  flex-wrap: wrap;
}
.cb-left {
  display: flex;
  align-items: center;
  gap: 6px;
}
.hint {
  font-size: 9.5px;
  color: var(--color-text-3);
}
.cb-right {
  display: flex;
  gap: 4px;
}
.mini {
  border: 1px solid var(--color-border);
  background: var(--color-surface);
  color: var(--color-text-2);
  font-size: 10px;
  border-radius: 6px;
  padding: 3px 8px;
  cursor: pointer;
  font-family: inherit;
}
.mini:hover,
.mini.on {
  border-color: var(--color-primary);
  color: var(--color-primary);
}
.canvas-foot {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 12px;
  border-top: 1px solid var(--color-border-2);
  font-size: 10px;
  color: var(--color-text-2);
  flex-wrap: wrap;
}
.canvas-foot .mono {
  color: var(--color-text-3);
}
.rule {
  margin-left: auto;
  font-size: 9.5px;
  color: var(--color-text-3);
}
.inspector {
  padding: 6px 12px 12px;
}
.insp-tabs {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.insp-body {
  overflow-y: auto;
  height: calc(100vh - var(--header-h) - 275px);
  min-height: 300px;
  padding: 4px 2px;
}
.ai-body {
  height: calc(100vh - var(--header-h) - 275px);
  min-height: 300px;
  display: flex;
  flex-direction: column;
}
.file-input {
  display: block;
  margin-bottom: 9px;
  font-size: 10.5px;
  color: var(--color-text-2);
}
.file-input::file-selector-button {
  border: 1px solid var(--color-border);
  background: var(--color-surface);
  color: var(--color-text-2);
  border-radius: 6px;
  padding: 4px 10px;
  font-size: 10px;
  cursor: pointer;
  margin-right: 8px;
  font-family: inherit;
}
.src-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.src-meta {
  margin-top: 6px;
  font-size: 10px;
  color: var(--color-text-3);
}
.snippet {
  margin-top: 12px;
  background: var(--color-warn-bg);
  border-left: 3px solid var(--color-warn);
  border-radius: 6px;
  padding: 10px 12px;
  font-size: 11.5px;
  line-height: 1.8;
  color: var(--color-text);
  white-space: pre-wrap;
}
.src-hint {
  margin-top: 10px;
  font-size: 9.5px;
  color: var(--color-text-3);
}
@media (max-width: 1280px) {
  .wb-body {
    grid-template-columns: 200px minmax(0, 1fr) 300px;
  }
}
@media (max-width: 1000px) {
  .workbench {
    height: auto;
  }
  .wb-body {
    grid-template-columns: 1fr;
  }
  .col-scroll,
  .insp-body,
  .ai-body {
    height: auto;
    max-height: 420px;
  }
  .canvas-col {
    min-height: 460px;
  }
}
</style>
