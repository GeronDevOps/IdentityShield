import { postJson, request } from './client'

export interface PortalIdentity {
  username: string
  role: 'user'
  auth_mode: 'password' | 'passkey_only'
  csrf_token: string
}

export interface PortalSession {
  id: string
  created_at: string
  last_seen_at: string
  expires_at: string
  current: boolean
}

interface Ceremony<T> { flow_id: string; publicKey: T }

function requireWebAuthn() {
  if (!window.isSecureContext || typeof PublicKeyCredential === 'undefined'
    || typeof PublicKeyCredential.parseCreationOptionsFromJSON !== 'function'
    || typeof PublicKeyCredential.parseRequestOptionsFromJSON !== 'function'
    || typeof PublicKeyCredential.prototype.toJSON !== 'function') {
    throw new Error('Las passkeys requieren un navegador compatible y el origen seguro del laboratorio.')
  }
}

function publicCredential(value: Credential | null) {
  if (!(value instanceof PublicKeyCredential)) throw new Error('El autenticador no devolvió una passkey.')
  const { id, rawId, type, response } = value.toJSON()
  return { id, rawId, type, response }
}

export async function registerPasskey(username: string, bootstrapToken: string): Promise<void> {
  requireWebAuthn()
  const exchange = await postJson<Ceremony<PublicKeyCredentialCreationOptionsJSON>>(
    '/auth/passkeys/register/options', { username, bootstrap_token: bootstrapToken },
  )
  const options = PublicKeyCredential.parseCreationOptionsFromJSON(exchange.publicKey)
  const { response, ...credential } = publicCredential(await navigator.credentials.create({ publicKey: options }))
  if (!('attestationObject' in response)) throw new Error('El registro devolvió una respuesta inesperada.')
  return postJson<void>('/auth/passkeys/register/verify', {
    flow_id: exchange.flow_id, bootstrap_token: bootstrapToken,
    credential: { ...credential, response: { clientDataJSON: response.clientDataJSON, attestationObject: response.attestationObject } },
  })
}

export async function loginPasskey(username: string): Promise<PortalIdentity> {
  requireWebAuthn()
  const exchange = await postJson<Ceremony<PublicKeyCredentialRequestOptionsJSON>>(
    '/auth/passkeys/login/options', { username },
  )
  const options = PublicKeyCredential.parseRequestOptionsFromJSON(exchange.publicKey)
  const { response, ...credential } = publicCredential(await navigator.credentials.get({ publicKey: options }))
  if (!('signature' in response)) throw new Error('El acceso devolvió una respuesta inesperada.')
  const { clientDataJSON, authenticatorData, signature, userHandle } = response
  return postJson<PortalIdentity>('/auth/passkeys/login/verify', {
    flow_id: exchange.flow_id, credential: { ...credential, response: { clientDataJSON, authenticatorData, signature, userHandle } },
  })
}

export function logoutPortal(identity: PortalIdentity) {
  return request<void>('/portal/auth/logout', { method: 'POST', headers: { 'X-CSRF-Token': identity.csrf_token } })
}
