"""Auth, RBAC, tenant scoping, and service-token dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

import jwt
from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.db import get_db
from backend.app.errors import ApiError
from backend.app.models import User
from backend.app.tokens import decode_token
from shared.models.enums import Role

bearer = HTTPBearer(auto_error=False)


@dataclass
class AuthContext:
    user: User | None
    tenant_id: UUID | None
    role: Role | None
    service_name: str | None = None

    @property
    def is_service(self) -> bool:
        return self.service_name is not None


def _parse_uuid(value: str | None) -> UUID | None:
    if not value:
        return None
    try:
        return UUID(str(value))
    except ValueError as exc:
        raise ApiError("invalid_request", "Invalid UUID in tenant header", 400) from exc


def get_current_user(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
    x_tenant_id: str | None = Header(default=None, alias="X-Tenant-ID"),
) -> AuthContext:
    if creds is None or creds.scheme.lower() != "bearer":
        raise ApiError("unauthorized", "Authentication required", 401)
    try:
        payload = decode_token(creds.credentials)
    except jwt.ExpiredSignatureError as exc:
        raise ApiError("token_expired", "Access token expired", 401) from exc
    except jwt.InvalidTokenError as exc:
        raise ApiError("unauthorized", "Invalid token", 401) from exc
    if payload.get("type") != "access":
        raise ApiError("unauthorized", "Invalid token type", 401)
    user = db.get(User, UUID(payload["sub"]))
    if user is None or not user.is_active:
        raise ApiError("unauthorized", "User is inactive or missing", 401)
    role = Role(user.role)
    token_tenant = _parse_uuid(payload.get("tenant_id"))
    header_tenant = _parse_uuid(x_tenant_id)
    if role == Role.SUPERADMIN:
        tenant_id = header_tenant or token_tenant
    else:
        tenant_id = user.tenant_id
        if header_tenant and user.tenant_id and header_tenant != user.tenant_id:
            raise ApiError("tenant_mismatch", "X-Tenant-ID does not match token tenant", 403)
    request.state.auth = AuthContext(user=user, tenant_id=tenant_id, role=role)
    return request.state.auth


def require_roles(*roles: Role):
    def _inner(auth: AuthContext = Depends(get_current_user)) -> AuthContext:
        if auth.role not in roles:
            raise ApiError("role_required", "Insufficient role", 403, {"required": [r.value for r in roles]})
        return auth

    return _inner


def require_tenant(auth: AuthContext = Depends(get_current_user)) -> AuthContext:
    if auth.role != Role.SUPERADMIN and auth.tenant_id is None:
        raise ApiError("forbidden", "Tenant context required", 403)
    if auth.role == Role.SUPERADMIN and auth.tenant_id is None:
        raise ApiError("invalid_request", "Superadmin must pass X-Tenant-ID for tenant resources", 400)
    return auth


def get_service_auth(
    x_service_token: str | None = Header(default=None, alias="X-Service-Token"),
    x_service_name: str | None = Header(default=None, alias="X-Service-Name"),
    x_tenant_id: str | None = Header(default=None, alias="X-Tenant-ID"),
) -> AuthContext:
    settings = get_settings()
    tokens = settings.service_tokens()
    if not x_service_token or not x_service_name or tokens.get(x_service_name) != x_service_token:
        raise ApiError("unauthorized", "Invalid service credentials", 401)
    return AuthContext(
        user=None,
        tenant_id=_parse_uuid(x_tenant_id),
        role=None,
        service_name=x_service_name,
    )


def get_user_or_service(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
    x_tenant_id: str | None = Header(default=None, alias="X-Tenant-ID"),
    x_service_token: str | None = Header(default=None, alias="X-Service-Token"),
    x_service_name: str | None = Header(default=None, alias="X-Service-Name"),
) -> AuthContext:
    if x_service_token or x_service_name:
        return get_service_auth(x_service_token, x_service_name, x_tenant_id)
    return get_current_user(request, creds, db, x_tenant_id)


def require_tenant_or_telegram_worker(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
    x_tenant_id: str | None = Header(default=None, alias="X-Tenant-ID"),
    x_service_token: str | None = Header(default=None, alias="X-Service-Token"),
    x_service_name: str | None = Header(default=None, alias="X-Service-Name"),
) -> AuthContext:
    """User JWT tenant scope, or telegram-worker service token scoped by X-Tenant-ID."""
    if x_service_token or x_service_name:
        auth = get_service_auth(x_service_token, x_service_name, x_tenant_id)
        if auth.service_name != "telegram-worker":
            raise ApiError("forbidden", "Only telegram-worker may use this route with a service token", 403)
        if auth.tenant_id is None:
            raise ApiError("invalid_request", "telegram-worker must pass X-Tenant-ID", 400)
        request.state.auth = auth
        return auth
    auth = get_current_user(request, creds, db, x_tenant_id)
    return require_tenant(auth)
