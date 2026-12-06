import { computed } from 'vue'
import { useAuthStore } from '@/stores/auth'
import type { Zone } from '@/types/ontology'

export function usePermission() {
  const auth = useAuthStore()

  const can = (action: string): boolean => auth.can(action)

  const canZoneWrite = (zone: Zone): boolean => {
    if (zone === 'production') {
      return false
    }
    return auth.can(`zone:write:${zone}`)
  }

  const readonlyZone = (zone: Zone): boolean => zone === 'production'

  const canPublish = computed(() => auth.can('approve:publish'))
  const canEditModel = computed(() => auth.can('edit:model'))
  const canExecuteAction = computed(() => auth.can('execute:action'))
  const canReadSensitive = computed(() => auth.can('read:sensitive'))

  const describeDenied = (action: string): string => `当前角色（${auth.user?.title ?? '未知'}）缺少权限：${action}`

  return {
    can,
    canZoneWrite,
    readonlyZone,
    canPublish,
    canEditModel,
    canExecuteAction,
    canReadSensitive,
    describeDenied,
  }
}
