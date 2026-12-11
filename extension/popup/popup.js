const byId = id => document.getElementById(id)
const mode = byId('mode')
const token = byId('token')
const result = byId('result')
const buttons = [...document.querySelectorAll('button')]
let state = null

function renderStatus(status) {
  state = status
  mode.textContent = status ? (status.active ? 'Prevención' : 'Observación') : 'Sin verificar'
  byId('rules').textContent = status?.ruleCount ?? '—'
  byId('sync').textContent = {
    verificado: 'Verificada', pendiente: 'Pendiente', degradado: 'Degradada',
  }[status?.sync] ?? 'Sin verificar'
  byId('policy').textContent = status?.policyVersion ?? '—'
}

function renderResult(assessment) {
  const heading = document.createElement('strong')
  heading.textContent = `${assessment.host} · ${assessment.risk_level} · ${assessment.risk_score}/100`
  const scope = document.createElement('p')
  scope.textContent = `Heurística ${assessment.heuristic_version} · alcance host-only.`
  scope.className = 'muted'
  const reasons = document.createElement('ul')
  for (const reason of assessment.reasons) {
    const item = document.createElement('li')
    item.textContent = reason.description
    reasons.append(item)
  }
  result.replaceChildren(heading, scope, reasons)
  result.hidden = false
}

async function send(command) {
  const feedback = byId('feedback')
  feedback.textContent = ''
  buttons.forEach(button => { button.disabled = true })
  if (command.type === 'ANALYZE') result.hidden = true
  try {
    const reply = await chrome.runtime.sendMessage(command)
    renderStatus(reply.status)
    if (reply.result) renderResult(reply.result)
    feedback.textContent = reply.error ?? reply.notice ?? ''
  } catch {
    renderStatus(null)
    feedback.textContent = 'No se pudo consultar la extensión.'
  } finally {
    buttons.forEach(button => { button.disabled = false })
    byId('analyze').disabled = !state?.connected
    byId('sync-button').disabled = !state?.connected
    byId('disconnect').disabled = !state?.connected
    byId('prevent').disabled = !state?.connected
  }
}

byId('connect-form').addEventListener('submit', event => {
  event.preventDefault()
  const credential = token.value.trim()
  token.value = ''
  void send({ type: 'CONNECT', token: credential })
})
byId('observe').addEventListener('click', () => { void send({ type: 'OBSERVE' }) })
byId('prevent').addEventListener('click', () => { void send({ type: 'PREVENT' }) })
byId('sync-button').addEventListener('click', () => { void send({ type: 'SYNC' }) })
byId('disconnect').addEventListener('click', () => { void send({ type: 'DISCONNECT' }) })
byId('analyze').addEventListener('click', () => { void send({ type: 'ANALYZE', host: byId('host').value }) })
void send({ type: 'STATUS' })
