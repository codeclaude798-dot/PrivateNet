import clsx from 'clsx'
import type { ReactNode } from 'react'

interface CardProps {
  title?: string
  action?: ReactNode
  children: ReactNode
  className?: string
  /** Extra padding override */
  noPadding?: boolean
}

export function Card({ title, action, children, className, noPadding = false }: CardProps) {
  return (
    <div
      className={clsx(
        'rounded-xl border border-primary-700/60 bg-primary-800/40 backdrop-blur-sm shadow-lg',
        className,
      )}
    >
      {(title !== undefined || action !== undefined) && (
        <div className="flex items-center justify-between border-b border-primary-700/50 px-5 py-3">
          {title !== undefined && (
            <h3 className="text-sm font-semibold text-slate-200 tracking-wide">{title}</h3>
          )}
          {action !== undefined && <div className="flex items-center gap-2">{action}</div>}
        </div>
      )}
      <div className={clsx(noPadding ? '' : 'p-5')}>{children}</div>
    </div>
  )
}

export default Card
