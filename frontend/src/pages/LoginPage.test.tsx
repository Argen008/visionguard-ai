import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AuthProvider } from '../auth/AuthContext'
import { clearSession } from '../api/tokens'
import { LoginPage } from './LoginPage'

function renderLogin() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <AuthProvider>
        <MemoryRouter>
          <LoginPage />
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  )
}

describe('auth flow', () => {
  beforeEach(() => {
    clearSession()
    vi.stubGlobal('fetch', vi.fn())
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    clearSession()
  })

  it('shows an error when credentials are rejected', async () => {
    vi.mocked(fetch).mockResolvedValue(
      new Response(
        JSON.stringify({
          error: { code: 'invalid_credentials', message: 'Invalid credentials', details: {}, request_id: 'req_1' },
        }),
        { status: 401, headers: { 'Content-Type': 'application/json' } },
      ),
    )

    const user = userEvent.setup()
    renderLogin()
    await user.type(screen.getByLabelText('Email'), 'admin@example.kg')
    await user.type(screen.getByLabelText('Пароль'), 'wrong-password')
    await user.click(screen.getByRole('button', { name: 'Войти' }))
    expect(await screen.findByText('Неверный email или пароль')).toBeInTheDocument()
  })

  it('stores tokens after a successful login', async () => {
    vi.mocked(fetch).mockImplementation(async (input) => {
      const url = String(input)
      if (url.includes('/auth/login')) {
        return new Response(
          JSON.stringify({
            access_token: 'access',
            refresh_token: 'refresh',
            token_type: 'bearer',
            expires_in: 900,
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        )
      }
      if (url.includes('/auth/me')) {
        return new Response(
          JSON.stringify({
            id: 'user-1',
            tenant_id: 'tenant-1',
            email: 'admin@example.kg',
            full_name: 'Администратор',
            role: 'company_admin',
            is_active: true,
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        )
      }
      return new Response('{}', { status: 404 })
    })

    const user = userEvent.setup()
    renderLogin()
    await user.type(screen.getByLabelText('Email'), 'admin@example.kg')
    await user.type(screen.getByLabelText('Пароль'), 'ChangeMeNow!123')
    await user.click(screen.getByRole('button', { name: 'Войти' }))
    expect(sessionStorage.getItem('vg.access_token')).toBe('access')
  })
})
