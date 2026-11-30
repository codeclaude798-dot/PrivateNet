import { useCallback } from 'react'
import {
  Wifi,
  Upload,
  Download,
  Clock,
  Activity,
  Users,
} from 'lucide-react'
import { formatDistanceToNow } from 'date-fns'
import { useVpnStatus } from '../hooks/useVpnStatus'
import { useSystemMetrics } from '../hooks/useSystemMetrics'
import { useApi } from '../hooks/useApi'
import { api } from '../services/api'
import type { TrafficHistoryPoint } from '../types'
import { DevModeBanner } from '../components/ui/DevModeBanner'
import { MetricCard } from '../components/ui/MetricCard'
import { Card } from '../components/ui/Card'
import { StatusIndicator } from '../components/ui/StatusIndicator'
import { LoadingSpinner } from '../components/ui/LoadingSpinner'
import { TrafficChart } from '../components/charts/TrafficChart'

const IS_DEV = import.meta.env.DEV

function formatBytes(bytes: number): string {
  if (bytes >= 1_073_741_824) return `${(bytes / 1_073_741_824).toFixed(2)} GB`
  if (bytes >= 1_048_576) return `${(bytes / 1_048_576).toFixed(2)} MB`
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(2)} KB`
  return `${bytes} B`
}

function formatUptime(seconds: number): string {
  const d = Math.floor(seconds / 86400)
  const h = Math.floor((seconds % 86400) / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  if (d > 0) return `${d}d ${h}h ${m}m`
  if (h > 0) return `${h}h ${m}m`
  return `${m}m`
}

export function Overview() {
  const { data: vpnStatus, loading: vpnLoading, error: vpnError } = useVpnStatus()
  const { data: sysInfo, loading: sysLoading } = useSystemMetrics()

  const trafficFetch = useCallback(
    (_signal: AbortSignal) => api.traffic.getHistory(30),
    [],
  )
  const { data: trafficHistory, loading: trafficLoading } = useApi<TrafficHistoryPoint[]>(
    trafficFetch,
    { interval: 10_000 },
  )

  const safeHistory = Array.isArray(trafficHistory) ? trafficHistory : []
  const totalSent = safeHistory.reduce((sum, p) => sum + (p.bytes_sent || 0), 0)
  const totalReceived = safeHistory.reduce((sum, p) => sum + (p.bytes_received || 0), 0)

  return (
    <div className="space-y-6">
      {IS_DEV && <DevModeBanner />}

      {/* Error banner */}
      {vpnError !== null && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-300">
          Failed to load VPN status: {vpnError}
        </div>
      )}

      {/* KPI metric cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          icon={<Wifi className="h-5 w-5" />}
          label="VPN Status"
          value={vpnLoading ? '…' : vpnStatus?.is_running ? 'Online' : 'Offline'}
          accentColor={vpnStatus?.is_running ? '#22c55e' : '#ef4444'}
        />
        <MetricCard
          icon={<Users className="h-5 w-5" />}
          label="Connected Peers"
          value={vpnStatus?.connected_peers ?? '—'}
          unit={`/ ${vpnStatus?.peer_count ?? '—'}`}
          accentColor="#06b6d4"
        />
        <MetricCard
          icon={<Upload className="h-5 w-5" />}
          label="Total Upload"
          value={formatBytes(totalSent)}
          accentColor="#818cf8"
        />
        <MetricCard
          icon={<Download className="h-5 w-5" />}
          label="Total Download"
          value={formatBytes(totalReceived)}
          accentColor="#34d399"
        />
      </div>

      {/* Traffic chart */}
      <Card
        title="Network Traffic — Last 30 Minutes"
        action={
          trafficLoading ? <LoadingSpinner size="xs" className="text-slate-400" /> : undefined
        }
      >
        {safeHistory.length > 0 ? (
          <TrafficChart data={safeHistory} height={220} />
        ) : trafficLoading ? (
          <div className="flex h-[220px] items-center justify-center">
            <LoadingSpinner size="md" className="text-accent-400" />
          </div>
        ) : (
          <div className="flex h-[220px] items-center justify-center text-sm text-slate-500">
            No traffic data available
          </div>
        )}
      </Card>

      {/* System info */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card title="CPU Usage">
          {sysLoading && sysInfo === null ? (
            <LoadingSpinner size="sm" className="text-accent-400" />
          ) : (
            <div className="space-y-2">
              <div className="flex items-center justify-between text-sm">
                <span className="text-slate-400">Usage</span>
                <span className="font-semibold text-slate-100">
                  {sysInfo?.cpu_percent.toFixed(1) ?? '—'}%
                </span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-primary-700">
                <div
                  className="h-full rounded-full bg-accent-500 transition-all duration-500"
                  style={{ width: `${sysInfo?.cpu_percent ?? 0}%` }}
                />
              </div>
              <p className="text-xs text-slate-500">{sysInfo?.cpu_count ?? '—'} cores</p>
            </div>
          )}
        </Card>

        <Card title="Memory">
          {sysLoading && sysInfo === null ? (
            <LoadingSpinner size="sm" className="text-accent-400" />
          ) : (
            <div className="space-y-2">
              <div className="flex items-center justify-between text-sm">
                <span className="text-slate-400">Usage</span>
                <span className="font-semibold text-slate-100">
                  {sysInfo?.memory_percent.toFixed(1) ?? '—'}%
                </span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-primary-700">
                <div
                  className="h-full rounded-full bg-violet-500 transition-all duration-500"
                  style={{ width: `${sysInfo?.memory_percent ?? 0}%` }}
                />
              </div>
              <p className="text-xs text-slate-500">
                {sysInfo
                  ? `${formatBytes(sysInfo.memory_used)} / ${formatBytes(sysInfo.memory_total)}`
                  : '—'}
              </p>
            </div>
          )}
        </Card>

        <Card title="Disk">
          {sysLoading && sysInfo === null ? (
            <LoadingSpinner size="sm" className="text-accent-400" />
          ) : (
            <div className="space-y-2">
              <div className="flex items-center justify-between text-sm">
                <span className="text-slate-400">Usage</span>
                <span className="font-semibold text-slate-100">
                  {((sysInfo?.disk?.percent ?? (sysInfo as any)?.disk_percent ?? 0)).toFixed(1)}%
                </span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-primary-700">
                <div
                  className={`h-full rounded-full transition-all duration-500 ${
                    ((sysInfo?.disk?.percent ?? (sysInfo as any)?.disk_percent ?? 0) > 80) ? 'bg-red-500' :
                    ((sysInfo?.disk?.percent ?? (sysInfo as any)?.disk_percent ?? 0) > 60) ? 'bg-yellow-500' : 'bg-green-500'
                  }`}
                  style={{ width: `${sysInfo?.disk?.percent ?? (sysInfo as any)?.disk_percent ?? 0}%` }}
                />
              </div>
              <p className="text-xs text-slate-500">
                {sysInfo?.disk?.used
                  ? `${formatBytes(sysInfo.disk.used)} / ${formatBytes(sysInfo.disk.total)}`
                  : `${((sysInfo?.disk?.percent ?? (sysInfo as any)?.disk_percent ?? 0)).toFixed(1)}% Used`}
              </p>
            </div>
          )}
        </Card>

        <Card title="Uptime">
          <div className="flex items-center gap-3">
            <Clock className="h-8 w-8 text-accent-400 shrink-0" />
            <div>
              <p className="text-lg font-bold text-slate-100">
                {sysInfo ? formatUptime(sysInfo.uptime_seconds) : '—'}
              </p>
              <p className="text-xs text-slate-500">{sysInfo?.platform ?? ''}</p>
            </div>
          </div>
        </Card>
      </div>

      {/* Recent peer activity */}
      <Card title="Recent Peer Activity">
        {vpnStatus?.peers && vpnStatus.peers.length > 0 ? (
          <ul className="divide-y divide-primary-700/40">
            {vpnStatus.peers.slice(0, 8).map((peer) => (
              <li key={peer.public_key} className="flex items-center justify-between py-3">
                <div className="flex items-center gap-3">
                  <StatusIndicator
                    status={peer.is_connected ? 'connected' : 'idle'}
                    pulse={peer.is_connected}
                  />
                  <div>
                    <p className="text-sm font-medium text-slate-200">
                      {peer.device_name ?? peer.public_key.slice(0, 16) + '…'}
                    </p>
                    <p className="text-xs text-slate-500">{peer.vpn_ip ?? peer.endpoint ?? 'No IP'}</p>
                  </div>
                </div>
                <div className="text-right">
                  <p className="text-xs text-slate-400">
                    {peer.latest_handshake
                      ? (() => {
                          try {
                            const d = new Date(peer.latest_handshake)
                            return isNaN(d.getTime()) ? 'Recently' : formatDistanceToNow(d, { addSuffix: true })
                          } catch {
                            return 'Recently'
                          }
                        })()
                      : 'Never'}
                  </p>
                  <p className="text-xs text-slate-500">
                    ↑ {formatBytes(peer.transfer_tx)} · ↓ {formatBytes(peer.transfer_rx)}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <div className="flex flex-col items-center gap-2 py-8 text-slate-500">
            <Activity className="h-8 w-8 opacity-40" />
            <p className="text-sm">No peer activity yet</p>
          </div>
        )}
      </Card>
    </div>
  )
}

export default Overview
