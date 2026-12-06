<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import OntButton from '@/components/base/OntButton.vue'
import OntTag from '@/components/base/OntTag.vue'
import OntCode from '@/components/base/OntCode.vue'
import OntEmpty from '@/components/base/OntEmpty.vue'
import OntIcon from '@/components/base/OntIcon.vue'
import { runCypher, runSparql, type CompiledQueryDTO } from '@/api/query'
import { useCqStore } from '@/stores/cq'

type Dialect = 'cypher' | 'sparql'

interface QueryTemplate {
  id: string
  title: string
  desc: string
  dialect: Dialect
  code: string
  params?: Record<string, string>
}

const cq = useCqStore()

const dialect = ref<Dialect>('cypher')
const code = ref('')
const paramsText = ref('{\n  "caseNo": "A2026-0001"\n}')
const running = ref(false)
const result = ref<CompiledQueryDTO | null>(null)
const error = ref('')
const gutterEl = ref<HTMLDivElement | null>(null)

function syncScroll(event: Event): void {
  if (gutterEl.value) {
    gutterEl.value.scrollTop = (event.target as HTMLElement).scrollTop
  }
}

const templates: QueryTemplate[] = [
  {
    id: 'case-360',
    title: '案件 360 视图',
    desc: '按案件编号取单条实例，验证主键与基础属性；生产环境强制 LIMIT',
    dialect: 'cypher',
    code: `MATCH (c:Case) WHERE c.caseNo = $caseNo
RETURN c.caseNo, c.caseName, c.caseCategory, c.caseStatus, c.district
LIMIT 50`,
    params: { caseNo: 'A2026-0001' },
  },
  {
    id: 'suspect-filter',
    title: '高危嫌疑人筛查',
    desc: '按属性过滤嫌疑人，验证字段类型与敏感字段剔除规则',
    dialect: 'cypher',
    code: `MATCH (s:Suspect) WHERE s.riskLevel = '高'
RETURN s.suspectNo, s.name, s.age, s.riskLevel
LIMIT 20`,
    params: {},
  },
  {
    id: 'case-sparql',
    title: '案件清单 SPARQL',
    desc: '标准兼容视图：由本地虚拟 RDF 视图执行，结果可回放',
    dialect: 'sparql',
    code: `PREFIX ont: <https://ontology.local/supply-chain#>
SELECT ?case ?no WHERE {
  ?case a ont:Case .
  ?case ont:caseNo ?no .
}
LIMIT 50`,
  },
  {
    id: 'amount-ask',
    title: '涉案金额 ASK',
    desc: 'ASK 只回答存在性，适合闸门前置判断',
    dialect: 'sparql',
    code: `PREFIX ont: <https://ontology.local/supply-chain#>
ASK {
  ?case a ont:Case .
  ?case ont:caseAmount ?amount .
}`,
  },
]

const lineCount = computed(() => code.value.split('\n').length)
const charCount = computed(() => code.value.length)
const paramsPreview = computed(() => {
  try {
    const parsed = JSON.parse(paramsText.value || '{}')
    return `${Object.keys(parsed).length} 个参数`
  } catch {
    return 'JSON 未闭合'
  }
})

const validationStatus = computed(() => {
  if (error.value) return { tone: 'r' as const, label: '校验未通过' }
  if (result.value) return { tone: 'g' as const, label: '只读校验通过' }
  return { tone: 'gray' as const, label: '尚未运行' }
})

const writeGuardError = computed(() => /只读|禁止|\b(CREATE|MERGE|DELETE|SET|REMOVE|INSERT|DROP)\b/i.test(error.value))

function applyTemplate(template: QueryTemplate): void {
  dialect.value = template.dialect
  code.value = template.code
  paramsText.value = JSON.stringify(template.params ?? {}, null, 2)
  result.value = null
  error.value = ''
}

function switchDialect(value: Dialect): void {
  if (dialect.value === value) {
    return
  }
  dialect.value = value
  result.value = null
  error.value = ''
  const sample = templates.find((template) => template.dialect === value)
  if (!code.value.trim() && sample) {
    applyTemplate(sample)
  }
}

