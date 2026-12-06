import { ElMessage, ElMessageBox } from 'element-plus'
import { usePermission } from './usePermission'
import { useValidationStore } from '@/stores/validation'
import type { Zone } from '@/types/ontology'

/**
 * 三区切换与发布守卫：生产区只读、破坏性变更强制二次确认。
 */
export function useZoneGuard() {
  const permission = usePermission()
  const validation = useValidationStore()

  async function guardZoneChange(zone: Zone): Promise<boolean> {
    if (zone === 'production') {
      const hasDestructive = (validation.diff?.lines ?? []).some((line) => line.kind === 'del')
      if (hasDestructive) {
        await ElMessageBox.confirm(
          '生产区为冻结只读版本；当前工作区存在破坏性变更，需先提交发布审批。',
          '生产区只读',
          { confirmButtonText: '查看校验结果', cancelButtonText: '留在工作区', type: 'warning' },
        ).catch(() => false)
      }
      return true
    }
    if (!permission.canZoneWrite(zone)) {
      ElMessage.warning(`当前角色不能写入${zone === 'candidate' ? '候选区' : '评审区'}`)
      return false
    }
    return true
  }

  async function guardPublish(): Promise<boolean> {
    if (!permission.canPublish.value) {
      ElMessage.error(permission.describeDenied('approve:publish'))
      return false
    }
    if (!validation.canPublish) {
      ElMessage.error(validation.publishBlockedReason || '发布门禁未通过')
      return false
    }
    const confirmed = await ElMessageBox.confirm(
      '发布将生成不可变版本快照并写入生产区，所有下游应用与 MCP 工具将切换到新版本。',
      '确认发布到生产区',
      { confirmButtonText: '确认发布', cancelButtonText: '取消', type: 'warning' },
    )
      .then(() => true)
      .catch(() => false)
    return confirmed
  }

  return { guardZoneChange, guardPublish }
}
