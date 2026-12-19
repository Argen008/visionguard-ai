import { apiBlob, apiRequest, resolveMediaUrl, toQuery } from './client'
import type {
  AcknowledgeRequest,
  AnalyticsSummary,
  AuditLog,
  Camera,
  CameraCreate,
  CameraHealth,
  CameraUpdate,
  DetectionZone,
  DiscoverOnvifRequest,
  DiscoverOnvifResponse,
  EventItem,
  HealthResponse,
  ListQuery,
  LoginRequest,
  LoginResponse,
  MeResponse,
  MetricsResponse,
  Paginated,
  Report,
  SignedUrlResponse,
  TelegramLinkCode,
  TelegramSettings,
  TelegramSettingsUpdate,
  TelegramTestNotification,
  Tenant,
  TenantCreate,
  TenantUpdate,
  TestConnectionResponse,
  User,
  UserCreate,
  UserUpdate,
  ZoneCreate,
  ZoneUpdate,
} from './types'

export const api = {
  login(payload: LoginRequest) {
    return apiRequest<LoginResponse>('/auth/login', { method: 'POST', body: payload, auth: false })
  },
  refresh(refreshToken: string) {
    return apiRequest<LoginResponse>('/auth/refresh', {
      method: 'POST',
      body: { refresh_token: refreshToken },
      auth: false,
    })
  },
  logout(refreshToken: string) {
    return apiRequest<void>('/auth/logout', { method: 'POST', body: { refresh_token: refreshToken } })
  },
  me() {
    return apiRequest<MeResponse>('/auth/me')
  },
  health() {
    return apiRequest<HealthResponse>('/health', { auth: false })
  },
  metrics() {
    return apiRequest<MetricsResponse>('/metrics')
  },
  listTenants(query: ListQuery = {}) {
    return apiRequest<Paginated<Tenant>>(`/tenants${toQuery({ page: query.page ?? 1, page_size: query.page_size ?? 50 })}`)
  },
  createTenant(payload: TenantCreate) {
    return apiRequest<Tenant>('/tenants', { method: 'POST', body: payload })
  },
  getTenant(tenantId: string) {
    return apiRequest<Tenant>(`/tenants/${tenantId}`)
  },
  updateTenant(tenantId: string, payload: TenantUpdate) {
    return apiRequest<Tenant>(`/tenants/${tenantId}`, { method: 'PATCH', body: payload })
  },
  listUsers(query: ListQuery = {}) {
    return apiRequest<Paginated<User>>(`/users${toQuery({ page: query.page ?? 1, page_size: query.page_size ?? 50 })}`)
  },
  createUser(payload: UserCreate) {
    return apiRequest<User>('/users', { method: 'POST', body: payload })
  },
  updateUser(userId: string, payload: UserUpdate) {
    return apiRequest<User>(`/users/${userId}`, { method: 'PATCH', body: payload })
  },
  deleteUser(userId: string) {
    return apiRequest<void>(`/users/${userId}`, { method: 'DELETE' })
  },
  listCameras(query: ListQuery & { status?: string; is_enabled?: boolean; vendor?: string } = {}) {
    return apiRequest<Paginated<Camera>>(
      `/cameras${toQuery({
        page: query.page ?? 1,
        page_size: query.page_size ?? 50,
        status: query.status,
        is_enabled: query.is_enabled,
        vendor: query.vendor,
      })}`,
    )
  },
  createCamera(payload: CameraCreate) {
    return apiRequest<Camera>('/cameras', { method: 'POST', body: payload })
  },
  getCamera(cameraId: string) {
    return apiRequest<Camera>(`/cameras/${cameraId}`)
  },
  updateCamera(cameraId: string, payload: CameraUpdate) {
    return apiRequest<Camera>(`/cameras/${cameraId}`, { method: 'PATCH', body: payload })
  },
  deleteCamera(cameraId: string) {
    return apiRequest<void>(`/cameras/${cameraId}`, { method: 'DELETE' })
  },
  discoverOnvif(payload: DiscoverOnvifRequest) {
    return apiRequest<DiscoverOnvifResponse>('/cameras/discover-onvif', { method: 'POST', body: payload })
  },
  testConnection(cameraId: string) {
    return apiRequest<TestConnectionResponse>(`/cameras/${cameraId}/test-connection`, { method: 'POST' })
  },
  cameraHealth(cameraId: string) {
    return apiRequest<CameraHealth>(`/cameras/${cameraId}/health`)
  },
  listZones(cameraId: string) {
    return apiRequest<Paginated<DetectionZone>>(`/cameras/${cameraId}/zones`)
  },
  createZone(cameraId: string, payload: ZoneCreate) {
    return apiRequest<DetectionZone>(`/cameras/${cameraId}/zones`, { method: 'POST', body: payload })
  },
  updateZone(cameraId: string, zoneId: string, payload: ZoneUpdate) {
    return apiRequest<DetectionZone>(`/cameras/${cameraId}/zones/${zoneId}`, { method: 'PATCH', body: payload })
  },
  deleteZone(cameraId: string, zoneId: string) {
    return apiRequest<void>(`/cameras/${cameraId}/zones/${zoneId}`, { method: 'DELETE' })
  },
  listEvents(
    query: ListQuery & {
      camera_id?: string
      zone_id?: string
      event_type?: string
      severity?: string
      status?: string
      from?: string
      to?: string
    } = {},
  ) {
    return apiRequest<Paginated<EventItem>>(
      `/events${toQuery({
        page: query.page ?? 1,
        page_size: query.page_size ?? 20,
        sort: query.sort ?? '-occurred_at',
        camera_id: query.camera_id,
        zone_id: query.zone_id,
        event_type: query.event_type,
        severity: query.severity,
        status: query.status,
        from: query.from,
        to: query.to,
      })}`,
    )
  },
  getEvent(eventId: string) {
    return apiRequest<EventItem>(`/events/${eventId}`)
  },
  acknowledgeEvent(eventId: string, payload: AcknowledgeRequest) {
    return apiRequest<EventItem>(`/events/${eventId}/acknowledge`, { method: 'POST', body: payload })
  },
  signedMediaUrl(mediaId: string) {
    return apiRequest<SignedUrlResponse>(`/media/${mediaId}/signed-url`)
  },
  async mediaSrc(mediaId: string) {
    const signed = await api.signedMediaUrl(mediaId)
    return resolveMediaUrl(signed.url)
  },
  analyticsSummary(query: { from?: string; to?: string; camera_id?: string } = {}) {
    return apiRequest<AnalyticsSummary>(`/analytics/summary${toQuery(query)}`)
  },
  dailyReport(date: string) {
    return apiRequest<Report>(`/reports/daily${toQuery({ date })}`)
  },
  weeklyReport(weekStart: string) {
    return apiRequest<Report>(`/reports/weekly${toQuery({ week_start: weekStart })}`)
  },
  exportReport(reportId: string, format: 'pdf' | 'csv') {
    return apiBlob(`/reports/${reportId}/export${toQuery({ format })}`)
  },
  telegramSettings() {
    return apiRequest<TelegramSettings>('/telegram/settings')
  },
  updateTelegramSettings(payload: TelegramSettingsUpdate) {
    return apiRequest<TelegramSettings>('/telegram/settings', { method: 'PATCH', body: payload })
  },
  createTelegramLinkCode() {
    return apiRequest<TelegramLinkCode>('/telegram/link-code', { method: 'POST' })
  },
  deleteTelegramSubscription(subscriptionId: string) {
    return apiRequest<void>(`/telegram/subscriptions/${subscriptionId}`, { method: 'DELETE' })
  },
  testTelegramNotification(subscriptionId: string) {
    return apiRequest<TelegramTestNotification>('/telegram/test-notification', {
      method: 'POST',
      body: { subscription_id: subscriptionId },
    })
  },
  listAuditLogs(
    query: ListQuery & {
      actor_user_id?: string
      action?: string
      resource_type?: string
      from?: string
      to?: string
    } = {},
  ) {
    return apiRequest<Paginated<AuditLog>>(
      `/audit-logs${toQuery({
        page: query.page ?? 1,
        page_size: query.page_size ?? 20,
        actor_user_id: query.actor_user_id,
        action: query.action,
        resource_type: query.resource_type,
        from: query.from,
        to: query.to,
      })}`,
    )
  },
}
