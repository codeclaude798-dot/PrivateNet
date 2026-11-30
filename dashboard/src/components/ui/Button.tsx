import clsx from 'clsx'
import type { ButtonHTMLAttributes, ReactNode } from 'react'
import type { ButtonVariant } from '../../types'
import { LoadingSpinner } from './LoadingSpinner'

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant
  size?: 'sm' | 'md' | 'lg' | string
  loading?: boolean
  icon?: ReactNode
  children: ReactNode
}

const variantClasses: Record<ButtonVariant, string> = {
  primary:
    'bg-accent-600 hover:bg-accent-500 text-white shadow-sm shadow-accent-900/40 focus-visible:ring-accent-500',
  secondary:
    'bg-primary-700 hover:bg-primary-600 text-slate-200 ring-1 ring-primary-600 focus-visible:ring-primary-400',
  danger:
    'bg-red-600 hover:bg-red-500 text-white shadow-sm shadow-red-900/40 focus-visible:ring-red-500',
  ghost:
    'bg-transparent hover:bg-primary-700/60 text-slate-300 hover:text-slate-100 focus-visible:ring-primary-400',
}

export function Button({
  variant = 'primary',
  loading = false,
  icon,
  children,
  className,
  disabled,
  ...rest
}: ButtonProps) {
  const isDisabled = disabled === true || loading

  return (
    <button
      {...rest}
      disabled={isDisabled}
      className={clsx(
        'inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition-colors duration-150',
        'focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-offset-primary-900',
        variantClasses[variant],
        isDisabled && 'cursor-not-allowed opacity-50',
        className,
      )}
    >
      {loading ? <LoadingSpinner size="xs" /> : icon}
      {children}
    </button>
  )
}

export default Button
