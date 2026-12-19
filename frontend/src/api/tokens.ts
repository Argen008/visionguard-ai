const ACCESS_KEY = 'vg.access_token'
const REFRESH_KEY = 'vg.refresh_token'
const TENANT_KEY = 'vg.selected_tenant'

function storage(): Storage | null {
  try {
    return window.sessionStorage
  } catch {
    return null
  }
}

export function getAccessToken(): string | null {
  return storage()?.getItem(ACCESS_KEY) ?? null
}

export function getRefreshToken(): string | null {
  return storage()?.getItem(REFRESH_KEY) ?? null
}

export function setTokens(accessToken: string, refreshToken: string): void {
  const store = storage()
  if (!store) return
  store.setItem(ACCESS_KEY, accessToken)
  store.setItem(REFRESH_KEY, refreshToken)
}

export function clearTokens(): void {
  const store = storage()
  if (!store) return
  store.removeItem(ACCESS_KEY)
  store.removeItem(REFRESH_KEY)
}

export function getSelectedTenantId(): string | null {
  return storage()?.getItem(TENANT_KEY) ?? null
}

export function setSelectedTenantId(tenantId: string | null): void {
  const store = storage()
  if (!store) return
  if (tenantId) store.setItem(TENANT_KEY, tenantId)
  else store.removeItem(TENANT_KEY)
}

export function clearSession(): void {
  clearTokens()
  setSelectedTenantId(null)
}
