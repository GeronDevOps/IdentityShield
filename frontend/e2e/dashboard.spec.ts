import { readFile, writeFile } from 'node:fs/promises'
import { join } from 'node:path'

import { expect, test } from '@playwright/test'

const username = process.env.IDENTITYSHIELD_E2E_USERNAME
const password = process.env.IDENTITYSHIELD_E2E_PASSWORD
const control = process.env.IDENTITYSHIELD_DASHBOARD_TEST_CONTROL

test('T14–T16 · dashboard, filtros, exportaciones y caída de PostgreSQL', async ({ page }, info) => {
  if (!username || !password || !control) {
    test.skip(true, 'Habilita el runner nativo de dashboard.')
    return
  }
  test.setTimeout(150_000)
  const violations: string[] = []
  page.on('console', message => {
    if (/violates the following Content Security Policy/i.test(message.text())) violations.push(message.text())
  })
  const initial = await page.goto('/')
  expect(initial?.headers()['content-security-policy']).toContain("connect-src 'self'")
  await page.getByLabel('Usuario').fill(username)
  await page.getByLabel('Contraseña').fill(password)
  await page.getByRole('button', { name: 'Iniciar sesión' }).click()
  await expect(page.getByRole('heading', { name: 'Centro de análisis' })).toBeVisible()
  await expect(page.getByText('No hay análisis que coincidan con los filtros.').first()).toBeVisible()

  const analyst = page.getByRole('region', { name: 'Analizador de URLs' })
  const entry = analyst.getByLabel('URL de laboratorio')
  await entry.fill('http://fixture:solo-prueba@nubaluna-login.example:8081/login/privada?q=omitido#fragmento')
  await analyst.getByRole('button', { name: 'Analizar URL' }).click()
  await expect(analyst.getByText('Recomendación de política: bloquear')).toBeVisible()
  await entry.fill('https://agenda.example')
  await analyst.getByRole('button', { name: 'Analizar URL' }).click()
  await expect(page.getByRole('cell', { name: 'https://agenda.example', exact: true })).toBeVisible()
  await expect(page.getByRole('link', { name: /nubaluna-login.example|agenda.example/ })).toHaveCount(0)

  const metric = (name: string) => page.getByRole('term').filter({ hasText: name }).locator('+ dd')
  await expect(metric('Análisis registrados')).toHaveText('2')
  await expect(metric('Riesgo alto')).toHaveText('1')
  await expect(metric('Alertas')).toHaveText('1')
  await expect(metric('Bloqueos confirmados')).toHaveText('2')
  await expect(metric('Sesiones revocadas')).toHaveText('0')
  await expect(page.locator('.chart-canvas svg.recharts-surface').first()).toBeVisible()

  const snapshot = { total: 2, high_risk: 1, alerts: 1, confirmed_blocks: 2, revoked_sessions: 0 }
  const summary = page.getByRole('region', { name: 'Centro de análisis' })
  const downloadEvent = page.waitForEvent('download')
  await summary.getByRole('button', { name: 'Exportar CSV' }).click()
  const download = await downloadEvent
  const csvPath = info.outputPath('T16_metricas.csv')
  await download.saveAs(csvPath)
  const csv = await readFile(csvPath, 'utf8')
  for (const [key, value] of Object.entries(snapshot)) expect(csv).toContain(`"${key}","total","${value}"`)
  await page.evaluate(() => window.scrollTo(0, 0))
  await page.screenshot({ path: info.outputPath('T16_resumen.png') })

  const filters = page.getByRole('form', { name: 'Filtros del dashboard' })
  await filters.getByLabel('Severidad').selectOption('alto')
  await filters.getByLabel('Fuente').selectOption('runner')
  await filters.getByLabel('Modo').selectOption('prevencion')
  await filters.getByLabel('Origen de datos').selectOption('lab')
  await filters.getByRole('button', { name: 'Aplicar filtros' }).click()
  await expect(metric('Análisis registrados')).toHaveText('0')
  await expect(metric('Bloqueos confirmados')).toHaveText('2')
  await page.getByRole('link', { name: 'Incidentes y alertas' }).click()
  const incidentLog = page.getByRole('region', { name: 'Registro de eventos' })
  await expect(incidentLog.getByRole('button', { name: 'Bloqueo confirmado', exact: true })).toHaveCount(2)
  await incidentLog.getByRole('button', { name: 'Bloqueo confirmado', exact: true }).first().click()
  await expect(incidentLog.getByText('Referencia de evidencia')).toBeVisible()
  await page.screenshot({ path: info.outputPath('T16_incidentes.png') })

  await page.getByRole('link', { name: 'Extensión', exact: true }).click()
  await expect(page.getByText('extension-lab-1.0.0')).toBeVisible()
  await page.getByRole('link', { name: 'Identidades y sesiones' }).click()
  await expect(page.getByText('No hay sesiones activas de empleados.')).toBeVisible()
  await page.getByRole('link', { name: 'Experimentos' }).click()
  await expect(page.getByText('No hay corridas registradas para este filtro.')).toBeVisible()
  await page.getByRole('link', { name: 'Auditoría' }).click()
  await expect(page.getByRole('cell', { name: 'Exportación registrada' })).toBeVisible()
  await page.getByRole('link', { name: 'Resumen' }).click()
  await filters.getByRole('button', { name: 'Limpiar' }).click()
  await expect(metric('Análisis registrados')).toHaveText('2')

  await page.setViewportSize({ width: 390, height: 844 })
  await expect.poll(async () => page.evaluate(() => document.documentElement.scrollWidth)).toBe(390)
  await page.evaluate(() => document.getElementById('resumen')?.scrollIntoView())
  await page.screenshot({ path: info.outputPath('T16_movil.png') })
  await page.setViewportSize({ width: 1440, height: 900 })

  await writeFile(join(control, 'request-database-stop'), 'stop\n', { flag: 'wx' })
  await expect.poll(async () => (await page.request.get('/api/v1/ready')).status(), { timeout: 20_000 }).toBe(503)
  expect((await page.request.get('/api/v1/health')).status()).toBe(200)
  await page.getByRole('button', { name: 'Actualizar resumen' }).click()
  await expect(summary.getByRole('alert')).toContainText('El servicio no está listo.')
  await page.evaluate(() => window.scrollTo(0, 0))
  await page.screenshot({ path: info.outputPath('T15_degradado.png') })

  await writeFile(join(control, 'request-database-start'), 'start\n', { flag: 'wx' })
  await expect.poll(async () => (await page.request.get('/api/v1/ready')).status(), { timeout: 20_000 }).toBe(200)
  await summary.getByRole('button', { name: 'Reintentar' }).click()
  await expect(metric('Análisis registrados')).toHaveText('2')
  await expect(metric('Bloqueos confirmados')).toHaveText('2')
  expect(violations).toEqual([])
  await writeFile(join(control, 'dashboard-observed.json'), JSON.stringify({
    utc: new Date().toISOString(), metrics: snapshot, filtered: { total: 0, confirmed_blocks: 2 },
    database_stopped: { health: 200, ready: 503 }, database_restarted: { ready: 200, total: 2 },
    csp_violations: violations.length, experiment_view: 'empty',
  }, null, 2) + '\n')
})
