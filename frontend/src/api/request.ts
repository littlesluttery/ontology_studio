import axios, { AxiosError, type AxiosRequestConfig } from 'axios'
import { ElMessage } from 'element-plus'
import type { ApiResponse } from '@/types/api'

export const DEMO_TOKEN = 'ontology-studio-demo-token'
const TOKEN_KEY = 'os-token'
const ROLE_KEY = 'os-role'

export class RequestError extends Error {
  code: number
  status: number
  detail: unknown

  constructor(message: string, code: number, status: number, detail: unknown = null) {
    super(message)
    this.name = 'RequestError'
    this.code = code
    this.status = status
    this.detail = detail
  }
}

declare module 'axios' {
  export interface AxiosRequestConfig {
    silent?: boolean
  }
}

export function getToken(): string {
  return localStorage.getItem(TOKEN_KEY) || ''
}

export function setToken(token: string): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token)
  } else {
    localStorage.removeItem(TOKEN_KEY)
  }
}

export function getActiveRole(): string {
  return localStorage.getItem(ROLE_KEY) || ''
}

export function setActiveRole(role: string): void {
  if (role) {
    localStorage.setItem(ROLE_KEY, role)
  } else {
    localStorage.removeItem(ROLE_KEY)
  }
}

function requestId(): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) {
    return crypto.randomUUID()
  }
  return 'idem-' + Date.now().toString(36) + Math.random().toString(36).slice(2, 10)
}

const instance = axios.create({ baseURL: '/api/v1', timeout: 30000 })

instance.interceptors.request.use((config) => {
  const token = getToken()
  config.headers.set('X-Token', token)
  if (token) {
    config.headers.set('Authorization', `Bearer ${token}`)
  }
  const role = getActiveRole()
  if (role) {
    config.headers.set('X-Active-Role', role)
  }
  const method = (config.method || 'get').toLowerCase()
  if (['post', 'put', 'patch', 'delete'].includes(method) && !config.headers.has('Idempotency-Key')) {
    config.headers.set('Idempotency-Key', requestId())
  }
  return config
})

function messageOf(status: number, fallback: string): string {
  switch (status) {
    case 401:
      return '未登录或令牌失效，请重新进入平台'
    case 403:
      return '当前角色无此操作权限'
    case 404:
      return '资源不存在'
    case 409:
      return '状态冲突，请刷新后重试'
    default:
      return fallback
  }
}

instance.interceptors.response.use(
  (response) => {
    const payload = response.data as ApiResponse<unknown> | unknown
    if (payload && typeof payload === 'object' && 'code' in (payload as Record<string, unknown>)) {
      const envelope = payload as ApiResponse<unknown>
      if (envelope.code === 0) {
        response.data = envelope.data
        return response
      }
      throw new RequestError(envelope.message, envelope.code, response.status, envelope.data)
    }
    return response
  },
  (error: AxiosError<ApiResponse<unknown>>) => {
    const status = error.response?.status ?? 0
    const envelope = error.response?.data
    const raw = envelope?.message || error.message || '请求失败'
    const message = messageOf(status, raw)
    if (!error.config?.silent) {
      ElMessage({ type: status === 422 ? 'warning' : 'error', message, showClose: true })
    }
    if (status === 401) {
      localStorage.removeItem(TOKEN_KEY)
      localStorage.removeItem(ROLE_KEY)
      if (!window.location.pathname.startsWith('/login')) {
        window.location.href = '/login'
      }
    }
    return Promise.reject(new RequestError(message, envelope?.code ?? status, status, envelope?.data ?? null))
  },
)

export async function apiRequest<T>(config: AxiosRequestConfig): Promise<T> {
  const response = await instance.request<T>(config)
  return response.data
}

export function apiGet<T>(url: string, params?: Record<string, unknown>, config?: AxiosRequestConfig): Promise<T> {
  return apiRequest<T>({ ...config, url, method: 'get', params })
}

export function apiPost<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> {
  return apiRequest<T>({ ...config, url, method: 'post', data })
}

export function apiPut<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> {
  return apiRequest<T>({ ...config, url, method: 'put', data })
}

export function apiPatch<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> {
  return apiRequest<T>({ ...config, url, method: 'patch', data })
}

export function apiDelete<T>(url: string, config?: AxiosRequestConfig): Promise<T> {
  return apiRequest<T>({ ...config, url, method: 'delete' })
}

export async function downloadFile(url: string, filename: string, params?: Record<string, unknown>): Promise<void> {
  const response = await instance.get<Blob>(url, { params, responseType: 'blob' })
  const blob = response.data instanceof Blob ? response.data : new Blob([response.data as BlobPart])
  const href = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = href
  anchor.download = filename
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(href)
}
