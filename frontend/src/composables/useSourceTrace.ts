import { computed } from 'vue'
import { useKnowledgeStore } from '@/stores/knowledge'
import type { SourceReferenceDTO } from '@/types/knowledge'

/**
 * 来源溯源：解析 source_id / chunk_id / offset 并在抽屉中定位原文片段。
 */
export function useSourceTrace() {
  const knowledge = useKnowledgeStore()

  const activeRef = computed<SourceReferenceDTO | null>(() => knowledge.activeRef)
  const drawerOpen = computed({
    get: () => knowledge.sourceDrawerOpen,
    set: (value: boolean) => {
      if (!value) {
        knowledge.closeSource()
      }
    },
  })

  async function open(refId: string): Promise<void> {
    await knowledge.open(refId)
  }

  function offsetLabel(ref: SourceReferenceDTO | null): string {
    if (!ref) {
      return ''
    }
    return `${ref.title} · ${ref.section} · ${ref.page} · chunk ${ref.chunkId} · offset ${ref.offsetStart}-${ref.offsetEnd}`
  }

  function evidenceText(ref: SourceReferenceDTO | null): string {
    if (!ref) {
      return ''
    }
    return ref.snippet || '（原文片段未缓存）'
  }

  return { activeRef, drawerOpen, open, offsetLabel, evidenceText }
}
