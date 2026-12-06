import { apiGet, apiPost } from './request'
import type { ProfileDTO, RoleName, UserDTO } from '@/types/auth'

export function getProfile(): Promise<ProfileDTO> {
  return apiGet('/auth/profile')
}

export function switchRole(role: RoleName): Promise<UserDTO> {
  return apiPost('/auth/switch-role', { role })
}
