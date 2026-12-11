import { randomUUID } from 'node:crypto'

import { expect, test } from '@playwright/test'

const username = process.env.IDENTITYSHIELD_E2E_USERNAME
const password = process.env.IDENTITYSHIELD_E2E_PASSWORD
const expectFixture = process.env.IDENTITYSHIELD_E2E_EXPECT_FIXTURE === '1'

test('T01/T02/T14/T15 · análisis real desde el navegador', async ({ page }, testInfo) => {
  if (!username || !password || process.env.IDENTITYSHIELD_E2E !== '1') {
    test.skip(true, 'Habilita el laboratorio E2E con una cuenta ficticia y PostgreSQL.')
    return
  }

  const otherOrigins: string[] = []
  await page.route('**/*', async route => {
    const origin = new URL(route.request().url()).origin
    if (origin === 'http://localhost:8080') await route.continue()
    else {
      otherOrigins.push(origin)
      await route.abort()
    }
  })
  await page.goto('/')
  expect(await page.evaluate(() => window.isSecureContext)).toBe(true)
  await page.getByLabel('Usuario').fill(username)
  await page.getByLabel('Contraseña').fill(password)
  await page.getByRole('button', { name: 'Iniciar sesión' }).click()
  await expect(page.getByRole('heading', { name: 'Centro de análisis' })).toBeVisible()

  await page.getByLabel('URL de laboratorio').fill('javascript:<marca>')
  await page.getByRole('button', { name: 'Analizar URL' }).click()
  await expect(page.getByRole('alert')).toContainText('formato válido')

  const host = `nubaluna-login.${randomUUID().slice(0, 10)}.example`
  const redacted = `http://${host}:8081`
  const sample = `http://fixture:privada@${host}:8081/login/privada?q=reservado#oculto`
  await page.getByLabel('URL de laboratorio').fill(sample)
  await page.getByRole('button', { name: 'Analizar URL' }).click()
  await expect(page.getByText('Recomendación de política: bloquear')).toBeVisible()
  await expect(page.getByRole('cell', { name: redacted, exact: true })).toBeVisible()
  await expect(page.getByText('privada', { exact: false })).toHaveCount(0)
  await expect(page.getByRole('link', { name: redacted })).toHaveCount(0)
  await page.screenshot({ path: testInfo.outputPath('T15_analisis_url.png'), fullPage: true })

  await page.reload()
  await expect(page.getByRole('cell', { name: redacted, exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Cerrar sesión' }).click()
  await expect(page.getByRole('heading', { name: 'Acceso administrativo' })).toBeVisible()
  expect(otherOrigins).toEqual([])
})

test('T05 · analiza un mensaje y conserva solo evidencia redactada', async ({ page }, testInfo) => {
  if (!username || !password || process.env.IDENTITYSHIELD_E2E !== '1') {
    test.skip(true, 'Habilita el laboratorio E2E con una cuenta ficticia y PostgreSQL.')
    return
  }
  const otherOrigins: string[] = []
  await page.route('**/*', async route => {
    const origin = new URL(route.request().url()).origin
    if (origin === 'http://localhost:8080') await route.continue()
    else {
      otherOrigins.push(origin)
      await route.abort()
    }
  })
  await page.goto('/')
  await page.getByLabel('Usuario').fill(username)
  await page.getByLabel('Contraseña').fill(password)
  await page.getByRole('button', { name: 'Iniciar sesión' }).click()

  const panel = page.getByRole('region', { name: 'Analizador de mensajes' })
  const input = panel.getByLabel('Mensaje de laboratorio')
  await input.fill('Ingresa tu contraseña urgente. <fixture-tag> ' +
    '[nubaluna.example](https://otro.example/ruta-privada?q=solo-ficticio) https://agenda.example/calendario')
  await panel.getByRole('button', { name: 'Analizar mensaje' }).click()
  await expect(panel.getByRole('heading', { name: 'URLs analizadas (2)' })).toBeVisible()
  await expect(panel.getByText('El dominio visible de un enlace difiere de su destino.')).toBeVisible()
  await expect(panel.getByText('El mensaje solicita credenciales o un código de acceso.')).toBeVisible()
  const modelText = expectFixture ? 'Modelo de prueba entrenado con fixtures' : 'Modelo no disponible'
  await expect(panel.getByText(modelText, { exact: false }).first()).toBeVisible()
  await expect(page.getByRole('cell', { name: 'Mensaje', exact: true })).toBeVisible()
  await expect(page.getByRole('link', { name: /otro\.example|agenda\.example/ })).toHaveCount(0)
  await expect(page.getByText(/solo-ficticio|ruta-privada|<fixture-tag>/)).toHaveCount(0)
  await expect(input).toHaveValue('')
  await page.locator('#mensajes details').first().locator('summary').click()
  await page.screenshot({ path: testInfo.outputPath('T05_mensaje.png'), fullPage: true })
  await page.reload()
  await expect(page.getByRole('cell', { name: 'Mensaje', exact: true })).toBeVisible()
  expect(otherOrigins).toEqual([])
})
