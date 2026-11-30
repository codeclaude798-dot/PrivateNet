import { useCallback } from 'react'
import { useApi } from './useApi'
import { api } from '../services/api'
import type { VpnStatus } from '../types'

const POLL_INTERVAL_MS = 5_000

/**
 * Polls /api/status every 5 seconds and returns the current VPN status.
 */
export function useVpnStatus() {
  const fetchFn = useCallback((_signal: AbortSignal) => api.status.getVpnStatus(), [])

  return useApi<VpnStatus>(fetchFn, { interval: POLL_INTERVAL_MS })
}

export default useVpnStatus
