import { computed, ref } from 'vue'
import { useAiChatStore } from '@/stores/aiChat'
import { useOntologyStore } from '@/stores/ontology'
import type { AiContextDTO } from '@/types/ai'

export function useAiChat(scope: AiContextDTO['scope'] = 'modeling') {
  const chat = useAiChatStore()
  const ontology = useOntologyStore()
  const activeScope = ref(scope)

  const messages = computed(() => chat.sessions[activeScope.value] ?? [])
  const loading = computed(() => chat.streaming && chat.streamingScope === activeScope.value)

  function send(text: string): Promise<void> {
    return chat.sendStream(text, {
      ontologyId: ontology.ontologyId,
      scope: activeScope.value,
    })
  }

  function switchScope(next: AiContextDTO['scope']): void {
    activeScope.value = next
    chat.setScope(next)
  }

  return {
    chat,
    messages,
    loading,
    streaming: computed(() => chat.streaming),
    send,
    abort: chat.abort,
    clear: () => chat.clearSession(activeScope.value),
    adopt: chat.adopt,
    ignore: chat.ignore,
    switchScope,
  }
}
