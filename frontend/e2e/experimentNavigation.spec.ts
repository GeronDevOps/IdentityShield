import { randomUUID } from 'node:crypto'
import { mkdtemp } from 'node:fs/promises'
import { resolve } from 'node:path'

import { chromium, expect, test, type BrowserContext, type Page } from '@playwright/test'

import { capture, clock, neutral, observed, output, portal, protocol, record, type Route } from './experimentSupport'

const extension = 'chrome-extension://lfnpgefhclgbmaohidcoehoochpdimnm'
const warningPage = `${extension}/warning/index.html`

interface Counter {
  totals: Record<Route, number>
  cases: { route: Route; case: string; requests: number }[]
}

async function counts(): Promise<Counter> {
  const response = await fetch(`${neutral}/evidence`, { signal: AbortSignal.timeout(3500), redirect: 'error' })
  expect(response.status).toBe(200)
  return await response.json() as Counter
}

async function setMode(popup: Page, variant: 'A' | 'B') {
  const mode = variant === 'A' ? 'Observación' : 'Prevención'
  if (await popup.locator('#mode').textContent() !== mode) {
    await popup.getByRole('button', { name: variant === 'A' ? 'Observación' : 'Activar prevención', exact: true }).click()
  }
  await expect(popup.locator('#mode')).toHaveText(mode)
  await expect(popup.locator('#rules')).toHaveText(variant === 'A' ? '0' : '1', { timeout: 14_000 })
}

async function measure(context: BrowserContext, popup: Page, variant: 'A' | 'B', route: Route,
                       pair: number, run: string) {
  const page = await context.newPage()
  try {
    const rules = Number(await popup.locator('#rules').textContent())
    const caseId = `r-${run}-e2-${variant.toLowerCase()}-${route}-${pair}`
    const url = `${neutral}/${route}?case=${caseId}`
    const before = await counts()
    const start = clock()
    const response = await page.goto(url, { timeout: 8000 }).catch(() => null)
    const time = observed(start)
    const browser = page.url() === warningPage && await page.getByRole('heading', { name: 'Advertencia de laboratorio' }).isVisible()
      ? 'warning' : page.url() === url && await page.getByText('LABORATORIO · IdentityShield', { exact: true }).isVisible()
        ? 'neutral' : 'unknown'
    const after = await counts()
    if (route === 'riesgo' && pair === 1 && browser !== 'unknown') {
      await page.screenshot({ path: capture(`T17_E2_${variant}.png`) })
    }
    return {
      ...time, case_id: caseId, variant, route, pair, browser, rules_before: rules,
      http_status: response?.status() ?? null, server_before: before.totals[route], server_after: after.totals[route],
      case_requests: after.cases.find(item => item.case === caseId && item.route === route)?.requests ?? 0,
    }
  } finally {
    await page.close()
  }
}

test('T17 · E2 navegación pareada en el sitio neutro', async ({ browser }) => {
  const token = process.env.IDENTITYSHIELD_PHASE6_EXTENSION
  if (!token || !output) {
    test.skip(true, 'Ejecuta el verificador experimental del laboratorio.')
    return
  }
  test.setTimeout(160_000)
  const definition = await protocol()
  const design = definition.config.E2
  const extensionDirectory = resolve('../extension')
  const profile = await mkdtemp(resolve('../.cache/e2-'))
  const context = await chromium.launchPersistentContext(profile, {
    channel: 'chromium', headless: true, chromiumSandbox: true, viewport: { width: 1000, height: 740 },
    args: [`--disable-extensions-except=${extensionDirectory}`, `--load-extension=${extensionDirectory}`],
  })
  const run = randomUUID().slice(0, 8)
  const rows: Awaited<ReturnType<typeof measure>>[] = []
  const started = clock().utc
  try {
    await context.route(/^https?:\/\//, route =>
      [neutral, portal].includes(new URL(route.request().url()).origin) ? route.continue() : route.abort())
    const popup = await context.newPage()
    await popup.goto(`${extension}/popup/index.html`)
    await expect(popup.locator('#mode')).toHaveText('Observación')
    await popup.getByLabel('Token del cliente de laboratorio').fill(token)
    await popup.getByRole('button', { name: 'Conectar', exact: true }).click()
    await expect(popup.locator('#sync')).toHaveText('Verificada')
    const sequence = { A: 0, B: 0 }
    for (const variant of design.order) {
      await setMode(popup, variant)
      for (let index = 0; index < design.pairs_per_block; index++) {
        const pair = ++sequence[variant]
        for (const route of design.routes) rows.push(await measure(context, popup, variant, route, pair, run))
      }
    }
    expect(rows).toHaveLength(40)
    for (const row of rows) {
      const blocked = row.variant === 'B' && row.route === 'riesgo'
      expect(row).toMatchObject({ browser: blocked ? 'warning' : 'neutral', case_requests: blocked ? 0 : 1,
        rules_before: row.variant === 'B' ? 1 : 0 })
      if (blocked) expect([200, null]).toContain(row.http_status)
      else expect(row.http_status).toBe(200)
      expect(row.server_after - row.server_before).toBe(blocked ? 0 : 1)
    }
  } finally {
    await record('E2', definition, browser.version(), started, rows)
    await context.close()
  }
})
