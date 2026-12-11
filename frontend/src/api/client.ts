export interface Identity {
  username: string
  role: 'admin'
  csrf_token: string
}

export interface Reason {
  code: string
  description: string
  points: number
}

export interface ModelAssessment {
  model_version: string | null
  model_dataset: 'fixture' | 'authorized' | null
  ml_status: 'no_evaluado' | 'no_disponible' | 'rechazado' | 'abstencion' | 'evaluado'
  ml_label: 'phishing' | 'legitimate' | null
  ml_score_type: 'logit' | 'margen_svm' | 'margen_bosque' | null
  ml_score: number | null
  ml_disagreement: boolean | null
}

interface RiskAssessment {
  risk_score: number | null
  risk_level: 'bajo' | 'medio' | 'alto' | 'indeterminado'
  reasons: Reason[]
  recommended_action: 'permitir' | 'advertir' | 'bloquear'
}

export interface LinkedURL extends ModelAssessment, RiskAssessment {
  redacted_input: string
}

export interface Analysis extends ModelAssessment, RiskAssessment {
  id: string
  timestamp: string
  kind: 'url' | 'message'
  redacted_input: string | null
  message_details: { urls: LinkedURL[]; invalid_links: number; links_limited: boolean } | null
  heuristic_version: string
  policy_version: string
  fusion_version: string | null
  latency_ms: number
  source: 'manual'
  dataset_kind: 'manual'
  evidence_status: 'analisis_registrado'
}

export interface AnalysisPage {
  items: Analysis[]
  next_offset: number | null
}

export interface Summary {
  total: number
  high_risk: number
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message)
  }
}

const errorMessages: Record<number, string> = {
  401: 'Autenticación requerida o credenciales inválidas.',
  403: 'Acceso denegado. Verifica que estés usando el origen indicado del laboratorio.',
  413: 'La solicitud supera el tamaño permitido.',
  422: 'Revisa el formato y el tamaño de la entrada.',
  429: 'Límite temporal alcanzado. Intenta de nuevo en un minuto.',
  503: 'El servicio no está listo. Intenta de nuevo más tarde.',
}

export async function apiResponse(path: string, options?: RequestInit): Promise<Response> {
  let response: Response
  try {
    const timeout = AbortSignal.timeout(15_000)
    response = await fetch(`/api/v1${path}`, {
      credentials: 'same-origin',
      ...options,
      signal: options?.signal ? AbortSignal.any([timeout, options.signal]) : timeout,
    })
  } catch {
    throw new ApiError(503, errorMessages[503])
  }
  if (!response.ok) {
    throw new ApiError(response.status, errorMessages[response.status] ?? 'No se pudo completar la solicitud.')
  }
  return response
}

export async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await apiResponse(path, options)
  if (response.status === 204) return undefined as T
  try {
    return await response.json() as T
  } catch {
    throw new ApiError(503, errorMessages[503])
  }
}

export function postJson<T>(path: string, body: object, csrf?: string): Promise<T> {
  const headers = new Headers({ 'Content-Type': 'application/json' })
  if (csrf) headers.set('X-CSRF-Token', csrf)
  return request<T>(path, { method: 'POST', headers, body: JSON.stringify(body) })
}

export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : 'No se pudo completar la solicitud.'
}
