<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import OntButton from '@/components/base/OntButton.vue'
import OntTag from '@/components/base/OntTag.vue'
import OntStatCard from '@/components/base/OntStatCard.vue'
import OntScoreBar from '@/components/base/OntScoreBar.vue'
import OntGauge from '@/components/base/OntGauge.vue'
import OntCode from '@/components/base/OntCode.vue'
import OntEmpty from '@/components/base/OntEmpty.vue'
import OntDrawer from '@/components/base/OntDrawer.vue'
import ConfidenceTag from '@/components/business/common/ConfidenceTag.vue'
import { useCqStore } from '@/stores/cq'
import { createCq } from '@/api/cq'
import { useSourceTrace } from '@/composables/useSourceTrace'
import type { CqDTO, CqProposalDTO, CqType } from '@/types/cq'

const router = useRouter()
const cq = useCqStore()
const { activeRef, drawerOpen, open: openSource, offsetLabel, evidenceText } = useSourceTrace()

const typeFilter = ref<'ALL' | CqType>('ALL')
const keyword = ref('')
const proposals = ref<CqProposalDTO[]>([])
const proposalNote = ref('')
const proposalDialog = ref(false)
const createDialog = ref(false)
const creating = ref(false)
const createForm = reactive<{
  question: string
  type: CqType
  linkedElements: string[]
  sourceRequirement: string
}>({ question: '', type: 'SINGLE', linkedElements: [], sourceRequirement: '' })

const elementOptions = computed(() => {
  const names = new Set<string>()
  for (const item of cq.items) {
    for (const element of item.linkedElements) {
      names.add(element)
    }
  }
  return [...names]
})

const TYPE_LABEL: Record<CqType, string> = {
  SINGLE: '单跳事实',
  MULTI: '多跳关系',
  AGGREGATE: '聚合指标',
  CONSTRAINT: '约束校验',
}
const TYPE_TONE: Record<CqType, 'b' | 't' | 'p' | 'o'> = {
  SINGLE: 'b',
  MULTI: 't',
  AGGREGATE: 'p',
  CONSTRAINT: 'o',
}

const typeKeys = Object.keys(TYPE_LABEL) as CqType[]

const filters = computed(() => {
  const counts: Record<string, number> = { ALL: cq.items.length }
  for (const type of typeKeys) {
    counts[type] = cq.items.filter((item) => item.type === type).length
  }
  return counts
})

const filtered = computed(() =>
  cq.items.filter((item) => {
    if (typeFilter.value !== 'ALL' && item.type !== typeFilter.value) {
      return false
    }
    if (keyword.value && !item.question.includes(keyword.value)) {
      return false
    }
    return true
  }),
)

const selected = computed<CqDTO | null>(() => cq.selectedCq)
const suggestion = computed(() => selected.value?.suggestion ?? null)
const gapCount = computed(() => cq.items.filter((item) => item.coverage < cq.threshold).length)
const selectedMissing = computed(() => (selected.value?.path ?? []).filter((step) => step.status === 'missing'))

function select(cqId: string): void {
  cq.select(cqId)
}

function stepTone(status: string): 'g' | 'o' | 'r' {
  if (status === 'ok') return 'g'
  if (status === 'partial') return 'o'
  return 'r'
}

function stepLabel(status: string): string {
  if (status === 'ok') return '已覆盖'
  if (status === 'partial') return '部分覆盖'
  return '缺失'
}

onMounted(async () => {
  await cq.load()
})

async function runCoverage(): Promise<void> {
  if (!selected.value) {
    return
  }
  const updated = await cq.runCoverage(selected.value.id)
  ElMessage.success(`覆盖度评估完成：${updated.coverage}%`)
}

async function adoptSuggestion(): Promise<void> {
  if (!selected.value) {
    return
  }
  const updated = await cq.adoptSuggestion(selected.value.id)
  ElMessage.success(`已采纳建模建议，覆盖度提升至 ${updated.coverage}%`)
}

