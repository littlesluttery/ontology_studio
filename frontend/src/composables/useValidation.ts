import { useValidationStore } from '@/stores/validation'
import { useCanvasStore } from '@/stores/canvas'
import { usePolling } from './usePolling'
import type { ValidationIssue } from '@/types/validation'

export function useValidation() {
  const validation = useValidationStore()
  const canvas = useCanvasStore()
  const { polling, start, stop } = usePolling()

  async function runWithProgress(spaceId = 'supply-chain'): Promise<void> {
    await start(
      () => validation.runValidationFor(spaceId).then(() => validation.gates),
      (gates) => gates.length === 3 && gates.every((gate) => gate.status !== 'warn' || gate.issues.length > 0),
      () => undefined,
      { interval: 600, maxAttempts: 4 },
    )
  }

  function locate(issue: ValidationIssue): void {
    const target = issue.target || ''
    if (target && canvas.selectedNodeId !== target) {
      canvas.selectedNodeId = target
      canvas.fitView()
    }
    validation.locate(issue)
  }

  return { validation, polling, runWithProgress, stop, locate }
}
