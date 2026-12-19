import type { Role } from '../api/types'

export function canManageCameras(role: Role | undefined): boolean {
  return role === 'superadmin' || role === 'company_admin'
}

export function canEditZones(role: Role | undefined): boolean {
  return role === 'superadmin' || role === 'company_admin' || role === 'operator'
}

export function canTestCameras(role: Role | undefined): boolean {
  return role === 'superadmin' || role === 'company_admin' || role === 'operator'
}

export function canAcknowledge(role: Role | undefined): boolean {
  return role === 'superadmin' || role === 'company_admin' || role === 'operator'
}

export function canManageUsers(role: Role | undefined): boolean {
  return role === 'superadmin' || role === 'company_admin'
}

export function canViewAudit(role: Role | undefined): boolean {
  return role === 'superadmin' || role === 'company_admin'
}

export function canManageTelegram(role: Role | undefined): boolean {
  return role === 'superadmin' || role === 'company_admin'
}

export function canManageTenants(role: Role | undefined): boolean {
  return role === 'superadmin'
}
