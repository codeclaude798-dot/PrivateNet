import { useLocation, useNavigate } from 'react-router-dom'
import { LogOut, User as UserIcon, ChevronDown } from 'lucide-react'
import { useState, useRef, useEffect } from 'react'
import clsx from 'clsx'
import { useAuth } from '../../hooks/useAuth'
import { useVpnStatus } from '../../hooks/useVpnStatus'
import { StatusIndicator } from '../ui/StatusIndicator'

const PAGE_TITLES: Record<string, string> = {
  '/overview':    'Overview',
  '/connections': 'Connections',
  '/devices':     'Device Management',
  '/monitoring':  'System Monitoring',
  '/settings':    'Settings',
}

export function TopBar() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const { data: vpnStatus } = useVpnStatus()

  const [menuOpen, setMenuOpen] = useState(false)
  const menuRef = useRef<HTMLDivElement>(null)

  const pageTitle = PAGE_TITLES[location.pathname] ?? 'PrivateNet'

  // Close menu on outside click
  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false)
      }
    }
    if (menuOpen) document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [menuOpen])

  const handleLogout = async () => {
    setMenuOpen(false)
    await logout()
    navigate('/login')
  }

  return (
    <header className="flex h-14 items-center justify-between border-b border-primary-700/50 bg-primary-900/60 px-6 backdrop-blur-md">
      {/* Page title */}
      <h1 className="text-base font-semibold text-slate-100">{pageTitle}</h1>

      {/* Right side */}
      <div className="flex items-center gap-4">
        {/* VPN status */}
        {vpnStatus !== null && (
          <StatusIndicator
            status={vpnStatus.is_running ? 'connected' : 'error'}
            label={vpnStatus.is_running ? 'VPN Running' : 'VPN Down'}
          />
        )}

        {/* User menu */}
        <div className="relative" ref={menuRef}>
          <button
            onClick={() => setMenuOpen((v) => !v)}
            className="flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium text-slate-300 transition-colors hover:bg-primary-700/60"
          >
            <div className="flex h-7 w-7 items-center justify-center rounded-full bg-accent-600/30 text-accent-300">
              <UserIcon className="h-4 w-4" />
            </div>
            <span className="max-w-[120px] truncate">{user?.username ?? 'User'}</span>
            <ChevronDown
              className={clsx(
                'h-3.5 w-3.5 text-slate-500 transition-transform duration-200',
                menuOpen && 'rotate-180',
              )}
            />
          </button>

          {/* Dropdown */}
          {menuOpen && (
            <div className="absolute right-0 top-full z-20 mt-2 w-48 overflow-hidden rounded-xl border border-primary-700/60 bg-primary-800 shadow-xl">
              <div className="border-b border-primary-700/50 px-4 py-3">
                <p className="text-xs font-semibold text-slate-200">{user?.username}</p>
                <p className="text-[11px] text-slate-500">{user?.email}</p>
              </div>
              <button
                onClick={() => void handleLogout()}
                className="flex w-full items-center gap-2 px-4 py-3 text-sm text-slate-300 transition-colors hover:bg-red-500/10 hover:text-red-400"
              >
                <LogOut className="h-4 w-4" />
                Sign Out
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}

export default TopBar
