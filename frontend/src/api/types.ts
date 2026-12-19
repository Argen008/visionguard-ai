export type Role = 'superadmin' | 'company_admin' | 'operator' | 'viewer'
export type CameraVendor = 'hikvision' | 'dahua' | 'onvif' | 'generic_rtsp'
export type DeviceType = 'ip_camera' | 'dvr' | 'nvr'
export type StreamProfile = 'sub' | 'main'
export type CameraStatus = 'unknown' | 'online' | 'offline' | 'reconnecting' | 'auth_failed'
export type EventType =
  | 'person_detected'
  | 'zone_intrusion'
  | 'after_hours_presence'
  | 'loitering'
  | 'line_crossed'
  | 'camera_offline'
  | 'camera_online'
export type Severity = 'info' | 'warning' | 'critical'
export type EventStatus = 'new' | 'acknowledged' | 'false_positive'
export type EventSource = 'live' | 'test'
export type RuleType = 'intrusion' | 'presence' | 'loitering' | 'line_cross' | 'count'
export type MediaKind = 'snapshot' | 'clip'
export type ReportType = 'daily' | 'weekly'
export type ReportStatus = 'pending' | 'ready' | 'failed' | 'sent'
export type ActorType = 'user' | 'service' | 'system'

export interface ApiErrorBody {
  error: {
    code: string
    message: string
    details: Record<string, unknown>
    request_id: string
  }
}

export interface Paginated<T> {
  items: T[]
  page: number
  page_size: number
  total: number
}

export interface LoginRequest {
  email: string
  password: string
  tenant_slug?: string | null
}

export interface LoginResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

export interface MeResponse {
  id: string
  tenant_id: string | null
  email: string
  full_name: string
  role: Role
  is_active: boolean
}

export interface Tenant {
  id: string
  name: string
  slug: string
  timezone: string
  is_active: boolean
  retention_days: number
  created_at: string
  updated_at: string
}

export interface TenantCreate {
  name: string
  slug: string
  timezone?: string
  retention_days?: number
}

export interface TenantUpdate {
  name?: string
  timezone?: string
  is_active?: boolean
  retention_days?: number
}

export interface User {
  id: string
  tenant_id: string | null
  email: string
  full_name: string
  role: Role
  is_active: boolean
  last_login_at: string | null
  created_at: string
  updated_at: string
}

export interface UserCreate {
  email: string
  password: string
  full_name: string
  role: Role
}

export interface UserUpdate {
  email?: string
  password?: string
  full_name?: string
  role?: Role
  is_active?: boolean
}

export interface Camera {
  id: string
  tenant_id: string
  name: string
  location: string
  vendor: CameraVendor
  device_type: DeviceType
  host: string
  rtsp_port: number
  onvif_port: number
  channel: number | null
  stream_profile: StreamProfile
  rtsp_path: string | null
  username: string
  has_password: boolean
  analysis_fps: number
  is_enabled: boolean
  status: CameraStatus
  last_seen_at: string | null
  created_at: string
  updated_at: string
}

export interface CameraCreate {
  name: string
  location?: string
  vendor: CameraVendor
  device_type?: DeviceType
  host: string
  rtsp_port?: number
  onvif_port?: number
  channel?: number | null
  stream_profile?: StreamProfile
  rtsp_path?: string | null
  username: string
  password: string
  analysis_fps?: number
}

export interface CameraUpdate {
  name?: string
  location?: string
  vendor?: CameraVendor
  device_type?: DeviceType
  host?: string
  rtsp_port?: number
  onvif_port?: number
  channel?: number | null
  stream_profile?: StreamProfile
  rtsp_path?: string | null
  username?: string
  password?: string
  analysis_fps?: number
  is_enabled?: boolean
}

export interface DiscoverOnvifRequest {
  timeout_seconds?: number
  network_cidr?: string | null
}

export interface OnvifDevice {
  host: string
  onvif_port: number
  manufacturer: string | null
  model: string | null
  xaddr: string | null
}

export interface DiscoverOnvifResponse {
  devices: OnvifDevice[]
  scanned_at: string
}

export interface StreamInfo {
  codec: string | null
  width: number | null
  height: number | null
  fps: number | null
}

export interface TestConnectionResponse {
  camera_id: string
  success: boolean
  status: CameraStatus
  stream: StreamInfo | null
  latency_ms: number | null
  error_code: string | null
  checked_at: string
}

