import { useState } from 'react'
import { Shield, Check, Info } from 'lucide-react'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { DevModeBanner } from '../components/ui/DevModeBanner'
import { useVpnStatus } from '../hooks/useVpnStatus'
import { api } from '../services/api'

const IS_DEV = import.meta.env.DEV

export function Settings() {
  const { data: vpnStatus } = useVpnStatus()

  const [apiUrl, setApiUrl] = useState(
    api.config.getApiUrl(),
  )
  const [savedSuccess, setSavedSuccess] = useState(false)

  const handleSaveApiUrl = (e: React.FormEvent) => {
    e.preventDefault()
    setApiUrl(api.config.setApiUrl(apiUrl))
    setSavedSuccess(true)
    setTimeout(() => setSavedSuccess(false), 3000)
  }

  return (
    <div className="space-y-6 max-w-4xl">
      {IS_DEV && <DevModeBanner />}

      <div>
        <h2 className="text-xl font-bold text-slate-100">Settings & Configuration</h2>
        <p className="text-sm text-slate-400">
          Manage backend endpoints, WireGuard interface settings, and security policies
        </p>
      </div>

      {/* Backend API Configuration */}
      <Card title="Backend Connection">
        <form onSubmit={handleSaveApiUrl} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-300 mb-1">
              Management API URL
            </label>
            <input
              type="text"
              value={apiUrl}
              onChange={(e) => setApiUrl(e.target.value)}
              placeholder="http://localhost:8000 or /api"
              className="w-full bg-primary-950 border border-primary-700/70 rounded-lg px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-cyan-500"
            />
            <p className="text-xs text-slate-400 mt-1">
              Points the dashboard to the FastAPI management server.
            </p>
          </div>

          <div className="flex items-center gap-3">
            <Button type="submit" variant="primary" size="sm">
              Save Configuration
            </Button>
            {savedSuccess && (
              <span className="text-xs text-emerald-400 flex items-center gap-1 font-medium">
                <Check className="h-4 w-4" /> Saved successfully
              </span>
            )}
          </div>
        </form>
      </Card>

      {/* WireGuard Interface Parameters */}
      <Card title="WireGuard VPN Gateway Parameters">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
          <div className="p-3 bg-primary-950 rounded-lg border border-primary-800/60">
            <span className="text-xs text-slate-400 block mb-0.5">Interface Name</span>
            <span className="font-mono font-medium text-slate-200">{vpnStatus?.interface_name ?? 'wg0'}</span>
          </div>
          <div className="p-3 bg-primary-950 rounded-lg border border-primary-800/60">
            <span className="text-xs text-slate-400 block mb-0.5">Assigned Subnet</span>
            <span className="font-mono font-medium text-slate-200">{vpnStatus?.vpn_cidr ?? '10.8.0.0/24'}</span>
          </div>
          <div className="p-3 bg-primary-950 rounded-lg border border-primary-800/60">
            <span className="text-xs text-slate-400 block mb-0.5">Server Tunnel IP</span>
            <span className="font-mono font-medium text-slate-200">{(vpnStatus as any)?.server_ip ?? '10.8.0.1'}</span>
          </div>
          <div className="p-3 bg-primary-950 rounded-lg border border-primary-800/60">
            <span className="text-xs text-slate-400 block mb-0.5">WireGuard Listen Port</span>
            <span className="font-mono font-medium text-slate-200">{vpnStatus?.listen_port ?? 51820} (UDP)</span>
          </div>
        </div>
      </Card>

      {/* Security notice */}
      <Card title="Security & Authentication">
        <div className="space-y-3 text-sm text-slate-300">
          <div className="flex items-start gap-3 p-3 bg-primary-950/60 border border-primary-800 rounded-lg">
            <Shield className="h-5 w-5 text-cyan-400 shrink-0 mt-0.5" />
            <div>
              <h4 className="font-semibold text-slate-100">Zero-Trust Key Management</h4>
              <p className="text-xs text-slate-400 mt-0.5">
                PrivateNet never stores client private keys on the server or in the database.
                Private keys are generated locally on client devices and stay on those devices.
              </p>
            </div>
          </div>

          <div className="flex items-start gap-3 p-3 bg-amber-950/20 border border-amber-800/40 rounded-lg">
            <Info className="h-5 w-5 text-amber-400 shrink-0 mt-0.5" />
            <div>
              <h4 className="font-semibold text-slate-100">Default Admin Credentials</h4>
              <p className="text-xs text-slate-400 mt-0.5">
                In development mode, the default credentials are <code>admin / changeme</code>.
                In production, set the <code>ADMIN_PASSWORD</code> environment variable before starting.
              </p>
            </div>
          </div>
        </div>
      </Card>
    </div>
  )
}
