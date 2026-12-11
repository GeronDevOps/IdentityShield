import { randomUUID } from 'node:crypto'
import { mkdir, mkdtemp, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { performance } from 'node:perf_hooks'

import { chromium, expect, test, type Page } from '@playwright/test'

const EXTENSION_ID = 'lfnpgefhclgbmaohidcoehoochpdimnm'
const EXTENSION = `chrome-extension://${EXTENSION_ID}`
const LAB = 'http://127.0.0.1:8081'
const PORTAL = 'http://localhost:8080'
const WARNING = `${EXTENSION}/warning/index.html`

type Bucket = 'riesgo' | 'legitimo' | 'vecina'
interface CounterSnapshot {
  totals: Record<Bucket, number>
  cases: { route: Bucket; case: string; requests: number }[]
}

async function counters(): Promise<CounterSnapshot> {
  const response = await fetch(`${LAB}/evidence`, { signal: AbortSignal.timeout(3500) })
  expect(response.status).toBe(200)
  return await response.json() as CounterSnapshot
}

test('T06–T09 · navegación MV3 con doble evidencia local', async ({ browserName }, info) => {
  const token = process.env.IDENTITYSHIELD_EXTENSION_TEST_TOKEN
  const control = process.env.IDENTITYSHIELD_EXTENSION_TEST_CONTROL
  if (!token || !control) {
    test.skip(true, 'Usa el verificador local de la fase 3 para coordinar la caída de la API.')
    return
  }
  expect(browserName).toBe('chromium')
  test.setTimeout(95000)
  const extensionDirectory = resolve('../extension')
  // The DNR store adds several nested paths inside Chromium's profile directory on Windows.
  await mkdir(resolve('../.cache'), { recursive: true })
  const profile = await mkdtemp(resolve('../.cache/mv3-'))
  const context = await chromium.launchPersistentContext(profile, {
    channel: 'chromium', headless: true, chromiumSandbox: true, viewport: { width: 1000, height: 760 },
    args: [`--disable-extensions-except=${extensionDirectory}`, `--load-extension=${extensionDirectory}`],
  })
  const run = randomUUID().slice(0, 8)
  const evidence: object[] = []
  const report = { utc: new Date().toISOString(), user_agent: '', engine: 'Playwright Chromium', run, cases: evidence }

  async function navigate(page: Page, scenario: string, path: string, bucket: Bucket, warning: boolean) {
    const caseId = `r-${run}-${scenario}`
    const before = await counters()
    const started = performance.now()
    const response = await page.goto(`${LAB}${path}?case=${caseId}#fragmento-de-fixture`)
    const browserMs = Math.round(performance.now() - started)
    if (warning) {
      await expect(page).toHaveURL(WARNING)
      await expect(page.getByRole('heading', { name: 'Advertencia de laboratorio' })).toBeVisible()
    } else {
      expect(response?.status()).toBe(200)
      await expect(page.getByText('LABORATORIO · IdentityShield', { exact: true })).toBeVisible()
    }
    const after = await counters()
    const totalDelta = after.totals[bucket] - before.totals[bucket]
    const caseCount = after.cases.find(item => item.case === caseId && item.route === bucket)?.requests ?? 0
    evidence.push({ scenario, case: caseId, route: path, browser_url: page.url(), http_status: response?.status() ?? null,
                    browser_ms: browserMs, server_before: before.totals[bucket], server_after: after.totals[bucket],
                    case_requests: caseCount, outcome: warning && totalDelta === 0 && caseCount === 0
                      ? 'redireccion_previa_confirmada' : (!warning && totalDelta === 1 && caseCount === 1 ? 'permitida' : 'no_confirmada') })
    expect(totalDelta).toBe(warning ? 0 : 1)
    expect(caseCount).toBe(warning ? 0 : 1)
  }

  try {
    const worker = context.serviceWorkers().find(item => item.url().startsWith(EXTENSION)) ??
      await context.waitForEvent('serviceworker', { predicate: item => item.url().startsWith(EXTENSION), timeout: 12000 })
    expect(worker.url()).toBe(`${EXTENSION}/service-worker.js`)
    const main = await context.newPage()
    report.user_agent = await main.evaluate(() => navigator.userAgent)
    const popup = await context.newPage()
    await popup.goto(`${EXTENSION}/popup/index.html`)
    await expect(popup.locator('#mode')).toHaveText('Observación')
    await expect(popup.locator('#rules')).toHaveText('0')
    await popup.getByLabel('Token del cliente de laboratorio').fill(token)
    await popup.getByRole('button', { name: 'Conectar', exact: true }).click()
    await expect(popup.locator('#sync')).toHaveText('Verificada')
    await expect(popup.locator('#rules')).toHaveText('0')
    await popup.getByLabel('Host del laboratorio').selectOption('127.0.0.1')
    await popup.getByRole('button', { name: 'Analizar host' }).click()
    await expect(popup.locator('#result')).toContainText('alcance host-only')
    evidence.push({ scenario: 'analisis-manual', scope: 'host_only', browser: 'resultado visible' })
    await navigate(main, 'observacion-riesgo', '/riesgo', 'riesgo', false)

    const activate = popup.getByRole('button', { name: 'Activar prevención' })
    await activate.click()
    await expect(activate).toBeEnabled({ timeout: 14000 })
    const activationFeedback = await popup.locator('#feedback').innerText()
    expect(await popup.locator('#mode').innerText(), activationFeedback || 'Modo después de activar').toBe('Prevención')
    await expect(popup.locator('#rules')).toHaveText('1')
    await navigate(main, 'prevencion-riesgo', '/riesgo', 'riesgo', true)
    await main.screenshot({ path: info.outputPath('T07_warning.png') })
    await navigate(main, 'prevencion-legitimo', '/legitimo', 'legitimo', false)
    await navigate(main, 'prevencion-vecina', '/riesgo-info', 'vecina', false)
    for (const url of [`${PORTAL}/`, `${PORTAL}/api/v1/health`]) {
      const response = await main.goto(url)
      expect(response?.status()).toBe(200)
      await expect(main).toHaveURL(url)
      evidence.push({ scenario: 'exclusion-portal-api', browser_url: main.url(), http_status: response?.status() })
    }
    await popup.getByRole('button', { name: 'Observación', exact: true }).click()
    await expect(popup.locator('#rules')).toHaveText('0')
    await navigate(main, 'retirada-riesgo', '/riesgo', 'riesgo', false)

    await activate.click()
    await expect(popup.locator('#rules')).toHaveText('1', { timeout: 14000 })
    await writeFile(resolve(control, 'request-api-stop'), 'stop\n', { flag: 'wx' })
    await expect.poll(async () => {
      try { return (await fetch(`${PORTAL}/api/v1/health`, { signal: AbortSignal.timeout(1800) })).ok }
      catch { return false }
    }, { timeout: 9000 }).toBe(false)
    await popup.getByRole('button', { name: 'Sincronizar', exact: true }).click()
    await expect(popup.locator('#sync')).toHaveText('Degradada')
    await expect(popup.locator('#rules')).toHaveText('1')
    await popup.getByRole('button', { name: 'Analizar host' }).click()
    await expect(popup.locator('#feedback')).toContainText('API no disponible')
    await expect(popup.locator('#result')).toBeHidden()
    await popup.screenshot({ path: info.outputPath('T09_degraded.png') })
    await navigate(main, 'api-caida-riesgo', '/riesgo', 'riesgo', true)
    await popup.getByRole('button', { name: 'Observación', exact: true }).click()
    await expect(popup.locator('#rules')).toHaveText('0')
    await navigate(main, 'retirada-offline-riesgo', '/riesgo', 'riesgo', false)
  } finally {
    await writeFile(info.outputPath('T06-T09-evidence.json'), JSON.stringify(report, null, 2) + '\n')
    await context.close()
  }
})