async function run(): Promise<void> {
  if (!code.value.trim()) {
    ElMessage.warning('查询语句不能为空')
    return
  }
  const normalized = code.value.replace(/^\s*#.*$/gm, '').trim()
  const looksCypher = /^MATCH\b/i.test(normalized)
  const looksSparql = /^(PREFIX|BASE|SELECT|ASK)\b/i.test(normalized)
  if (looksCypher && dialect.value === 'sparql') {
    dialect.value = 'cypher'
    ElMessage.info('已识别为 Cypher 查询，自动切换到 Cypher 方言')
  } else if (looksSparql && dialect.value === 'cypher') {
    dialect.value = 'sparql'
    ElMessage.info('已识别为 SPARQL 查询，自动切换到 SPARQL 方言')
  }
  if (looksCypher && (normalized.match(/\bMATCH\s*\(/gi) || []).length > 1) {
    ElMessage.warning('检测到重复粘贴的查询，请只保留一条 MATCH 语句')
    return
  }
  let params: Record<string, unknown> = {}
  if (dialect.value === 'cypher' && paramsText.value.trim()) {
    try {
      params = JSON.parse(paramsText.value) as Record<string, unknown>
    } catch {
      ElMessage.warning('参数必须是合法 JSON 对象')
      return
    }
  }
  running.value = true
  error.value = ''
  result.value = null
  try {
    result.value = dialect.value === 'cypher' ? await runCypher(code.value, params) : await runSparql(code.value)
  } catch (err) {
    error.value = err instanceof Error ? err.message : '查询校验失败'
  } finally {
    running.value = false
  }
}

async function loadFromCq(): Promise<void> {
  if (!cq.items.length) {
    await cq.load()
  }
  const sparql = cq.selectedCq?.sparql
  if (!sparql) {
    ElMessage.info('当前 CQ 尚未生成可回放查询；请先在 CQ 覆盖度页补全关联元素并重新评估')
    return
  }
  dialect.value = 'sparql'
  code.value = sparql
  result.value = null
  error.value = ''
  ElMessage.success(`已载入 ${cq.selectedCq?.id} 的 SPARQL 回放语句`)
}

function clearEditor(): void {
  code.value = ''
  result.value = null
  error.value = ''
}

onMounted(async () => {
  applyTemplate(templates[0])
  await cq.load().catch(() => undefined)
})
</script>

<template>
  <div class="fade-in">
    <div class="page-head">
      <div>
        <h1>受控查询控制台</h1>
        <p>只读 DSL 校验：Cypher / SPARQL 先过写子句与形态检查，再由运行平面执行；POC 明确返回「未执行」，不伪造结果</p>
      </div>
      <div class="actions">
        <OntButton icon="cq" @click="loadFromCq">载入当前 CQ 回放</OntButton>
        <OntButton @click="clearEditor">清空编辑器</OntButton>
        <OntButton type="primary" icon="play" :loading="running" @click="run">校验查询</OntButton>
      </div>
    </div>

    <div class="policy-strip">
      <div class="policy">
        <OntIcon name="shield" :size="14" />
        <div><b>只读策略</b><span>写子句直接拒绝，不做「先执行再回滚」</span></div>
      </div>
      <div class="policy">
        <OntIcon name="validation" :size="14" />
        <div><b>校验模式</b><span>Cypher 必须以 MATCH 开始；SPARQL 仅 SELECT / ASK（支持 PREFIX）</span></div>
      </div>
      <div class="policy">
        <OntIcon name="agent" :size="14" />
        <div><b>执行侧</b><span>本地对象库 / 虚拟 RDF 视图真实执行，强制 LIMIT 与行数上限</span></div>
      </div>
      <div class="policy">
        <OntIcon name="data" :size="14" />
        <div><b>数据边界</b><span>内网执行、结果按权限脱敏，前端不直连图库</span></div>
      </div>
    </div>

    <div class="query-grid">
      <section class="panel editor-panel">
        <div class="panel-head">
          <div class="dialects">
            <button type="button" :class="{ on: dialect === 'cypher' }" @click="switchDialect('cypher')">Cypher</button>
            <button type="button" :class="{ on: dialect === 'sparql' }" @click="switchDialect('sparql')">SPARQL</button>
          </div>
          <span class="mono">{{ lineCount }} 行 · {{ charCount }} 字符</span>
        </div>
        <div class="editor-body">
          <div class="code-shell">
            <div ref="gutterEl" class="gutter" aria-hidden="true">
              <span v-for="line in lineCount" :key="line">{{ line }}</span>
            </div>
            <textarea
              v-model="code"
              class="code-editor mono"
              spellcheck="false"
              wrap="off"
              :aria-label="dialect === 'cypher' ? 'Cypher 查询编辑器' : 'SPARQL 查询编辑器'"
              placeholder="输入只读查询；Ctrl / Cmd + Enter 运行校验"
              @scroll="syncScroll"
              @keydown.ctrl.enter.prevent="run"
              @keydown.meta.enter.prevent="run"
            />
          </div>

          <div v-if="dialect === 'cypher'" class="params">
            <div class="params-head">
              <span>参数（JSON）</span>
              <span class="mono" :class="{ bad: paramsPreview === 'JSON 未闭合' }">{{ paramsPreview }}</span>
            </div>
            <textarea v-model="paramsText" class="params-editor mono" spellcheck="false" aria-label="Cypher 参数 JSON" />
          </div>

          <div class="editor-foot">
            <span class="hint">Ctrl / Cmd + Enter 运行；写操作不会到达图库</span>
            <OntButton size="small" type="primary" icon="play" :loading="running" @click="run">运行校验</OntButton>
          </div>
        </div>
      </section>

      <section class="panel result-panel">
        <div class="panel-head">
          <span>校验结果</span>
          <OntTag :tone="validationStatus.tone" size="small">{{ validationStatus.label }}</OntTag>
        </div>
        <div class="result-body">
          <template v-if="result">
            <div class="result-grid">
              <div class="rg"><span>方言</span><b class="mono">{{ result.dialect }}</b></div>
              <div class="rg"><span>只读</span><b :class="result.readOnly ? 'ok' : 'bad'">{{ result.readOnly ? '是' : '否' }}</b></div>
              <div class="rg"><span>语法</span><b :class="result.valid ? 'ok' : 'bad'">{{ result.valid ? '通过' : '未通过' }}</b></div>
              <div class="rg"><span>样例行</span><b class="mono">{{ result.sample.length }}</b></div>
            </div>
            <div class="sub-label">查询回显</div>
            <OntCode :code="result.query" :language="result.dialect" />
            <div class="exec-note">
              <b>执行说明</b>
              <p>{{ result.note }}</p>
            </div>
            <div class="sample">
              <div class="sub-label">样例结果</div>
              <div v-if="result.sample.length" class="sample-table">
                <table>
                  <thead>
                    <tr><th v-for="key in Object.keys(result.sample[0])" :key="key">{{ key }}</th></tr>
                  </thead>
                  <tbody>
                    <tr v-for="(row, index) in result.sample" :key="index">
                      <td v-for="key in Object.keys(result.sample[0])" :key="key" class="mono">{{ row[key] }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <OntEmpty v-else compact description="本次查询返回 0 行；结果来自本地对象库或虚拟 RDF 视图，未伪造样例" />
            </div>
          </template>

          <div v-else-if="error" class="blocked">
            <div class="blocked-head">
              <OntTag tone="r" size="small">{{ writeGuardError ? '只读守卫' : '语法未支持' }}</OntTag>
              <span class="mono">HTTP 422 · {{ writeGuardError ? '只读守卫' : '语法校验' }}</span>
            </div>
            <p class="blocked-msg">{{ error }}</p>
            <div class="blocked-tip">
              {{ writeGuardError
                ? '写子句（CREATE / MERGE / DELETE / SET / REMOVE / INSERT / DROP 等）不会发送到图库；请改为只读查询，或走受控变更流程。'
                : '当前仅支持受限语法：Cypher 单节点 MATCH + 单属性 WHERE + RETURN；SPARQL SELECT / ASK + 三元组模式，可用 PREFIX。请按提示调整语句。' }}
            </div>
          </div>

          <div v-else class="empty-state">
            <OntEmpty description="运行查询后在此查看只读校验、查询回显与执行侧说明；结果为空不会被伪装成成功" />
            <div class="rule-list">
              <div class="rule-row"><span>1</span>Cypher 必须以 MATCH 开始，参数用 $name 绑定</div>
              <div class="rule-row"><span>2</span>SPARQL 仅允许 SELECT / ASK，可用 PREFIX 声明前缀</div>
              <div class="rule-row"><span>3</span>查询强制 LIMIT，结果行数上限 500</div>
              <div class="rule-row"><span>4</span>查询与审计绑定：谁在何时查了什么，可追溯</div>
            </div>
          </div>
        </div>
        <div class="result-foot">
          <span>本地执行 · 受限 Cypher / SPARQL 子集</span>
          <span class="mono">read-only guard v1</span>
        </div>
      </section>
    </div>

    <div class="sec-title" style="margin-top: 20px">查询模板（来自真实 CQ 与对象模型）</div>
    <div class="template-grid">
      <article v-for="template in templates" :key="template.id" class="template-card">
        <div class="t-head">
          <OntTag :tone="template.dialect === 'cypher' ? 'b' : 't'" size="small">{{ template.dialect }}</OntTag>
          <b>{{ template.title }}</b>
        </div>
        <p>{{ template.desc }}</p>
        <pre class="t-code mono">{{ template.code.split('\n').slice(0, 4).join('\n') }}<span v-if="template.code.split('\n').length > 4"> …</span></pre>
        <button type="button" class="t-load" @click="applyTemplate(template)">载入模板</button>
      </article>
    </div>
  </div>
</template>

<style scoped>
.policy-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}
.policy {
  display: flex;
  gap: 9px;
  align-items: flex-start;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  padding: 11px 13px;
  color: var(--color-primary);
}
.policy div {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.policy b {
  font-size: 11px;
  color: var(--color-text);
}
.policy span {
  font-size: 9.5px;
  color: var(--color-text-3);
  line-height: 1.5;
}
.query-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr);
  gap: 14px;
  align-items: stretch;
}
.panel {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  min-width: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 14px;
  border-bottom: 1px solid var(--color-border-2);
  font-size: 11.5px;
  font-weight: 700;
}
.panel-head .mono {
  font-size: 9.5px;
  color: var(--color-text-3);
  font-weight: 400;
}
.dialects {
  display: flex;
  gap: 4px;
}
.dialects button {
  border: 1px solid var(--color-border);
  background: var(--color-surface);
  color: var(--color-text-2);
  font-size: 10px;
  padding: 4px 12px;
  border-radius: 6px;
  cursor: pointer;
  font-family: var(--font-mono);
}
.dialects button.on {
  background: var(--color-primary);
  border-color: var(--color-primary);
  color: #fff;
  font-weight: 600;
}
.editor-body {
  padding: 12px 14px 13px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  flex: 1;
}
.code-shell {
  display: flex;
  background: #0f172a;
  border-radius: 9px;
  overflow: hidden;
  min-height: 300px;
  flex: 1;
}
.gutter {
  display: flex;
  flex-direction: column;
  padding: 12px 8px;
  background: #0b1220;
  color: #475569;
  font-family: var(--font-mono);
  font-size: 11px;
  line-height: 1.7;
  text-align: right;
  user-select: none;
  min-width: 34px;
  overflow: hidden;
}
.code-editor {
  flex: 1;
  border: none;
  outline: none;
  resize: none;
  background: transparent;
  color: #e2e8f0;
  padding: 12px 14px;
  font-size: 11px;
  line-height: 1.7;
  min-height: 300px;
  tab-size: 2;
  white-space: pre;
  overflow: auto;
}
.code-editor::placeholder {
  color: #64748b;
}
.params-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 10px;
  color: var(--color-text-2);
  font-weight: 600;
}
.params-head .mono {
  font-weight: 400;
  color: var(--color-text-3);
}
.params-head .mono.bad {
  color: var(--color-warn);
}
.params-editor {
  width: 100%;
  min-height: 72px;
  margin-top: 5px;
  resize: vertical;
  border: 1px solid var(--color-border);
  border-radius: 8px;
  background: var(--color-surface-2);
  color: var(--color-text);
  padding: 8px 10px;
  font-size: 10px;
  line-height: 1.7;
  outline: none;
}
.params-editor:focus {
  border-color: var(--color-primary);
}
.editor-foot {
  display: flex;
  align-items: center;
  gap: 10px;
}
.hint {
  font-size: 9.5px;
  color: var(--color-text-3);
  flex: 1;
}
.result-body {
  padding: 14px 16px;
  flex: 1;
  overflow-y: auto;
  max-height: 560px;
}
.result-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin-bottom: 12px;
}
.rg {
  background: var(--color-surface-2);
  border: 1px solid var(--color-border-2);
  border-radius: 7px;
  padding: 7px 9px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.rg span {
  font-size: 9px;
  color: var(--color-text-3);
}
.rg b {
  font-size: 11px;
}
.ok {
  color: var(--color-success);
}
.bad {
  color: var(--color-danger);
}
.sub-label {
  font-size: 9.5px;
  letter-spacing: 0.7px;
  color: var(--color-text-3);
  font-weight: 700;
  text-transform: uppercase;
  margin: 12px 0 6px;
}
.exec-note {
  margin-top: 12px;
  background: var(--color-warn-bg);
  border: 1px solid #fde68a;
  border-radius: 8px;
  padding: 9px 11px;
}
.exec-note b {
  font-size: 10.5px;
  color: #92400e;
}
.exec-note p {
  margin-top: 4px;
  font-size: 10px;
  line-height: 1.7;
  color: #78350f;
}
.sample-table {
  overflow-x: auto;
  border: 1px solid var(--color-border-2);
  border-radius: 7px;
}
.sample-table table {
  width: 100%;
  border-collapse: collapse;
  font-size: 9.5px;
}
.sample-table th {
  text-align: left;
  padding: 6px 9px;
  background: var(--color-surface-2);
  color: var(--color-text-3);
  font-weight: 600;
  white-space: nowrap;
}
.sample-table td {
  padding: 6px 9px;
  border-top: 1px solid var(--color-border-2);
}
.blocked {
  border: 1px solid #fecaca;
  background: var(--color-danger-bg);
  border-radius: 9px;
  padding: 12px 14px;
}
.blocked-head {
  display: flex;
  align-items: center;
  gap: 8px;
}
.blocked-head .mono {
  font-size: 9px;
  color: #b91c1c;
}
.blocked-msg {
  margin-top: 8px;
  font-size: 11.5px;
  font-weight: 600;
  color: #991b1b;
  line-height: 1.6;
}
.blocked-tip {
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px dashed #fca5a5;
  font-size: 10px;
  color: #b91c1c;
  line-height: 1.7;
}
.empty-state {
  padding: 10px 0;
}
.rule-list {
  margin-top: 14px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.rule-row {
  display: flex;
  gap: 8px;
  align-items: center;
  font-size: 10px;
  color: var(--color-text-2);
  background: var(--color-surface-2);
  border: 1px solid var(--color-border-2);
  border-radius: 6px;
  padding: 6px 9px;
}
.rule-row span {
  width: 16px;
  height: 16px;
  border-radius: 4px;
  background: var(--color-primary-bg);
  color: var(--color-primary);
  font-size: 9px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 16px;
}
.result-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 14px;
  border-top: 1px solid var(--color-border-2);
  font-size: 9px;
  color: var(--color-text-3);
}
.template-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}
.template-card {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.t-head {
  display: flex;
  align-items: center;
  gap: 6px;
}
.t-head b {
  font-size: 11.5px;
}
.template-card p {
  font-size: 9.5px;
  color: var(--color-text-3);
  line-height: 1.6;
  min-height: 31px;
}
.t-code {
  background: #0b1220;
  color: #a5f3fc;
  border-radius: 7px;
  padding: 8px 10px;
  font-size: 8.5px;
  line-height: 1.6;
  overflow: hidden;
  min-height: 72px;
}
.t-load {
  margin-top: auto;
  border: 1px solid var(--color-border);
  background: var(--color-surface);
  color: var(--color-text-2);
  border-radius: 6px;
  font-size: 9.5px;
  padding: 4px 0;
  cursor: pointer;
  font-family: inherit;
}
.t-load:hover {
  border-color: var(--color-primary);
  color: var(--color-primary);
}
@media (max-width: 1300px) {
  .policy-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .template-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 1000px) {
  .query-grid {
    grid-template-columns: 1fr;
  }
  .template-grid {
    grid-template-columns: 1fr;
  }
}
</style>
