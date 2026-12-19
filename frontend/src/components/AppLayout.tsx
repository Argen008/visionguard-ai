import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../auth/AuthContext'
import { ROLE_LABELS } from '../lib/labels'
import {
  canManageTelegram,
  canManageTenants,
  canManageUsers,
  canViewAudit,
} from '../lib/rbac'
import { Button, Select } from './ui'

const linkClass = ({ isActive }: { isActive: boolean }) =>
  `block rounded-lg px-3 py-2 text-sm ${isActive ? 'bg-teal-500/15 text-teal-200' : 'text-slate-300 hover:bg-slate-800'}`

export function AppLayout() {
  const { user, logout, tenants, selectedTenantId, selectTenant } = useAuth()
  if (!user) return null

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[240px_1fr]">
      <aside className="border-b border-slate-800 bg-[#0a1624] p-4 lg:border-b-0 lg:border-r">
        <div className="mb-6">
          <p className="text-xs uppercase tracking-[0.2em] text-teal-300">VisionGuard AI</p>
          <h1 className="mt-1 text-lg font-semibold text-white">Панель наблюдения</h1>
        </div>
        <nav className="space-y-1">
          <NavLink to="/" end className={linkClass}>
            Обзор
          </NavLink>
          <NavLink to="/cameras" className={linkClass}>
            Камеры и регистраторы
          </NavLink>
          <NavLink to="/events" className={linkClass}>
            События
          </NavLink>
          <NavLink to="/analytics" className={linkClass}>
            Аналитика и отчёты
          </NavLink>
          {canManageTelegram(user.role) ? (
            <NavLink to="/telegram" className={linkClass}>
              Telegram
            </NavLink>
          ) : null}
          {canManageUsers(user.role) ? (
            <NavLink to="/users" className={linkClass}>
              Пользователи
            </NavLink>
          ) : null}
          {canViewAudit(user.role) ? (
            <NavLink to="/audit" className={linkClass}>
              Журнал аудита
            </NavLink>
          ) : null}
          {canManageTenants(user.role) ? (
            <NavLink to="/tenants" className={linkClass}>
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
          <Button variant="secondary" className="w-full" onClick={() => void logout()}>
            Выйти
          </Button>
        </div>
      </aside>
      <main className="p-4 lg:p-6">
        {user.role === 'superadmin' && !selectedTenantId ? (
          <div className="mb-4 rounded-xl border border-amber-500/30 bg-amber-950/30 px-4 py-3 text-sm text-amber-100">
            Для работы с камерами, событиями и отчётами выберите компанию в боковой панели.
          </div>
        ) : null}
        <Outlet />
      </main>
    </div>
  )
}
