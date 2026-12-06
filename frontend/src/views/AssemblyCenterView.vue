<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import OntButton from '@/components/base/OntButton.vue'
import OntTag from '@/components/base/OntTag.vue'
import OntEmpty from '@/components/base/OntEmpty.vue'
import { useAssemblyStore } from '@/stores/assembly'
import type { AssemblyLayerDTO, AssemblyMessageDTO } from '@/types/assembly'

const assembly = useAssemblyStore()

const prompt = ref('生成一个「违约合同看板」：按责任人分组，展示合同金额与状态')
const chatEl = ref<HTMLDivElement | null>(null)
const producedFiles = ref<string[]>([])

const layers = computed(() => assembly.layers)
const manifest = computed(() => assembly.manifest)
const readyCount = computed(() => layers.value.filter((layer) => layer.status === 'ready').length)

const statusTone = (status: AssemblyLayerDTO['status']): 'g' | 'o' | 'r' => {
  if (status === 'ready') return 'g'
  if (status === 'pending') return 'o'
  return 'r'
}

const statusLabel: Record<AssemblyLayerDTO['status'], string> = {
  ready: '已就绪',
  pending: '待装配',
  error: '异常',
}

function scrollToBottom(): void {
  nextTick(() => {
    if (chatEl.value) {
      chatEl.value.scrollTop = chatEl.value.scrollHeight
    }
  })
}

watch(() => assembly.messages.length, scrollToBottom, { deep: true })

onMounted(async () => {
  await assembly.load()
  scrollToBottom()
})

async function toggle(layer: AssemblyLayerDTO): Promise<void> {
  await assembly.toggleLayer(layer.id)
  ElMessage.success(`装配层「${layer.name}」已更新`)
}

async function generate(): Promise<void> {
  const value = prompt.value.trim()
  if (!value) {
    ElMessage.warning('请描述要生成或修改的功能')
    return
  }
  if (!assembly.allAssembled) {
    ElMessage.warning('四层装配未全部就绪，对话开发只能在装配约束内生成')
    return
  }
  const result = await assembly.generate(value)
  producedFiles.value = result.files
  ElMessage.success(`已生成到会话目录 ${result.sessionDir}`)
}

async function download(): Promise<void> {
  await assembly.downloadPackage()
  ElMessage.success('开发包已导出（标准源码，脱离平台可运行）')
}

function roleLabel(message: AssemblyMessageDTO): string {
  return message.role === 'user' ? '我' : '✦'
}
</script>

