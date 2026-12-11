import { createHash } from 'node:crypto'
import { readFile } from 'node:fs/promises'
import assert from 'node:assert/strict'
import test from 'node:test'

import { createProtection } from '../protection.js'
import { approvedPolicy, authorizedHost, buildRule, matchesInstalled } from '../rules/lab.js'

const policy = {
  version: 'extension-lab-1.0.0',
  rules: [{ id: 1001, origin: 'http://127.0.0.1:8081', path: '/riesgo', action: 'redirect_warning' }],
  exclusions: ['http://localhost:8080'],
}
const token = 'A'.repeat(43)

function storage() {
  const values = {}
  return {
    get: async keys => Object.fromEntries([keys].flat().map(key => [key, values[key]])),
    set: async updates => Object.assign(values, updates),
    remove: async keys => { for (const key of keys) delete values[key] },
  }
}

function testRuntime() {
  const requests = []
  const local = storage()
  const session = storage()
  let rules = []
  let online = true
  let remotePolicy = policy
  let tabURL = 'http://127.0.0.1:8081/privada?q=no-enviar#ni-fragmento'
  const descriptor = {
    storage: { local, session },
    declarativeNetRequest: {
      getDynamicRules: async () => structuredClone(rules),
      updateDynamicRules: async ({ addRules = [], removeRuleIds = [] }) => {
        rules = rules.filter(rule => !removeRuleIds.includes(rule.id)).concat(addRules)
      },
      isRegexSupported: async () => ({ isSupported: true }),
    },
    tabs: { query: async () => [{ url: tabURL }] },
  }
  const request = async (url, init) => {
    const body = init.body ? JSON.parse(init.body) : null
    requests.push({ url, body, credentials: init.credentials, redirect: init.redirect })
    if (!online) throw new Error('API unavailable')
    if (url.endsWith('/policy')) return Response.json(remotePolicy)
    if (url.endsWith('/events')) return new Response(null, { status: 204 })
    return Response.json({ host: body.host, input_scope: 'host_only', risk_level: 'bajo', risk_score: 22,
                           reasons: [{ description: 'IP literal' }], heuristic_version: 'url-1.0.0' })
  }
  return { operate: createProtection(descriptor, request), requests, local, session, ruleSet: () => rules,
           offline: () => { online = false }, withPolicy: value => { remotePolicy = value },
           withTab: value => { tabURL = value }, injectRules: value => { rules = value } }
}

test('manifest de permisos locales y origen fijo para CORS', async () => {
  const manifest = JSON.parse(await readFile(new URL('../manifest.json', import.meta.url), 'utf8'))
  assert.equal(manifest.manifest_version, 3)
  assert.deepEqual(manifest.permissions, ['storage', 'activeTab', 'declarativeNetRequest'])
  assert.deepEqual(manifest.host_permissions, ['http://localhost:8080/*', 'http://127.0.0.1:8081/*'])
  assert.equal(manifest.content_scripts, undefined)
  assert.equal(manifest.incognito, 'not_allowed')
  const extensionID = createHash('sha256').update(Buffer.from(manifest.key, 'base64')).digest('hex').slice(0, 32)
    .replace(/[a-f0-9]/g, letter => String.fromCharCode(97 + Number.parseInt(letter, 16)))
  assert.equal(extensionID, 'lfnpgefhclgbmaohidcoehoochpdimnm')
})

test('regla anclada al host, puerto y ruta principal de prueba', () => {
  const rule = buildRule(policy)
  const condition = new RegExp(rule.condition.regexFilter)
  assert.ok(condition.test('http://127.0.0.1:8081/riesgo?case=r-11111111-prueba#x'))
  for (const url of ['http://localhost:8081/riesgo', 'http://127.0.0.1:8080/riesgo',
    'http://127.0.0.1:8081/riesgo-info', 'http://127.0.0.1:8081/riesgo/', 'http://127.0.0.1:8081/RIESGO',
    'https://127.0.0.1:8081/riesgo']) assert.equal(condition.test(url), false)
  assert.deepEqual(rule.condition.resourceTypes, ['main_frame'])
  assert.equal(rule.condition.isUrlFilterCaseSensitive, true)
  assert.equal(approvedPolicy({ ...policy, exclusions: [] }), false)
  assert.equal(approvedPolicy({ ...policy, rules: [{ ...policy.rules[0], path: '/*' }] }), false)
  assert.equal(matchesInstalled({ ...rule, priority: 2 }, policy), false)
})

test('el análisis de pestaña transmite solo el host autorizado', async () => {
  const env = testRuntime()
  assert.equal(authorizedHost('http://localhost:8080/propia'), 'localhost')
  for (const input of ['http://localhost:8000/', 'http://usuario@localhost:8080/', 'https://fuera.example/']) {
    assert.equal(authorizedHost(input), null)
  }
  await env.operate({ type: 'CONNECT', token })
  const report = await env.operate({ type: 'ANALYZE', host: 'active' })
  assert.equal(report.result.input_scope, 'host_only')
  assert.deepEqual(env.requests.at(-1).body, { host: '127.0.0.1' })
  assert.equal(env.requests.at(-1).credentials, 'omit')
  assert.equal(env.requests.at(-1).redirect, 'error')
  env.withTab('http://localhost:9080/')
  const outside = await env.operate({ type: 'ANALYZE', host: 'active' })
  assert.match(outside.error, /autorizada/)
  assert.equal(env.requests.length, 2)
  assert.equal((await env.local.get('token')).token, undefined)
})

test('observación es inicial, prevención es explícita y la regla persiste durante caída', async () => {
  const env = testRuntime()
  assert.equal((await env.operate({ type: 'STATUS' })).status.active, false)
  assert.equal((await env.operate({ type: 'CONNECT', token })).status.active, false)
  const armed = await env.operate({ type: 'PREVENT' })
  assert.equal(armed.status.ruleCount, 1)
  assert.equal(env.requests.at(-1).body.kind, 'policy_installed')
  env.offline()
  const failed = await env.operate({ type: 'SYNC' })
  assert.equal(failed.status.sync, 'degradado')
  assert.equal(failed.status.active, true)
  assert.equal((await env.operate({ type: 'ANALYZE', host: 'localhost' })).result, undefined)
  const removed = await env.operate({ type: 'OBSERVE' })
  assert.equal(removed.status.active, false)
  assert.equal(env.ruleSet().length, 0)
  assert.equal((await env.operate({ type: 'PREVENT' })).status.active, false)
})

test('retira reglas desconocidas y rechaza una política más amplia', async () => {
  const env = testRuntime()
  env.injectRules([{ id: 73 }])
  await env.operate({ type: 'STATUS' })
  assert.equal(env.ruleSet().length, 0)
  env.withPolicy({ ...policy, rules: [{ ...policy.rules[0], origin: 'https://fuera.example' }] })
  assert.equal((await env.operate({ type: 'CONNECT', token })).status.sync, 'degradado')
  assert.equal((await env.operate({ type: 'PREVENT' })).status.active, false)
})
