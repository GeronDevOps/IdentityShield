import { useState, type FormEvent } from 'react'

import { ApiError, errorMessage, postJson, type Analysis, type AnalysisPage, type Identity } from '../api/client'
import { emptyFilters, filterValues, queryPath, type Filters } from '../api/dashboard'
import { DataState, ExportButtons, useDashboardData } from '../components/DashboardData'
import { Experiments } from '../components/Experiments'
import { AuditDashboard, IdentityDashboard } from '../components/IdentityDashboard'
import { Overview } from '../components/Overview'
import { History, ResultDetails } from '../components/Results'
import { ExtensionDashboard, Incidents } from '../components/SecurityEvents'

export function Dashboard({ identity, onExpired, section }: { identity: Identity; onExpired: () => void; section: string }) {
  const [filters, setFilters] = useState<Filters>(emptyFilters)
  if (section === 'incidentes') return <Incidents filters={filters} onApply={setFilters} csrf={identity.csrf_token} onExpired={onExpired} />
  if (section === 'extension') return <ExtensionDashboard csrf={identity.csrf_token} onExpired={onExpired} />
  if (section === 'identidades') return <IdentityDashboard csrf={identity.csrf_token} onExpired={onExpired} />
  if (section === 'experimentos') return <Experiments csrf={identity.csrf_token} onExpired={onExpired} />
  if (section === 'auditoria') return <AuditDashboard onExpired={onExpired} />
  return <AnalysisDashboard identity={identity} onExpired={onExpired} filters={filters} onApply={setFilters} />
}

function AnalysisDashboard({ identity, onExpired, filters, onApply }: {
  identity: Identity; onExpired: () => void; filters: Filters; onApply: (value: Filters) => void
}) {
  const [revision, setRevision] = useState(0)
  const [offset, setOffset] = useState(0)
  const [results, setResults] = useState<Partial<Record<Analysis['kind'], Analysis>>>({})
  const [submitting, setSubmitting] = useState<Analysis['kind'] | null>(null)
  const [analysisErrors, setAnalysisErrors] = useState<Partial<Record<Analysis['kind'], string>>>({})
  const values = filterValues(filters)
  const history = useDashboardData<AnalysisPage>(queryPath('/dashboard/analyses', { ...values, limit: 20, offset }), onExpired)

  function refresh() {
    setOffset(0)
    setRevision(value => value + 1)
    history.reload()
  }

  async function analyze(event: FormEvent<HTMLFormElement>, kind: Analysis['kind']) {
    event.preventDefault()
    const form = event.currentTarget
    const field = kind === 'url' ? 'url' : 'text'
    const data = String(new FormData(form).get(field))
    if (kind === 'message' && [...data].length > 10000) {
      setAnalysisErrors(current => ({ ...current, message: 'Escribe un mensaje de hasta 10 000 caracteres.' }))
      return
    }
    form.reset()
    setSubmitting(kind)
    setResults(current => ({ ...current, [kind]: undefined }))
    setAnalysisErrors(current => ({ ...current, [kind]: '' }))
    try {
      const result = await postJson<Analysis>(`/analysis/${kind}`, { [field]: data }, identity.csrf_token)
      setResults(current => ({ ...current, [kind]: result }))
      refresh()
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) onExpired()
      else {
        const message = error instanceof ApiError && error.status === 422
          ? kind === 'url'
            ? 'Revisa que la URL sea HTTP o HTTPS y tenga un formato válido.'
            : 'Escribe un mensaje válido de hasta 10 000 caracteres.'
          : errorMessage(error)
        setAnalysisErrors(current => ({ ...current, [kind]: message }))
      }
    } finally {
      setSubmitting(null)
    }
  }

  const pending = submitting !== null

  return (
    <>
      <Overview filters={filters} onApply={value => { setOffset(0); onApply(value) }}
        csrf={identity.csrf_token} onExpired={onExpired} revision={revision} refresh={refresh} />
      <section id="analizador" className="panel dashboard-section" aria-labelledby="analysis-title">
        <h2 id="analysis-title">Analizador de URLs</h2>
        <form onSubmit={event => void analyze(event, 'url')}>
          <label htmlFor="analysis-url">URL de laboratorio</label>
          <div className="input-row">
            <input id="analysis-url" name="url" required maxLength={2048} autoComplete="off"
              spellCheck={false} placeholder="https://nubaluna.example" aria-describedby="url-help" />
            <button className="primary" disabled={pending}>{submitting === 'url' ? 'Analizando…' : 'Analizar URL'}</button>
          </div>
          <p id="url-help" className="metadata">Hasta 2048 caracteres. El historial conserva el origen redactado.</p>
        </form>
        {analysisErrors.url && <p className="notice error" role="alert">{analysisErrors.url}</p>}
        {results.url && <ResultDetails result={results.url} />}
      </section>

      <section id="mensajes" className="panel" aria-labelledby="message-title">
        <h2 id="message-title">Analizador de mensajes</h2>
        <form onSubmit={event => void analyze(event, 'message')}>
          <label htmlFor="analysis-message">Mensaje de laboratorio</label>
          <textarea id="analysis-message" name="text" required maxLength={20000} rows={5}
            autoComplete="off" spellCheck={false} aria-describedby="message-help" />
          <p id="message-help" className="metadata">Hasta 10 000 caracteres y 20 candidatos de URL. El texto original se descarta después del análisis.</p>
          <button className="primary" disabled={pending}>{submitting === 'message' ? 'Analizando…' : 'Analizar mensaje'}</button>
        </form>
        {analysisErrors.message && <p className="notice error" role="alert">{analysisErrors.message}</p>}
        {results.message && <ResultDetails result={results.message} />}
      </section>

      <section id="historial" className="panel" aria-labelledby="history-title" aria-busy={history.loading}>
        <div className="panel-heading">
          <h2 id="history-title">Historial de análisis</h2>
          <div className="toolbar">
            <button disabled={pending} onClick={refresh}>Actualizar</button>
            {history.data?.items.length ? <ExportButtons path="/dashboard/analyses/export" body={values}
              csrf={identity.csrf_token} onExpired={onExpired} /> : null}
          </div>
        </div>
        <DataState {...history} available={!!history.data} onRetry={history.reload}>
          {history.data && <History page={history.data} offset={offset} pending={pending} onPage={setOffset} />}
        </DataState>
      </section>
    </>
  )
}
