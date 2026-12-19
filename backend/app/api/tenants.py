"""Tenant endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.audit import write_audit
from backend.app.db import get_db
from backend.app.deps import AuthContext, get_current_user, require_roles
from backend.app.errors import ApiError
from backend.app.models import Tenant
from backend.app.pagination import clamp_page
from backend.app.serializers import tenant_to_api
from shared.contracts.api import TenantCreate, TenantResponse, TenantUpdate
from shared.models.enums import Role

router = APIRouter(prefix="/tenants", tags=["tenants"])


@router.get("")
def list_tenants(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    auth: AuthContext = Depends(require_roles(Role.SUPERADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    page, page_size = clamp_page(page, page_size)
    total = db.scalar(select(func.count()).select_from(Tenant)) or 0
    rows = db.scalars(select(Tenant).order_by(Tenant.created_at.desc()).offset((page - 1) * page_size).limit(page_size))
    return {
        "items": [tenant_to_api(t).model_dump(mode="json") for t in rows],
        "page": page,
        "page_size": page_size,
        "total": total,
    }


@router.post("", status_code=201, response_model=TenantResponse)
def create_tenant(
    payload: TenantCreate,
    request: Request,
    auth: AuthContext = Depends(require_roles(Role.SUPERADMIN)),
    db: Session = Depends(get_db),
) -> TenantResponse:
    if db.scalar(select(Tenant).where(Tenant.slug == payload.slug)):
        raise ApiError("conflict", "Tenant slug already exists", 409)
    tenant = Tenant(
        name=payload.name,
        slug=payload.slug,
        timezone=payload.timezone,
        retention_days=payload.retention_days,
    )
    db.add(tenant)
    db.flush()
    write_audit(
        db,
        action="tenant.create",
        tenant_id=tenant.id,
        actor_user_id=auth.user.id if auth.user else None,
        resource_type="tenant",
        resource_id=str(tenant.id),
        request=request,
    )
    db.commit()
    db.refresh(tenant)
    return tenant_to_api(tenant)


def _get_tenant_for_auth(db: Session, tenant_id: UUID, auth: AuthContext) -> Tenant:
    tenant = db.get(Tenant, tenant_id)
    if tenant is None:
        raise ApiError("not_found", "Tenant not found", 404)
    if auth.role != Role.SUPERADMIN and auth.user and auth.user.tenant_id != tenant.id:
        raise ApiError("not_found", "Tenant not found", 404)
    return tenant


@router.get("/{tenant_id}", response_model=TenantResponse)
def get_tenant(
    tenant_id: UUID,
    auth: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TenantResponse:
    if auth.role not in {Role.SUPERADMIN, Role.COMPANY_ADMIN}:
        raise ApiError("role_required", "Insufficient role", 403)
    return tenant_to_api(_get_tenant_for_auth(db, tenant_id, auth))


@router.patch("/{tenant_id}", response_model=TenantResponse)
def patch_tenant(
    tenant_id: UUID,
    payload: TenantUpdate,
    request: Request,
    auth: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TenantResponse:
    if auth.role not in {Role.SUPERADMIN, Role.COMPANY_ADMIN}:
        raise ApiError("role_required", "Insufficient role", 403)
    tenant = _get_tenant_for_auth(db, tenant_id, auth)
    data = payload.model_dump(exclude_unset=True)
    if auth.role == Role.COMPANY_ADMIN:
        data = {k: v for k, v in data.items() if k in {"name", "timezone"}}
    for key, value in data.items():
        setattr(tenant, key, value)
    write_audit(
        db,
        action="tenant.update",
        tenant_id=tenant.id,
        actor_user_id=auth.user.id if auth.user else None,
        resource_type="tenant",
        resource_id=str(tenant.id),
        request=request,
        details={"changed_fields": list(data)},
    )
    db.commit()
    db.refresh(tenant)
    return tenant_to_api(tenant)
