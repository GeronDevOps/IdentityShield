import { ALLOWED_HOSTS, PORTAL, RULE_ID, approvedPolicy, authorizedHost, buildRule, matchesInstalled } from './rules/lab.js'

const API = `${PORTAL}/api/v1/extension`
const TOKEN_FORMAT = /^[a-zA-Z0-9_-]{43}$/

function hostResult(value, host) {
  const levels = ['bajo', 'medio', 'alto', 'indeterminado']
  return value?.host === host && value.input_scope === 'host_only'
    && Number.isInteger(value.risk_score) && value.risk_score >= 0 && value.risk_score <= 100
    && levels.includes(value.risk_level) && Array.isArray(value.reasons)
    && value.reasons.length <= 16 && value.reasons.every(reason =>
      typeof reason?.description === 'string' && reason.description.length <= 160)
    && typeof value.heuristic_version === 'string' && value.heuristic_version.length <= 40
}

export function createProtection(browser, request = fetch) {
  const local = browser.storage.local
  const session = browser.storage.session
  const dnr = browser.declarativeNetRequest

  async function ruleState() {
    const [{ policy }, installed] = await Promise.all([local.get('policy'), dnr.getDynamicRules()])
    const active = installed.length === 1 && matchesInstalled(installed[0], policy)
    if (installed.length && !active) {
      await dnr.updateDynamicRules({ removeRuleIds: installed.map(rule => rule.id) })
      if ((await dnr.getDynamicRules()).length) throw new Error('No se pudo verificar la retirada.')
    }
    return { active, policy: approvedPolicy(policy) ? policy : null }
  }

  async function status() {
    const [{ active, policy }, { token, sync }] = await Promise.all([ruleState(), session.get(['token', 'sync'])])
    return { active, ruleCount: Number(active), policyVersion: policy?.version ?? null,
             connected: Boolean(token), sync: sync ?? 'pendiente' }
  }

  async function api(path, payload) {
    const { token } = await session.get('token')
    if (!token || !TOKEN_FORMAT.test(token)) throw new Error('Conecta un cliente de laboratorio.')
    try {
      const response = await request(`${API}${path}`, {
        method: payload ? 'POST' : 'GET',
        headers: { Authorization: `Bearer ${token}`, ...(payload ? { 'Content-Type': 'application/json' } : {}) },
        body: payload ? JSON.stringify(payload) : undefined,
        credentials: 'omit', redirect: 'error', cache: 'no-store', referrerPolicy: 'no-referrer',
        signal: AbortSignal.timeout(3500),
      })
      if (!response.ok) throw new Error('API request failed')
      return response.status === 204 ? null : await response.json()
    } catch {
      await session.set({ sync: 'degradado' })
      throw new Error('API no disponible o credencial inválida.')
    }
  }

  async function checkedPolicy() {
    const policy = await api('/policy')
    if (!approvedPolicy(policy)) {
      await session.set({ sync: 'degradado' })
      throw new Error('La API devolvió una política fuera del ámbito autorizado.')
    }
    return policy
  }

  async function report(kind, policy) {
    try {
      await api('/events', { kind, event_id: crypto.randomUUID(), policy_version: policy.version, rule_id: RULE_ID })
      return true
    } catch {
      return false
    }
  }

  async function synchronize(enable = false) {
    const previous = await ruleState()
    const policy = await checkedPolicy()
    await local.set({ policy })
    await session.set({ sync: 'verificado' })
    if (!enable || previous.active) return
    const rule = buildRule(policy)
    const supported = await dnr.isRegexSupported({ regex: rule.condition.regexFilter, isCaseSensitive: true })
    if (!supported.isSupported) throw new Error('Este navegador no admite la regla del laboratorio.')
    await dnr.updateDynamicRules({ addRules: [rule] })
    if (!(await ruleState()).active) throw new Error('No se pudo verificar la regla instalada.')
    if (!(await report('policy_installed', policy))) {
      return 'Regla instalada. El registro del evento quedó sin confirmar.'
    }
  }

  async function observe() {
    const { active, policy } = await ruleState()
    if (!active) return
    await dnr.updateDynamicRules({ removeRuleIds: [RULE_ID] })
    if ((await ruleState()).active) throw new Error('No se pudo verificar la retirada.')
    if (!(await report('policy_removed', policy))) return 'Regla retirada. El registro del evento quedó sin confirmar.'
  }

  async function handle(message) {
    if (message?.type === 'STATUS') return { status: await status() }
    let result
    let notice
    switch (message?.type) {
      case 'CONNECT':
        if (typeof message.token !== 'string' || !TOKEN_FORMAT.test(message.token)) throw new Error('El formato del token es inválido.')
        await session.set({ token: message.token, sync: 'pendiente' })
        await synchronize()
        break
      case 'DISCONNECT':
        await session.remove(['token', 'sync'])
        break
      case 'SYNC':
        await synchronize()
        break
      case 'PREVENT':
        notice = await synchronize(true)
        break
      case 'OBSERVE':
        notice = await observe()
        break
      case 'ANALYZE': {
        let host = message.host
        if (host === 'active') {
          const [tab] = await browser.tabs.query({ active: true, lastFocusedWindow: true })
          host = authorizedHost(tab?.url)
        }
        if (!ALLOWED_HOSTS.includes(host)) throw new Error('Elige un host del laboratorio o abre una pestaña autorizada.')
        result = await api('/analysis/host', { host })
        if (!hostResult(result, host)) {
          await session.set({ sync: 'degradado' })
          throw new Error('La respuesta de análisis no es válida.')
        }
        break
      }
      default:
        throw new Error('Operación desconocida.')
    }
    return { status: await status(), result, notice }
  }

  let queue = Promise.resolve()
  return message => {
    const response = queue.then(async () => {
      try {
        return await handle(message)
      } catch (error) {
        const statusSnapshot = await status().catch(() => null)
        return { status: statusSnapshot, error: error instanceof Error ? error.message : 'Operación no disponible.' }
      }
    })
    queue = response.catch(() => {})
    return response
  }
}
