import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import {
  exportPackage,
  generateCode,
  getAssemblyMessages,
  getAssemblyState,
  getManifest,
  toggleLayer as apiToggleLayer,
} from '@/api/assembly'
import type {
  AssemblyLayerDTO,
  AssemblyMessageDTO,
  ExportManifestDTO,
  GenerateResultDTO,
} from '@/types/assembly'

export const useAssemblyStore = defineStore('assembly', () => {
  const layers = ref<AssemblyLayerDTO[]>([])
  const messages = ref<AssemblyMessageDTO[]>([])
  const manifest = ref<ExportManifestDTO | null>(null)
  const sessionId = ref('session-042')
  const target = ref<{ appName: string; objectTypes: number; sessionId: string } | null>(null)
  const generating = ref(false)
  const exporting = ref(false)
  const error = ref('')

  const allAssembled = computed(() => layers.value.length > 0 && layers.value.every((layer) => layer.status === 'ready'))

  async function load(): Promise<void> {
    try {
      const [state, messageResult, manifestResult] = await Promise.all([
        getAssemblyState(),
        getAssemblyMessages(),
        getManifest(),
      ])
      layers.value = state.layers
      target.value = state.target
      sessionId.value = messageResult.sessionId
      messages.value = messageResult.items
      manifest.value = manifestResult
    } catch (err) {
      error.value = err instanceof Error ? err.message : '装配中心加载失败'
    }
  }

  async function toggleLayer(layerId: string, status?: string): Promise<void> {
    const result = await apiToggleLayer(layerId, status ? { status } : {})
    layers.value = result.layers
  }

  async function generate(prompt: string): Promise<GenerateResultDTO> {
    generating.value = true
    try {
      const result = await generateCode(prompt, sessionId.value)
      const messageResult = await getAssemblyMessages()
      messages.value = messageResult.items
      return result
    } finally {
      generating.value = false
    }
  }

  async function refreshManifest(): Promise<void> {
    manifest.value = await getManifest()
  }

  async function downloadPackage(): Promise<void> {
    exporting.value = true
    try {
      await exportPackage()
    } finally {
      exporting.value = false
    }
  }

  return {
    layers,
    messages,
    manifest,
    sessionId,
    target,
    generating,
    exporting,
    error,
    allAssembled,
    load,
    toggleLayer,
    generate,
    refreshManifest,
    downloadPackage,
  }
})
