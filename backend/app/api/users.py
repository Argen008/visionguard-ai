"""User management endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.audit import write_audit
from backend.app.db import get_db
from backend.app.deps import AuthContext, require_roles, require_tenant
from backend.app.errors import ApiError
from backend.app.models import User
from backend.app.pagination import clamp_page
from backend.app.passwords import hash_password
from backend.app.serializers import user_to_api
from shared.contracts.api import UserCreate, UserResponse, UserUpdate
from shared.models.enums import Role

router = APIRouter(prefix="/users", tags=["users"])


def _scope_users(auth: AuthContext):
    stmt = select(User)
    if auth.role != Role.SUPERADMIN:
        stmt = stmt.where(User.tenant_id == auth.tenant_id)
    elif auth.tenant_id:
        stmt = stmt.where(User.tenant_id == auth.tenant_id)
    return stmt


@router.get("")
def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    auth: AuthContext = Depends(require_roles(Role.COMPANY_ADMIN, Role.SUPERADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    if auth.role != Role.SUPERADMIN:
        auth = require_tenant(auth)
    page, page_size = clamp_page(page, page_size)
    base = _scope_users(auth)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.scalars(base.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size))
    return {
        "items": [user_to_api(u).model_dump(mode="json") for u in rows],
        "page": page,
        "page_size": page_size,
        "total": total,
    }


@router.post("", status_code=201, response_model=UserResponse)
def create_user(
    payload: UserCreate,
    request: Request,
    auth: AuthContext = Depends(require_roles(Role.COMPANY_ADMIN, Role.SUPERADMIN)),
    db: Session = Depends(get_db),
) -> UserResponse:
    if payload.role == Role.SUPERADMIN and auth.role != Role.SUPERADMIN:
        raise ApiError("forbidden", "Cannot create superadmin", 403)
    tenant_id = auth.tenant_id
    if auth.role == Role.SUPERADMIN and payload.role != Role.SUPERADMIN and tenant_id is None:
        raise ApiError("invalid_request", "X-Tenant-ID required to create tenant users", 400)
    if payload.role == Role.SUPERADMIN:
        tenant_id = None
    existing = db.scalar(
        select(User).where(User.email == payload.email.lower(), User.tenant_id == tenant_id)
    )
    if existing:
        raise ApiError("conflict", "User already exists", 409)
    user = User(
        tenant_id=tenant_id,
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        role=payload.role.value,
    )
    db.add(user)
    db.flush()
    write_audit(
        db,
        action="user.create",
        tenant_id=tenant_id,
        actor_user_id=auth.user.id if auth.user else None,
        resource_type="user",
        resource_id=str(user.id),
        request=request,
        details={"role": user.role},
    )
    db.commit()
    db.refresh(user)
    return user_to_api(user)


def _get_user(db: Session, user_id: UUID, auth: AuthContext) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise ApiError("not_found", "User not found", 404)
    if auth.role != Role.SUPERADMIN and user.tenant_id != auth.tenant_id:
        raise ApiError("not_found", "User not found", 404)
    return user


@router.get("/{user_id}", response_model=UserResponse)
def get_user(
    user_id: UUID,
    auth: AuthContext = Depends(require_roles(Role.COMPANY_ADMIN, Role.SUPERADMIN)),
    db: Session = Depends(get_db),
) -> UserResponse:
    return user_to_api(_get_user(db, user_id, auth))


@router.patch("/{user_id}", response_model=UserResponse)
def patch_user(
    user_id: UUID,
    payload: UserUpdate,
    request: Request,
    auth: AuthContext = Depends(require_roles(Role.COMPANY_ADMIN, Role.SUPERADMIN)),
    db: Session = Depends(get_db),
) -> UserResponse:
    user = _get_user(db, user_id, auth)
    data = payload.model_dump(exclude_unset=True)
    if data.get("role") == Role.SUPERADMIN and auth.role != Role.SUPERADMIN:
        raise ApiError("forbidden", "Cannot assign superadmin", 403)
    if "password" in data and data["password"]:
        user.password_hash = hash_password(data.pop("password"))
    if "email" in data and data["email"]:
        user.email = str(data.pop("email")).lower()
    if "role" in data and data["role"] is not None:
        user.role = data.pop("role").value if hasattr(data["role"], "value") else data.pop("role")
    for key, value in data.items():
        if value is not None:
            setattr(user, key, value)
    write_audit(
        db,
        action="user.update",
        tenant_id=user.tenant_id,
        actor_user_id=auth.user.id if auth.user else None,
        resource_type="user",
        resource_id=str(user.id),
        request=request,
        details={"changed_fields": list(payload.model_dump(exclude_unset=True))},
    )
    db.commit()
    db.refresh(user)
    return user_to_api(user)


@router.delete("/{user_id}", status_code=204)
def delete_user(
    user_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_roles(Role.COMPANY_ADMIN, Role.SUPERADMIN)),
    db: Session = Depends(get_db),
):
    user = _get_user(db, user_id, auth)
    user.is_active = False
    write_audit(
        db,
        action="user.delete",
        tenant_id=user.tenant_id,
        actor_user_id=auth.user.id if auth.user else None,
        resource_type="user",
        resource_id=str(user.id),
        request=request,
    )
    db.commit()
    return None
