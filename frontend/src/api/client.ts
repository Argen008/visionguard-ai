import { ApiClientError, isApiErrorBody } from './errors'
import {
  clearTokens,
  getAccessToken,
  getRefreshToken,
  getSelectedTenantId,
  setTokens,
} from './tokens'
import type { LoginResponse } from './types'

const LOOPBACK_HOSTS = new Set(['localhost', '127.0.0.1', '::1', '[::1]'])

export function isLoopbackHost(hostname: string): boolean {
  return LOOPBACK_HOSTS.has(hostname.trim().toLowerCase())
}

export function resolveApiBase(configured?: string | null, pageHostname?: string | null): string {
  const value = configured?.trim()
  if (!value) return '/api/v1'
  const trimmed = value.replace(/\/$/, '')
  const withPrefix = trimmed.endsWith('/api/v1') ? trimmed : `${trimmed}/api/v1`
  try {
    const url = new URL(withPrefix, 'http://visionguard.local')
    const pageHost = (pageHostname ?? (typeof window === 'undefined' ? '' : window.location.hostname)).trim()
    if (isLoopbackHost(url.hostname) && pageHost && !isLoopbackHost(pageHost)) {
      return '/api/v1'
    }
  } catch {
    return withPrefix
  }
  return withPrefix
}

export function getApiBase(): string {
  return resolveApiBase(import.meta.env.VITE_API_BASE_URL)
}

export function toQuery(params: Record<string, string | number | boolean | null | undefined>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '') continue
    search.set(key, String(value))
  }
  const encoded = search.toString()
  return encoded ? `?${encoded}` : ''
}

type RequestOptions = Omit<RequestInit, 'body'> & {
  body?: unknown
  auth?: boolean
  retryOnUnauthorized?: boolean
}

let refreshInFlight: Promise<boolean> | null = null
let onSessionExpired: (() => void) | null = null

export function setSessionExpiredHandler(handler: (() => void) | null): void {
  onSessionExpired = handler
}

async function parseError(response: Response): Promise<ApiClientError> {
  const requestId = response.headers.get('X-Request-ID')
  try {
    const payload: unknown = await response.json()
    if (isApiErrorBody(payload)) {
      return new ApiClientError(
        payload.error.message,
        response.status,
        payload.error.code,
        payload.error.details ?? {},
        payload.error.request_id || requestId,
      )
    }
  } catch {
    // Fall through to a generic error when the body is not JSON.
  }
  return new ApiClientError('Ошибка запроса', response.status, 'invalid_request', {}, requestId)
}

async function refreshTokens(): Promise<boolean> {
  const refreshToken = getRefreshToken()
  if (!refreshToken) return false
  const response = await fetch(`${getApiBase()}/auth/refresh`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh_token: refreshToken }),
  })
  if (!response.ok) {
    clearTokens()
    return false
  }
  const data = (await response.json()) as LoginResponse
  setTokens(data.access_token, data.refresh_token)
  return true
}

async function ensureRefresh(): Promise<boolean> {
  if (!refreshInFlight) {
    refreshInFlight = refreshTokens().finally(() => {
      refreshInFlight = null
    })
  }
  return refreshInFlight
}

function buildHeaders(options: RequestOptions): Headers {
  const headers = new Headers(options.headers)
  if (options.body !== undefined && !(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  if (options.auth !== false) {
    const token = getAccessToken()
    if (token) headers.set('Authorization', `Bearer ${token}`)
    const tenantId = getSelectedTenantId()
    if (tenantId) headers.set('X-Tenant-ID', tenantId)
  }
  return headers
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { body, retryOnUnauthorized = true, ...init } = options
  const response = await fetch(`${getApiBase()}${path}`, {
    ...init,
    headers: buildHeaders(options),
    body: body === undefined ? undefined : body instanceof FormData ? body : JSON.stringify(body),
  })

  if (response.status === 401 && retryOnUnauthorized && options.auth !== false) {
    const refreshed = await ensureRefresh()
    if (refreshed) {
      return apiRequest<T>(path, { ...options, retryOnUnauthorized: false })
    }
    onSessionExpired?.()
    throw await parseError(response)
  }

  if (response.status === 204) {
    return undefined as T
  }

  if (!response.ok) {
    throw await parseError(response)
  }

  if (response.status === 205) {
    return undefined as T
  }

  const contentType = response.headers.get('Content-Type') || ''
  if (contentType.includes('application/json')) {
    return (await response.json()) as T
  }
  return undefined as T
}

export async function apiBlob(path: string, options: RequestOptions = {}): Promise<Blob> {
  const { body, retryOnUnauthorized = true, ...init } = options
  const response = await fetch(`${getApiBase()}${path}`, {
    ...init,
    headers: buildHeaders(options),
    body: body === undefined ? undefined : JSON.stringify(body),
  })

  if (response.status === 401 && retryOnUnauthorized && options.auth !== false) {
    const refreshed = await ensureRefresh()
    if (refreshed) {
      return apiBlob(path, { ...options, retryOnUnauthorized: false })
    }
    onSessionExpired?.()
    throw await parseError(response)
  }

  if (!response.ok) {
    throw await parseError(response)
  }
  return response.blob()
}

export function resolveMediaUrl(url: string): string {
  if (url.startsWith('http://') || url.startsWith('https://')) return url
  if (url.startsWith('/api/v1')) {
    const base = getApiBase()
    if (base === '/api/v1') return url
    return `${base.replace(/\/api\/v1$/, '')}${url}`
  }
  return `${getApiBase()}${url.startsWith('/') ? url : `/${url}`}`
}