async function generateProposals(): Promise<void> {
  const result = await cq.generate()
  proposals.value = result
  proposalNote.value = 'AI 只输出候选 CQ，需人工确认后入库；CQ 同时作为回归测试用例。'
  proposalDialog.value = true
}

function openCreate(): void {
  Object.assign(createForm, { question: '', type: 'SINGLE', linkedElements: [], sourceRequirement: '' })
  createDialog.value = true
}

async function submitCreate(): Promise<void> {
  if (!createForm.question.trim()) {
    ElMessage.warning('请填写 CQ 问题文本')
    return
  }
  creating.value = true
  try {
    const created = await createCq({
      question: createForm.question.trim(),
      type: createForm.type,
      linkedElements: [...createForm.linkedElements],
      sourceRequirement: createForm.sourceRequirement.trim(),
    })
    await cq.load()
    cq.select(created.id)
    createDialog.value = false
    ElMessage.success(`CQ 已创建：${created.id}，覆盖度为基线值，请评估并补建模`)
  } finally {
    creating.value = false
  }
}

async function createFromProposal(proposal: CqProposalDTO): Promise<void> {
  await createCq({
    question: proposal.question,
    type: proposal.type,
    linkedElements: proposal.linkedElements,
  })
  ElMessage.success('候选 CQ 已入库，进入待评估状态')
  await cq.load()
}

async function previewSource(): Promise<void> {
  if (!selected.value) {
    return
  }
  const refId = 'ref-1'
  await openSource(refId)
}
</script>

