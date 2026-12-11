import { writeFile } from 'node:fs/promises'

import { expect, test, type Page } from '@playwright/test'

const origin = 'http://localhost:8080'
const headers = { Origin: origin }
const prefix = '/api/v1/auth/passkeys/login'

interface Assertion {
  flow_id: string
  credential: {
    id: string; rawId: string; type: string
    response: { clientDataJSON: string; authenticatorData: string; signature: string; userHandle?: string }
  }
}

async function begin(page: Page, username: string) {
  const response = await page.request.post(`${prefix}/options`, { headers, data: { username } })
  expect(response.status()).toBe(200)
  return await response.json() as { flow_id: string; publicKey: PublicKeyCredentialRequestOptionsJSON }
}

async function assertion(page: Page, username: string): Promise<Assertion> {
  const flow = await begin(page, username)
  const credential = await page.evaluate(async options => {
    const value = await navigator.credentials.get({ publicKey: PublicKeyCredential.parseRequestOptionsFromJSON(options) })
    if (!(value instanceof PublicKeyCredential)) throw new Error('El autenticador virtual no devolvió una credencial.')
    const { id, rawId, type, response } = value.toJSON()
    if (!('signature' in response)) throw new Error('La respuesta no es una aserción.')
    return { id, rawId, type, response: { clientDataJSON: response.clientDataJSON, authenticatorData: response.authenticatorData,
      signature: response.signature, userHandle: response.userHandle } }
  }, flow.publicKey)
  return { flow_id: flow.flow_id, credential }
}

