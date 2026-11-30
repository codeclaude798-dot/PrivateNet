import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  type TooltipProps,
} from 'recharts'
import { format, parseISO } from 'date-fns'
import type { TrafficHistoryPoint } from '../../types'

interface TrafficChartProps {
  data: TrafficHistoryPoint[]
  height?: number
}

function formatBytes(bytes: number): string {
  if (bytes >= 1_073_741_824) return `${(bytes / 1_073_741_824).toFixed(1)} GB`
  if (bytes >= 1_048_576) return `${(bytes / 1_048_576).toFixed(1)} MB`
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${bytes} B`
}

function CustomTooltip({ active, payload, label }: TooltipProps<number, string>) {
  if (!active || !payload?.length) return null

  let formattedTime = label as string
  try {
    formattedTime = format(parseISO(label as string), 'HH:mm:ss')
  } catch {
    // keep raw
  }

  return (
    <div className="rounded-lg border border-primary-700/60 bg-primary-900 p-3 text-xs shadow-xl">
      <p className="mb-2 font-semibold text-slate-300">{formattedTime}</p>
      {payload.map((entry) => (
        <div key={entry.name} className="flex items-center gap-2">
          <span className="h-2 w-2 rounded-full" style={{ backgroundColor: entry.color }} />
          <span className="text-slate-400">{entry.name}:</span>
          <span className="font-medium text-slate-200">
            {formatBytes(entry.value as number)}
          </span>
        </div>
      ))}
    </div>
  )
}

export function TrafficChart({ data, height = 220 }: TrafficChartProps) {
  const formatted = data.map((p) => ({
    ...p,
    time: p.timestamp,
    upload: p.bytes_sent,
    download: p.bytes_received,
  }))

  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={formatted} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
        <defs>
          <linearGradient id="uploadGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%" stopColor="#06b6d4" stopOpacity={0.3} />
            <stop offset="95%" stopColor="#06b6d4" stopOpacity={0} />
          </linearGradient>
          <linearGradient id="downloadGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%" stopColor="#818cf8" stopOpacity={0.3} />
            <stop offset="95%" stopColor="#818cf8" stopOpacity={0} />
          </linearGradient>
        </defs>

        <CartesianGrid strokeDasharray="3 3" stroke="#334155" strokeOpacity={0.4} />

        <XAxis
          dataKey="time"
          tick={{ fill: '#94a3b8', fontSize: 10 }}
          tickLine={false}
          axisLine={false}
          tickFormatter={(v: string) => {
            try { return format(parseISO(v), 'HH:mm') } catch { return v }
          }}
          interval="preserveStartEnd"
        />

        <YAxis
          tick={{ fill: '#94a3b8', fontSize: 10 }}
          tickLine={false}
          axisLine={false}
          tickFormatter={(v: number) => formatBytes(v)}
          width={60}
        />

        <Tooltip content={<CustomTooltip />} />

        <Legend
          wrapperStyle={{ fontSize: 11, color: '#94a3b8', paddingTop: 8 }}
        />

        <Area
          type="monotone"
          dataKey="upload"
          name="Upload"
          stroke="#06b6d4"
          strokeWidth={2}
          fill="url(#uploadGrad)"
          dot={false}
          isAnimationActive={false}
        />
        <Area
          type="monotone"
          dataKey="download"
          name="Download"
          stroke="#818cf8"
          strokeWidth={2}
          fill="url(#downloadGrad)"
          dot={false}
          isAnimationActive={false}
        />
      </AreaChart>
    </ResponsiveContainer>
  )
}

export default TrafficChart
