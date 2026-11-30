import clsx from 'clsx'
import type { ReactNode } from 'react'
import { TrendingUp, TrendingDown } from 'lucide-react'
import {
  ResponsiveContainer,
  AreaChart,
  Area,
} from 'recharts'

interface SparkPoint {
  value: number
}

interface MetricCardProps {
  icon: ReactNode
  label?: string
  title?: string
  value: string | number
  unit?: string
  trend?: 'up' | 'down' | 'neutral' | null
  trendLabel?: string
  change?: string
  sparkline?: SparkPoint[]
  className?: string
  accentColor?: string
}

export function MetricCard({
  icon,
  label,
  title,
  value,
  unit,
  trend,
  trendLabel,
  change,
  sparkline,
  className,
  accentColor = '#06b6d4',
}: MetricCardProps) {
  const displayLabel = label ?? title ?? ''
  const displayTrendLabel = trendLabel ?? change
  return (
    <div
      className={clsx(
        'relative overflow-hidden rounded-xl border border-primary-700/60 bg-primary-800/40 backdrop-blur-sm p-5 shadow-lg',
        className,
      )}
    >
      {/* Background glow */}
      <div
        className="pointer-events-none absolute -right-4 -top-4 h-24 w-24 rounded-full opacity-10 blur-xl"
        style={{ backgroundColor: accentColor }}
      />

      <div className="flex items-start justify-between">
        <div className="flex flex-col gap-1">
          <span className="text-xs font-medium uppercase tracking-widest text-slate-400">
            {displayLabel}
          </span>
          <div className="flex items-baseline gap-1">
            <span className="text-2xl font-bold text-slate-100">{value}</span>
            {unit !== undefined && (
              <span className="text-sm text-slate-400">{unit}</span>
            )}
          </div>

          {/* Trend */}
          {trend !== null && trend !== undefined && (
            <div
              className={clsx(
                'inline-flex items-center gap-1 text-xs font-medium',
                trend === 'up' ? 'text-green-400' : trend === 'down' ? 'text-red-400' : 'text-slate-400',
              )}
            >
              {trend === 'up' ? (
                <TrendingUp className="h-3 w-3" />
              ) : trend === 'down' ? (
                <TrendingDown className="h-3 w-3" />
              ) : null}
              {displayTrendLabel}
            </div>
          )}
        </div>

        {/* Icon */}
        <div
          className="flex h-10 w-10 items-center justify-center rounded-lg"
          style={{ backgroundColor: `${accentColor}20` }}
        >
          <span style={{ color: accentColor }}>{icon}</span>
        </div>
      </div>

      {/* Sparkline */}
      {sparkline !== undefined && sparkline.length > 1 && (
        <div className="mt-4 h-10 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={sparkline} margin={{ top: 0, right: 0, left: 0, bottom: 0 }}>
              <defs>
                <linearGradient id={`spark-${label}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={accentColor} stopOpacity={0.3} />
                  <stop offset="95%" stopColor={accentColor} stopOpacity={0} />
                </linearGradient>
              </defs>
              <Area
                type="monotone"
                dataKey="value"
                stroke={accentColor}
                strokeWidth={1.5}
                fill={`url(#spark-${label})`}
                dot={false}
                isAnimationActive={false}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  )
}

export default MetricCard
