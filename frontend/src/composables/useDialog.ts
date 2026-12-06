import { reactive } from 'vue'

export interface DestructiveConfirm {
  visible: boolean
  title: string
  message: string
  impact: string[]
  confirmText: string
  resolve: ((value: boolean) => void) | null
}

export const confirmState = reactive<DestructiveConfirm>({
  visible: false,
  title: '破坏性变更确认',
  message: '',
  impact: [],
  confirmText: '确认继续',
  resolve: null,
})

/**
 * 破坏性操作二次确认：展示影响面，需显式确认；替代浏览器原生 confirm。
 */
export function confirmDestructive(options: {
  title?: string
  message: string
  impact?: string[]
  confirmText?: string
}): Promise<boolean> {
  confirmState.title = options.title ?? '破坏性变更确认'
  confirmState.message = options.message
  confirmState.impact = options.impact ?? []
  confirmState.confirmText = options.confirmText ?? '确认继续'
  confirmState.visible = true
  return new Promise<boolean>((resolve) => {
    confirmState.resolve = resolve
  })
}

export function settleConfirm(value: boolean): void {
  confirmState.resolve?.(value)
  confirmState.resolve = null
  confirmState.visible = false
}
