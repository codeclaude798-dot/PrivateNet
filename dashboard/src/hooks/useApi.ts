import { useState, useEffect, useCallback, useRef } from 'react'

interface UseApiState<T> {
  data: T | null
  loading: boolean
  error: string | null
}

interface UseApiOptions {
  /** Milliseconds between automatic re-fetches. 0 = disabled. */
  interval?: number
  /** Skip the initial fetch on mount. */
  skip?: boolean
}

interface UseApiResult<T> extends UseApiState<T> {
  refetch: () => Promise<void>
}

/**
 * Generic hook for fetching data from an async function.
 *
 * @param fetchFn   - Async function that returns the data (must be stable / wrapped in useCallback)
 * @param options   - `interval` for polling, `skip` to defer the first call
 */
export function useApi<T>(
  fetchFn: (signal: AbortSignal) => Promise<T>,
  options: UseApiOptions = {},
): UseApiResult<T> {
  const { interval = 0, skip = false } = options

  const [state, setState] = useState<UseApiState<T>>({
    data: null,
    loading: !skip,
    error: null,
  })

  // Keep a stable ref to the latest fetchFn without triggering re-runs
  const fetchFnRef = useRef(fetchFn)
  useEffect(() => {
    fetchFnRef.current = fetchFn
  }, [fetchFn])

  const execute = useCallback(async (signal: AbortSignal) => {
    setState((prev) => ({ ...prev, loading: true, error: null }))
    try {
      const data = await fetchFnRef.current(signal)
      if (!signal.aborted) {
        setState({ data, loading: false, error: null })
      }
    } catch (err: unknown) {
      if (!signal.aborted) {
        const message = err instanceof Error ? err.message : 'Unknown error'
        setState((prev) => ({ ...prev, loading: false, error: message }))
      }
    }
  }, [])

  // Exposed refetch (creates its own abort controller for one-shot calls)
  const refetch = useCallback(async () => {
    const ctrl = new AbortController()
    await execute(ctrl.signal)
  }, [execute])

  useEffect(() => {
    if (skip) return

    const ctrl = new AbortController()
    void execute(ctrl.signal)

    let timerId: ReturnType<typeof setInterval> | undefined
    if (interval > 0) {
      timerId = setInterval(() => {
        void execute(ctrl.signal)
      }, interval)
    }

    return () => {
      ctrl.abort()
      if (timerId !== undefined) clearInterval(timerId)
    }
  }, [execute, interval, skip])

  return { ...state, refetch }
}

export default useApi
