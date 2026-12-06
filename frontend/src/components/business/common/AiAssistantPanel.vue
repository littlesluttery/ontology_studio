<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import AiMessage from './AiMessage.vue'
import OntButton from '@/components/base/OntButton.vue'
import OntIcon from '@/components/base/OntIcon.vue'
import OntEmpty from '@/components/base/OntEmpty.vue'
import type { AiContextDTO, AiMessageDTO } from '@/types/ai'
import type { SourceReferenceDTO } from '@/types/knowledge'

const props = withDefaults(
  defineProps<{
    context: AiContextDTO
    messages: AiMessageDTO[]
    loading?: boolean
  }>(),
  { loading: false },
)

const emit = defineEmits<{
  send: [text: string]
  'adopt-candidate': [candidateId: string]
  'ignore-candidate': [candidateId: string]
  'open-source': [ref: SourceReferenceDTO]
}>()

const text = ref('')
const listEl = ref<HTMLDivElement | null>(null)

async function scrollToBottom(): Promise<void> {
  await nextTick()
  if (listEl.value) {
    listEl.value.scrollTop = listEl.value.scrollHeight
  }
}

watch(
  () => [props.messages.length, props.messages[props.messages.length - 1]?.content],
  scrollToBottom,
  { deep: true },
)

function submit(): void {
  const value = text.value.trim()
  if (!value || props.loading) {
    return
  }
  emit('send', value)
  text.value = ''
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    submit()
  }
}
</script>

<template>
  <div class="ai-panel">
    <div ref="listEl" class="list">
      <AiMessage
        v-for="message in messages"
        :key="message.id"
        :message="message"
        @adopt="emit('adopt-candidate', $event)"
        @ignore="emit('ignore-candidate', $event)"
        @open-source="emit('open-source', $event)"
        @cite-click="emit('open-source', $event)"
      />
      <OntEmpty v-if="!messages.length" compact description="向 AI 提问：依据文档抽取候选对象、分析 CQ 缺口、生成约束草案" />
    </div>
    <div class="input-row">
      <el-input
        v-model="text"
        type="textarea"
        :autosize="{ minRows: 1, maxRows: 3 }"
        resize="none"
        :placeholder="`向 AI 提问（当前范围：${context.scope}）… Enter 发送，Shift+Enter 换行`"
        @keydown="onKeydown"
      />
      <OntButton type="primary" size="small" :loading="loading" icon="sparkles" @click="submit">发送</OntButton>
    </div>
    <div class="foot-note">
      <OntIcon name="shield" :size="11" />
      模型只做提案，人做判断；AI 产物只进候选区，未过校验闸不是资产。
    </div>
  </div>
</template>

<style scoped>
.ai-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}
.list {
  flex: 1;
  overflow-y: auto;
  padding: 4px 2px;
  min-height: 0;
}
.input-row {
  display: flex;
  gap: 8px;
  align-items: flex-end;
  margin-top: 4px;
}
.input-row :deep(.el-textarea__inner) {
  font-size: 11px;
  padding: 7px 10px;
  line-height: 1.6;
}
.foot-note {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 9.5px;
  color: var(--color-text-3);
  margin-top: 6px;
}
</style>
