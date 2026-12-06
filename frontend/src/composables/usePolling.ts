import { onBeforeUnmount, ref } from 'vue'

export interface PollingOptions {
  interval?: number
  maxAttempts?: number
  backoff?: boolean
}

/** 通用可取消轮询：用于长任务、校验进度与执行状态跟踪。 */
export function usePolling() {
  const polling = ref(false)
  const attempts = ref(0)
  let timer: ReturnType<typeof setTimeout> | null = null
  let cancelled = false

  function stop(): void {
    cancelled = true
    polling.value = false
    if (timer) {
      clearTimeout(timer)
      timer = null
    }
  }

  async function start<T>(
    task: () => Promise<T>,
    isDone: (result: T) => boolean,
    onTick?: (result: T) => void,
    options: PollingOptions = {},
  ): Promise<T | null> {
    stop()
    cancelled = false
    polling.value = true
    attempts.value = 0
    const interval = options.interval ?? 1500
    const maxAttempts = options.maxAttempts ?? 40

    let last: T | null = null
    for (;;) {
      if (cancelled) {
        return last
      }
      attempts.value += 1
      try {
        const result = await task()
        last = result
        onTick?.(result)
        if (isDone(result) || attempts.value >= maxAttempts) {
          polling.value = false
          return result
        }
      } catch {
        if (attempts.value >= maxAttempts) {
          polling.value = false
          return last
        }
      }
      const delay = options.backoff ? Math.min(interval * attempts.value, 8000) : interval
      await new Promise<void>((resolve) => {
        timer = setTimeout(resolve, delay)
      })
    }
  }

  onBeforeUnmount(stop)

  return { polling, attempts, start, stop }
}
