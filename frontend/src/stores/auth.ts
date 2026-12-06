import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { getProfile, switchRole } from '@/api/auth'
import { setActiveRole } from '@/api/request'
import type { RoleName, UserDTO } from '@/types/auth'

export const ROLE_LABELS: Record<RoleName, string> = {
  'ontology-owner': '本体 Owner',
  'ontology-editor': '本体 Editor',
  'ontology-reviewer': '评审专家',
  'ontology-viewer': '本体 Viewer',
  'data-engineer': '数据工程师',
  'knowledge-operator': '知识运营',
  'agent-engineer': 'Agent 工程师',
  discoverer: 'Discoverer',
}

export const useAuthStore = defineStore('auth', () => {
  const user = ref<UserDTO | null>(null)
  const rolePresets = ref<RoleName[]>([])
  const loading = ref(false)
  const error = ref('')

  const roles = computed<RoleName[]>(() => user.value?.roles ?? [])
  const permissions = computed<string[]>(() => user.value?.permissions ?? [])
  const isEditor = computed(() => permissions.value.includes('edit:model'))
  const isReviewer = computed(() => permissions.value.includes('approve:publish'))

  function can(action: string): boolean {
    return permissions.value.includes(action)
  }

  async function fetchProfile(): Promise<void> {
    if (user.value) {
      return
    }
    loading.value = true
    try {
      const profile = await getProfile()
      user.value = profile.user
      rolePresets.value = profile.rolePresets
    } catch (err) {
      error.value = err instanceof Error ? err.message : '身份加载失败'
    } finally {
      loading.value = false
    }
  }

  async function changeRole(role: RoleName): Promise<void> {
    const updated = await switchRole(role)
    user.value = updated
    setActiveRole(role)
  }

  function logout(): void {
    localStorage.removeItem('os-token')
    localStorage.removeItem('os-role')
    user.value = null
  }

  return {
    user,
    rolePresets,
    loading,
    error,
    roles,
    permissions,
    isEditor,
    isReviewer,
    can,
    fetchProfile,
    changeRole,
    logout,
  }
})
