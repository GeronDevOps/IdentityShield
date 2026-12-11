export const PORTAL = 'http://localhost:8080'
export const LAB = 'http://127.0.0.1:8081'
export const ALLOWED_HOSTS = ['127.0.0.1', 'localhost']
export const RULE_ID = 1001
export const WARNING_PATH = '/warning/index.html'

const APPROVED_TARGET = { id: RULE_ID, origin: LAB, path: '/riesgo', action: 'redirect_warning' }

function canonical(value) {
  if (Array.isArray(value)) return value.map(canonical)
  if (value && typeof value === 'object') {
    return Object.fromEntries(Object.keys(value).sort().map(key => [key, canonical(value[key])]))
  }
  return value
}

function sameValue(actual, expected) {
  return JSON.stringify(canonical(actual)) === JSON.stringify(canonical(expected))
}

export function approvedPolicy(value) {
  if (!value || typeof value.version !== 'string' || !/^extension-lab-\d{1,4}\.\d{1,4}\.\d{1,4}$/.test(value.version)) {
    return false
  }
  return sameValue(value, { version: value.version, rules: [APPROVED_TARGET], exclusions: [PORTAL] })
}

export function buildRule(policy) {
  if (!approvedPolicy(policy)) throw new Error('Política fuera del ámbito autorizado.')
  return {
    id: RULE_ID,
    priority: 1,
    action: { type: 'redirect', redirect: { extensionPath: WARNING_PATH } },
    condition: {
      regexFilter: '^http://127[.]0[.]0[.]1:8081/riesgo(?:[?#].*)?$',
      isUrlFilterCaseSensitive: true,
      resourceTypes: ['main_frame'],
      excludedRequestDomains: ['localhost'],
    },
  }
}

export function matchesInstalled(rule, policy) {
  return approvedPolicy(policy) && sameValue(rule, buildRule(policy))
}

export function authorizedHost(tabUrl) {
  try {
    const url = new URL(tabUrl)
    return [PORTAL, LAB].includes(url.origin) && !url.username && !url.password ? url.hostname : null
  } catch {
    return null
  }
}
