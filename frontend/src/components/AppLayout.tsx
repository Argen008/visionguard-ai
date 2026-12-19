import { useEffect, useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../auth/AuthContext'
import { ROLE_LABELS } from '../lib/labels'
import {
  canManageTelegram,
  canManageTenants,
  canManageUsers,
  canViewAudit,
} from '../lib/rbac'
import { InstallAppButton, InstallBanner } from './InstallBanner'
import { Button, Select } from './ui'

const desktopLinkClass = ({ isActive }: { isActive: boolean }) =>
  `block min-h-11 rounded-lg px-3 py-2 text-sm ${isActive ? 'bg-teal-500/15 text-teal-200' : 'text-slate-300 hover:bg-slate-800'}`

const bottomLinkClass = ({ isActive }: { isActive: boolean }) =>
  `flex min-h-11 min-w-11 flex-1 flex-col items-center justify-center gap-0.5 px-1 text-[11px] leading-none ${
    isActive ? 'text-teal-300' : 'text-slate-400'
  }`

export function AppLayout() {
  const { user, logout, tenants, selectedTenantId, selectTenant } = useAuth()
  const [moreOpen, setMoreOpen] = useState(false)

  useEffect(() => {
    if (!moreOpen) return
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') setMoreOpen(false)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [moreOpen])

  if (!user) return null

  const moreActive = moreOpen

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[240px_1fr]">
      <aside className="hidden border-r border-slate-800 bg-[#0a1624] p-4 lg:block">
        <div className="mb-6">
          <p className="text-xs uppercase tracking-[0.2em] text-teal-300">VisionGuard AI</p>
          <h1 className="mt-1 text-lg font-semibold text-white">Панель наблюдения</h1>
        </div>
        <nav className="space-y-1">
          <NavLink to="/" end className={desktopLinkClass}>
            Обзор
          </NavLink>
          <NavLink to="/cameras" className={desktopLinkClass}>
            Камеры и регистраторы
          </NavLink>
          <NavLink to="/events" className={desktopLinkClass}>
            События
          </NavLink>
          <NavLink to="/analytics" className={desktopLinkClass}>
            Аналитика и отчёты
          </NavLink>
          {canManageTelegram(user.role) ? (
            <NavLink to="/telegram" className={desktopLinkClass}>
              Telegram
            </NavLink>
          ) : null}
          {canManageUsers(user.role) ? (
            <NavLink to="/users" className={desktopLinkClass}>
              Пользователи
            </NavLink>
          ) : null}
          {canViewAudit(user.role) ? (
            <NavLink to="/audit" className={desktopLinkClass}>
              Журнал аудита
            </NavLink>
          ) : null}
          {canManageTenants(user.role) ? (
            <NavLink to="/tenants" className={desktopLinkClass}>
              Компании
            </NavLink>
          ) : null}
        </nav>
        <div className="mt-8 space-y-3 border-t border-slate-800 pt-4 text-sm">
          <p className="text-slate-200">{user.full_name}</p>
          <p className="text-slate-400">{ROLE_LABELS[user.role]}</p>
          {user.role === 'superadmin' ? (
            <Select
              value={selectedTenantId ?? ''}
              onChange={(event) => selectTenant(event.target.value || null)}
            >
              <option value="">Выберите компанию</option>
              {tenants.map((tenant) => (
                <option key={tenant.id} value={tenant.id}>
                  {tenant.name}
                </option>
              ))}
            </Select>
          ) : null}
          <InstallAppButton />
          <Button variant="secondary" className="min-h-11 w-full" onClick={() => void logout()}>
            Выйти
          </Button>
        </div>
      </aside>

      <div className="flex min-h-dvh flex-col">
        <header className="sticky top-0 z-30 border-b border-slate-800 bg-[#0a1624]/95 px-4 py-3 pt-[max(0.75rem,env(safe-area-inset-top))] lg:hidden">
          <p className="text-xs uppercase tracking-[0.2em] text-teal-300">VisionGuard AI</p>
          <h1 className="text-base font-semibold text-white">Панель наблюдения</h1>
        </header>
        <main className="flex-1 overflow-x-hidden p-4 pb-[calc(5.5rem+env(safe-area-inset-bottom))] lg:p-6 lg:pb-6">
          <InstallBanner />
          {user.role === 'superadmin' && !selectedTenantId ? (
            <div className="mb-4 rounded-xl border border-amber-500/30 bg-amber-950/30 px-4 py-3 text-sm text-amber-100">
              <span className="lg:hidden">Для работы с камерами, событиями и отчётами выберите компанию в меню «Ещё».</span>
              <span className="hidden lg:inline">Для работы с камерами, событиями и отчётами выберите компанию в боковой панели.</span>
            </div>
          ) : null}
          <Outlet />
        </main>
      </div>

      <nav
        className="fixed inset-x-0 bottom-0 z-40 border-t border-slate-800 bg-[#0a1624]/95 pb-[env(safe-area-inset-bottom)] lg:hidden"
        aria-label="Основная навигация"
      >
        <div className="flex">
          <NavLink to="/" end className={bottomLinkClass}>
            Обзор
          </NavLink>
          <NavLink to="/cameras" className={bottomLinkClass}>
            Камеры
          </NavLink>
          <NavLink to="/events" className={bottomLinkClass}>
            События
          </NavLink>
          <NavLink to="/analytics" className={bottomLinkClass}>
            Отчёты
          </NavLink>
          <button
            type="button"
            className={`flex min-h-11 min-w-11 flex-1 flex-col items-center justify-center gap-0.5 px-1 text-[11px] leading-none ${
              moreActive ? 'text-teal-300' : 'text-slate-400'
            }`}
            onClick={() => setMoreOpen(true)}
          >
            Ещё
          </button>
        </div>
      </nav>

      {moreOpen ? (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label="Дополнительное меню">
          <button type="button" className="absolute inset-0 bg-black/60" aria-label="Закрыть меню" onClick={() => setMoreOpen(false)} />
          <div className="absolute inset-x-0 bottom-0 max-h-[85dvh] overflow-auto rounded-t-2xl border border-slate-700 bg-[#0d1b2a] p-4 pb-[calc(1rem+env(safe-area-inset-bottom))]">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-lg font-semibold text-white">Ещё</h2>
              <Button variant="ghost" className="min-h-11" onClick={() => setMoreOpen(false)}>
                Закрыть
              </Button>
            </div>
            <p className="text-sm text-slate-200">{user.full_name}</p>
            <p className="mb-3 text-xs text-slate-400">{ROLE_LABELS[user.role]}</p>
            {user.role === 'superadmin' ? (
              <div className="mb-3">
                <Select
                  value={selectedTenantId ?? ''}
                  onChange={(event) => selectTenant(event.target.value || null)}
                >
                  <option value="">Выберите компанию</option>
                  {tenants.map((tenant) => (
                    <option key={tenant.id} value={tenant.id}>
                      {tenant.name}
                    </option>
                  ))}
                </Select>
              </div>
            ) : null}
            <div className="space-y-1">
              {canManageTelegram(user.role) ? (
                <NavLink to="/telegram" className={desktopLinkClass} onClick={() => setMoreOpen(false)}>
                  Telegram
                </NavLink>
              ) : null}
              {canManageUsers(user.role) ? (
                <NavLink to="/users" className={desktopLinkClass} onClick={() => setMoreOpen(false)}>
                  Пользователи
                </NavLink>
              ) : null}
              {canViewAudit(user.role) ? (
                <NavLink to="/audit" className={desktopLinkClass} onClick={() => setMoreOpen(false)}>
                  Аудит
                </NavLink>
              ) : null}
              {canManageTenants(user.role) ? (
                <NavLink to="/tenants" className={desktopLinkClass} onClick={() => setMoreOpen(false)}>
                  Компании
                </NavLink>
              ) : null}
            </div>
            <div className="mt-4 space-y-2 border-t border-slate-800 pt-4">
              <InstallAppButton />
              <Button variant="secondary" className="min-h-11 w-full" onClick={() => void logout()}>
                Выход
              </Button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  )
}
