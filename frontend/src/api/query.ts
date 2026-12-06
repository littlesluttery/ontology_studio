import { apiPost } from './request'

export interface CompiledQueryDTO {
  dialect: 'cypher' | 'sparql'
  readOnly: boolean
  valid: boolean
  query: string
  note: string
  sample: Record<string, unknown>[]
}

export function runCypher(cypher: string, params: Record<string, unknown> = {}): Promise<CompiledQueryDTO> {
  return apiPost('/query/cypher', { cypher, params })
}

export function runSparql(sparql: string): Promise<CompiledQueryDTO> {
  return apiPost('/query/sparql', { sparql })
}
