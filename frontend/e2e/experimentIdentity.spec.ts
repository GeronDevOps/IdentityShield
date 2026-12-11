import { expect, request, test, type APIRequestContext, type Page } from '@playwright/test'

import { attachment, capture, clock, neutral, observed, origin, output, portal, protocol, record } from './experimentSupport'

interface IdentityObservation {
  case_id: string
  variant: string
  pair: number
  actual: string
  http_status: number | null
  started_at: string
  finished_at: string
  duration_ms: number
}

function statusResult(status: number) {
  return status === 200 ? 'accepted' : status === 401 ? 'denied' : 'unknown'
}

async function passwordAccess(client: APIRequestContext, variant: 'A' | 'B', pair: number, password: string) {
  const start = clock()
  const attempt = await client.post('/api/v1/portal/auth/login', {
    headers: origin, data: { username: variant === 'A' ? 'cuenta_a' : 'cuenta_b', password },
  })
  const row = {
    ...observed(start), case_id: `password-${variant.toLowerCase()}-${pair}`, variant: `password-${variant}`,
    pair, actual: statusResult(attempt.status()), http_status: attempt.status(),
  }
  if (attempt.ok()) {
    expect((await client.get('/api/v1/portal/workspace')).status()).toBe(200)
    const { csrf_token: csrf } = await attempt.json() as { csrf_token: string }
    expect((await client.post('/api/v1/portal/auth/logout', { headers: { ...origin, 'X-CSRF-Token': csrf } })).status()).toBe(204)
  }
  return row
}

async function checkOrigin(page: Page, other: Page, pair: number) {
  const optionsResponse = await page.request.post('/api/v1/auth/passkeys/login/options', {
    headers: origin, data: { username: 'cuenta_b' },
  })
  expect(optionsResponse.status()).toBe(200)
  const { publicKey } = await optionsResponse.json() as { publicKey: PublicKeyCredentialRequestOptionsJSON }
  const start = clock()
  const result = await other.evaluate(async options => {
    try {
      await navigator.credentials.get({
        publicKey: PublicKeyCredential.parseRequestOptionsFromJSON(options), signal: AbortSignal.timeout(2500),
      })
    } catch (error) {
      if (error instanceof DOMException && error.name === 'SecurityError') return 'browser-denied'
    }
    return 'unknown'
  }, publicKey)
  return {
    ...observed(start), case_id: `origin-b-${pair}`, variant: 'origin-B', pair, actual: result, http_status: null,
  }
}

async function measureLatency(admin: Page, csrf: string, design: Awaited<ReturnType<typeof protocol>>['config']['latency']) {
  const started = clock().utc
  const samples = []
  for (let index = 1 - design.warmup; index <= design.samples; index++) {
    const start = clock()
    const response = await admin.request.post('/api/v1/analysis/url', {
      headers: { ...origin, 'X-CSRF-Token': csrf }, data: { url: 'https://agenda.example/calendario' },
    })
    const data = response.status() === 201 ? await response.json() as { latency_ms: number } : null
    const duration = observed(start)
    if (index > 0) samples.push({
      index, http_status: response.status(), total_ms: duration.duration_ms, analysis_ms: data?.latency_ms ?? null,
    })
    else expect(response.status()).toBe(201)
  }
  await attachment('latency.json', {
    protocol: 'phase6-v1', warmup: design.warmup, target_p95_ms: design.target_p95_ms,
    started_at: started, finished_at: new Date().toISOString(), samples,
  })
  expect(samples.filter(row => row.http_status === 201)).toHaveLength(design.samples)
}

