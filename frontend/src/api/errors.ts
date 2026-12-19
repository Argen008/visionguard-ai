import type { ApiErrorBody } from './types'

export class ApiClientError extends Error {
  readonly status: number
  readonly code: string
  readonly details: Record<string, unknown>
  readonly requestId: string | null

  constructor(
    message: string,
    status: number,
    code: string,
    details: Record<string, unknown> = {},
    requestId: string | null = null,
  ) {
    super(message)
    this.name = 'ApiClientError'
    this.status = status
    this.code = code
    this.details = details
    this.requestId = requestId
  }
}

export function isApiErrorBody(value: unknown): value is ApiErrorBody {
  if (!value || typeof value !== 'object') return false
  const error = (value as { error?: unknown }).error
  if (!error || typeof error !== 'object') return false
  const body = error as { code?: unknown; message?: unknown }
  return typeof body.code === 'string' && typeof body.message === 'string'
}

const ERROR_MESSAGES: Record<string, string> = {
  invalid_credentials: 'Неверный email или пароль',
  unauthorized: 'Требуется вход в систему',
  token_expired: 'Сессия истекла, войдите снова',
  forbidden: 'Недостаточно прав',
  role_required: 'Недостаточно прав для этого действия',
  tenant_mismatch: 'Компания в запросе не совпадает с учётной записью',
  rate_limited: 'Слишком много попыток. Подождите и повторите',
  validation_error: 'Проверьте заполнение полей',
  invalid_request: 'Некорректный запрос',
  not_found: 'Объект не найден',
  camera_not_found: 'Камера не найдена',
  event_not_found: 'Событие не найдено',
  media_not_found: 'Медиафайл не найден',
  conflict: 'Такая запись уже существует',
  internal_error: 'Внутренняя ошибка сервера',
  service_unavailable: 'Сервис временно недоступен',
}

export function errorMessage(error: unknown, fallback = 'Не удалось выполнить запрос'): string {
  if (error instanceof ApiClientError) {
    return ERROR_MESSAGES[error.code] || error.message || fallback
  }
  if (error instanceof Error && error.message) return error.message
  return fallback
}
