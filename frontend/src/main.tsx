import { useCallback, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'

import { ApiError, errorMessage, request, type Identity } from './api/client'
import { Login } from './components/Login'
import { Dashboard } from './pages/Dashboard'
import { Portal } from './pages/Portal'
import './style.css'

function App() {
  const [identity, setIdentity] = useState<Identity | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [leaving, setLeaving] = useState(false)
  const [section, setSection] = useState(() => window.location.hash.slice(1) || 'resumen')

  const readIdentity = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      setIdentity(await request<Identity>('/auth/me'))
    } catch (failure) {
      if (!(failure instanceof ApiError && failure.status === 401)) setError(errorMessage(failure))
    } finally {
      setLoading(false)
    }
  }, [])

  const sessionExpired = useCallback(() => {
    setIdentity(null)
    setError('La sesión terminó. Inicia sesión de nuevo.')
  }, [])

  useEffect(() => { void readIdentity() }, [readIdentity])
  useEffect(() => {
    const hashChanged = () => setSection(window.location.hash.slice(1) || 'resumen')
    window.addEventListener('hashchange', hashChanged)
    return () => window.removeEventListener('hashchange', hashChanged)
  }, [])
  useEffect(() => {
    if (identity) {
      const target = document.getElementById(section)
      if (target) target.scrollIntoView()
      else window.scrollTo(0, 0)
    }
  }, [section, identity])

  async function logout() {
    if (!identity) return
    setLeaving(true)
    setError('')
    try {
      await request<void>('/auth/logout', { method: 'POST', headers: { 'X-CSRF-Token': identity.csrf_token } })
      setIdentity(null)
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 401) sessionExpired()
      else setError(errorMessage(failure))
    } finally {
      setLeaving(false)
    }
  }

  return (
    <div className="shell">
      <aside>
        <div className="brand"><span className="brand-mark" aria-hidden="true">IS</span><span>IdentityShield</span></div>
        <p className="muted lab-label">Laboratorio de seguridad</p>
        <a href="/portal" className="portal-link">Portal de empleados</a>
        {identity && (
          <>
            <nav aria-label="Navegación principal">
              {[
                ['resumen', 'Resumen'], ['analizador', 'Analizador URL'], ['mensajes', 'Analizador de mensajes'],
                ['historial', 'Historial'], ['incidentes', 'Incidentes y alertas'], ['extension', 'Extensión'],
                ['identidades', 'Identidades y sesiones'], ['experimentos', 'Experimentos'], ['auditoria', 'Auditoría'],
              ].map(([key, label]) => <a key={key} href={`#${key}`} aria-current={section === key ? 'location' : undefined}>{label}</a>)}
            </nav>
            <div className="identity">
              <span className="muted">{identity.username}</span>
              <button disabled={leaving} onClick={() => void logout()}>{leaving ? 'Cerrando…' : 'Cerrar sesión'}</button>
            </div>
          </>
        )}
      </aside>
      <main>
        {error && (
          <div className="notice error" role="alert">
            {error}{!identity && <button disabled={loading} onClick={() => void readIdentity()}>Reintentar conexión</button>}
          </div>
        )}
        {loading ? <p role="status">Comprobando sesión…</p> : identity
          ? <Dashboard identity={identity} onExpired={sessionExpired} section={section} />
          : <Login onLogin={account => { setError(''); setIdentity(account) }} />}
      </main>
    </div>
  )
}

createRoot(document.getElementById('root')!).render(/^\/portal\/?$/.test(window.location.pathname) ? <Portal /> : <App />)