test('T17 · E3 identidad ficticia pareada y latencia de URL', async ({ page, context, browser }) => {
  const password = process.env.IDENTITYSHIELD_PHASE6_PASSWORD
  const bootstrap = process.env.IDENTITYSHIELD_PHASE6_BOOTSTRAP
  const adminPassword = process.env.IDENTITYSHIELD_PHASE6_ADMIN
  if (!output || !password || !bootstrap || !adminPassword) {
    test.skip(true, 'Ejecuta el verificador experimental en una base temporal del laboratorio.')
    return
  }
  test.setTimeout(140_000)
  const definition = await protocol()
  const start = clock().utc
  const rows: IdentityObservation[] = []
  const cdp = await context.newCDPSession(page)
  const client = await request.newContext({ baseURL: portal })
  const admin = await context.newPage()
  const other = await context.newPage()
  try {
    await cdp.send('WebAuthn.enable')
    await cdp.send('WebAuthn.addVirtualAuthenticator', { options: {
      protocol: 'ctap2', transport: 'internal', hasResidentKey: true, hasUserVerification: true,
      automaticPresenceSimulation: true, isUserVerified: true,
    } })
    await page.goto('/portal')
    await page.getByRole('button', { name: 'Registrar passkey', exact: true }).click()
    await page.getByLabel('Usuario').fill('cuenta_b')
    await page.getByLabel('Código de enrolamiento').fill(bootstrap)
    await page.getByRole('button', { name: 'Crear passkey' }).click()
    await expect(page.getByRole('status').filter({ hasText: 'Passkey registrada' })).toBeVisible()
    await other.goto(`${neutral}/legitimo`)

    const adminLogin = await admin.request.post('/api/v1/auth/login', {
      headers: origin, data: { username: 'admin_lab', password: adminPassword },
    })
    expect(adminLogin.status()).toBe(200)
    const { csrf_token: csrf } = await adminLogin.json() as { csrf_token: string }
    await admin.goto('/#identidades')
    await expect(admin.getByRole('heading', { name: 'Identidades y sesiones' })).toBeVisible()

    for (const [index, order] of definition.config.E3.password_order.entries()) {
      const pair = index + 1
      const variants: ['A', 'B'] | ['B', 'A'] = order === 'AB' ? ['A', 'B'] : ['B', 'A']
      for (const variant of variants) rows.push(await passwordAccess(client, variant, pair, password))
    }
    for (let pair = 1; pair <= definition.config.E3.passkey_rounds; pair++) {
      await page.goto('/portal')
      await page.getByLabel('Usuario').fill('cuenta_b')
      const verification = page.waitForResponse(response => response.url().endsWith('/auth/passkeys/login/verify'))
      const begin = clock()
      await page.getByRole('button', { name: 'Entrar con passkey' }).click()
      const response = await verification
      rows.push({
        ...observed(begin), case_id: `passkey-b-${pair}`, pair, variant: 'passkey-B',
        actual: statusResult(response.status()), http_status: response.status(),
      })
      expect(response.status()).toBe(200)
      await expect(page.getByText('Acceso exclusivo con passkey')).toBeVisible()
      expect((await page.request.get('/api/v1/portal/workspace')).status()).toBe(200)
      if (pair === 1) await page.screenshot({ path: capture('T17_E3_B_passkey.png') })
      rows.push(await checkOrigin(page, other, pair))

      await admin.getByRole('button', { name: 'Actualizar sesiones' }).click()
      await admin.getByRole('button', { name: 'Revocar sesión de cuenta_b' }).click()
      const revokeStart = clock()
      await admin.getByRole('button', { name: 'Confirmar revocación' }).click()
      await expect(admin.getByRole('status').filter({ hasText: 'Sesión de cuenta_b revocada' })).toBeVisible()
      const checked = await page.request.get('/api/v1/portal/workspace')
      rows.push({
        ...observed(revokeStart), case_id: `revoked-b-${pair}`, pair, variant: 'revoked-B',
        actual: statusResult(checked.status()), http_status: checked.status(),
      })
      if (pair === 1) await admin.screenshot({ path: capture('T17_E3_B_revocada.png') })
    }
    const expected: Record<string, string> = {
      'password-A': 'accepted', 'password-B': 'denied', 'passkey-B': 'accepted',
      'origin-B': 'browser-denied', 'revoked-B': 'denied',
    }
    expect(rows).toHaveLength(15)
    for (const row of rows) expect(row.actual, row.variant).toBe(expected[row.variant])
    await measureLatency(admin, csrf, definition.config.latency)
  } finally {
    await record('E3', definition, browser.version(), start, rows)
    await client.dispose()
    await cdp.detach()
  }
})
