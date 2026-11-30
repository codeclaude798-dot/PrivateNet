import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  type TooltipProps,
} from 'recharts'
import { format, parseISO } from 'date-fns'
import type { MetricHistory } from '../../types'

interface MetricsChartProps {
  series: MetricHistory[]
  height?: number
}

const COLORS = ['#06b6d4', '#a78bfa', '#34d399', '#fb923c', '#f472b6']

function CustomTooltip({ active, payload, label }: TooltipProps<number, string>) {
  if (!active || !payload?.length) return null
  let time = label as string
  try { time = format(parseISO(label as string), 'HH:mm:ss') } catch { /* keep */ }

  return (
    <div className="rounded-lg border border-primary-700/60 bg-primary-900 p-3 text-xs shadow-xl">
      <p className="mb-2 font-semibold text-slate-300">{time}</p>
      {payload.map((entry) => (
        <div key={entry.name} className="flex items-center gap-2">
          <span className="h-2 w-2 rounded-full" style={{ backgroundColor: entry.color }} />
          <span className="text-slate-400">{entry.name}:</span>
          <span className="font-medium text-slate-200">
            {(entry.value as number).toFixed(1)}%
          </span>
        </div>
      ))}
    </div>
  )
}

export function MetricsChart({ series, height = 220 }: MetricsChartProps) {
  // Merge all series onto a common time axis
  const timeMap = new Map<string, Record<string, number>>()

  series.forEach((s) => {
    s.points.forEach((pt) => {
      const existing = timeMap.get(pt.timestamp) ?? {}
      existing[s.metric] = pt.value
      timeMap.set(pt.timestamp, existing)
    })
  })

  const data = Array.from(timeMap.entries())
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([timestamp, values]) => ({ timestamp, ...values }))

  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#334155" strokeOpacity={0.4} />

        <XAxis
          dataKey="timestamp"
          tick={{ fill: '#94a3b8', fontSize: 10 }}
          tickLine={false}
          axisLine={false}
          tickFormatter={(v: string) => {
            try { return format(parseISO(v), 'HH:mm') } catch { return v }
          }}
          interval="preserveStartEnd"
        />

        <YAxis
          domain={[0, 100]}
          tick={{ fill: '#94a3b8', fontSize: 10 }}
          tickLine={false}
          axisLine={false}
          tickFormatter={(v: number) => `${v}%`}
          width={40}
        />

        <Tooltip content={<CustomTooltip />} />
        <Legend wrapperStyle={{ fontSize: 11, color: '#94a3b8', paddingTop: 8 }} />

        {series.map((s, i) => (
          <Line
            key={s.metric}
            type="monotone"
            dataKey={s.metric}
            name={s.metric.toUpperCase()}
            stroke={COLORS[i % COLORS.length]}
            strokeWidth={2}
            dot={false}
            isAnimationActive={false}
          />
        ))}
      </LineChart>
    </ResponsiveContainer>
  )
}

export default MetricsChart
