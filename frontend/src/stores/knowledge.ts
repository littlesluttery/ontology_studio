import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import {
  ask as apiAsk,
  deleteDoc as apiDeleteDoc,
  extract as apiExtract,
  getDocs,
  getGraph,
  getMessages,
  getRefs,
  getStats,
  openSource,
  updateDoc as apiUpdateDoc,
  uploadDoc as apiUploadDoc,
} from '@/api/knowledge'
import type {
  ChatMessageDTO,
  ExtractResultDTO,
  KnowledgeDocDTO,
  KnowledgeStatsDTO,
  MiniGraphDTO,
  SourceReferenceDTO,
} from '@/types/knowledge'

export const useKnowledgeStore = defineStore('knowledge', () => {
  const stats = ref<KnowledgeStatsDTO | null>(null)
  const messages = ref<ChatMessageDTO[]>([])
  const sourceRefs = ref<SourceReferenceDTO[]>([])
  const graph = ref<MiniGraphDTO | null>(null)
  const docs = ref<KnowledgeDocDTO[]>([])
  const activeRef = ref<SourceReferenceDTO | null>(null)
  const sourceDrawerOpen = ref(false)
  const extraction = ref<ExtractResultDTO | null>(null)
  const loading = ref(false)
  const asking = ref(false)
  const error = ref('')

  const hasUnknownAnswer = computed(() => messages.value.some((message) => message.tone === 'unknown'))

  async function load(): Promise<void> {
    loading.value = true
    try {
      const [statsResult, messagesResult, refsResult, graphResult, docsResult] = await Promise.all([
        getStats(),
        getMessages(),
        getRefs(),
        getGraph(),
        getDocs(),
      ])
      stats.value = statsResult
      messages.value = messagesResult.items
      sourceRefs.value = refsResult.items
      graph.value = graphResult
      docs.value = docsResult.items
    } catch (err) {
      error.value = err instanceof Error ? err.message : '知识中心加载失败'
    } finally {
      loading.value = false
    }
  }

  async function ask(question: string): Promise<void> {
    if (!question.trim()) {
      return
    }
    asking.value = true
    const optimistic: ChatMessageDTO = {
      id: 'local-' + Date.now(),
      role: 'user',
      content: question,
      citations: [],
      status: 'done',
      createdAt: new Date().toISOString(),
    }
    messages.value = [...messages.value, optimistic]
    try {
      const answer = await apiAsk(question)
      messages.value = [...messages.value, answer]
    } finally {
      asking.value = false
    }
  }

  async function open(refId: string): Promise<void> {
    activeRef.value = await openSource(refId)
    sourceDrawerOpen.value = true
  }

  function closeSource(): void {
    sourceDrawerOpen.value = false
  }

  async function extract(docId: string): Promise<ExtractResultDTO> {
    extraction.value = await apiExtract(docId)
    return extraction.value
  }

  async function upload(payload: Record<string, unknown>): Promise<void> {
    await apiUploadDoc(payload)
    await refreshDocs()
  }

  async function refreshDocs(): Promise<void> {
    const [docsResult, statsResult, refsResult, messagesResult] = await Promise.all([
      getDocs(),
      getStats(),
      getRefs(),
      getMessages(),
    ])
    docs.value = docsResult.items
    stats.value = statsResult
    sourceRefs.value = refsResult.items
    messages.value = messagesResult.items
  }

  async function updateDoc(
    docId: string,
    payload: { title?: string; docVersion?: string; sourceType?: string },
  ): Promise<KnowledgeDocDTO> {
    const updated = await apiUpdateDoc(docId, payload)
    await refreshDocs()
    return updated
  }

  async function removeDoc(docId: string): Promise<{ id: string; title: string; removedRefs: number }> {
    const result = await apiDeleteDoc(docId)
    await refreshDocs()
    return result
  }

  return {
    stats,
    messages,
    sourceRefs,
    graph,
    docs,
    activeRef,
    sourceDrawerOpen,
    extraction,
    loading,
    asking,
    error,
    hasUnknownAnswer,
    load,
    ask,
    open,
    closeSource,
    extract,
    upload,
    updateDoc,
    removeDoc,
  }
})
