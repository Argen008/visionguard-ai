import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api } from '../api/endpoints'
import { setSessionExpiredHandler } from '../api/client'
import { clearSession, getAccessToken, getRefreshToken, getSelectedTenantId, setSelectedTenantId, setTokens } from '../api/tokens'
import type { LoginRequest, MeResponse, Tenant } from '../api/types'

interface AuthContextValue {
  user: MeResponse | null
  loading: boolean
  selectedTenantId: string | null
  tenants: Tenant[]
  login: (payload: LoginRequest) => Promise<void>
  logout: () => Promise<void>
  selectTenant: (tenantId: string | null) => void
  refreshTenants: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<MeResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [selectedTenantId, setSelectedTenant] = useState<string | null>(getSelectedTenantId())
  const [tenants, setTenants] = useState<Tenant[]>([])

  const refreshTenants = useCallback(async () => {
    if (!user || user.role !== 'superadmin') {
      setTenants([])
      return
    }
    const result = await api.listTenants({ page_size: 100 })
    setTenants(result.items)
  }, [user])

  const logout = useCallback(async () => {
    const refresh = getRefreshToken()
    try {
      if (refresh && getAccessToken()) {
        await api.logout(refresh)
      }
    } catch {
      // Local session is cleared even if the revoke call fails.
    } finally {
      clearSession()
      setUser(null)
      setTenants([])
      setSelectedTenant(null)
    }
  }, [])

  useEffect(() => {
    setSessionExpiredHandler(() => {
      clearSession()
      setUser(null)
      setSelectedTenant(null)
    })
    return () => setSessionExpiredHandler(null)
  }, [])

  useEffect(() => {
    let cancelled = false
    async function bootstrap() {
      if (!getAccessToken() && !getRefreshToken()) {
        setLoading(false)
        return
      }
      try {
        const me = await api.me()
        if (cancelled) return
        setUser(me)
        if (me.tenant_id) {
          setSelectedTenantId(me.tenant_id)
          setSelectedTenant(me.tenant_id)
        }
      } catch {
        if (!cancelled) {
          clearSession()
          setUser(null)
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    void bootstrap()
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    if (user?.role === 'superadmin') {
      void refreshTenants()
    }
  }, [user, refreshTenants])

  const login = useCallback(async (payload: LoginRequest) => {
    const tokens = await api.login(payload)
    setTokens(tokens.access_token, tokens.refresh_token)
    const me = await api.me()
    setUser(me)
    if (me.tenant_id) {
      setSelectedTenantId(me.tenant_id)
      setSelectedTenant(me.tenant_id)
    }
  }, [])

  const selectTenant = useCallback((tenantId: string | null) => {
    setSelectedTenantId(tenantId)
    setSelectedTenant(tenantId)
  }, [])

  const value = useMemo(
    () => ({
      user,
      loading,
      selectedTenantId,
      tenants,
      login,
      logout,
      selectTenant,
      refreshTenants,
    }),
    [user, loading, selectedTenantId, tenants, login, logout, selectTenant, refreshTenants],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
