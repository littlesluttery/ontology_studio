import { apiGet, apiPost } from './request'
import type { ProfileDTO, RoleName, UserDTO } from '@/types/auth'

export function getProfile(): Promise<ProfileDTO> {
  return apiGet('/auth/profile')
}

export function switchRole(role: RoleName): Promise<UserDTO> {
  return apiPost('/auth/switch-role', { role })
}

export interface LoginResultDTO {
  token: string
  tokenType: string
  expiresIn: number
  user: UserDTO
  rolePresets: RoleName[]
}

export function login(role: RoleName): Promise<LoginResultDTO> {
  return apiPost('/auth/login', { role })
}

export function logoutApi(): Promise<{ loggedOut: boolean; user: string }> {
  return apiPost('/auth/logout', {}, { silent: true })
}