<template>
  <div class="fade-in">
    <div class="page-head">
      <div>
        <h1>CQ 覆盖度</h1>
        <p>能力问题驱动建模：CQ 既是建模起点，也是验收回归测试集</p>
      </div>
      <div class="actions">
        <OntButton icon="plus" @click="openCreate">新建 CQ</OntButton>
        <OntButton icon="sparkles" @click="generateProposals">AI 生成 CQ 候选</OntButton>
        <OntButton type="primary" icon="validation" :loading="cq.running" @click="runCoverage">评估选中 CQ</OntButton>
        <OntButton @click="router.push('/modeling/supply-chain')">返回工作台</OntButton>
      </div>
    </div>

    <div class="stat-grid">
      <OntStatCard label="整体覆盖度" :value="cq.coverage + '%'" :delta="`验收阈值 ${cq.threshold}%`" icon="cq" tone="primary" />
      <OntStatCard label="CQ 总数" :value="cq.items.length" delta="含单跳 / 多跳 / 聚合 / 约束" icon="object" tone="teal" />
      <OntStatCard label="低于阈值" :value="gapCount" delta="需补建模或补数据" icon="warning" tone="warn" warn />
      <OntStatCard label="建议可采纳" :value="cq.items.filter((i) => i.suggestion).length" delta="AI 建议只进候选区" icon="candidate" tone="info" />
    </div>

    <div class="cq-grid">
      <section class="panel list-panel">
        <div class="panel-head">
          <span>CQ 清单</span>
          <span class="mono">{{ filtered.length }} / {{ cq.items.length }}</span>
        </div>
        <div class="filters">
          <button type="button" class="chip" :class="{ on: typeFilter === 'ALL' }" @click="typeFilter = 'ALL'">
            全部 {{ filters.ALL }}
          </button>
          <button
            v-for="type in typeKeys"
            :key="type"
            type="button"
            class="chip"
            :class="{ on: typeFilter === type }"
            @click="typeFilter = type"
          >
            {{ TYPE_LABEL[type] }} {{ filters[type] }}
          </button>
        </div>
        <div class="search">
          <input v-model="keyword" type="search" placeholder="搜索 CQ 问题…" aria-label="搜索 CQ" />
        </div>
        <div class="list">
          <button
            v-for="item in filtered"
            :key="item.id"
            type="button"
            class="cq-item"
            :class="{ sel: item.id === cq.selectedCqId }"
            @click="select(item.id)"
          >
            <div class="qi-head">
              <span class="mono id">{{ item.id }}</span>
              <OntTag :tone="TYPE_TONE[item.type]" size="small">{{ TYPE_LABEL[item.type] }}</OntTag>
            </div>
            <div class="qi-q">{{ item.question }}</div>
            <div class="qi-score">
              <OntScoreBar :value="item.coverage" :show-label="false" />
              <b :class="{ low: item.coverage < cq.threshold }">{{ item.coverage }}%</b>
            </div>
          </button>
          <OntEmpty v-if="!filtered.length" compact description="没有匹配的 CQ；可尝试 AI 生成候选" />
        </div>
      </section>

      <section class="panel detail-panel">
        <template v-if="selected">
          <div class="detail-head">
            <div>
              <div class="mono id">{{ selected.id }}</div>
              <h2>{{ selected.question }}</h2>
              <div class="meta">
                <OntTag :tone="TYPE_TONE[selected.type]" size="small">{{ selected.typeLabel ?? TYPE_LABEL[selected.type] }}</OntTag>
                <OntTag tone="gray" size="small">阈值 {{ cq.threshold }}%</OntTag>
                <OntTag :tone="selected.coverage >= cq.threshold ? 'g' : 'o'" size="small">当前 {{ selected.coverage }}%</OntTag>
              </div>
            </div>
            <div class="head-right">
              <OntGauge :value="selected.coverage" label="覆盖度" :size="86" />
            </div>
          </div>

          <div class="sub-label">关联模型元素</div>
          <div class="elements">
            <span v-for="element in selected.linkedElements" :key="element" class="el mono">{{ element }}</span>
            <span v-if="!selected.linkedElements.length" class="muted">尚未关联元素</span>
          </div>

          <div class="sub-label">覆盖路径（逐跳评估）</div>
          <div class="path">
            <div v-for="(step, index) in selected.path" :key="index" class="step">
              <span class="idx">{{ index + 1 }}</span>
              <div class="step-main">
                <b>{{ step.label }}</b>
                <span class="detail">{{ step.detail }}</span>
              </div>
              <span v-if="step.weight !== undefined" class="weight mono">w{{ step.weight }}</span>
              <OntTag :tone="stepTone(step.status)" size="small">{{ stepLabel(step.status) }}</OntTag>
            </div>
            <OntEmpty v-if="!selected.path.length" compact description="该 CQ 尚未配置覆盖路径" />
          </div>

          <div v-if="suggestion" class="suggest">
            <div class="sug-head">
              <b>AI 建模建议</b>
              <ConfidenceTag :value="suggestion.expectedCoverage / 100" label="预期覆盖" />
            </div>
            <p>{{ suggestion.text }}</p>
            <div class="sug-actions">
              <OntButton size="small" type="primary" @click="adoptSuggestion">采纳建议（进入候选/评审区）</OntButton>
              <OntButton size="small" @click="previewSource">查看来源</OntButton>
            </div>
          </div>

          <div class="sub-label">等效 SKOS / SPARQL（只读回放）</div>
          <OntCode :code="selected.sparql || '# 该 CQ 尚未生成可回放查询，请补充关联元素后重试'" language="sparql" />

          <div class="detail-foot">
            <span>来源需求：{{ selected.sourceRequirement || '未标注' }}</span>
            <span v-if="selectedMissing.length" class="warn">缺口 {{ selectedMissing.length }} 跳，建议补建关系</span>
            <OntButton size="small" @click="router.push('/modeling/supply-chain')">去建模补缺口</OntButton>
          </div>
        </template>
        <OntEmpty v-else description="从左侧选择一个 CQ，查看覆盖路径与建模建议" />
      </section>
    </div>

    <el-dialog v-model="createDialog" title="新建 CQ（能力问题）" width="560px">
      <div class="note" style="margin-bottom: 10px">
        CQ 是建模起点也是回归测试用例：先用业务语言写清问题，再倒推对象、属性与关系；新建后覆盖度为基线值。
      </div>
      <el-form label-width="82px" label-position="left">
        <el-form-item label="问题" required>
          <el-input
            v-model="createForm.question"
            type="textarea"
            :rows="3"
            placeholder="如：某个合同当前由谁负责，依据哪条付款条件？"
          />
        </el-form-item>
        <el-form-item label="类型">
          <el-select v-model="createForm.type" style="width: 100%">
            <el-option v-for="type in typeKeys" :key="type" :label="`${TYPE_LABEL[type]}（${type}）`" :value="type" />
          </el-select>
        </el-form-item>
        <el-form-item label="关联元素">
          <el-select
            v-model="createForm.linkedElements"
            multiple
            filterable
            allow-create
            default-first-option
            style="width: 100%"
            placeholder="选择已有对象/链接 API 名，或直接输入"
          >
            <el-option v-for="element in elementOptions" :key="element" :label="element" :value="element" />
          </el-select>
        </el-form-item>
        <el-form-item label="来源需求">
          <el-input v-model="createForm.sourceRequirement" placeholder="如：合同履约管理办法 3.2 节" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialog = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="submitCreate">创建 CQ</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="proposalDialog" title="AI 生成的 CQ 候选（需人工确认）" width="680px">
      <div class="note">{{ proposalNote }}</div>
      <div class="proposal-list">
        <article v-for="proposal in proposals" :key="proposal.id" class="proposal">
          <div class="p-head">
            <OntTag :tone="TYPE_TONE[proposal.type]" size="small">{{ TYPE_LABEL[proposal.type] }}</OntTag>
            <ConfidenceTag :value="proposal.confidence" />
            <span class="mono p-id">{{ proposal.id }}</span>
          </div>
          <p class="p-q">{{ proposal.question }}</p>
          <div class="p-why">{{ proposal.rationale }}</div>
          <div class="p-foot">
            <span class="els mono">{{ proposal.linkedElements.join(' · ') }}</span>
            <OntButton size="small" @click="createFromProposal(proposal)">纳入 CQ 清单</OntButton>
          </div>
        </article>
      </div>
      <template #footer>
        <el-button @click="proposalDialog = false">关闭</el-button>
      </template>
    </el-dialog>

    <OntDrawer v-model="drawerOpen" title="原文依据" :width="460">
      <template v-if="activeRef">
        <b>{{ activeRef.title }}</b>
        <div class="src-meta mono">{{ offsetLabel(activeRef) }}</div>
        <blockquote class="snippet">{{ evidenceText(activeRef) }}</blockquote>
      </template>
      <OntEmpty v-else description="尚未选择来源引用" />
    </OntDrawer>
  </div>
