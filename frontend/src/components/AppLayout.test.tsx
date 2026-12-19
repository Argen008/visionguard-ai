import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AppLayout } from './AppLayout'

const logout = vi.fn()

vi.mock('../auth/AuthContext', () => ({
  useAuth: () => ({
    user: {
      id: 'user-1',
      tenant_id: 'tenant-1',
      email: 'admin@example.kg',
      full_name: 'Администратор',
      role: 'company_admin',
      is_active: true,
    },
    logout,
    tenants: [],
    selectedTenantId: 'tenant-1',
    selectTenant: vi.fn(),
  }),
}))

function renderLayout() {
  return render(
    <MemoryRouter>
      <Routes>
        <Route element={<AppLayout />}>
          <Route path="/" element={<p>Страница обзора</p>} />
          <Route path="/telegram" element={<p>Страница Telegram</p>} />
        </Route>
      </Routes>
    </MemoryRouter>,
  )
}

describe('mobile navigation', () => {
  beforeEach(() => {
    logout.mockReset()
  })

  it('shows the bottom bar labels used on phones', () => {
    renderLayout()
    expect(screen.getByRole('navigation', { name: 'Основная навигация' })).toBeInTheDocument()
    expect(screen.getAllByRole('link', { name: 'Обзор' }).length).toBeGreaterThan(0)
    expect(screen.getByRole('link', { name: 'Камеры' })).toBeInTheDocument()
    expect(screen.getAllByRole('link', { name: 'События' }).length).toBeGreaterThan(0)
    expect(screen.getByRole('link', { name: 'Отчёты' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Ещё' })).toBeInTheDocument()
  })

  it('opens the More sheet with RBAC links, install, and logout', async () => {
    const user = userEvent.setup()
    renderLayout()
    await user.click(screen.getByRole('button', { name: 'Ещё' }))
    expect(screen.getByRole('dialog', { name: 'Дополнительное меню' })).toBeInTheDocument()
    expect(screen.getAllByRole('link', { name: 'Telegram' }).length).toBeGreaterThan(0)
    expect(screen.getAllByRole('link', { name: 'Пользователи' }).length).toBeGreaterThan(0)
    expect(screen.getByRole('link', { name: 'Аудит' })).toBeInTheDocument()
    expect(screen.getAllByRole('button', { name: 'Установить приложение' }).length).toBeGreaterThan(0)
    await user.click(screen.getByRole('button', { name: 'Выход' }))
    expect(logout).toHaveBeenCalled()
  })
})
