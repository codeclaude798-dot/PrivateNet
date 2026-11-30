import clsx from 'clsx'

type IndicatorStatus = 'connected' | 'warning' | 'error' | 'idle'

interface StatusIndicatorProps {
  status: IndicatorStatus
  label?: string
  className?: string
  pulse?: boolean
}

const colorMap: Record<IndicatorStatus, string> = {
  connected: 'bg-green-500',
  warning:   'bg-yellow-400',
  error:     'bg-red-500',
  idle:      'bg-slate-500',
}

const ringMap: Record<IndicatorStatus, string> = {
  connected: 'ring-green-500/30',
  warning:   'ring-yellow-400/30',
  error:     'ring-red-500/30',
  idle:      'ring-slate-500/30',
}

export function StatusIndicator({
  status,
  label,
  className,
  pulse = true,
}: StatusIndicatorProps) {
  return (
    <span className={clsx('inline-flex items-center gap-2', className)}>
      <span className="relative flex h-2.5 w-2.5">
        {pulse && status !== 'idle' && (
          <span
            className={clsx(
              'absolute inline-flex h-full w-full animate-ping rounded-full opacity-60',
              colorMap[status],
            )}
          />
        )}
        <span
          className={clsx(
            'relative inline-flex h-2.5 w-2.5 rounded-full ring-2',
            colorMap[status],
            ringMap[status],
          )}
        />
      </span>
      {label !== undefined && (
        <span className="text-xs font-medium text-slate-300">{label}</span>
      )}
    </span>
  )
}

export default StatusIndicator
