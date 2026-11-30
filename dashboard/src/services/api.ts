import axios, {
  type AxiosInstance,
  type AxiosRequestConfig,
  type InternalAxiosRequestConfig,
} from 'axios'
import type {
  ApiError,
  ApiResponse,
  Device,
  DeviceCreate,
  DeviceStats,
  HealthResponse,
  LoginRequest,
  LoginResponse,
  MetricHistory,
  PaginatedResponse,
  SystemInfo,
  TrafficHistoryPoint,
  TrafficStats,
  User,
  VpnStatus,
} from '../types'

// ----------------------------------------------------------------
// Constants
// ----------------------------------------------------------------
const TOKEN_KEY = 'privatenet_token'
const API_URL_KEY = 'privatenet_api_url'

function normalizeApiBaseUrl(value: string): string {
  const trimmed = value.trim().replace(/\/+$/, '')
  if (!trimmed) return '/api'
  return trimmed.endsWith('/api') ? trimmed : trimmed + '/api'
}

const BASE_URL = normalizeApiBaseUrl(
  localStorage.getItem(API_URL_KEY) || (import.meta.env.VITE_API_URL as string | undefined) || '/api',
)

// ----------------------------------------------------------------
// Token helpers
// ----------------------------------------------------------------
export const tokenStorage = {
  get: (): string | null => localStorage.getItem(TOKEN_KEY),
  set: (token: string): void => localStorage.setItem(TOKEN_KEY, token),
  remove: (): void => localStorage.removeItem(TOKEN_KEY),
}

// ----------------------------------------------------------------
// Axios instance
// ----------------------------------------------------------------
const client: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  headers: { 'Content-Type': 'application/json' },
  timeout: 15_000,
})

// Request interceptor – attach bearer token
client.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = tokenStorage.get()
  if (token && config.headers) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Response interceptor – auto-logout on 401
client.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (axios.isAxiosError(error) && error.response?.status === 401) {
      tokenStorage.remove()
      // Avoid circular dep – use a custom event so the app can react
      window.dispatchEvent(new CustomEvent('privatenet:unauthorized'))
    }
    return Promise.reject(error)
  },
)

// ----------------------------------------------------------------
// Generic request helper with typed error
// ----------------------------------------------------------------
async function request<T>(config: AxiosRequestConfig): Promise<T> {
  try {
    const response = await client.request<T>(config)
    return response.data
  } catch (err: unknown) {
    if (axios.isAxiosError(err)) {
      const apiErr = err.response?.data as ApiError | undefined
      throw new Error(apiErr?.detail ?? err.message)
    }
    throw err
  }
}

