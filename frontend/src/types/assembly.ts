export interface AssemblyLayerDTO {
  id: string
  seq: number
  name: string
  description: string
  tech: string
  status: 'ready' | 'pending' | 'error'
  config: Record<string, unknown>
}

export interface AssemblyStateDTO {
  layers: AssemblyLayerDTO[]
  allAssembled: boolean
  target: { appName: string; objectTypes: number; sessionId: string }
}

export interface AssemblyMessageDTO {
  id: string
  role: 'user' | 'ai'
  content: string
  files: string[]
  sessionId: string
  createdAt: string
}

export interface ManifestItemDTO {
  key: string
  label: string
  included: boolean
  detail: string
}

export interface ExportManifestDTO {
  appName: string
  ontology: {
    version: string
    objectTypes: number
    links: number
    actions: number
    functions: number
    cqs: number
  }
  items: ManifestItemDTO[]
  layers: AssemblyLayerDTO[]
  standard: { privateTemplate: boolean; runnableOffline: boolean; note: string }
}

export interface GenerateResultDTO {
  sessionId: string
  sessionDir: string
  files: string[]
  message: string
}
