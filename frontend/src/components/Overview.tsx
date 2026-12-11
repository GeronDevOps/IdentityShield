import { lazy, Suspense } from 'react'

import { filterValues, queryPath, type Filters, type Overview as OverviewData } from '../api/dashboard'
import { DataState, ExportButtons, FilterBar, useDashboardData } from './DashboardData'

const metrics = [
  ['total', 'Análisis registrados'],
  ['high_risk', 'Riesgo alto'],
  ['alerts', 'Alertas'],
  ['confirmed_blocks', 'Bloqueos confirmados'],
  ['revoked_sessions', 'Sesiones revocadas'],
] as const

const number = new Intl.NumberFormat('es-CO')
const OverviewCharts = lazy(() => import('./OverviewCharts'))

export function Overview({ filters, onApply, csrf, onExpired, refresh, revision }: {
  filters: Filters; onApply: (filters: Filters) => void; csrf: string; onExpired: () => void;
  refresh: () => void; revision: number
}) {
  return <section id="resumen" className="overview" aria-labelledby="overview-title">
    <header className="dashboard-heading">
      <div><h1 id="overview-title">Centro de análisis</h1><p className="muted">Actividad de seguridad del laboratorio</p></div>
      <button onClick={refresh}>Actualizar resumen</button>
    </header>
    <FilterBar value={filters} onApply={onApply} />
    <OverviewContent key={revision} filters={filters} csrf={csrf} onExpired={onExpired} />
  </section>
}

function OverviewContent({ filters, csrf, onExpired }: { filters: Filters; csrf: string; onExpired: () => void }) {
  const values = filterValues(filters)
  const overview = useDashboardData<OverviewData>(queryPath('/dashboard/overview', values), onExpired, true)
  return <>
    <dl className="metrics" aria-label="Métricas del laboratorio">
      {metrics.map(([key, label]) => <div key={key} className={`panel metric metric-${key}`}>
        <dt>{label}</dt><dd>{overview.data ? number.format(overview.data[key]) : '—'}</dd>
      </div>)}
    </dl>
    <DataState {...overview} available={!!overview.data} onRetry={overview.reload}>
      {overview.data && <>
        <Suspense fallback={<p className="muted" role="status">Cargando gráficas…</p>}>
          <OverviewCharts data={overview.data} />
        </Suspense>
        <div className="dashboard-export">
          <ExportButtons path="/dashboard/metrics/export" body={values} csrf={csrf} onExpired={onExpired} />
        </div>
      </>}
    </DataState>
  </>
}
