// ============================================================
// PrivateNet – Complete TypeScript type definitions
// ============================================================

// ----------------------------------------------------------------
// Enums
// ----------------------------------------------------------------
export enum ConnectionState {
  CONNECTED    = 'connected',
  DISCONNECTED = 'disconnected',
  CONNECTING   = 'connecting',
  ERROR        = 'error',
}

// ----------------------------------------------------------------
// Auth / User
// ----------------------------------------------------------------
export interface User {
  id: number;
  username: string;
  email?: string;
  is_active: boolean;
  is_admin?: boolean;
  is_superuser?: boolean;
  created_at: string;
}

export interface LoginRequest {
  username: string;
  password: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  user: User;
}

// ----------------------------------------------------------------
// Devices
// ----------------------------------------------------------------
export interface Device {
  id: number;
  name: string;
  public_key: string;
  vpn_ip: string;
  description: string | null;
  owner_id: number;
  owner_username: string;
  created_at: string;
  last_seen: string | null;
  is_active: boolean;
}

export interface DeviceCreate {
  name: string;
  public_key: string;
  description?: string;
}

export interface DeviceStats {
  device_id: number;
  device_name: string;
  vpn_ip: string;
  bytes_sent: number;
  bytes_received: number;
  last_handshake: string | null;
  endpoint: string | null;
  connection_state: ConnectionState;
}

// ----------------------------------------------------------------
// VPN / WireGuard Status
// ----------------------------------------------------------------
export interface PeerStats {
  public_key: string;
  endpoint: string | null;
  allowed_ips: string[];
  latest_handshake: string | null;
  transfer_rx: number;
  transfer_tx: number;
  persistent_keepalive: number | null;
}

export interface PeerStatus {
  public_key: string;
  device_name: string | null;
  vpn_ip: string | null;
  endpoint: string | null;
  latest_handshake: string | null;
  transfer_rx: number;
  transfer_tx: number;
  is_connected: boolean;
}

export interface VpnStatus {
  interface_name: string;
  public_key: string;
  listen_port: number;
  vpn_cidr: string;
  peer_count: number;
  connected_peers: number;
  peers: PeerStatus[];
  is_running: boolean;
  uptime_seconds: number | null;
}

// ----------------------------------------------------------------
// System Info
// ----------------------------------------------------------------
export interface DiskInfo {
  path: string;
  total: number;
  used: number;
  free: number;
  percent: number;
}

export interface NetworkInterface {
  name: string;
  bytes_sent: number;
  bytes_recv: number;
  packets_sent: number;
  packets_recv: number;
}

export interface SystemInfo {
  cpu_percent: number;
  cpu_count: number;
  memory_total: number;
  memory_used: number;
  memory_percent: number;
  disk: DiskInfo;
  network_interfaces: NetworkInterface[];
  uptime_seconds: number;
  load_average: number[] | null;
  platform: string;
  python_version: string;
}

// ----------------------------------------------------------------
// Traffic / Metrics
// ----------------------------------------------------------------
export interface TrafficStats {
  bytes_sent: number;
  bytes_received: number;
  packets_sent: number;
  packets_received: number;
  timestamp: string;
}

export interface MetricPoint {
  timestamp: string;
  value: number;
}

export interface MetricHistory {
  metric: string;
  unit: string;
  points: MetricPoint[];
}

export interface TrafficHistoryPoint {
  timestamp: string;
  bytes_sent: number;
  bytes_received: number;
}

// ----------------------------------------------------------------
// Health / API responses
// ----------------------------------------------------------------
export interface HealthResponse {
  status: 'ok' | 'degraded' | 'error';
  version: string;
  timestamp: string;
  components: Record<string, ComponentHealth>;
}

export interface ComponentHealth {
  status: 'ok' | 'degraded' | 'error';
  message?: string;
  latency_ms?: number;
}

export interface ApiResponse<T> {
  data: T;
  message?: string;
  success: boolean;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface ApiError {
  detail: string;
  status_code?: number;
}

// ----------------------------------------------------------------
// UI helpers
// ----------------------------------------------------------------
export type BadgeVariant = 'connected' | 'disconnected' | 'warning' | 'info' | 'default';
export type ButtonVariant = 'primary' | 'secondary' | 'danger' | 'ghost';
export type SpinnerSize = 'xs' | 'sm' | 'md' | 'lg';

export interface NavItem {
  label: string;
  path: string;
  icon: string;
}

export interface TableColumn<T> {
  key: keyof T | string;
  header: string;
  render?: (row: T) => React.ReactNode;
  className?: string;
}
