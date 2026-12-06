export type RoleName =
  | 'ontology-owner'
  | 'ontology-editor'
  | 'ontology-reviewer'
  | 'ontology-viewer'
  | 'data-engineer'
  | 'knowledge-operator'
  | 'agent-engineer'
  | 'discoverer'

export interface UserDTO {
  id: string
  name: string
  title: string
  avatar: string
  roles: RoleName[]
  permissions: string[]
  activeRole?: RoleName
}

export interface ProfileDTO {
  user: UserDTO
  rolePresets: RoleName[]
}
