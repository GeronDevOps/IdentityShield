import { useCallback, useEffect, useState, type FormEvent } from 'react'

import { ApiError, errorMessage, postJson, request } from '../api/client'
import { loginPasskey, logoutPortal, registerPasskey, type PortalIdentity, type PortalSession } from '../api/portal'

type AccessMode = 'passkey' | 'password' | 'enroll'

function portalError(failure: unknown): string {
  if (failure instanceof DOMException && ['NotAllowedError', 'AbortError'].includes(failure.name)) {
    return 'El acceso se canceló, venció o no se encontró un autenticador disponible.'
  }
  if (failure instanceof DOMException && ['SecurityError', 'NotSupportedError'].includes(failure.name)) {
    return 'El navegador no pudo usar la passkey en este origen.'
  }
  if (failure instanceof ApiError) return errorMessage(failure)
  return failure instanceof Error ? failure.message : errorMessage(failure)
}

function PortalAccess({ onLogin }: { onLogin: (identity: PortalIdentity) => void }) {
  const [mode, setMode] = useState<AccessMode>('passkey')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [status, setStatus] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const fields = new FormData(form)
    const username = String(fields.get('username'))
    form.reset()
    setPending(true)
    setError('')
    setStatus('')
    try {
      if (mode === 'enroll') {
        await registerPasskey(username, String(fields.get('bootstrap')))
        setMode('passkey')
        setStatus('Passkey registrada. Ya puedes iniciar sesión.')
      } else {
        onLogin(mode === 'passkey' ? await loginPasskey(username)
          : await postJson<PortalIdentity>('/portal/auth/login', { username, password: String(fields.get('password')) }))
      }
    } catch (failure) {
      setError(portalError(failure))
    } finally {
      setPending(false)
    }
  }

  const modes = { passkey: 'Passkey', password: 'Contraseña de laboratorio', enroll: 'Registrar passkey' }
  const submitLabels = { passkey: 'Entrar con passkey', password: 'Entrar con contraseña', enroll: 'Crear passkey' }
  return <section className="panel portal-access" aria-labelledby="access-title">
    <h2 id="access-title">Acceso de empleados</h2>
    <div className="portal-actions" aria-label="Método de acceso">
      {Object.entries(modes).map(([value, label]) => <button type="button" key={value} aria-pressed={mode === value}
        disabled={pending} onClick={() => { setMode(value as AccessMode); setError(''); setStatus('') }}>{label}</button>)}
    </div>
    <form key={mode} onSubmit={submit} className="grid gap-4">
      <label>Usuario<input name="username" autoComplete="username" required maxLength={48} /></label>
      {mode === 'password' && <label>Contraseña<input name="password" type="password" autoComplete="current-password" required maxLength={128} /></label>}
      {mode === 'enroll' && <label>Código de enrolamiento<input name="bootstrap" type="password" autoComplete="off" required maxLength={43} /></label>}
      <button className="primary" disabled={pending}>{pending ? 'Verificando…' : submitLabels[mode]}</button>
    </form>
    {status && <p role="status">{status}</p>}
    {error && <p className="notice error" role="alert">{error}</p>}
  </section>
}

interface Workspace { organization: string; document: string; summary: string }
const clock = new Intl.DateTimeFormat('es-CO', { dateStyle: 'short', timeStyle: 'short' })

function PortalWorkspace({ identity, onExit }: { identity: PortalIdentity; onExit: () => void }) {
  const [workspace, setWorkspace] = useState<Workspace | null>(null)
  const [sessions, setSessions] = useState<PortalSession[] | null>(null)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const load = useCallback(async () => {
    try {
      const [content, active] = await Promise.all([request<Workspace>('/portal/workspace'), request<PortalSession[]>('/sessions')])
      setWorkspace(content)
      setSessions(active)
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 401) onExit()
      else setError(portalError(failure))
    }
  }, [onExit])
  useEffect(() => { void load() }, [load])

  async function changeSession(session?: PortalSession) {
    setError('')
    setPending(true)
    try {
      if (session) {
        await request<void>(`/sessions/${session.id}`, { method: 'DELETE', headers: { 'X-CSRF-Token': identity.csrf_token } })
        if (!session.current) await load()
        else onExit()
      } else {
        await logoutPortal(identity)
        onExit()
      }
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 401) onExit()
      else setError(portalError(failure))
    } finally {
      setPending(false)
    }
  }

  return <>
    <section className="panel" aria-labelledby="profile-title">
      <div className="portal-actions portal-section-title"><h2 id="profile-title">Perfil de empleado</h2>
        <button disabled={pending} onClick={() => void changeSession()}>Cerrar sesión</button></div>
      <p>{identity.username}</p>
      <p className="muted">{identity.auth_mode === 'passkey_only' ? 'Acceso exclusivo con passkey' : 'Acceso con contraseña de laboratorio'}</p>
      {workspace && <article><h3>{workspace.document}</h3><p className="muted">{workspace.summary}</p></article>}
    </section>
    <section className="panel" aria-labelledby="sessions-title">
      <div className="portal-actions portal-section-title"><h2 id="sessions-title">Sesiones activas</h2>
        <button disabled={pending} onClick={() => { setError(''); void load() }}>Actualizar</button></div>
      {sessions === null && !error && <p role="status">Consultando sesiones…</p>}
      {sessions?.map(session => <div className="portal-session" key={session.id}>
        <div><strong>{session.current ? 'Esta sesión' : 'Otra sesión'}</strong><p className="muted">Iniciada {clock.format(new Date(session.created_at))}</p></div>
        <button disabled={pending} onClick={() => void changeSession(session)}>{session.current ? 'Revocar esta sesión' : 'Revocar otra sesión'}</button>
      </div>)}
      {error && <p className="notice error" role="alert">{error}</p>}
    </section>
  </>
}

export function Portal() {
  const [identity, setIdentity] = useState<PortalIdentity | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const exit = useCallback(() => setIdentity(null), [])
  useEffect(() => {
    request<PortalIdentity>('/portal/auth/me').then(setIdentity).catch((failure: unknown) => {
      if (!(failure instanceof ApiError && failure.status === 401)) setError(portalError(failure))
    }).finally(() => setLoading(false))
  }, [])

  return <main className="portal-layout">
    <header className="portal-header">
      <p className="muted">Empresa ficticia · Laboratorio IdentityShield</p>
      <h1>Portal de Lumenvalle</h1>
      <a href="/" className="portal-link">Panel administrativo</a>
    </header>
    {loading ? <p role="status">Comprobando sesión…</p> : identity
      ? <PortalWorkspace identity={identity} onExit={exit} />
      : <PortalAccess onLogin={value => { setError(''); setIdentity(value) }} />}
    {error && <p className="notice error" role="alert">{error}</p>}
  </main>
}
