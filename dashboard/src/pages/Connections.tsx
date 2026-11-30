import { useCallback } from 'react'
import { RefreshCw } from 'lucide-react'
import { formatDistanceToNow, parseISO } from 'date-fns'
import { useApi } from '../hooks/useApi'
import { api } from '../services/api'
import type { Device, TableColumn } from '../types'
import { Card } from '../components/ui/Card'
import { Table } from '../components/ui/Table'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { DevModeBanner } from '../components/ui/DevModeBanner'
import { useVpnStatus } from '../hooks/useVpnStatus'

const IS_DEV = import.meta.env.DEV

function formatHandshake(ts: string | null): string {
  if (!ts) return 'Never'
  try {
    return formatDistanceToNow(parseISO(ts), { addSuffix: true })
  } catch {
    return ts
  }
}

export function Connections() {
  const { data: vpnStatus } = useVpnStatus()

  const fetchDevices = useCallback(
    async (_signal: AbortSignal) => {
      const res = await api.devices.list()
      return res.items
    },
    [],
  )

  const { data: devices, loading, error, refetch } = useApi<Device[]>(
    fetchDevices,
    { interval: 10_000 },
  )

  const columns: TableColumn<Device>[] = [
    {
      key: 'name',
      header: 'Device / Peer',
      render: (row) => (
        <div>
          <div className="font-medium text-slate-100">{row.name}</div>
          <div className="font-mono text-xs text-slate-400">{row.public_key.slice(0, 16)}...</div>
        </div>
      ),
    },
    {
      key: 'vpn_ip',
      header: 'VPN IP Address',
      render: (row) => (
        <span className="font-mono text-xs text-cyan-400 bg-cyan-950/40 px-2 py-0.5 rounded border border-cyan-800/50">
          {row.vpn_ip}
        </span>
      ),
    },
    {
      key: 'is_active',
      header: 'Status',
      render: (row) => (
        <Badge variant={row.is_active ? 'connected' : 'disconnected'}>
          {row.is_active ? 'Active' : 'Inactive'}
        </Badge>
      ),
    },
    {
      key: 'last_seen',
      header: 'Last Handshake',
      render: (row) => (
        <span className="text-xs text-slate-400">
          {formatHandshake(row.last_seen)}
        </span>
      ),
    },
    {
      key: 'created_at',
      header: 'Created',
      render: (row) => (
        <span className="text-xs text-slate-400">
          {row.created_at ? formatDistanceToNow(parseISO(row.created_at), { addSuffix: true }) : '—'}
        </span>
      ),
    },
  ]

  return (
    <div className="space-y-6">
      {IS_DEV && <DevModeBanner />}
      {error && (
        <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-300">
          Unable to load registered devices: {error}
        </div>
      )}

      {/* Header action bar */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-100">Active WireGuard Connections</h2>
          <p className="text-sm text-slate-400">
            Real-time status of authorized WireGuard peers and tunnel endpoints
          </p>
        </div>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => void refetch()}
          loading={loading}
        >
          <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
          Refresh
        </Button>
      </div>

      {/* Server tunnel summary card */}
      <Card
        title="Gateway Tunnel Interface"
        action={
          <Badge variant={vpnStatus?.is_running ? 'connected' : 'warning'}>
            {vpnStatus?.interface_name ?? 'wg0'}
          </Badge>
        }
      >
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 py-2">
          <div>
            <span className="text-xs text-slate-400 block">Subnet</span>
            <span className="font-mono text-sm text-slate-200">{vpnStatus?.vpn_cidr ?? '10.8.0.0/24'}</span>
          </div>
          <div>
            <span className="text-xs text-slate-400 block">Server VPN IP</span>
            <span className="font-mono text-sm text-slate-200">{(vpnStatus as any)?.server_ip ?? '10.8.0.1'}</span>
          </div>
          <div>
            <span className="text-xs text-slate-400 block">Listen Port</span>
            <span className="font-mono text-sm text-slate-200">{vpnStatus?.listen_port ?? 51820}</span>
          </div>
          <div>
            <span className="text-xs text-slate-400 block">Active Peers</span>
            <span className="font-mono text-sm text-cyan-400 font-semibold">{devices?.length ?? 0} Registered</span>
          </div>
        </div>
      </Card>

      {/* Peer connections table */}
      <Card title="Authorized Peer List">
        <Table<Device>
          columns={columns}
          data={devices ?? []}
          loading={loading}
          emptyMessage="No peers currently registered on this WireGuard gateway."
        />
      </Card>
    </div>
  )
}
