import { useState } from 'react'

import { ApiError, errorMessage, request } from '../api/client'
import { formatUtc, queryPath, type Audit, type Employee, type EmployeeSession, type Page } from '../api/dashboard'
import { DataState, Pagination, pageSize, useDashboardData } from './DashboardData'
import { actionLabels } from './SecurityEvents'

function Employees({ onExpired }: { onExpired: () => void }) {
  const [offset, setOffset] = useState(0)
  const employees = useDashboardData<Page<Employee>>(queryPath('/admin/portal/identities', { limit: pageSize, offset }), onExpired)
  return <section className="panel dashboard-section" aria-labelledby="employees-title">
    <div className="panel-heading"><h2 id="employees-title">Cuentas del portal</h2><button onClick={employees.reload}>Actualizar cuentas</button></div>
    <DataState {...employees} available={!!employees.data} onRetry={employees.reload}>
      {employees.data?.items.length ? <div className="table-scroll"><table className="event-table">
        <thead><tr><th>Cuenta</th><th>Autenticación</th><th>Passkey</th><th>Estado</th></tr></thead>
        <tbody>{employees.data.items.map(employee => <tr key={employee.username}>
          <td>{employee.username}</td><td>{employee.auth_mode === 'passkey_only' ? 'Solo passkey' : 'Contraseña'}</td>
          <td>{employee.passkey_registered ? 'Registrada' : (employee.auth_mode === 'passkey_only' ? 'Pendiente' : 'No aplica')}</td>
          <td>{employee.active ? 'Activa' : 'Inactiva'}</td>
        </tr>)}</tbody>
      </table></div> : employees.data && <p className="empty-state">Todavía no hay cuentas de empleados.</p>}
      {employees.data && <Pagination offset={offset} next={employees.data.next_offset} onPage={setOffset} />}
    </DataState>
  </section>
}

function Sessions({ csrf, onExpired }: { csrf: string; onExpired: () => void }) {
  const [offset, setOffset] = useState(0)
  const [selected, select] = useState<EmployeeSession | null>(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<{ error?: string; notice?: string }>({})
  const sessions = useDashboardData<Page<EmployeeSession>>(queryPath('/dashboard/portal/sessions', { limit: pageSize, offset }), onExpired)

  async function revoke(session: EmployeeSession) {
    setBusy(true)
    setMessage({})
    try {
      await request<void>(`/admin/portal/sessions/${session.id}`, { method: 'DELETE', headers: { 'X-CSRF-Token': csrf } })
      select(null)
      setMessage({ notice: `Sesión de ${session.username} revocada.` })
      sessions.reload()
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) onExpired()
      else if (error instanceof ApiError && error.status === 404) {
        select(null)
        setMessage({ notice: 'La sesión ya no está activa.' })
        sessions.reload()
      } else setMessage({ error: errorMessage(error) })
    } finally {
      setBusy(false)
    }
  }

  return <section className="panel dashboard-section" aria-labelledby="portal-sessions-title">
    <div className="panel-heading">
      <h2 id="portal-sessions-title">Sesiones activas</h2><button disabled={busy} onClick={sessions.reload}>Actualizar sesiones</button>
    </div>
    {message.notice && <p className="notice success" role="status">{message.notice}</p>}
    {message.error && <p className="notice error" role="alert">{message.error}</p>}
    <DataState {...sessions} available={!!sessions.data} onRetry={sessions.reload}>
      {sessions.data?.items.length ? <div className="table-scroll"><table className="event-table">
        <thead><tr><th>Cuenta</th><th>Última actividad UTC</th><th>Expira UTC</th><th>Acción</th></tr></thead>
        <tbody>{sessions.data.items.map(session => <tr key={session.id}>
          <td>{session.username}</td><td>{formatUtc(session.last_seen_at)}</td><td>{formatUtc(session.expires_at)}</td>
          <td><button disabled={busy} aria-label={`Revocar sesión de ${session.username}`} onClick={() => select(session)}>Revocar</button></td>
        </tr>)}</tbody>
      </table></div> : sessions.data && <p className="empty-state">No hay sesiones activas de empleados.</p>}
      {selected && <div className="notice" role="group" aria-label="Confirmación de revocación">
        <p>¿Revocar esta sesión de <strong>{selected.username}</strong>?</p>
        <button className="danger" disabled={busy} onClick={() => void revoke(selected)}>Confirmar revocación</button>
        <button disabled={busy} onClick={() => select(null)}>Cancelar</button>
      </div>}
      {sessions.data && <Pagination offset={offset} next={sessions.data.next_offset} onPage={position => { select(null); setOffset(position) }} />}
    </DataState>
  </section>
}

export function IdentityDashboard({ csrf, onExpired }: { csrf: string; onExpired: () => void }) {
  return <>
    <header className="dashboard-heading"><div><h1>Identidades y sesiones</h1>
      <p className="muted">Cuentas ficticias y sesiones del portal de empleados</p></div></header>
    <Employees onExpired={onExpired} />
    <Sessions csrf={csrf} onExpired={onExpired} />
  </>
}

export function AuditDashboard({ onExpired }: { onExpired: () => void }) {
  const [offset, setOffset] = useState(0)
  const audit = useDashboardData<Page<Audit>>(queryPath('/audit', { limit: pageSize, offset }), onExpired)
  return <>
    <header className="dashboard-heading"><div><h1>Auditoría</h1>
      <p className="muted">Accesos, cambios de sesión, enrolamientos y exportaciones</p></div></header>
    <section className="panel dashboard-section" aria-labelledby="audit-title">
      <div className="panel-heading"><h2 id="audit-title">Registro de auditoría</h2><button onClick={audit.reload}>Actualizar</button></div>
      <DataState {...audit} available={!!audit.data} onRetry={audit.reload}>
        {audit.data?.items.length ? <div className="table-scroll"><table className="event-table">
          <thead><tr><th>Acción</th><th>Fecha UTC</th><th>Resultado</th><th>Canal</th><th>Actor y objeto</th></tr></thead>
          <tbody>{audit.data.items.map(item => <tr key={item.id}>
            <td>{actionLabels[item.action]}</td><td>{formatUtc(item.timestamp)}</td>
            <td>{item.result === 'denied' ? 'Denegado' : 'Registrado'}</td><td>{item.channel ?? '—'}</td>
            <td><details><summary>Identificadores</summary>
              <p><code>{item.actor_id ?? 'Sin actor identificado'}</code></p>
              <p>{item.target_type} · <code>{item.target_id ?? '—'}</code></p>
            </details></td>
          </tr>)}</tbody>
        </table></div> : audit.data && <p className="empty-state">Todavía no hay registros de auditoría.</p>}
        {audit.data && <Pagination offset={offset} next={audit.data.next_offset} onPage={setOffset} />}
      </DataState>
    </section>
  </>
}
