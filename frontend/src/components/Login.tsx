import { useState, type FormEvent } from 'react'

import { ApiError, errorMessage, postJson, type Identity } from '../api/client'

export function Login({ onLogin }: { onLogin: (identity: Identity) => void }) {
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const fields = new FormData(form)
    const username = String(fields.get('username'))
    const password = String(fields.get('password'))
    form.reset()
    setPending(true)
    setError('')
    try {
      onLogin(await postJson<Identity>('/auth/login', { username, password }))
    } catch (failure) {
      setError(failure instanceof ApiError && failure.status === 422
        ? 'Revisa el formato del usuario y de la contraseña.' : errorMessage(failure))
    } finally {
      setPending(false)
    }
  }

  return (
    <section className="panel login-panel" aria-labelledby="login-title">
      <h1 id="login-title">Acceso administrativo</h1>
      <p className="muted">Usa la cuenta ficticia aprovisionada para este laboratorio.</p>
      <form onSubmit={submit} className="grid gap-4">
        <label>Usuario<input name="username" autoComplete="username" required maxLength={48} /></label>
        <label>Contraseña<input name="password" type="password" autoComplete="current-password" required maxLength={128} /></label>
        <button className="primary" disabled={pending}>{pending ? 'Verificando…' : 'Iniciar sesión'}</button>
      </form>
      {error && <p className="notice error" role="alert">{error}</p>}
    </section>
  )
}
