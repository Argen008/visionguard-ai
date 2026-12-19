import type {
  CameraStatus,
  CameraVendor,
  DeviceType,
  EventStatus,
  EventType,
  Role,
  RuleType,
  Severity,
  StreamProfile,
} from '../api/types'

export const ROLE_LABELS: Record<Role, string> = {
  superadmin: 'Суперадмин',
  company_admin: 'Администратор',
  operator: 'Оператор',
  viewer: 'Наблюдатель',
}

export const VENDOR_LABELS: Record<CameraVendor, string> = {
  hikvision: 'Hikvision',
  dahua: 'Dahua',
  onvif: 'ONVIF',
  generic_rtsp: 'Generic RTSP',
}

export const DEVICE_LABELS: Record<DeviceType, string> = {
  ip_camera: 'IP-камера',
  dvr: 'DVR',
  nvr: 'NVR',
}

export const STREAM_LABELS: Record<StreamProfile, string> = {
  sub: 'Субпоток',
  main: 'Основной поток',
}

export const CAMERA_STATUS_LABELS: Record<CameraStatus, string> = {
  unknown: 'Неизвестно',
  online: 'В сети',
  offline: 'Не в сети',
  reconnecting: 'Переподключение',
  auth_failed: 'Ошибка авторизации',
}

export const EVENT_TYPE_LABELS: Record<EventType, string> = {
  person_detected: 'Обнаружен человек',
  zone_intrusion: 'Вторжение в зону',
  after_hours_presence: 'Присутствие вне часов',
  loitering: 'Длительное пребывание',
  line_crossed: 'Пересечение линии',
  camera_offline: 'Камера offline',
  camera_online: 'Камера online',
}

export const SEVERITY_LABELS: Record<Severity, string> = {
  info: 'Инфо',
  warning: 'Предупреждение',
  critical: 'Критично',
}

export const EVENT_STATUS_LABELS: Record<EventStatus, string> = {
  new: 'Новое',
  acknowledged: 'Подтверждено',
  false_positive: 'Ложное',
}

export const RULE_TYPE_LABELS: Record<RuleType, string> = {
  intrusion: 'Вторжение',
  presence: 'Присутствие',
  loitering: 'Задержка',
  line_cross: 'Пересечение линии',
  count: 'Подсчёт',
}

export function cameraHealthBucket(status: CameraStatus): 'online' | 'degraded' | 'offline' {
  if (status === 'online') return 'online'
  if (status === 'offline') return 'offline'
  return 'degraded'
}

export const HEALTH_BUCKET_LABELS = {
  online: 'В сети',
  degraded: 'Нестабильно',
  offline: 'Не в сети',
} as const
