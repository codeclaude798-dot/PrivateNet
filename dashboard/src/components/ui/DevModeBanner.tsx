import { AlertTriangle } from 'lucide-react'

interface DevModeBannerProps {
  className?: string
}

export function DevModeBanner({ className }: DevModeBannerProps) {
  return (
    <div
      role="alert"
      className={`flex items-center gap-3 rounded-xl border border-yellow-500/40 bg-yellow-500/10 px-4 py-3 text-yellow-300 ${className ?? ''}`}
    >
      <AlertTriangle className="h-5 w-5 shrink-0 text-yellow-400" aria-hidden="true" />
      <p className="text-sm font-medium">
        <span className="font-bold">⚠ DEVELOPMENT MODE</span>
        {' — '}
        Displaying mock / simulated data. This is{' '}
        <span className="underline underline-offset-2">not</span> a real VPN connection.
      </p>
    </div>
  )
}

export default DevModeBanner