<template>
  <div class="fade-in">
    <div class="page-head">
      <div>
        <h1>应用装配中心</h1>
        <p>需求探索 → 业务本体 → 四层装配 → 对话开发 → 导出交付；本体直接驱动应用生成</p>
      </div>
      <div class="actions">
        <OntButton icon="refresh" @click="assembly.load">刷新装配状态</OntButton>
        <OntButton type="primary" icon="download" :loading="assembly.exporting" @click="download">导出开发包 ZIP</OntButton>
      </div>
    </div>

    <div class="target-strip">
      <div class="t-main">
        <span class="t-label">目标应用</span>
        <b>{{ manifest?.appName ?? assembly.target?.appName ?? '合同履约管理系统' }}</b>
        <OntTag tone="p" size="small">{{ assembly.sessionId }}</OntTag>
        <OntTag :tone="assembly.allAssembled ? 'g' : 'o'" size="small">
          {{ readyCount }} / {{ layers.length }} 层就绪
        </OntTag>
      </div>
      <div class="t-counts" v-if="manifest">
        <span>对象类型 <b>{{ manifest.ontology.objectTypes }}</b></span>
        <span>链接 <b>{{ manifest.ontology.links }}</b></span>
        <span>操作 <b>{{ manifest.ontology.actions }}</b></span>
        <span>函数 <b>{{ manifest.ontology.functions }}</b></span>
        <span>CQ <b>{{ manifest.ontology.cqs }}</b></span>
      </div>
    </div>

    <div class="layer-grid">
      <article v-for="layer in layers" :key="layer.id" class="layer-card" :class="layer.status">
        <div class="l-head">
          <span class="seq">{{ layer.seq }}</span>
          <div>
            <b>{{ layer.name }}</b>
            <div class="tech mono">{{ layer.tech }}</div>
          </div>
          <OntTag :tone="statusTone(layer.status)" size="small">{{ statusLabel[layer.status] }}</OntTag>
        </div>
        <p class="l-desc">{{ layer.description }}</p>
        <button type="button" class="l-toggle" @click="toggle(layer)">
          {{ layer.status === 'ready' ? '置为待装配' : '标记为就绪' }}
        </button>
      </article>
      <OntEmpty v-if="!layers.length" description="尚未加载四层装配" />
    </div>

    <div v-if="!assembly.allAssembled" class="note warn" style="margin-top: 14px">
      <b>装配约束</b>
      四层装配未全部就绪时，对话开发被禁止；应用只能在已装配的技术底座与本体约束内生成。
    </div>

    <div class="asm-grid">
      <section class="panel chat-panel">
        <div class="panel-head">
          <span>对话式开发（会话隔离目录）</span>
          <span class="mono">{{ assembly.messages.length }} 条</span>
        </div>
        <div ref="chatEl" class="chat-list">
          <div v-for="message in assembly.messages" :key="message.id" class="msg" :class="message.role">
            <div class="av">{{ roleLabel(message) }}</div>
            <div class="bubble">
              <p>{{ message.content }}</p>
              <div v-if="message.files.length" class="files">
                <span v-for="file in message.files" :key="file" class="file mono">{{ file }}</span>
              </div>
              <div class="msg-time">{{ message.createdAt }} · {{ message.sessionId }}</div>
            </div>
          </div>
          <div v-if="assembly.generating" class="msg ai">
            <div class="av">✦</div>
            <div class="bubble typing">正在按装配约束生成源码到会话目录…</div>
          </div>
          <OntEmpty v-if="!assembly.messages.length" description="描述一个业务界面，AI 将按本体与装配层生成源码" />
        </div>
        <div class="composer">
          <el-input v-model="prompt" type="textarea" :autosize="{ minRows: 2, maxRows: 4 }" resize="none" placeholder="描述要生成或修改的功能…" />
          <div class="composer-foot">
            <span class="hint">产物写入会话独立目录，与其他会话互不覆盖</span>
            <OntButton type="primary" icon="sparkles" :loading="assembly.generating" :disabled="!assembly.allAssembled" @click="generate">生成代码</OntButton>
          </div>
        </div>
      </section>

      <aside class="right-col">
        <section class="panel">
          <div class="panel-head">
            <span>导出清单</span>
            <span class="mono">{{ manifest?.items.filter((item) => item.included).length ?? 0 }} 项</span>
          </div>
          <div class="panel-body">
            <div v-for="item in manifest?.items ?? []" :key="item.key" class="manifest-item">
              <span class="mi-check" :class="{ on: item.included }">{{ item.included ? '✓' : '○' }}</span>
              <div class="mi-main">
                <b>{{ item.label }}</b>
                <span>{{ item.detail }}</span>
              </div>
            </div>
            <OntEmpty v-if="!manifest" compact description="尚未加载导出清单" />
          </div>
        </section>

        <section class="panel" style="margin-top: 14px">
          <div class="panel-head">
            <span>交付标准</span>
            <OntTag v-if="manifest" :tone="manifest.standard.privateTemplate ? 'o' : 'g'" size="small">
              {{ manifest.standard.privateTemplate ? '含私有模板' : '无私有模板' }}
            </OntTag>
          </div>
          <div class="panel-body">
            <div class="standard">
              <div><span>离线可运行</span><b>{{ manifest?.standard.runnableOffline ? '是' : '否' }}</b></div>
              <div><span>会话</span><b class="mono">{{ assembly.sessionId }}</b></div>
              <div><span>目标对象类型</span><b>{{ assembly.target?.objectTypes ?? '—' }}</b></div>
            </div>
            <p class="standard-note">{{ manifest?.standard.note }}</p>
          </div>
        </section>

        <section v-if="producedFiles.length" class="panel" style="margin-top: 14px">
          <div class="panel-head">
            <span>本次生成文件</span>
            <span class="mono">{{ producedFiles.length }}</span>
          </div>
          <div class="panel-body">
            <div v-for="file in producedFiles" :key="file" class="gen-file mono">{{ file }}</div>
          </div>
        </section>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.target-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  padding: 12px 16px;
}
.t-main {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.t-label {
  font-size: 10px;
  color: var(--color-text-3);
}
.t-main b {
  font-size: 13px;
}
.t-counts {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  font-size: 10px;
  color: var(--color-text-2);
}
.t-counts b {
  color: var(--color-text);
}
.layer-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-top: 14px;
}
.layer-card {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  padding: 13px 15px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.layer-card.ready {
  border-top: 3px solid var(--color-success);
}
.layer-card.pending {
  border-top: 3px solid var(--color-warn);
}
.layer-card.error {
  border-top: 3px solid var(--color-danger);
}
.l-head {
  display: flex;
  align-items: flex-start;
  gap: 8px;
}
.seq {
  width: 22px;
  height: 22px;
  border-radius: 6px;
  background: var(--color-primary-bg);
  color: var(--color-primary);
  font-size: 10px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 22px;
}
.l-head b {
  font-size: 12px;
  display: block;
}
.tech {
  font-size: 8.5px;
  color: var(--color-text-3);
  margin-top: 1px;
}
.l-desc {
  font-size: 10px;
  color: var(--color-text-2);
  line-height: 1.6;
  flex: 1;
}
.l-toggle {
  border: 1px solid var(--color-border);
  background: var(--color-surface);
  color: var(--color-text-2);
  border-radius: 6px;
  font-size: 9.5px;
  padding: 4px 0;
  cursor: pointer;
  font-family: inherit;
}
.l-toggle:hover {
  border-color: var(--color-primary);
  color: var(--color-primary);
}
.asm-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 360px;
  gap: 14px;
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
.panel-body {
  padding: 12px 14px;
}
.chat-list {
  flex: 1;
  max-height: 460px;
  min-height: 300px;
  overflow-y: auto;
  padding: 14px 16px;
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
.bubble.typing {
  color: var(--color-text-3);
}
.files {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 7px;
}
.file {
  font-size: 9px;
  background: var(--color-surface);
  border: 1px solid var(--color-border-2);
  border-radius: 4px;
  padding: 1px 6px;
  color: var(--color-primary);
}
.msg-time {
  margin-top: 5px;
  font-size: 9px;
  color: var(--color-text-3);
}
.composer {
  border-top: 1px solid var(--color-border-2);
  padding: 10px 14px 13px;
}
.composer :deep(.el-textarea__inner) {
  font-size: 11px;
  padding: 7px 10px;
  line-height: 1.6;
}
.composer-foot {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 7px;
}
.hint {
  font-size: 9.5px;
  color: var(--color-text-3);
  flex: 1;
}
.manifest-item {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  padding: 7px 0;
  border-bottom: 1px solid var(--color-border-2);
}
.mi-check {
  width: 16px;
  height: 16px;
  border-radius: 4px;
  border: 1px solid var(--color-border);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 9px;
  color: var(--color-text-3);
  flex: 0 0 16px;
}
.mi-check.on {
  background: var(--color-success-bg);
  border-color: #bbf7d0;
  color: var(--color-success);
}
.mi-main {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}
.mi-main b {
  font-size: 11px;
}
.mi-main span {
  font-size: 9.5px;
  color: var(--color-text-3);
}
.standard {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 10.5px;
}
.standard > div {
  display: flex;
  justify-content: space-between;
  gap: 10px;
}
.standard span {
  color: var(--color-text-2);
}
.standard-note {
  margin-top: 9px;
  font-size: 9.5px;
  color: var(--color-text-3);
  line-height: 1.6;
}
.gen-file {
  font-size: 9.5px;
  color: var(--color-teal);
  padding: 3px 0;
  border-bottom: 1px dashed var(--color-border-2);
  word-break: break-all;
}
@media (max-width: 1300px) {
  .layer-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 1000px) {
  .asm-grid {
    grid-template-columns: 1fr;
  }
  .layer-grid {
    grid-template-columns: 1fr;
  }
}
</style>
