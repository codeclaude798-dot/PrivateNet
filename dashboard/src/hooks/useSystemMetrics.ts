import { useCallback } from 'react'
import { useApi } from './useApi'
import { api } from '../services/api'
import type { SystemInfo } from '../types'

const POLL_INTERVAL_MS = 3_000

/**
 * Polls /api/system every 3 seconds and returns live system metrics.
 */
export function useSystemMetrics() {
  const fetchFn = useCallback((_signal: AbortSignal) => api.status.getSystemInfo(), [])

  return useApi<SystemInfo>(fetchFn, { interval: POLL_INTERVAL_MS })
}

export default useSystemMetrics
