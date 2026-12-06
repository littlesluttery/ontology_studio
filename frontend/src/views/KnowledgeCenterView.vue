<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import OntButton from '@/components/base/OntButton.vue'
import OntTag from '@/components/base/OntTag.vue'
import OntStatCard from '@/components/base/OntStatCard.vue'
import OntEmpty from '@/components/base/OntEmpty.vue'
import OntDrawer from '@/components/base/OntDrawer.vue'
import SourceRef from '@/components/business/common/SourceRef.vue'
import ConfidenceTag from '@/components/business/common/ConfidenceTag.vue'
import MiniGraph from '@/components/business/common/MiniGraph.vue'
import { useKnowledgeStore } from '@/stores/knowledge'
import { useSourceTrace } from '@/composables/useSourceTrace'
import { askGraphRag, uploadDocFile, type GraphRagAnswerDTO } from '@/api/knowledge'
import type { ChatMessageDTO, KnowledgeDocDTO, SourceReferenceDTO } from '@/types/knowledge'

const knowledge = useKnowledgeStore()
const { activeRef, drawerOpen, open: openSource, offsetLabel, evidenceText } = useSourceTrace()

const question = ref('')
const engine = ref<'store' | 'graphrag'>('store')
const ragMode = ref<'auto' | 'local' | 'global'>('auto')
const ragAnswer = ref<GraphRagAnswerDTO | null>(null)
const ragBusy = ref(false)
const selectedDocId = ref('')
const extractDialog = ref(false)
const uploadDialog = ref(false)
const uploading = ref(false)
const uploadForm = reactive({
  title: '',
  sourceType: 'md',
  docVersion: 'v1',
  chunkCount: 12,
  content: '',
})
const docFile = ref<File | null>(null)
const docFileName = ref('')
const editDialog = ref(false)
const editSaving = ref(false)
const editForm = reactive({ id: '', title: '', docVersion: 'v1', sourceType: 'md' })
const chatEl = ref<HTMLDivElement | null>(null)

const extractResult = computed(() => knowledge.extraction)
const docs = computed(() => knowledge.docs)
const stats = computed(() => knowledge.stats)
const previewText = computed(() => {
  if (docFile.value) {
    return `${docFileName.value}（二进制文件，提交后由后端解析）`
  }
  if (uploadForm.content) {
    return `${uploadForm.content.length} 字符已读取`
  }
  return '未选择文件'
})

function scrollToBottom(): void {
  nextTick(() => {
    if (chatEl.value) {
      chatEl.value.scrollTop = chatEl.value.scrollHeight
    }
  })
}

watch(() => knowledge.messages.length, scrollToBottom, { deep: true })

onMounted(async () => {
  await knowledge.load()
  selectedDocId.value = knowledge.docs[0]?.id ?? ''
  scrollToBottom()
})

async function submitQuestion(): Promise<void> {
  const value = question.value.trim()
  if (!value) {
    return
  }
  if (engine.value === 'graphrag') {
    if (ragBusy.value) {
      return
    }
    ragBusy.value = true
    try {
      ragAnswer.value = await askGraphRag(value, ragMode.value)
      question.value = ''
    } finally {
      ragBusy.value = false
    }
    return
  }
  if (knowledge.asking) {
    return
  }
  question.value = ''
  await knowledge.ask(value)
}

async function openCitation(ref: SourceReferenceDTO): Promise<void> {
  await openSource(ref.refId)
}

async function runExtract(): Promise<void> {
  if (!selectedDocId.value) {
    ElMessage.warning('请先在左侧选择一份文档')
    return
  }
  const result = await knowledge.extract(selectedDocId.value)
  ElMessage.success(`抽取完成：${result.candidates.length} 个候选，只进候选区`)
  extractDialog.value = true
}

function openUpload(): void {
  Object.assign(uploadForm, { title: '', sourceType: 'md', docVersion: 'v1', chunkCount: 12, content: '' })
  docFile.value = null
  docFileName.value = ''
  uploadDialog.value = true
}

