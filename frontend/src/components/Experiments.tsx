import { useState } from 'react'

import { formatUtc, queryPath, type Experiment, type ExperimentResults, type Page } from '../api/dashboard'
import { DataState, ExportButtons, Pagination, pageSize, useDashboardData } from './DashboardData'

const datasets: Record<string, string> = { fixture: 'Fixture sintética', lab: 'Laboratorio', holdout: 'Evaluación independiente' }
const outcomes = { pass: 'Aprobado', fail: 'Fallido', indeterminate: 'Indeterminado' }

function RunResults({ id, csrf, onExpired }: { id: string; csrf: string; onExpired: () => void }) {
  const [offset, setOffset] = useState(0)
  const results = useDashboardData<ExperimentResults>(queryPath(`/experiments/${id}/results`, { offset, limit: pageSize }), onExpired)
  const data = results.data
  return <section className="panel dashboard-section" aria-labelledby="run-results-title">
    <div className="panel-heading">
      <h2 id="run-results-title">Resultados de la corrida</h2>
      {data && <ExportButtons path={`/experiments/${id}/export`} body={{}} csrf={csrf} onExpired={onExpired} />}
    </div>
    <DataState {...results} onRetry={results.reload}>
      {data && <>
        <p>{data.run.experiment} · {data.run.scenario} · {datasets[data.run.dataset_kind]}</p>
        <details className="run-details"><summary>Configuración y procedencia</summary>
          <dl className="detail-list">
            <div><dt>Protocolo</dt><dd>{data.run.protocol_version}</dd></div>
            <div><dt>Fin UTC</dt><dd>{formatUtc(data.run.finished_at)}</dd></div>
            <div><dt>Hash del conjunto</dt><dd><code>{data.run.dataset_hash}</code></dd></div>
            <div><dt>Hash de la configuración</dt><dd><code>{data.run.configuration_hash}</code></dd></div>
            <div><dt>Hash del manifiesto</dt><dd><code>{data.run.manifest_hash}</code></dd></div>
            {Object.entries(data.run.versions).map(([key, version]) => <div key={key}><dt>{key}</dt><dd>{version}</dd></div>)}
          </dl>
        </details>
        {data.items.length ? <div className="table-scroll"><table className="event-table">
          <thead><tr><th>Caso</th><th>Esperado</th><th>Observado</th><th>Resultado</th><th>Evidencia</th></tr></thead>
          <tbody>{data.items.map(item => <tr key={item.case_id}>
            <td><code>{item.case_id}</code></td><td>{item.expected}</td><td>{item.actual}</td>
            <td>{outcomes[item.outcome]}</td><td><code>{item.evidence_ref ?? '—'}</code></td>
          </tr>)}</tbody>
        </table></div> : <p className="empty-state">La corrida no tiene casos registrados.</p>}
        <Pagination offset={offset} next={data.next_offset} onPage={setOffset} />
      </>}
    </DataState>
  </section>
}

export function Experiments({ csrf, onExpired }: { csrf: string; onExpired: () => void }) {
  const [offset, setOffset] = useState(0)
  const [experiment, setExperiment] = useState('')
  const [selected, select] = useState<string | null>(null)
  const runs = useDashboardData<Page<Experiment>>(queryPath('/experiments', {
    offset, limit: pageSize, ...(experiment ? { experiment } : {}),
  }), onExpired)
  return <>
    <header className="dashboard-heading"><div><h1>Experimentos</h1>
      <p className="muted">Corridas registradas por el operador del laboratorio</p></div></header>
    <section className="panel dashboard-section" aria-labelledby="experiments-title">
      <div className="panel-heading"><h2 id="experiments-title">Corridas registradas</h2>
        <div className="toolbar">
          <label className="inline-label">Experimento<select value={experiment} onChange={event => {
            setExperiment(event.target.value); setOffset(0); select(null)
          }}><option value="">Todos</option><option>E1</option><option>E2</option><option>E3</option></select></label>
          <button onClick={runs.reload}>Actualizar</button>
        </div>
      </div>
      <DataState {...runs} available={!!runs.data} onRetry={runs.reload}>
        {runs.data?.items.length ? <div className="table-scroll"><table className="event-table">
          <thead><tr><th>Escenario</th><th>Origen</th><th>Inicio UTC</th><th>Estado</th><th>Casos</th></tr></thead>
          <tbody>{runs.data.items.map(run => <tr key={run.id} className={run.id === selected ? 'selected-row' : undefined}>
            <td><button className="text-button" aria-expanded={run.id === selected}
              onClick={() => select(run.id === selected ? null : run.id)}>{run.experiment} · {run.scenario}</button></td>
            <td>{datasets[run.dataset_kind]}</td><td>{formatUtc(run.started_at)}</td>
            <td>{run.status === 'completed' ? 'Completada' : 'Fallida'}</td><td>{run.cases}</td>
          </tr>)}</tbody>
        </table></div> : runs.data && <p className="empty-state">No hay corridas registradas para este filtro.</p>}
        {runs.data && <Pagination offset={offset} next={runs.data.next_offset} onPage={position => { setOffset(position); select(null) }} />}
      </DataState>
    </section>
    {selected && <RunResults key={selected} id={selected} csrf={csrf} onExpired={onExpired} />}
  </>
}
