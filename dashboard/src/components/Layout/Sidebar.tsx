import { NavLink, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard,
  Cable,
  Cpu,
  Monitor,
  Settings,
  Shield,
  LogOut,
} from 'lucide-react'
import clsx from 'clsx'
import { useAuth } from '../../hooks/useAuth'
import { StatusIndicator } from '../ui/StatusIndicator'
import { useVpnStatus } from '../../hooks/useVpnStatus'

const IS_DEV = import.meta.env.DEV

interface NavItemConfig {
  label: string
  path: string
  icon: React.ReactNode
}

const navItems: NavItemConfig[] = [
  { label: 'Overview',     path: '/overview',     icon: <LayoutDashboard className="h-4 w-4" /> },
  { label: 'Connections',  path: '/connections',  icon: <Cable className="h-4 w-4" /> },
  { label: 'Devices',      path: '/devices',      icon: <Cpu className="h-4 w-4" /> },
  { label: 'Monitoring',   path: '/monitoring',   icon: <Monitor className="h-4 w-4" /> },
  { label: 'Settings',     path: '/settings',     icon: <Settings className="h-4 w-4" /> },
]

export function Sidebar() {
  const { logout } = useAuth()
  const navigate = useNavigate()
  const { data: vpnStatus } = useVpnStatus()

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  const vpnIndicatorStatus = vpnStatus?.is_running
    ? 'connected'
    : vpnStatus === null
    ? 'idle'
    : 'error'

  return (
    <aside className="flex h-screen w-60 shrink-0 flex-col border-r border-primary-700/50 bg-primary-900/80 backdrop-blur-md">
      {/* Logo */}
      <div className="flex items-center gap-3 border-b border-primary-700/50 px-5 py-5">
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-accent-600/20 ring-1 ring-accent-500/40">
          <Shield className="h-5 w-5 text-accent-400" />
        </div>
        <div>
          <span className="block text-sm font-bold text-slate-100 tracking-wide">
            PrivateNet
          </span>
          <span className="block text-[10px] font-medium text-slate-500 uppercase tracking-widest">
            VPN Manager
          </span>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 overflow-y-auto px-3 py-4" aria-label="Sidebar navigation">
        <ul className="space-y-0.5">
          {navItems.map((item) => (
            <li key={item.path}>
              <NavLink
                to={item.path}
                className={({ isActive }) =>
                  clsx(
                    'flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-all duration-150',
                    isActive
                      ? 'bg-accent-600/20 text-accent-300 ring-1 ring-accent-500/30'
                      : 'text-slate-400 hover:bg-primary-700/40 hover:text-slate-200',
                  )
                }
              >
                {item.icon}
                {item.label}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      {/* Bottom area */}
      <div className="border-t border-primary-700/50 px-4 py-4 space-y-3">
        {/* Dev mode indicator */}
        {IS_DEV && (
          <div className="rounded-lg border border-yellow-500/30 bg-yellow-500/10 px-3 py-2">
            <p className="text-[10px] font-semibold uppercase tracking-widest text-yellow-400">
              Development Mode
            </p>
          </div>
        )}

        {/* VPN status */}
        <div className="flex items-center justify-between px-1">
          <StatusIndicator
            status={vpnIndicatorStatus}
            label={
              vpnStatus?.is_running
                ? `VPN Active · ${vpnStatus.connected_peers} peer${vpnStatus.connected_peers !== 1 ? 's' : ''}`
                : 'VPN Offline'
            }
          />
        </div>

        {/* Logout */}
        <button
          onClick={() => void handleLogout()}
          className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-slate-400 transition-colors hover:bg-red-500/10 hover:text-red-400"
        >
          <LogOut className="h-4 w-4" />
          Sign Out
        </button>
      </div>
    </aside>
  )
}

export default Sidebar
