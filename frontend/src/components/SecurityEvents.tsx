import { useState } from 'react'

import {
  emptyFilters, filterValues, formatUtc, queryPath,
  type ExtensionPolicy, type Filters, type Page, type SecurityEvent,
} from '../api/dashboard'
import { DataState, ExportButtons, FilterBar, Pagination, pageSize, useDashboardData } from './DashboardData'

export const actionLabels: Record<string, string> = {
  analysis: 'Análisis', alert: 'Alerta de riesgo alto', policy_installed: 'Regla instalada',
  policy_removed: 'Regla retirada', block_confirmed: 'Bloqueo confirmado', auth_success: 'Acceso concedido',
  auth_denied: 'Acceso rechazado', session_created: 'Sesión creada', session_revoked: 'Sesión revocada',
  passkey_registered: 'Passkey registrada', passkey_counter_anomaly: 'Anomalía de contador',
  export_created: 'Exportación registrada',
}
const sources: Record<string, string> = {
  manual: 'Analizador', auth: 'Autenticación', dashboard: 'Dashboard', extension: 'Extensión', runner: 'Runner local',
}
const evidence: Record<SecurityEvent['evidence_status'], string> = {
  registrado: 'Registrado', reportado: 'Reportado por la extensión', confirmado: 'Confirmado por navegador y servidor',
}

function EventDetails({ id, onExpired }: { id: string; onExpired: () => void }) {
  const event = useDashboardData<SecurityEvent>(`/events/${id}`, onExpired)
  return <DataState {...event} onRetry={event.reload}>
    {event.data && <dl className="detail-list">
      <div><dt>Resultado</dt><dd>{event.data.result}</dd></div>
      <div><dt>Modo</dt><dd>{event.data.mode}</dd></div>
      <div><dt>Origen de datos</dt><dd>{event.data.dataset}</dd></div>
      {event.data.policy_version && <div><dt>Política</dt><dd><code>{event.data.policy_version}</code></dd></div>}
      {event.data.analysis_id && <div><dt>Análisis asociado</dt><dd><code>{event.data.analysis_id}</code></dd></div>}
      {event.data.evidence_ref && <div><dt>Referencia de evidencia</dt><dd><code>{event.data.evidence_ref}</code></dd></div>}
    </dl>}
  </DataState>
}

function Stream({ filters, csrf, onExpired, title }: { filters: Filters; csrf: string; onExpired: () => void; title: string }) {
  const [offset, setOffset] = useState(0)
  const [selected, select] = useState<string | null>(null)
  const values = filterValues(filters)
  const events = useDashboardData<Page<SecurityEvent>>(queryPath('/events', { ...values, offset, limit: pageSize }), onExpired)
  const page = events.data
  return <section className="panel dashboard-section" aria-label={title}>
    <div className="panel-heading">
      <h2>{title}</h2>
      <div className="toolbar">
        <button onClick={events.reload}>Actualizar</button>
        {page?.items.length ? <ExportButtons path="/events/export" body={values} csrf={csrf} onExpired={onExpired} /> : null}
      </div>
    </div>
    <DataState {...events} available={!!page} onRetry={events.reload}>
      {page && (page.items.length > 0 ? <>
        <div className="table-scroll"><table className="event-table">
          <thead><tr><th>Evento</th><th>Fecha UTC</th><th>Fuente</th><th>Riesgo</th><th>Evidencia</th></tr></thead>
          <tbody>{page.items.map(event => <tr key={event.id} className={selected === event.id ? 'selected-row' : undefined}>
            <td><button className="text-button" aria-expanded={selected === event.id}
              onClick={() => select(selected === event.id ? null : event.id)}>{actionLabels[event.kind]}</button></td>
            <td>{formatUtc(event.timestamp)}</td><td>{sources[event.source]}</td>
            <td><span className={`risk ${event.severity}`}>{event.severity}</span></td>
            <td>{evidence[event.evidence_status]}</td>
          </tr>)}</tbody>
        </table></div>
        {selected && <div className="event-detail"><h3>Detalle del evento</h3><EventDetails id={selected} onExpired={onExpired} /></div>}
      </> : <p className="empty-state">No hay eventos que coincidan con los filtros.</p>)}
      {page && <Pagination offset={offset} next={page.next_offset} onPage={position => { setOffset(position); select(null) }} />}
    </DataState>
  </section>
}

export function Incidents({ filters, onApply, csrf, onExpired }: {
  filters: Filters; onApply: (filters: Filters) => void; csrf: string; onExpired: () => void
}) {
  return <>
    <header className="dashboard-heading"><div><h1>Incidentes y alertas</h1>
      <p className="muted">Eventos del analizador, la extensión y el sistema de identidad</p></div></header>
    <FilterBar value={filters} onApply={onApply} />
    <Stream key={JSON.stringify(filters)} filters={filters} csrf={csrf} onExpired={onExpired} title="Registro de eventos" />
  </>
}

export function ExtensionDashboard({ csrf, onExpired }: { csrf: string; onExpired: () => void }) {
  const policy = useDashboardData<ExtensionPolicy>('/dashboard/extension/policy', onExpired)
  return <>
    <header className="dashboard-heading"><div><h1>Protección de la extensión</h1>
      <p className="muted">Política local y actividad reportada por la extensión</p></div></header>
    <section className="panel dashboard-section" aria-labelledby="policy-title">
      <div className="panel-heading"><h2 id="policy-title">Política del laboratorio</h2><button onClick={policy.reload}>Actualizar política</button></div>
      <DataState {...policy} available={!!policy.data} onRetry={policy.reload}>
        {policy.data && <dl className="detail-list">
          <div><dt>Versión</dt><dd><code>{policy.data.version}</code></dd></div>
          {policy.data.rules.map(rule => <div key={rule.id}><dt>Destino de la regla {rule.id}</dt><dd><code>{rule.origin}{rule.path}</code></dd></div>)}
          <div><dt>Exclusiones</dt><dd>{policy.data.exclusions.map(origin => <code key={origin}>{origin}</code>)}</dd></div>
        </dl>}
      </DataState>
      <p className="metadata">El popup indica el modo y la conectividad del navegador. Los bloqueos confirmados aparecen en Incidentes con fuente Runner local.</p>
    </section>
    <Stream filters={{ ...emptyFilters, source: 'extension' }} csrf={csrf} onExpired={onExpired} title="Actividad de la extensión" />
  </>
}
