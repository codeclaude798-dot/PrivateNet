import clsx from 'clsx'
import type { SpinnerSize } from '../../types'

interface LoadingSpinnerProps {
  size?: SpinnerSize
  className?: string
}

const sizeClasses: Record<SpinnerSize, string> = {
  xs: 'h-3 w-3 border-[2px]',
  sm: 'h-4 w-4 border-2',
  md: 'h-6 w-6 border-2',
  lg: 'h-10 w-10 border-[3px]',
}

export function LoadingSpinner({ size = 'md', className }: LoadingSpinnerProps) {
  return (
    <span
      role="status"
      aria-label="Loading"
      className={clsx(
        'inline-block rounded-full border-current border-b-transparent animate-spin',
        sizeClasses[size],
        className,
      )}
    />
  )
}

export default LoadingSpinner
