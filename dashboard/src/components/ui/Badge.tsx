import clsx from 'clsx'
import type { BadgeVariant } from '../../types'

interface BadgeProps {
  variant?: BadgeVariant
  children: React.ReactNode
  className?: string
}

const variantClasses: Record<BadgeVariant, string> = {
  connected:    'bg-green-500/15 text-green-400 ring-1 ring-green-500/30',
  disconnected: 'bg-slate-500/15 text-slate-400 ring-1 ring-slate-500/30',
  warning:      'bg-yellow-500/15 text-yellow-400 ring-1 ring-yellow-500/30',
  info:         'bg-cyan-500/15 text-cyan-400 ring-1 ring-cyan-500/30',
  default:      'bg-primary-700/50 text-slate-300 ring-1 ring-primary-600/50',
}

export function Badge({ variant = 'default', children, className }: BadgeProps) {
  return (
    <span
      className={clsx(
        'inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium',
        variantClasses[variant],
        className,
      )}
    >
      {children}
    </span>
  )
}

export default Badge
