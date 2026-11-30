import { Cpu, HardDrive, MemoryStick, Clock, RefreshCw } from 'lucide-react'
import { useSystemMetrics } from '../hooks/useSystemMetrics'
import type { MetricHistory } from '../types'
import { Card } from '../components/ui/Card'
import { MetricCard } from '../components/ui/MetricCard'
import { Button } from '../components/ui/Button'
import { MetricsChart } from '../components/charts/MetricsChart'
import { DevModeBanner } from '../components/ui/DevModeBanner'

const IS_DEV = import.meta.env.DEV

function formatUptime(seconds: number): string {
  const d = Math.floor(seconds / 86400)
  const h = Math.floor((seconds % 86400) / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  if (d > 0) return `${d}d ${h}h ${m}m`
  if (h > 0) return `${h}h ${m}m`
  return `${m}m`
}

export function Monitoring() {
  const { data: sysInfo, refetch: refetchSys } = useSystemMetrics()

  const cpuPercent = sysInfo?.cpu_percent ?? 0
  const ramPercent = sysInfo?.memory_percent ?? 0
  const diskPercent = sysInfo?.disk?.percent ?? (sysInfo as any)?.disk_percent ?? 0
  const uptime = sysInfo?.uptime_seconds ?? 0

  // Mock series for MetricsChart if history API returns metrics
  const now = new Date().toISOString()
  const metricSeries: MetricHistory[] = [
    {
      metric: 'CPU',
      unit: '%',
      points: [
        { timestamp: now, value: cpuPercent },
      ],
    },
    {
      metric: 'Memory',
      unit: '%',
      points: [
        { timestamp: now, value: ramPercent },
      ],
    },
  ]

  const handleRefresh = async () => {
    await refetchSys()
  }

  return (
    <div className="space-y-6">
      {IS_DEV && <DevModeBanner />}

      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-100">Host System Monitoring</h2>
          <p className="text-sm text-slate-400">
            Real-time operating system metrics, resource utilization, and health
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={handleRefresh}>
          <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
          Refresh
        </Button>
      </div>

      {/* Real-time Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="CPU Utilization"
          value={`${cpuPercent.toFixed(1)}%`}
          icon={<Cpu className="h-5 w-5 text-cyan-400" />}
          change={cpuPercent > 80 ? 'High Load' : 'Normal'}
          trend={cpuPercent > 80 ? 'down' : 'up'}
        />
        <MetricCard
          title="Memory (RAM) Usage"
          value={`${ramPercent.toFixed(1)}%`}
          icon={<MemoryStick className="h-5 w-5 text-purple-400" />}
          change={ramPercent > 85 ? 'High Memory' : 'Healthy'}
          trend={ramPercent > 85 ? 'down' : 'neutral'}
        />
        <MetricCard
          title="Disk Space Usage"
          value={`${diskPercent.toFixed(1)}%`}
          icon={<HardDrive className="h-5 w-5 text-emerald-400" />}
          change={diskPercent > 90 ? 'Low Space' : 'Adequate'}
          trend={diskPercent > 90 ? 'down' : 'up'}
        />
        <MetricCard
          title="Server Uptime"
          value={formatUptime(uptime)}
          icon={<Clock className="h-5 w-5 text-amber-400" />}
          change="Continuously Active"
          trend="neutral"
        />
      </div>

      {/* Resource Utilization Gauges */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <Card title="CPU Usage">
          <div className="space-y-3 py-2">
            <div className="flex justify-between text-xs text-slate-300">
              <span>Overall Load</span>
              <span className="font-mono font-bold text-cyan-400">{cpuPercent.toFixed(1)}%</span>
            </div>
            <div className="h-3 w-full bg-primary-950 rounded-full overflow-hidden border border-primary-700/60">
              <div
                className={`h-full transition-all duration-500 rounded-full ${
                  cpuPercent > 80 ? 'bg-red-500' : cpuPercent > 50 ? 'bg-amber-500' : 'bg-cyan-500'
                }`}
                style={{ width: `${Math.min(100, Math.max(0, cpuPercent))}%` }}
              />
            </div>
            <p className="text-xs text-slate-400 pt-1">
              Monitored across all host CPU cores and threads.
            </p>
          </div>
        </Card>

        <Card title="RAM Utilization">
          <div className="space-y-3 py-2">
            <div className="flex justify-between text-xs text-slate-300">
              <span>Physical Memory</span>
              <span className="font-mono font-bold text-purple-400">{ramPercent.toFixed(1)}%</span>
            </div>
            <div className="h-3 w-full bg-primary-950 rounded-full overflow-hidden border border-primary-700/60">
              <div
                className={`h-full transition-all duration-500 rounded-full ${
                  ramPercent > 85 ? 'bg-red-500' : 'bg-purple-500'
                }`}
                style={{ width: `${Math.min(100, Math.max(0, ramPercent))}%` }}
              />
            </div>
            <p className="text-xs text-slate-400 pt-1">
              Used by system processes, kernel WireGuard, and PrivateNet.
            </p>
          </div>
        </Card>

        <Card title="Disk Storage">
          <div className="space-y-3 py-2">
            <div className="flex justify-between text-xs text-slate-300">
              <span>Primary Volume</span>
              <span className="font-mono font-bold text-emerald-400">{diskPercent.toFixed(1)}%</span>
            </div>
            <div className="h-3 w-full bg-primary-950 rounded-full overflow-hidden border border-primary-700/60">
              <div
                className={`h-full transition-all duration-500 rounded-full ${
                  diskPercent > 90 ? 'bg-red-500' : 'bg-emerald-500'
                }`}
                style={{ width: `${Math.min(100, Math.max(0, diskPercent))}%` }}
              />
            </div>
            <p className="text-xs text-slate-400 pt-1">
              SQLite database, audit logs, and OS root partition.
            </p>
          </div>
        </Card>
      </div>

      {/* Historical chart */}
      <Card title="System Performance Timeline">
        <MetricsChart series={metricSeries} height={260} />
      </Card>
    </div>
  )
}