</template>

<style scoped>
.stat-grid {
  display: grid;
  gap: 14px;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  margin-bottom: 16px;
}
.cq-grid {
  display: grid;
  gap: 14px;
  grid-template-columns: 360px minmax(0, 1fr);
  align-items: start;
}
.panel {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  min-width: 0;
}
.list-panel {
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 13px 16px;
  border-bottom: 1px solid var(--color-border-2);
  font-size: 12px;
  font-weight: 700;
}
.panel-head .mono {
  font-size: 10px;
  color: var(--color-text-3);
  font-weight: 400;
}
.filters {
  display: flex;
  gap: 5px;
  flex-wrap: wrap;
  padding: 10px 12px 0;
}
.chip {
  border: 1px solid var(--color-border);
  background: var(--color-surface);
  color: var(--color-text-2);
  border-radius: 20px;
  font-size: 10px;
  padding: 3px 9px;
  cursor: pointer;
  font-family: inherit;
}
.chip.on {
  background: var(--color-primary-bg);
  border-color: var(--color-primary);
  color: var(--color-primary);
  font-weight: 600;
}
.search {
  padding: 8px 12px;
}
.search input {
  width: 100%;
  border: 1px solid var(--color-border);
  background: var(--color-bg);
  border-radius: 7px;
  padding: 6px 9px;
  font-size: 11px;
  outline: none;
  font-family: inherit;
}
.search input:focus {
  border-color: var(--color-primary);
}
.list {
  border-top: 1px solid var(--color-border-2);
  max-height: 560px;
  overflow-y: auto;
  padding: 6px;
}
.cq-item {
  display: block;
  width: 100%;
  text-align: left;
  border: 1px solid transparent;
  background: transparent;
  border-radius: 8px;
  padding: 9px 10px;
  cursor: pointer;
  font-family: inherit;
  margin-bottom: 4px;
}
.cq-item:hover {
  background: var(--color-surface-2);
}
.cq-item.sel {
  background: var(--color-primary-bg);
  border-color: #c7d2fe;
}
.qi-head {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 4px;
}
.id {
  font-size: 9.5px;
  color: var(--color-text-3);
}
.qi-q {
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--color-text);
}
.qi-score {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
}
.qi-score b {
  font-size: 10px;
  color: var(--color-success);
}
.qi-score b.low {
  color: var(--color-warn);
}
.detail-panel {
  padding: 18px 20px;
}
.detail-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}
.detail-head h2 {
  font-size: 16px;
  margin: 5px 0 8px;
  line-height: 1.5;
}
.meta {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.head-right {
  flex: 0 0 auto;
}
.sub-label {
  font-size: 10px;
  letter-spacing: 0.8px;
  color: var(--color-text-3);
  font-weight: 700;
  text-transform: uppercase;
  margin: 18px 0 8px;
}
.elements {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}
.el {
  font-size: 10px;
  background: var(--color-bg);
  border: 1px solid var(--color-border-2);
  border-radius: 5px;
  padding: 2px 7px;
  color: var(--color-text-2);
}
.path {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.step {
  display: flex;
  align-items: center;
  gap: 10px;
  border: 1px solid var(--color-border-2);
  background: var(--color-surface-2);
  border-radius: 8px;
  padding: 8px 11px;
}
.idx {
  width: 20px;
  height: 20px;
  border-radius: 6px;
  background: var(--color-primary-bg);
  color: var(--color-primary);
  font-size: 10px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 20px;
}
.step-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.step-main b {
  font-size: 11.5px;
}
.detail {
  font-size: 10px;
  color: var(--color-text-3);
}
.weight {
  font-size: 9px;
  color: var(--color-text-3);
}
.suggest {
  margin-top: 16px;
  background: var(--color-teal-bg);
  border: 1px dashed var(--color-teal);
  border-radius: 9px;
  padding: 12px 14px;
}
.sug-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11.5px;
  color: var(--color-teal);
}
.suggest p {
  margin-top: 7px;
  font-size: 11.5px;
  line-height: 1.8;
  color: var(--color-text);
}
.sug-actions {
  display: flex;
  gap: 6px;
  margin-top: 9px;
}
.detail-foot {
  margin-top: 16px;
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 10px;
  color: var(--color-text-3);
}
.detail-foot .warn {
  color: var(--color-warn);
}
.detail-foot .el-button {
  margin-left: auto;
}
.proposal-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 420px;
  overflow-y: auto;
}
.proposal {
  border: 1px solid var(--color-border-2);
  border-radius: 8px;
  padding: 11px 13px;
  background: var(--color-surface-2);
}
.p-head {
  display: flex;
  align-items: center;
  gap: 7px;
}
.p-id {
  margin-left: auto;
  font-size: 9px;
  color: var(--color-text-3);
}
.p-q {
  margin-top: 7px;
  font-size: 12px;
  font-weight: 600;
}
.p-why {
  margin-top: 3px;
  font-size: 10.5px;
  color: var(--color-text-2);
}
.p-foot {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
}
.els {
  font-size: 9px;
  color: var(--color-text-3);
  flex: 1;
  min-width: 0;
}
.src-meta {
  margin-top: 6px;
  font-size: 10px;
  color: var(--color-text-3);
}
.snippet {
  margin-top: 10px;
  background: var(--color-warn-bg);
  border-left: 3px solid var(--color-warn);
  border-radius: 6px;
  padding: 10px 12px;
  font-size: 11.5px;
  line-height: 1.8;
  white-space: pre-wrap;
}
@media (max-width: 1200px) {
  .stat-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .cq-grid {
    grid-template-columns: 1fr;
  }
  .list {
    max-height: 380px;
  }
}
</style>
