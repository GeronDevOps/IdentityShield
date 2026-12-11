import type { Analysis, AnalysisPage, ModelAssessment, Reason } from '../api/client'

const timestamp = new Intl.DateTimeFormat('es-CO', { dateStyle: 'medium', timeStyle: 'medium', timeZone: 'UTC' })
const decimal = new Intl.NumberFormat('es-CO', { maximumFractionDigits: 3 })

export function RiskBadge({ level }: { level: Analysis['risk_level'] }) {
  return <span className={`risk ${level}`}>{level}</span>
}

function ReasonList({ reasons }: { reasons: Reason[] }) {
  if (!reasons.length) return <p className="muted">La política no detectó señales en esta entrada.</p>
  return (
    <ul className="reasons">
      {reasons.map(reason => (
        <li key={reason.code}><span>{reason.description}</span>{reason.points > 0 && <strong>+{reason.points}</strong>}</li>
      ))}
    </ul>
  )
}

const modelStatus: Record<ModelAssessment['ml_status'], string> = {
  no_evaluado: 'Modelo no evaluado en este registro.',
  no_disponible: 'Modelo no disponible. Se aplicó la heurística.',
  rechazado: 'El modelo no pudo utilizarse. Se aplicó la heurística.',
  abstencion: 'El modelo se abstuvo de clasificar esta entrada.',
  evaluado: 'Predicción del modelo',
}

const scoreType = { logit: 'logit', margen_svm: 'margen SVM', margen_bosque: 'margen del bosque' }

function ModelDetails({ assessment }: { assessment: ModelAssessment }) {
  return (
    <p className="metadata">
      {modelStatus[assessment.ml_status]}
      {assessment.ml_label && <>: {assessment.ml_label === 'phishing' ? 'phishing' : 'legítimo'}.</>}
      {assessment.model_version && <> {assessment.model_version}.</>}
      {assessment.ml_score_type !== null && assessment.ml_score !== null && (
        <> {scoreType[assessment.ml_score_type]} {decimal.format(assessment.ml_score)}.</>
      )}
      {assessment.model_dataset === 'fixture' && <> Modelo de prueba entrenado con fixtures.</>}
      {assessment.ml_disagreement === true && <> La clasificación difiere de la heurística.</>}
    </p>
  )
}

export function ResultDetails({ result }: { result: Analysis }) {
  return (
    <div className="result" aria-live="polite">
      <div className="flex flex-wrap items-center gap-3">
        <RiskBadge level={result.risk_level} />
        <strong>{result.risk_score === null ? 'N/D' : `${result.risk_score}/100`}</strong>
        <span>Recomendación de política: {result.recommended_action}</span>
      </div>
      {result.redacted_input && <code className="origin">{result.redacted_input}</code>}
      <ReasonList reasons={result.reasons} />
      <ModelDetails assessment={result} />
      {result.message_details && (
        <div className="embedded-urls">
          <h3>URLs analizadas ({result.message_details.urls.length})</h3>
          {result.message_details.links_limited && <p className="metadata">Se alcanzó el límite de 20 candidatos.</p>}
          {result.message_details.invalid_links > 0 && <p className="metadata">Candidatos con formato inválido: {result.message_details.invalid_links}.</p>}
          {result.message_details.urls.map((url, index) => (
            <details key={`${index}-${url.redacted_input}`}>
              <summary><code>{url.redacted_input}</code> <RiskBadge level={url.risk_level} /> {url.risk_score}/100</summary>
              <ReasonList reasons={url.reasons} />
              <ModelDetails assessment={url} />
            </details>
          ))}
        </div>
      )}
      <p className="metadata">
        Heurística {result.heuristic_version} · Política {result.policy_version}{result.fusion_version && ` · Fusión ${result.fusion_version}`} · {decimal.format(result.latency_ms)} ms · Origen {result.source}
      </p>
    </div>
  )
}

function HistoryDetail({ item }: { item: Analysis }) {
  const [open, setOpen] = useState(false)
  return <details className="history-detail" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>Resultado</summary>
    {open && <><ResultDetails result={item} /><p className="metadata">Evidencia registrada · {item.dataset_kind}</p></>}
  </details>
}

export function History({ page, offset, pending, onPage }: {
  page: AnalysisPage | null
  offset: number
  pending: boolean
  onPage: (offset: number) => void
}) {
  if (!page) return <p className="muted">{pending ? 'Cargando historial…' : 'Historial sin cargar.'}</p>
  if (!page.items.length && offset === 0) return <p className="empty-state">No hay análisis que coincidan con los filtros.</p>

  return (
    <>
      <div className="table-scroll" tabIndex={0} role="region" aria-label="Resultados de análisis">
        <table>
          <thead><tr><th scope="col">Entrada</th><th scope="col">Riesgo</th><th scope="col">Puntaje</th><th scope="col">Fecha UTC</th><th scope="col">Detalle</th></tr></thead>
          <tbody>
            {page.items.map(item => (
              <tr key={item.id}>
                <td>{item.kind === 'message' ? 'Mensaje' : <code>{item.redacted_input}</code>}</td>
                <td><RiskBadge level={item.risk_level} /></td>
                <td>{item.risk_score === null ? 'N/D' : `${item.risk_score}/100`}</td>
                <td><time dateTime={item.timestamp}>{timestamp.format(new Date(item.timestamp))}</time></td>
                <td><HistoryDetail item={item} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {(offset > 0 || page.next_offset !== null) && (
        <div className="pagination">
          <button disabled={pending || offset === 0} onClick={() => onPage(Math.max(0, offset - 20))}>Anterior</button>
          <button disabled={pending || page.next_offset === null} onClick={() => {
            if (page.next_offset !== null) onPage(page.next_offset)
          }}>Siguiente</button>
        </div>
      )}
    </>
  )
}
import { useState } from 'react'