async function onPickDoc(event: Event): Promise<void> {
  const target = event.target as HTMLInputElement
  const file = target.files?.[0]
  if (!file) {
    docFile.value = null
    docFileName.value = ''
    return
  }
  target.value = ''
  const lower = file.name.toLowerCase()
  docFileName.value = file.name
  if (!uploadForm.title.trim()) {
    uploadForm.title = file.name.replace(/\.[^.]+$/, '')
  }
  if (lower.endsWith('.docx')) {
    docFile.value = file
    uploadForm.content = ''
    uploadForm.sourceType = 'docx'
    uploadForm.chunkCount = 12
    return
  }
  if (!/\.(md|markdown|txt|csv|json)$/.test(lower)) {
    docFile.value = null
    uploadForm.content = ''
    ElMessage.warning('仅支持 .md / .txt / .csv / .json / .docx；PDF 请先转为文本或 Word')
    return
  }
  try {
    const text = await file.text()
    docFile.value = null
    uploadForm.content = text
    uploadForm.sourceType = /\.(md|markdown)$/.test(lower) ? 'md' : 'txt'
    uploadForm.chunkCount = Math.max(1, Math.ceil(text.length / 800))
  } catch {
    ElMessage.warning('读取文件失败，请确认文件为 UTF-8 文本')
  }
}

async function submitUpload(): Promise<void> {
  if (!uploadForm.title.trim()) {
    ElMessage.warning('文档标题必填')
    return
  }
  const isBinary = Boolean(docFile.value)
  if (!isBinary && !uploadForm.content.trim()) {
    ElMessage.warning('请先选择要上传的 .md / .txt / .csv / .json / .docx 文档')
    return
  }
  uploading.value = true
  try {
    if (docFile.value) {
      await uploadDocFile(docFile.value, { title: uploadForm.title, docVersion: uploadForm.docVersion })
      await knowledge.load()
    } else {
      await knowledge.upload({ ...uploadForm })
    }
    ElMessage.success('文档已登记并解析（私有化内网，不出内网）')
    uploadDialog.value = false
    selectedDocId.value = knowledge.docs[0]?.id ?? ''
  } finally {
    uploading.value = false
  }
}

function openEditDoc(doc: KnowledgeDocDTO): void {
  Object.assign(editForm, {
    id: doc.id,
    title: doc.title,
    docVersion: doc.docVersion || 'v1',
    sourceType: doc.sourceType || 'md',
  })
  editDialog.value = true
}

async function submitEditDoc(): Promise<void> {
  if (!editForm.title.trim()) {
    ElMessage.warning('文档标题必填')
    return
  }
  editSaving.value = true
  try {
    await knowledge.updateDoc(editForm.id, {
      title: editForm.title.trim(),
      docVersion: editForm.docVersion.trim() || 'v1',
      sourceType: editForm.sourceType,
    })
    ElMessage.success('文档信息已更新')
    editDialog.value = false
  } finally {
    editSaving.value = false
  }
}