// ----------------------------------------------------------------
// API namespace
// ----------------------------------------------------------------
export const api = {
  // ── Runtime configuration ────────────────────────────────────
  config: {
    getApiUrl(): string {
      return client.defaults.baseURL ?? '/api'
    },
    setApiUrl(value: string): string {
      const normalized = normalizeApiBaseUrl(value)
      localStorage.setItem(API_URL_KEY, normalized)
      client.defaults.baseURL = normalized
      return normalized
    },
  },

  // ── Auth ──────────────────────────────────────────────────────
  auth: {
    async login(credentials: LoginRequest): Promise<LoginResponse> {
      // OAuth2 form encoding
      const form = new URLSearchParams()
      form.append('username', credentials.username)
      form.append('password', credentials.password)

      const data = await request<{ access_token: string; token_type: string }>({
        method: 'POST',
        url: '/auth/token',
        data: form,
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      })
      tokenStorage.set(data.access_token)
      const user = await api.auth.me()
      return { ...data, user }
    },

    async logout(): Promise<void> {
      try {
        await request<void>({ method: 'POST', url: '/auth/logout' })
      } finally {
        tokenStorage.remove()
      }
    },

    async me(): Promise<User> {
      return request<User>({ method: 'GET', url: '/auth/me' })
    },

    async changePassword(currentPassword: string, newPassword: string): Promise<void> {
      return request<void>({
        method: 'POST',
        url: '/auth/change-password',
        data: { current_password: currentPassword, new_password: newPassword },
      })
    },
  },

  // ── Health ────────────────────────────────────────────────────
  health: {
    async check(): Promise<HealthResponse> {
      return request<HealthResponse>({ method: 'GET', url: '/health' })
    },
  },

  // ── VPN Status ────────────────────────────────────────────────
  status: {
    async getVpnStatus(): Promise<VpnStatus> {
      const data = await request<any>({ method: 'GET', url: '/status' })
      return {
        interface_name: data.interface_name ?? data.interface ?? 'wg0',
        public_key: data.public_key ?? 'MOCK_SERVER_PUBLIC_KEY==',
        listen_port: data.listen_port ?? 51820,
        vpn_cidr: data.vpn_cidr ?? data.vpn_subnet ?? '10.8.0.0/24',
        peer_count: data.peer_count ?? (data.connected_peers || 0),
        connected_peers: data.connected_peers ?? 0,
        peers: Array.isArray(data.peers) ? data.peers : [],
        is_running: Boolean(data.is_running ?? data.is_up),
        uptime_seconds: data.uptime_seconds ?? null,
      }
    },

    async getSystemInfo(): Promise<SystemInfo> {
      const d = await request<any>({ method: 'GET', url: '/system' })
      const memTotal = 16 * 1024 * 1024 * 1024
      const diskTotal = 512 * 1024 * 1024 * 1024
      const diskPct = d.disk_percent ?? d.disk?.percent ?? 0
      const memPct = d.memory_percent ?? 0
      return {
        cpu_percent: d.cpu_percent ?? 0,
        cpu_count: d.cpu_count ?? 4,
        memory_total: d.memory_total ?? memTotal,
        memory_used: d.memory_used ?? Math.round((memPct / 100) * memTotal),
        memory_percent: memPct,
        disk: {
          path: '/',
          total: d.disk?.total ?? diskTotal,
          used: d.disk?.used ?? Math.round((diskPct / 100) * diskTotal),
          free: d.disk?.free ?? Math.round((1 - diskPct / 100) * diskTotal),
          percent: diskPct,
        },
        network_interfaces: Array.isArray(d.network_interfaces) ? d.network_interfaces : [],
        uptime_seconds: d.uptime_seconds ?? 0,
        load_average: Array.isArray(d.load_average) ? d.load_average : [0, 0, 0],
        platform: d.platform ?? 'Windows / x86_64',
        python_version: d.python_version ?? '3.14',
      }
    },
  },

  // ── Devices ───────────────────────────────────────────────────
  devices: {
    async keygen(): Promise<{ private_key: string; public_key: string }> {
      const res = await request<{ success: boolean; data: { private_key: string; public_key: string } }>({
        method: 'POST',
        url: '/devices/keygen',
      })
      return res.data
    },

    async list(page = 1, pageSize = 50): Promise<PaginatedResponse<Device>> {
      return request<PaginatedResponse<Device>>({
        method: 'GET',
        url: '/devices',
        params: { page, page_size: pageSize },
      })
    },

    async create(payload: DeviceCreate): Promise<Device> {
      return request<Device>({ method: 'POST', url: '/devices', data: payload })
    },

    async delete(deviceId: number): Promise<void> {
      return request<void>({ method: 'DELETE', url: `/devices/${deviceId}` })
    },

    async getStats(deviceId: number): Promise<DeviceStats> {
      return request<DeviceStats>({ method: 'GET', url: `/devices/${deviceId}/stats` })
    },

    async getConfig(deviceId: number): Promise<string> {
      const res = await request<ApiResponse<string> | string>({ method: 'GET', url: `/devices/${deviceId}/config` })
      return typeof res === 'object' && 'data' in res ? (res as ApiResponse<string>).data : String(res)
    },
  },

  // ── Traffic ───────────────────────────────────────────────────
  traffic: {
    async getStats(): Promise<TrafficStats> {
      const res = await request<ApiResponse<any> | any>({ method: 'GET', url: '/traffic' })
      const d = (typeof res === 'object' && res && 'data' in res) ? res.data : res
      return {
        bytes_sent: d.total_bytes_sent ?? d.bytes_sent ?? 0,
        bytes_received: d.total_bytes_received ?? d.bytes_received ?? 0,
        packets_sent: d.packets_sent ?? 0,
        packets_received: d.packets_received ?? 0,
        timestamp: d.timestamp ?? new Date().toISOString(),
      }
    },

    async getHistory(minutes = 30): Promise<TrafficHistoryPoint[]> {
      const res = await request<ApiResponse<any[]> | any[]>({
        method: 'GET',
        url: '/traffic/history',
        params: { minutes },
      })
      const list = (typeof res === 'object' && res && 'data' in res) ? (res as any).data : res
      if (!Array.isArray(list)) return []
      return list.map((item: any) => ({
        timestamp: item.timestamp,
        bytes_sent: item.bytes_sent ?? Math.round((item.value ?? 0) * 1024 * 50),
        bytes_received: item.bytes_received ?? Math.round((item.value ?? 0) * 1024 * 120),
      }))
    },

    async getMetricHistory(metric: string, minutes = 30): Promise<MetricHistory> {
      return request<MetricHistory>({
        method: 'GET',
        url: `/metrics/${metric}/history`,
        params: { minutes },
      })
    },
  },
}

export default api