export interface CameraHealth {
  camera_id: string
  status: CameraStatus
  last_frame_at: string | null
  reconnect_count: number
  measured_fps: number
  last_error: string | null
  updated_at: string | null
}

export interface ZoneSchedule {
  days?: number[]
  from?: string
  to?: string
}

export interface DetectionZone {
  id: string
  tenant_id: string
  camera_id: string
  name: string
  polygon: number[][]
  rule_type: RuleType
  schedule: ZoneSchedule | null
  params: Record<string, unknown>
  is_enabled: boolean
  created_at: string
  updated_at: string
}

export interface ZoneCreate {
  name: string
  polygon: number[][]
  rule_type: RuleType
  schedule?: ZoneSchedule | null
  params?: Record<string, unknown>
  is_enabled?: boolean
}

export interface ZoneUpdate {
  name?: string
  polygon?: number[][]
  rule_type?: RuleType
  schedule?: ZoneSchedule | null
  params?: Record<string, unknown>
  is_enabled?: boolean
}

export interface MediaRef {
  id: string
  kind: MediaKind | string
}

export interface EventItem {
  id: string
  tenant_id: string
  camera_id: string
  camera_name: string | null
  zone_id: string | null
  zone_name: string | null
  event_type: EventType
  severity: Severity
  occurred_at: string
  ended_at: string | null
  track_ids: number[]
  person_count: number | null
  confidence: number | null
  status: EventStatus
  source: EventSource
  media: MediaRef[]
  metadata: Record<string, unknown>
  created_at: string
}

export interface AcknowledgeRequest {
  status: 'acknowledged' | 'false_positive'
  comment?: string | null
}

export interface SignedUrlResponse {
  url: string
  expires_at: number
}

export interface AnalyticsSummary {
  period: { from: string; to: string }
  total_events: number
  by_type: Record<string, number>
  by_severity: Record<string, number>
  by_camera: Array<{ camera_id: string; camera_name: string; events: number }>
  by_hour: Array<{ hour: number; events: number }>
  by_day: Array<{ date: string; events: number }>
  acknowledged: number
  false_positive: number
}

export interface Report {
  id: string
  tenant_id: string
  report_type: ReportType | string
  period_start: string
  period_end: string
  timezone: string
  status: ReportStatus | string
  data: {
    total_events?: number
    by_type?: Record<string, number>
    by_camera?: Array<{ camera_id: string; camera_name: string; events: number }>
    peak_hour?: number | null
    camera_downtime?: Array<{ camera_id: string; offline_minutes: number }>
    comparison_previous_period_pct?: number | null
    [key: string]: unknown
  }
  generated_at: string | null
}

export interface TelegramSubscription {
  id: string
  chat_id: string
  chat_title: string | null
  notify_events: boolean
  notify_daily: boolean
  notify_weekly: boolean
  min_severity: Severity
  camera_ids: string[] | null
  is_active: boolean
  linked_at: string | null
}

export interface TelegramSettings {
  tenant_id: string
  is_enabled: boolean
  bot_username: string | null
  language: string
  daily_report_time: string
  weekly_report_day: number
  weekly_report_time: string
  send_snapshot: boolean
  send_clip: boolean
  subscriptions: TelegramSubscription[]
}

export interface TelegramSettingsUpdate {
  is_enabled?: boolean
  language?: string
  daily_report_time?: string
  weekly_report_day?: number
  weekly_report_time?: string
  send_snapshot?: boolean
  send_clip?: boolean
}

export interface TelegramLinkCode {
  code: string
  expires_at: string
}

export interface TelegramTestNotification {
  success: boolean
  sent_at: string | null
  error: string | null
  note?: string
}

export interface AuditLog {
  id: string
  tenant_id: string | null
  actor_user_id: string | null
  actor_type: ActorType | string
  action: string
  resource_type: string | null
  resource_id: string | null
  ip_address: string | null
  details: Record<string, unknown>
  created_at: string | null
}

export interface HealthResponse {
  status: string
  version: string
  db: string
  time: string
}

export interface MetricsResponse {
  cameras_total: number
  cameras_online: number
  events_last_hour: number
  cv: { avg_inference_ms: number | null; analysis_fps: number | null; frames_dropped: number | null }
  system: { cpu_percent: number | null; ram_used_mb: number | null }
  queues: { frame_queue_size: number | null; notification_backlog: number | null }
}

export interface ListQuery {
  page?: number
  page_size?: number
  sort?: string
}