async function confirmDeleteDoc(doc: KnowledgeDocDTO): Promise<void> {
  try {
    await ElMessageBox.confirm(
      `删除「${doc.title}」会同时清理其 ${doc.chunkCount} 条来源片段，相关引用将失效且不可恢复。`,
      '删除文档',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  const result = await knowledge.removeDoc(doc.id)
  ElMessage.success(`已删除「${result.title}」，清理 ${result.removedRefs} 条片段`)
  if (selectedDocId.value === doc.id) {
    selectedDocId.value = knowledge.docs[0]?.id ?? ''
  }
}

function messageTone(message: ChatMessageDTO): 'unknown' | 'answer' {
  return message.tone === 'unknown' ? 'unknown' : 'answer'
}
</script>

<template>
  <div class="fade-in">
    <div class="page-head">
      <div>
        <h1>知识中心</h1>
        <p>文档萃取 → 知识本体 → RAG 知识库 → 知识问答；回答附来源，可核验、可追溯</p>
      </div>
      <div class="actions">
        <OntButton icon="upload" @click="openUpload">上传文档</OntButton>
        <OntButton icon="sparkles" @click="runExtract">知识萃取为候选</OntButton>
        <OntButton type="primary" icon="refresh" :loading="knowledge.loading" @click="knowledge.load">刷新知识库</OntButton>
      </div>
    </div>

    <div class="stat-grid">
      <OntStatCard label="知识文档" :value="stats?.documents.value ?? '—'" :delta="stats?.documents.note" icon="document" tone="primary" />
      <OntStatCard label="规范实体" :value="stats?.entities.value ?? '—'" :delta="stats?.entities.note" icon="knowledge" tone="teal" />
      <OntStatCard label="来源溯源率" :value="(stats?.traceRate.value ?? '—') + '%'" :delta="stats?.traceRate.note" icon="link" tone="info" />
      <OntStatCard label="社区摘要" :value="stats?.communities.value ?? '—'" :delta="stats?.communities.note" icon="object" tone="warn" />
    </div>

    <div class="knowledge-grid">
      <aside class="panel docs-panel">
        <div class="panel-head">
          <span>文档库</span>
          <span class="mono">{{ docs.length }} 份</span>
        </div>
        <div class="doc-list">
          <button
            v-for="doc in docs"
            :key="doc.id"
            type="button"
            class="doc"
            :class="{ sel: doc.id === selectedDocId }"
            @click="selectedDocId = doc.id"
          >
            <div class="d-head">
              <b>{{ doc.title }}</b>
              <OntTag :tone="doc.status === 'parsed' ? 'g' : 'o'" size="small">{{ doc.status }}</OntTag>
            </div>
            <div class="d-meta mono">{{ doc.id }} · {{ doc.docVersion }} · {{ doc.sourceType }}</div>
            <div class="d-foot"><span>{{ doc.chunkCount }} chunks</span><span>{{ doc.uploadedAt }}</span></div>
            <div class="d-actions">
              <span class="link" @click.stop="openEditDoc(doc)">编辑</span>
              <span class="link danger" @click.stop="confirmDeleteDoc(doc)">删除</span>
            </div>
          </button>
          <OntEmpty v-if="!docs.length" compact description="尚无文档，先上传制度或手册" />
        </div>
        <div class="docs-foot">
          <span class="mono">{{ stats?.rawDocs ?? 0 }} raw → {{ stats?.graphNodes ?? 0 }} 节点 / {{ stats?.graphEdges ?? 0 }} 边</span>
        </div>
      </aside>

      <section class="panel chat-panel">
        <div class="panel-head">
          <span>知识问答（仅限当前知识库）</span>
          <OntTag v-if="knowledge.hasUnknownAnswer" tone="o" size="small">存在「可核验的不知道」</OntTag>
        </div>
        <div ref="chatEl" class="chat-list">
          <div v-for="message in knowledge.messages" :key="message.id" class="msg" :class="message.role">
            <div class="av">{{ message.role === 'user' ? '我' : '✦' }}</div>
            <div class="bubble" :class="messageTone(message)">
              <p>{{ message.content }}</p>
              <div v-if="message.citations.length" class="cites">
                <SourceRef v-for="ref in message.citations" :key="ref.refId" :source="ref" @open="openCitation" />
              </div>
              <div v-if="message.note" class="msg-note">{{ message.note }}</div>
              <div v-if="message.tone === 'unknown'" class="unknown-tag">无依据不推测 · 建议去数据中心查实例</div>
            </div>
          </div>
          <div v-if="knowledge.asking" class="msg ai">
            <div class="av">✦</div>
            <div class="bubble typing">正在检索知识库并核验来源…</div>
          </div>
          <OntEmpty v-if="!knowledge.messages.length" description="提问即检索：回答必须附来源引用，否则明确说「不知道」" />
        </div>
        <div v-if="ragAnswer" class="rag-block">
          <div class="rag-head">
            <OntTag size="small" :tone="ragAnswer.tone === 'answer' ? 'b' : 'gray'">
              GraphRAG · {{ ragAnswer.mode }}
            </OntTag>
            <span v-if="ragAnswer.communityCount" class="mono">社区 {{ ragAnswer.communityCount }} 个</span>
          </div>
          <p class="rag-answer">{{ ragAnswer.answer }}</p>
          <div v-if="ragAnswer.citations.length" class="rag-cites">
            <div v-for="cite in ragAnswer.citations" :key="cite.id" class="rag-cite">
              <b>{{ cite.title }}</b> · {{ cite.section }}
              <p>{{ cite.snippet }}</p>
            </div>
          </div>
          <p v-else class="rag-note">无引用片段：按纪律不推测，请回到资料核验。</p>
        </div>
        <div class="ask-row">
          <div class="engine-row">
            <select v-model="engine" class="engine-select" aria-label="问答引擎">
              <option value="store">检索式问答</option>
              <option value="graphrag">GraphRAG</option>
            </select>
            <select v-if="engine === 'graphrag'" v-model="ragMode" class="engine-select" aria-label="GraphRAG 模式">
              <option value="auto">auto</option>
              <option value="local">local（邻域）</option>
              <option value="global">global（社区汇总）</option>
            </select>
          </div>
          <el-input
            v-model="question"
            type="textarea"
            :autosize="{ minRows: 1, maxRows: 3 }"
            resize="none"
            placeholder="如：违约合同的处置流程是什么？Enter 发送，Shift+Enter 换行"
            @keydown.enter.exact.prevent="submitQuestion"
          />
          <OntButton type="primary" icon="search" :loading="knowledge.asking || ragBusy" @click="submitQuestion">提问</OntButton>
        </div>
      </section>

      <aside class="right-col">
        <div class="panel">
          <div class="panel-head">
            <span>知识图谱邻域</span>
            <span class="mono">{{ knowledge.graph?.hops ?? 0 }} hops</span>
          </div>
          <div class="panel-body graph-body">
            <MiniGraph
              v-if="knowledge.graph"
              :nodes="knowledge.graph.nodes"
              :edges="knowledge.graph.edges"
              :width="300"
              :height="190"
              @node-click="(node) => ElMessage.info(`${node.label}（${node.id}）`)"
            />
            <div v-if="knowledge.graph" class="graph-note">{{ knowledge.graph.note }}</div>
            <OntEmpty v-else compact description="暂无图谱邻域" />
          </div>
        </div>

        <div class="panel" style="margin-top: 14px">
          <div class="panel-head">
            <span>来源引用</span>
            <span class="mono">{{ knowledge.sourceRefs.length }}</span>
          </div>
          <div class="panel-body ref-list">
            <button
              v-for="ref in knowledge.sourceRefs"
              :key="ref.refId"
              type="button"
              class="ref-item"
              @click="openSource(ref.refId)"
            >
              <span class="ref-label">{{ ref.label }}</span>
              <div class="ref-main">
                <b>{{ ref.title }} · {{ ref.section }}</b>
                <span class="mono">{{ ref.page }} / chunk {{ ref.chunkId }} / offset {{ ref.offsetStart }}-{{ ref.offsetEnd }}</span>
              </div>
              <ConfidenceTag :value="ref.confidence" label="" :decimals="2" />
            </button>
            <OntEmpty v-if="!knowledge.sourceRefs.length" compact description="暂无来源引用" />
          </div>
        </div>
      </aside>
    </div>

    <el-dialog v-model="extractDialog" title="知识萃取候选（只进候选区）" width="640px">
      <template v-if="extractResult">
        <div class="extract-head">
          <span>文档：<b>{{ extractResult.docTitle }}</b></span>
          <span class="mono">zone: {{ extractResult.zone }}</span>
        </div>
        <div class="quality">
          <span>精确率 {{ (extractResult.quality.precision * 100).toFixed(0) }}%</span>
          <span>召回率 {{ (extractResult.quality.recall * 100).toFixed(0) }}%</span>
          <span>F1 {{ (extractResult.quality.f1 * 100).toFixed(0) }}%</span>
          <span>溯源率 {{ (extractResult.quality.traceRate * 100).toFixed(0) }}%</span>
        </div>
        <div class="cand-list">
          <article v-for="candidate in extractResult.candidates" :key="candidate.id" class="cand">
            <div class="c-head">
              <b>{{ candidate.label }}（{{ candidate.kind }}）</b>
              <ConfidenceTag :value="candidate.confidence" />
            </div>
            <div class="c-api mono">{{ candidate.apiName }}</div>
            <div v-if="candidate.properties?.length" class="c-props">
              <span v-for="prop in candidate.properties" :key="prop" class="prop">{{ prop }}</span>
            </div>
            <div v-if="candidate.evidence" class="c-evidence">{{ candidate.evidence }}</div>
            <div v-if="candidate.source" class="c-source">
              <SourceRef :source="candidate.source" @open="openCitation" />
              <span class="c-src-text">{{ candidate.source.snippet }}</span>
            </div>
          </article>
        </div>
        <div class="note">{{ extractResult.note }}</div>
      </template>
      <template #footer>
        <el-button @click="extractDialog = false">关闭</el-button>
        <el-button type="primary" @click="extractDialog = false">仅接受进入候选区</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="editDialog" title="编辑文档信息" width="440px">
      <el-form label-width="82px" label-position="left">
        <el-form-item label="标题" required>
          <el-input v-model="editForm.title" placeholder="如：受案立案工作规范" />
        </el-form-item>
        <el-form-item label="版本">
          <el-input v-model="editForm.docVersion" placeholder="v1" />
        </el-form-item>
        <el-form-item label="类型">
          <el-select v-model="editForm.sourceType" style="width: 100%">
            <el-option label="Markdown" value="md" />
            <el-option label="纯文本" value="txt" />
            <el-option label="CSV" value="csv" />
            <el-option label="JSON" value="json" />
            <el-option label="Word" value="docx" />
          </el-select>
        </el-form-item>
        <span class="form-hint">仅修改文档元数据，正文与分块保持不变；如需更新正文请删除后重新上传。改标题会同步更新引用片段的文档名。</span>
      </el-form>
      <template #footer>
        <el-button @click="editDialog = false">取消</el-button>
        <el-button type="primary" :loading="editSaving" @click="submitEditDoc">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="uploadDialog" title="上传文档（内网，不出网）" width="480px">
      <el-form label-width="82px" label-position="left">
        <el-form-item label="文档文件" required>
          <input type="file" accept=".md,.markdown,.txt,.csv,.json,.docx" @change="onPickDoc" />
          <span class="form-hint">支持 Markdown / TXT / CSV / JSON / Word(.docx)；PDF 请先转为文本或 Word</span>
        </el-form-item>
        <el-form-item label="标题" required>
          <el-input v-model="uploadForm.title" placeholder="如：受案立案工作规范" />
        </el-form-item>
        <el-form-item label="类型">
          <el-select v-model="uploadForm.sourceType" style="width: 100%">
            <el-option label="Markdown" value="md" />
            <el-option label="纯文本" value="txt" />
            <el-option label="CSV" value="csv" />
            <el-option label="JSON" value="json" />
            <el-option label="Word" value="docx" />
          </el-select>
        </el-form-item>
        <el-form-item label="版本">
          <el-input v-model="uploadForm.docVersion" placeholder="v1" />
        </el-form-item>
        <el-form-item label="分块数">
          <el-input v-model.number="uploadForm.chunkCount" type="number" />
        </el-form-item>
        <el-form-item label="正文预览">
          <span class="form-hint">{{ previewText }}</span>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="uploadDialog = false">取消</el-button>
        <el-button type="primary" :loading="uploading" @click="submitUpload">登记并解析</el-button>
      </template>
    </el-dialog>

    <OntDrawer v-model="drawerOpen" title="原文依据（chunk / offset 定位）" :width="520">
      <template v-if="activeRef">
        <b>{{ activeRef.title }}</b>
        <div class="src-meta mono">{{ offsetLabel(activeRef) }}</div>
        <blockquote class="snippet">{{ evidenceText(activeRef) }}</blockquote>
        <div class="src-tip">高亮片段 = chunk {{ activeRef.chunkId }}，偏移 {{ activeRef.offsetStart }}-{{ activeRef.offsetEnd }}；置信度 {{ activeRef.confidence.toFixed(2) }}</div>
      </template>
      <OntEmpty v-else description="尚未选择来源引用" />
    </OntDrawer>
  </div>
</template>

<style scoped>
.form-hint {
  font-size: 10px;
  color: var(--color-text-3);
  line-height: 1.6;
  display: block;
  margin-top: 4px;
}
.stat-grid {
  display: grid;
  gap: 14px;
  grid-template-columns: repeat(4, minmax(0, 1fr));
}
.knowledge-grid {
  display: grid;
  gap: 14px;
  grid-template-columns: 250px minmax(0, 1fr) 340px;
  margin-top: 14px;
  align-items: start;
}
.panel {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  min-width: 0;
  display: flex;
  flex-direction: column;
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
.doc-list {
  padding: 7px;
  display: flex;
  flex-direction: column;
  gap: 5px;
  max-height: 520px;
  overflow-y: auto;
}
.doc {
  text-align: left;
  border: 1px solid var(--color-border-2);
  background: var(--color-surface-2);
  border-radius: 8px;
  padding: 8px 10px;
  cursor: pointer;
  font-family: inherit;
}
.doc:hover {
  border-color: var(--color-primary);
}
.doc.sel {
  background: var(--color-primary-bg);
  border-color: #c7d2fe;
}
.d-head {
  display: flex;
  align-items: center;
  gap: 6px;
  justify-content: space-between;
  font-size: 11px;
}
.d-meta {
  font-size: 9px;
  color: var(--color-text-3);
  margin-top: 3px;
}
.d-foot {
  display: flex;
  justify-content: space-between;
  font-size: 9px;
  color: var(--color-text-3);
  margin-top: 4px;
}
.d-actions {
  display: flex;
  gap: 10px;
  margin-top: 5px;
  padding-top: 5px;
  border-top: 1px dashed var(--color-border-2);
}
.link {
  font-size: 9.5px;
  color: var(--color-primary);
  cursor: pointer;
}
.link.danger {
  color: var(--color-danger, #ef4444);
}
.docs-foot {
  border-top: 1px solid var(--color-border-2);
  padding: 8px 12px;
  font-size: 9px;
  color: var(--color-text-3);
}
.chat-panel {
  min-height: 520px;
}
.chat-list {
  flex: 1;
  overflow-y: auto;
  padding: 14px 16px;
  max-height: 520px;
  min-height: 380px;
}
.msg {
  display: flex;
  gap: 9px;
  margin-bottom: 12px;
}
.msg.user {
  flex-direction: row-reverse;
}
.av {
  width: 24px;
  height: 24px;
  border-radius: 7px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  flex: 0 0 24px;
  color: #fff;
  background: linear-gradient(135deg, var(--color-primary), #7c3aed);
}
.msg.user .av {
  background: #94a3b8;
  font-weight: 700;
}
.bubble {
  max-width: 88%;
  background: var(--color-bg);
  border: 1px solid var(--color-border-2);
  border-radius: 8px;
  padding: 9px 12px;
  font-size: 11.5px;
  line-height: 1.8;
}
.msg.user .bubble {
  background: var(--color-primary);
  border-color: var(--color-primary);
  color: #fff;
}
.bubble.unknown {
  background: var(--color-warn-bg);
  border-color: #fde68a;
}
.bubble.typing {
  color: var(--color-text-3);
}
.cites {
  display: flex;
  flex-wrap: wrap;
  gap: 2px;
  margin-top: 5px;
}
.msg-note {
  margin-top: 5px;
  font-size: 9.5px;
  color: var(--color-text-3);
}
.unknown-tag {
  margin-top: 6px;
  font-size: 9.5px;
  color: var(--color-warn);
  font-weight: 600;
}
.rag-block {
  margin: 10px 14px 0;
  border: 1px solid var(--color-border-2);
  border-radius: 8px;
  padding: 10px 12px;
  background: var(--color-bg-2, #fafafa);
}
.rag-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
  font-size: 10px;
  color: var(--color-text-3);
}
.rag-answer {
  margin: 0 0 8px;
  font-size: 11px;
  line-height: 1.7;
  color: var(--color-text-1);
}
.rag-cites {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.rag-cite {
  font-size: 10px;
  color: var(--color-text-2);
  border-left: 2px solid var(--color-border-2);
  padding-left: 8px;
}
.rag-cite p {
  margin: 2px 0 0;
  color: var(--color-text-3);
  line-height: 1.6;
}
.rag-note {
  margin: 0;
  font-size: 10px;
  color: var(--color-warn);
}
.engine-row {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.engine-select {
  height: 24px;
  border: 1px solid var(--color-border-2);
  border-radius: 5px;
  font-size: 10px;
  background: #fff;
  color: var(--color-text-2);
}
.ask-row {
  display: flex;
  gap: 8px;
  align-items: flex-end;
  padding: 10px 14px 13px;
  border-top: 1px solid var(--color-border-2);
}
.ask-row :deep(.el-textarea__inner) {
  font-size: 11px;
  padding: 7px 10px;
  line-height: 1.6;
}
.right-col .panel {
  display: flex;
  flex-direction: column;
}
.panel-body {
  padding: 12px 14px;
}
.graph-body {
  display: flex;
  flex-direction: column;
  align-items: center;
}
.graph-note {
  font-size: 9px;
  color: var(--color-text-3);
  margin-top: 6px;
  text-align: center;
  line-height: 1.6;
}
.ref-list {
  max-height: 240px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.ref-item {
  display: flex;
  align-items: center;
  gap: 7px;
  width: 100%;
  text-align: left;
  border: 1px solid var(--color-border-2);
  background: var(--color-surface-2);
  border-radius: 7px;
  padding: 7px 9px;
  cursor: pointer;
  font-family: inherit;
}
.ref-item:hover {
  border-color: var(--color-teal);
}
.ref-label {
  font-size: 9px;
  color: var(--color-teal);
  background: var(--color-teal-bg);
  border-radius: 4px;
  padding: 1px 5px;
  flex: 0 0 auto;
}
.ref-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 1px;
}
.ref-main b {
  font-size: 10.5px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.ref-main .mono {
  font-size: 8.5px;
  color: var(--color-text-3);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.extract-head {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  margin-bottom: 6px;
}
.extract-head .mono {
  font-size: 9.5px;
  color: var(--color-text-3);
}
.quality {
  display: flex;
  gap: 12px;
  font-size: 10px;
  color: var(--color-text-2);
  background: var(--color-surface-2);
  border: 1px solid var(--color-border-2);
  border-radius: 7px;
  padding: 7px 11px;
  margin-bottom: 10px;
}
.cand-list {
  display: flex;
  flex-direction: column;
  gap: 9px;
  max-height: 360px;
  overflow-y: auto;
}
.cand {
  border: 1px solid var(--color-border-2);
  border-radius: 8px;
  padding: 10px 12px;
}
.c-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 11.5px;
}
.c-api {
  font-size: 9.5px;
  color: var(--color-text-3);
  margin-top: 2px;
}
.c-props {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 6px;
}
.prop {
  font-size: 9px;
  background: var(--color-bg);
  border: 1px solid var(--color-border-2);
  border-radius: 4px;
  padding: 0 5px;
  color: var(--color-text-2);
}
.c-evidence {
  margin-top: 6px;
  font-size: 10.5px;
  color: var(--color-text-2);
}
.c-source {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-top: 6px;
}
.c-src-text {
  font-size: 9.5px;
  color: var(--color-text-3);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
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
.src-tip {
  margin-top: 9px;
  font-size: 9.5px;
  color: var(--color-text-3);
}
@media (max-width: 1400px) {
  .knowledge-grid {
    grid-template-columns: 230px minmax(0, 1fr);
  }
  .right-col {
    grid-column: 1 / -1;
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 14px;
    align-items: start;
  }
  .right-col .panel {
    margin-top: 0 !important;
  }
}
@media (max-width: 1000px) {
  .stat-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .knowledge-grid {
    grid-template-columns: 1fr;
  }
  .right-col {
    grid-template-columns: 1fr;
  }
  .chat-list {
    max-height: 420px;
  }
}
</style>
