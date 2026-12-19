import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { apiRequest } from './client'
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