test('T10–T14 · portal A/B, passkey virtual y verificación negativa', async ({ page, context, browser }, info) => {
  const password = process.env.IDENTITYSHIELD_IAM_FIXTURE_PASSWORD
  const bootstrap = process.env.IDENTITYSHIELD_IAM_FIXTURE_BOOTSTRAP
  if (!password || !bootstrap || process.env.IDENTITYSHIELD_IAM_E2E !== '1') {
    test.skip(true, 'Ejecuta el verificador nativo de IAM con una base de prueba nueva.')
    return
  }
  test.setTimeout(90000)
  const observations: object[] = []
  const record = (testId: string, scenario: string, status: string | number) => observations.push({ testId, scenario, status })
  const report = { utc: new Date().toISOString(), chromium: browser.version(), authenticator: 'CTAP2 virtual', observations }

  const cdp = await context.newCDPSession(page)
  await cdp.send('WebAuthn.enable')
  await cdp.send('WebAuthn.addVirtualAuthenticator', { options: {
    protocol: 'ctap2', transport: 'internal', hasResidentKey: true, hasUserVerification: true,
    automaticPresenceSimulation: true, isUserVerified: true,
  } })

  try {
    await page.goto('/portal')
    expect(await page.evaluate(() => window.isSecureContext)).toBe(true)
    await page.getByRole('button', { name: 'Contraseña de laboratorio', exact: true }).click()
    await page.getByLabel('Usuario').fill('cuenta_a')
    await page.getByLabel('Contraseña', { exact: true }).fill(password)
    await page.getByRole('button', { name: 'Entrar con contraseña' }).click()
    await expect(page.getByRole('heading', { name: 'Perfil de empleado' })).toBeVisible()
    record('T10', 'A con contraseña ficticia preconocida', 200)
    await page.getByRole('button', { name: 'Cerrar sesión' }).click()
    await page.getByRole('button', { name: 'Contraseña de laboratorio', exact: true }).click()
    await page.getByLabel('Usuario').fill('cuenta_b')
    await page.getByLabel('Contraseña', { exact: true }).fill(password)
    const denied = page.waitForResponse(item => item.url().endsWith('/portal/auth/login') && item.request().method() === 'POST')
    await page.getByRole('button', { name: 'Entrar con contraseña' }).click()
    const passwordRejection = await denied
    expect(passwordRejection.status()).toBe(401)
    await expect(page.getByRole('alert')).toContainText('credenciales inválidas')
    record('T10', 'B con la misma contraseña ficticia', passwordRejection.status())

    await page.getByRole('button', { name: 'Registrar passkey', exact: true }).click()
    await page.getByLabel('Usuario').fill('cuenta_b')
    await page.getByLabel('Código de enrolamiento').fill(bootstrap)
    await page.getByRole('button', { name: 'Crear passkey' }).click()
    await expect(page.getByRole('status')).toContainText('Passkey registrada', { timeout: 12000 })
    record('T11', 'Registro desde navigator.credentials.create', 204)
    await page.getByLabel('Usuario').fill('cuenta_b')
    await page.getByRole('button', { name: 'Entrar con passkey' }).click()
    await expect(page.getByText('Acceso exclusivo con passkey')).toBeVisible({ timeout: 12000 })
    await expect(page.getByRole('heading', { name: 'Resumen del turno de demostración' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Revocar esta sesión' })).toBeVisible()
    await page.screenshot({ path: info.outputPath('T11_B_portal.png') })
    record('T11', 'Autenticación desde navigator.credentials.get', 200)
    expect((await page.request.get('/api/v1/auth/me')).status()).toBe(401)
    record('T14', 'La sesión del portal carece de acceso administrativo', 401)

    async function reject(packet: Assertion, scenario: string) {
      const response = await page.request.post(`${prefix}/verify`, { headers, data: packet })
      expect(response.status(), scenario).toBe(401)
      record('T12', scenario, response.status())
    }

    const wrongChallenge = await assertion(page, 'cuenta_b')
    wrongChallenge.flow_id = (await begin(page, 'cuenta_b')).flow_id
    await reject(wrongChallenge, 'Reto de otra ceremonia')
    const wrongOrigin = await assertion(page, 'cuenta_b')
    const data = JSON.parse(Buffer.from(wrongOrigin.credential.response.clientDataJSON, 'base64url').toString('utf8'))
    data.origin = 'http://127.0.0.1:8081'
    wrongOrigin.credential.response.clientDataJSON = Buffer.from(JSON.stringify(data)).toString('base64url')
    await reject(wrongOrigin, 'Paquete local con un origen distinto en clientDataJSON')
    const wrongSignature = await assertion(page, 'cuenta_b')
    wrongSignature.credential.response.signature = 'AA'
    await reject(wrongSignature, 'Firma inválida de una fixture local')
    await reject(await assertion(page, 'cuenta_control'), 'Credencial B presentada para otra cuenta passkey-only')

    const once = await assertion(page, 'cuenta_b')
    const submit = () => page.request.post(`${prefix}/verify`, { headers, data: once })
    const results = await Promise.all([submit(), submit()])
    expect(results.map(response => response.status()).sort()).toEqual([200, 401])
    record('T12', 'Dos verificaciones concurrentes del mismo reto', '200 y 401')

    const otherOrigin = await context.newPage()
    try {
      await otherOrigin.goto('http://127.0.0.1:8081/legitimo')
      const flow = await begin(page, 'cuenta_b')
      const browserResult = await otherOrigin.evaluate(async options => {
        try {
          await navigator.credentials.get({ publicKey: PublicKeyCredential.parseRequestOptionsFromJSON(options),
            signal: AbortSignal.timeout(3000) })
          return 'accepted'
        } catch (failure) {
          return failure instanceof DOMException ? failure.name : 'unexpected'
        }
      }, flow.publicKey)
      expect(browserResult).toBe('SecurityError')
      record('T12', 'Navegador en 127.0.0.1:8081 bloquea el RP localhost', browserResult)
    } finally {
      await otherOrigin.close()
    }

    await page.reload()
    await expect(page.getByRole('heading', { name: 'Sesiones activas' })).toBeVisible()
    await page.getByRole('button', { name: 'Revocar esta sesión' }).click()
    await expect(page.getByRole('heading', { name: 'Acceso de empleados' })).toBeVisible()
    expect((await page.request.get('/api/v1/portal/workspace')).status()).toBe(401)
    record('T13', 'Sesión B revocada desde la interfaz', 401)
  } finally {
    await writeFile(info.outputPath('T10-T14-iam.json'), JSON.stringify(report, null, 2) + '\n')
    await cdp.detach()
  }
})
