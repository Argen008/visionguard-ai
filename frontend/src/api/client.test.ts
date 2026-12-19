import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { apiRequest, resolveApiBase } from './client'
import { ApiClientError } from './errors'
import { clearSession, getAccessToken, setTokens } from './tokens'

function jsonResponse(body: unknown, status = 200, headers: Record<string, string> = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', 'X-Request-ID': 'req_test', ...headers },
  })
}

describe('API client', () => {
  beforeEach(() => {
    clearSession()
    vi.stubGlobal('fetch', vi.fn())
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    clearSession()
  })

  it('parses the standard error envelope', async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      jsonResponse(
        {
          error: {
            code: 'invalid_credentials',
            message: 'Invalid credentials',
            details: {},
            request_id: 'req_test',
          },
        },
        401,
      ),
    )

    await expect(apiRequest('/auth/login', { method: 'POST', body: { email: 'a', password: 'b' }, auth: false })).rejects.toMatchObject({
      name: 'ApiClientError',
      code: 'invalid_credentials',
      status: 401,
    } satisfies Partial<ApiClientError>)
  })

  it('refreshes the access token after 401 and retries the request', async () => {
    setTokens('expired-access', 'refresh-token')
    vi.mocked(fetch)
      .mockResolvedValueOnce(
        jsonResponse(
          { error: { code: 'token_expired', message: 'Access token expired', details: {}, request_id: 'req_1' } },
          401,
        ),
      )
      .mockResolvedValueOnce(
        jsonResponse({
          access_token: 'new-access',
          refresh_token: 'new-refresh',
          token_type: 'bearer',
          expires_in: 900,
        }),
      )
      .mockResolvedValueOnce(jsonResponse({ id: 'user-1', email: 'admin@example.kg' }))

    const result = await apiRequest<{ id: string }>('/auth/me')
    expect(result.id).toBe('user-1')
    expect(getAccessToken()).toBe('new-access')
    expect(fetch).toHaveBeenCalledTimes(3)
    const refreshCall = vi.mocked(fetch).mock.calls[1]
    expect(String(refreshCall[0])).toContain('/auth/refresh')
  })
})

describe('API base URL', () => {
  it('defaults to same-origin /api/v1 when VITE_API_BASE_URL is empty', () => {
    expect(resolveApiBase('', '192.168.1.20')).toBe('/api/v1')
    expect(resolveApiBase(undefined, 'localhost')).toBe('/api/v1')
  })

  it('honors an explicit non-loopback VITE_API_BASE_URL', () => {
    expect(resolveApiBase('https://vg.example.kg', 'vg.example.kg')).toBe('https://vg.example.kg/api/v1')
    expect(resolveApiBase('https://vg.example.kg/api/v1', 'phone.local')).toBe('https://vg.example.kg/api/v1')
  })

  it('does not send a phone to its own localhost when the page is opened over LAN', () => {
    expect(resolveApiBase('http://localhost:8000', '192.168.0.15')).toBe('/api/v1')
    expect(resolveApiBase('http://127.0.0.1:8000/api/v1', '10.0.0.8')).toBe('/api/v1')
    expect(resolveApiBase('http://localhost:8000', 'localhost')).toBe('http://localhost:8000/api/v1')
  })
})
