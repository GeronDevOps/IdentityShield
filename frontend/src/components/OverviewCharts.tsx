import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import type { Overview as OverviewData } from '../api/dashboard'

const risks = [
  ['bajo', 'Bajo', '#74ddc4'], ['medio', 'Medio', '#f6cc7d'],
  ['alto', 'Alto', '#ff9caa'], ['indeterminado', 'Indeterminado', '#a9b7d7'],
] as const

const number = new Intl.NumberFormat('es-CO')
const tooltipStyle = { background: '#162436', border: '1px solid #536883', borderRadius: 8 }
const chartText = { fill: '#afbed0', fontSize: 11 }
const dateLabel = (day: string) => day.slice(5).split('-').reverse().join('/')

export default function OverviewCharts({ data }: { data: OverviewData }) {
  const categories = risks.map(([key, label, color]) => ({ label, color, value: data.categories[key] }))
  const hasActivity = data.daily.some(day => day.analyses || day.alerts || day.confirmed_blocks || day.revoked_sessions)
  const dot = data.daily.length === 1 ? { r: 4 } : false
  return (
    <div className="chart-grid">
      <section className="panel chart-panel" aria-labelledby="activity-title">
        <h2 id="activity-title">Actividad por día</h2>
        <p className="metadata">UTC · hasta 30 días del intervalo seleccionado</p>
        {hasActivity ? <>
          <div className="chart-canvas" aria-label="Gráfica temporal de actividad">
            <ResponsiveContainer width="100%" height="100%" minWidth={0} minHeight={0}>
              <LineChart data={data.daily} margin={{ top: 12, right: 15, left: 0, bottom: 4 }}>
                <CartesianGrid stroke="#26384e" vertical={false} />
                <XAxis dataKey="day" tickFormatter={dateLabel} tick={chartText} minTickGap={24} />
                <YAxis width={30} allowDecimals={false} tick={chartText} />
                <Tooltip contentStyle={tooltipStyle} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line dataKey="analyses" name="Análisis" stroke="#76e5cb" strokeWidth={2} dot={dot} isAnimationActive={false} />
                <Line dataKey="alerts" name="Alertas" stroke="#ffc77c" strokeWidth={2} strokeDasharray="4 3" dot={dot} isAnimationActive={false} />
                <Line dataKey="confirmed_blocks" name="Bloqueos confirmados" stroke="#9bb8ff" strokeWidth={2} dot={dot} isAnimationActive={false} />
                <Line dataKey="revoked_sessions" name="Revocaciones" stroke="#f4a1c3" strokeWidth={2} strokeDasharray="2 3" dot={dot} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <details>
            <summary>Ver datos diarios</summary>
            <div className="table-scroll"><table>
              <thead><tr><th>Fecha UTC</th><th>Análisis</th><th>Alertas</th><th>Bloqueos</th><th>Revocaciones</th></tr></thead>
              <tbody>{data.daily.map(day => <tr key={day.day}>
                <td>{day.day}</td><td>{day.analyses}</td><td>{day.alerts}</td><td>{day.confirmed_blocks}</td><td>{day.revoked_sessions}</td>
              </tr>)}</tbody>
            </table></div>
          </details>
        </> : <p className="empty-state">Sin actividad en los días mostrados.</p>}
      </section>
      <section className="panel chart-panel" aria-labelledby="risk-title">
        <h2 id="risk-title">Distribución de riesgo</h2>
        <p className="metadata">Análisis registrados en el intervalo</p>
        {data.total ? <>
          <div className="chart-canvas" aria-label="Gráfica de categorías de riesgo">
            <ResponsiveContainer width="100%" height="100%" minWidth={0} minHeight={0}>
              <BarChart data={categories} margin={{ top: 12, right: 8, left: 0, bottom: 4 }}>
                <CartesianGrid stroke="#26384e" vertical={false} />
                <XAxis dataKey="label" tick={chartText} />
                <YAxis width={24} allowDecimals={false} tick={chartText} />
                <Tooltip cursor={false} contentStyle={tooltipStyle} />
                <Bar dataKey="value" name="Análisis" radius={[4, 4, 0, 0]} isAnimationActive={false}>
                  {categories.map(category => <Cell key={category.label} fill={category.color} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <ul className="risk-totals">{categories.map(category => <li key={category.label}>
            <span>{category.label}</span><strong>{number.format(category.value)}</strong>
          </li>)}</ul>
        </> : <p className="empty-state">Sin análisis que coincidan con los filtros.</p>}
      </section>
    </div>
  )
}

