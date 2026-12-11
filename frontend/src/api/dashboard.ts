import { apiResponse, type Analysis, type Summary } from './client'

export interface Filters {
  start: string
  end: string
  source: string
  severity: string
  mode: string
  dataset: string
}

export const emptyFilters: Filters = { start: '', end: '', source: '', severity: '', mode: '', dataset: '' }
export const filterValues = (filters: Filters) => Object.fromEntries(
  Object.entries(filters).filter(([, value]) => value !== ''),
)

export function queryPath(path: string, params: Record<string, string | number>) {
  const query = new URLSearchParams(Object.entries(params).map(([key, value]) => [key, String(value)]))
  return query.size ? `${path}?${query}` : path
}

export interface Day {
  day: string
  analyses: number
  alerts: number
  confirmed_blocks: number
  revoked_sessions: number
}

export interface Overview extends Summary {
  alerts: number
  confirmed_blocks: number
  revoked_sessions: number
  categories: Record<Analysis['risk_level'], number>
  daily: Day[]
}

export interface Page<T> {
  items: T[]
  next_offset: number | null
}

export interface SecurityEvent {
  id: string
  analysis_id: string | null
  timestamp: string
  kind: string
  severity: Analysis['risk_level']
  source: string
  result: string
  mode: string
  dataset: string
  evidence_ref: string | null
  evidence_status: 'registrado' | 'reportado' | 'confirmado'
  policy_version: string | null
}

export interface Audit {
  id: string
  actor_id: string | null
  action: string
  target_type: string
  target_id: string | null
  result: string
  timestamp: string
  channel: string | null
}

export interface Employee {
  username: string
  auth_mode: 'password' | 'passkey_only'
  active: boolean
  passkey_registered: boolean
}

export interface EmployeeSession {
  id: string
  username: string
  created_at: string
  last_seen_at: string
  expires_at: string
}

export interface Experiment {
  id: string
  experiment: 'E1' | 'E2' | 'E3'
  protocol_version: string
  scenario: string
  dataset_kind: string
  dataset_hash: string
  configuration_hash: string
  manifest_hash: string
  versions: Record<string, string>
  started_at: string
  finished_at: string
  status: 'completed' | 'failed'
  cases: number
}

export interface ExperimentCase {
  case_id: string
  expected: string
  actual: string
  started_at: string
  finished_at: string
  outcome: 'pass' | 'fail' | 'indeterminate'
  evidence_ref: string | null
}

export interface ExperimentResults extends Page<ExperimentCase> {
  run: Experiment
}

export interface ExtensionPolicy {
  version: string
  rules: { id: number; origin: string; path: string }[]
  exclusions: string[]
}

export function formatUtc(timestamp: string) {
  return new Intl.DateTimeFormat('es-CO', {
    year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit', timeZone: 'UTC', hourCycle: 'h23',
  }).format(new Date(timestamp))
}

export async function exportFile(path: string, format: 'csv' | 'json', csrf: string, body: object) {
  const response = await apiResponse(`${path}/${format}`, {
    method: 'POST',
    headers: { 'X-CSRF-Token': csrf, 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  const filename = response.headers.get('Content-Disposition')?.match(/filename="(identityshield-[a-z]+\.(csv|json))"/)?.[1]
  const url = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.download = filename ?? `identityshield.${format}`
  link.href = url
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
