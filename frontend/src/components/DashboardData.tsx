import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from 'react'

import { ApiError, errorMessage, request } from '../api/client'
import { emptyFilters, exportFile, type Filters } from '../api/dashboard'

export const pageSize = 20

export function useDashboardData<T>(path: string | null, onExpired: () => void, poll = false) {
  const [state, setState] = useState<{ path: string; data?: T; error?: string }>()
  const [revision, setRevision] = useState(0)
  const reload = useCallback(() => setRevision(value => value + 1), [])
  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    let active = false
    async function load(url: string) {
      if (active) return
      active = true
      try {
        const data = await request<T>(url, { signal: controller.signal })
        if (!controller.signal.aborted) setState({ path: url, data })
      } catch (error) {
        if (controller.signal.aborted) return
        if (error instanceof ApiError && error.status === 401) onExpired()
        else setState(previous => ({ path: url, data: previous?.path === url ? previous.data : undefined, error: errorMessage(error) }))
      } finally {
        active = false
      }
    }
    void load(path)
    const timer = poll ? window.setInterval(() => {
      if (!document.hidden) void load(path)
    }, 10_000) : undefined
    return () => {
      controller.abort()
      window.clearInterval(timer)
    }
  }, [path, onExpired, revision, poll])
  const current = state?.path === path ? state : undefined
  return { data: current?.data, error: current?.error, loading: path !== null && !current, reload }
}

const options: { field: 'source' | 'severity' | 'mode' | 'dataset'; label: string; values: [string, string][] }[] = [
  { field: 'source', label: 'Fuente', values: [
    ['manual', 'Analizador'], ['extension', 'Extensión'], ['auth', 'Autenticación'],
    ['runner', 'Runner del laboratorio'], ['dashboard', 'Dashboard'],
  ] },
  { field: 'severity', label: 'Severidad', values: [['bajo', 'Baja'], ['medio', 'Media'], ['alto', 'Alta'], ['indeterminado', 'Indeterminada']] },
  { field: 'mode', label: 'Modo', values: [
    ['analisis', 'Análisis'], ['observacion', 'Observación'], ['prevencion', 'Prevención'],
    ['identidad', 'Identidad'], ['administracion', 'Administración'],
  ] },
  { field: 'dataset', label: 'Origen de datos', values: [
    ['manual', 'Entrada manual'], ['lab', 'Laboratorio'], ['fixture', 'Fixture'], ['holdout', 'Evaluación independiente'],
  ] },
]

export function FilterBar({ value, onApply }: { value: Filters; onApply: (filters: Filters) => void }) {
  const [draft, setDraft] = useState(value)
  function update(field: keyof Filters, input: string) {
    setDraft(previous => ({ ...previous, [field]: input }))
  }
  function submit(event: FormEvent) {
    event.preventDefault()
    onApply(draft)
  }
  return (
    <form className="panel filters" aria-label="Filtros del dashboard" onSubmit={submit}>
      <label>Desde (UTC)<input type="date" min="2000-01-01" max={draft.end || '2100-12-31'}
        value={draft.start} onChange={event => update('start', event.target.value)} /></label>
      <label>Hasta (UTC)<input type="date" min={draft.start || '2000-01-01'} max="2100-12-31"
        value={draft.end} onChange={event => update('end', event.target.value)} /></label>
      {options.map(option => <label key={option.field}>{option.label}
        <select value={draft[option.field]} onChange={event => update(option.field, event.target.value)}>
          <option value="">Todas</option>
          {option.values.map(([code, label]) => <option key={code} value={code}>{label}</option>)}
        </select>
      </label>)}
      <div className="toolbar">
        <button className="primary">Aplicar filtros</button>
        <button type="button" onClick={() => { setDraft(emptyFilters); onApply(emptyFilters) }}>Limpiar</button>
      </div>
    </form>
  )
}

export function DataState({ loading, error, available, onRetry, children }: {
  loading: boolean; error?: string; available?: boolean; onRetry: () => void; children?: ReactNode
}) {
  if (loading) return <p className="muted" role="status">Cargando registros…</p>
  return <>
    {error && <div className="notice error" role="alert">
      <span>{error}{available && ' Se muestra la última consulta disponible.'}</span>
      <button onClick={onRetry}>Reintentar</button>
    </div>}
    {children}
  </>
}

export function Pagination({ offset, next, onPage }: { offset: number; next: number | null; onPage: (n: number) => void }) {
  if (offset === 0 && next === null) return null
  return <div className="pagination" aria-label="Paginación">
    <button disabled={!offset} onClick={() => onPage(Math.max(0, offset - pageSize))}>Anterior</button>
    <span className="metadata">Página {Math.floor(offset / pageSize) + 1}</span>
    <button disabled={next === null} onClick={() => { if (next !== null) onPage(next) }}>Siguiente</button>
  </div>
}

export function ExportButtons({ path, csrf, body, onExpired }: {
  path: string; csrf: string; body: object; onExpired: () => void
}) {
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  async function send(format: 'csv' | 'json') {
    setPending(true)
    setError('')
    try {
      await exportFile(path, format, csrf, body)
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 401) onExpired()
      else if (failure instanceof ApiError && failure.status === 422) setError('Reduce el intervalo para exportar estos registros.')
      else setError(errorMessage(failure))
    } finally {
      setPending(false)
    }
  }
  return <div className="export-actions">
    <div className="toolbar" aria-label="Exportación">
      <button disabled={pending} onClick={() => void send('csv')}>Exportar CSV</button>
      <button disabled={pending} onClick={() => void send('json')}>Exportar JSON</button>
    </div>
    {error && <p className="notice error" role="alert">{error}</p>}
  </div>
}
