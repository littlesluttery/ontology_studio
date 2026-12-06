<script setup lang="ts">
import { computed } from 'vue'
import OntTag from '@/components/base/OntTag.vue'
import OntButton from '@/components/base/OntButton.vue'
import SourceRef from './SourceRef.vue'
import ConfidenceTag from './ConfidenceTag.vue'
import type { AiMessageDTO } from '@/types/ai'
import type { SourceReferenceDTO } from '@/types/knowledge'

const props = defineProps<{ message: AiMessageDTO }>()

const emit = defineEmits<{
  'cite-click': [ref: SourceReferenceDTO]
  adopt: [candidateId: string]
  ignore: [candidateId: string]
  'open-source': [ref: SourceReferenceDTO]
}>()

const isUser = computed(() => props.message.role === 'user')
const candidate = computed(() => props.message.candidate ?? null)
</script>

<template>
  <div class="ai-msg" :class="isUser ? 'user' : 'ai'">
    <div class="av" :class="isUser ? 'user-av' : 'ai-av'">{{ isUser ? '我' : '✦' }}</div>
    <div class="body">
      <div class="bubble" :class="{ streaming: message.streaming }">
        <p v-if="message.content" class="text">{{ message.content }}</p>
        <p v-else-if="message.streaming" class="typing">正在生成候选模型…</p>
        <div v-if="message.citations?.length" class="cites">
          <SourceRef
            v-for="ref in message.citations"
            :key="ref.refId"
            :source="ref"
            @open="emit('open-source', $event)"
          />
        </div>
      </div>

      <div v-if="candidate" class="candidate">
        <div class="c-head">
          <b>✦ {{ candidate.label }}（候选）</b>
          <ConfidenceTag :value="candidate.confidence" />
        </div>
        <div class="c-props">
          <span v-for="prop in candidate.properties" :key="prop.apiName" class="prop">
            {{ prop.apiName }} : {{ prop.dataType }}
          </span>
        </div>
        <div class="c-meta">来源：{{ candidate.source }} · 只进候选区，待人工确认</div>
        <div class="c-actions">
          <OntButton size="small" type="primary" @click="emit('adopt', candidate.id)">纳入候选区</OntButton>
          <OntButton size="small" @click="emit('ignore', candidate.id)">忽略</OntButton>
          <button
            v-if="candidate.citations.length"
            class="link"
            type="button"
            @click="emit('open-source', candidate.citations[0])"
          >
            查看原文依据
          </button>
        </div>
      </div>

      <div v-if="message.disclaimer" class="disclaimer">{{ message.disclaimer }}</div>
      <OntTag v-if="message.streaming" tone="t" size="small">流式生成中</OntTag>
    </div>
  </div>
</template>

<style scoped>
.ai-msg {
  display: flex;
  gap: 9px;
  margin-bottom: 11px;
}
.ai-msg.user {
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
}
.ai-av {
  background: linear-gradient(135deg, var(--color-primary), #7c3aed);
}
.user-av {
  background: #94a3b8;
  font-weight: 700;
}
.body {
  max-width: 92%;
  min-width: 0;
}
.bubble {
  background: var(--color-bg);
  border: 1px solid var(--color-border-2);
  border-radius: 8px;
  padding: 9px 12px;
  font-size: 11px;
  line-height: 1.7;
}
.user .bubble {
  background: var(--color-primary);
  border-color: var(--color-primary);
  color: #fff;
}
.text {
  white-space: pre-wrap;
  word-break: break-word;
}
.typing {
  color: var(--color-text-3);
}
.cites {
  margin-top: 6px;
  display: flex;
  flex-wrap: wrap;
  gap: 2px;
}
.candidate {
  margin-top: 8px;
  background: var(--color-teal-bg);
  border: 1px dashed var(--color-teal);
  border-radius: 8px;
  padding: 10px 12px;
}
.c-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 11.5px;
  color: var(--color-teal);
}
.c-props {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 7px;
}
.prop {
  font-family: var(--font-mono);
  font-size: 9.5px;
  background: var(--color-surface);
  border: 1px solid var(--color-border-2);
  border-radius: 4px;
  padding: 1px 5px;
  color: var(--color-text-2);
}
.c-meta {
  font-size: 9.5px;
  color: var(--color-text-3);
  margin-top: 6px;
}
.c-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 8px;
  flex-wrap: wrap;
}
.link {
  border: none;
  background: transparent;
  color: var(--color-primary);
  font-size: 10px;
  cursor: pointer;
  padding: 0;
}
.disclaimer {
  margin-top: 6px;
  font-size: 9.5px;
  color: var(--color-text-3);
}
</style>
