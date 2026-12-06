export interface ApiResponse<T> {
  code: number
  data: T
  message: string
  traceId?: string
}

export interface ApiErrorDetail {
  code?: number
  message?: string
  data?: unknown
}

export interface ListResult<T> {
  items: T[]
  total: number
}

export interface SearchResult {
  kind: 'objectType' | 'cq' | 'document' | 'action'
  id: string
  title: string
  subtitle: string
  path: string
}

export interface SearchGroup {
  label: string
  items: SearchResult[]
}
