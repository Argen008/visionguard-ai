"""Authentication endpoints."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.audit import write_audit
from backend.app.config import get_settings
from backend.app.db import get_db
from backend.app.deps import AuthContext, get_current_user
from backend.app.errors import ApiError
from backend.app.models import RefreshToken, Tenant, User
from backend.app.passwords import verify_password
from backend.app.tokens import create_access_token, create_refresh_token, decode_token
from shared.contracts.api import LoginRequest, LoginResponse, MeResponse, RefreshRequest

router = APIRouter(prefix="/auth", tags=["auth"])
_login_hits: dict[str, deque[float]] = defaultdict(deque)


def _rate_limit(ip: str) -> None:
    settings = get_settings()
    now = time.time()
    window = settings.login_rate_window_seconds
    hits = _login_hits[ip]
    while hits and now - hits[0] > window:
        hits.popleft()
    if len(hits) >= settings.login_rate_limit:
        raise ApiError("rate_limited", "Too many login attempts", 429)
    hits.append(now)


def _issue_tokens(db: Session, user: User) -> LoginResponse:
    settings = get_settings()
    tenant_id = str(user.tenant_id) if user.tenant_id else None
    access = create_access_token(user_id=str(user.id), tenant_id=tenant_id, role=user.role)
    refresh, jti, expires = create_refresh_token(user_id=str(user.id), tenant_id=tenant_id, role=user.role)
    db.add(RefreshToken(user_id=user.id, jti=jti, expires_at=expires))
    return LoginResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in=settings.access_token_minutes * 60,
    )


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> LoginResponse:
    ip = request.client.host if request.client else "unknown"
    _rate_limit(ip)
    stmt = select(User).where(User.email == payload.email.lower(), User.is_active.is_(True))
    if payload.tenant_slug:
        tenant = db.scalar(select(Tenant).where(Tenant.slug == payload.tenant_slug))
        if tenant is None:
            write_audit(db, action="auth.login_failed", request=request, details={"email": payload.email})
            db.commit()
            raise ApiError("invalid_credentials", "Invalid credentials", 401)
        stmt = stmt.where(User.tenant_id == tenant.id)
    users = list(db.scalars(stmt))
    user = None
    if payload.tenant_slug:
        user = users[0] if users else None
    else:
        superadmins = [u for u in users if u.role == "superadmin"]
        user = superadmins[0] if superadmins else (users[0] if len(users) == 1 else None)
    if user is None or not verify_password(payload.password, user.password_hash):
        write_audit(
            db,
            action="auth.login_failed",
            tenant_id=user.tenant_id if user else None,
            request=request,
            details={"email": payload.email},
        )
        db.commit()
        raise ApiError("invalid_credentials", "Invalid credentials", 401)
    user.last_login_at = datetime.now(timezone.utc)
    tokens = _issue_tokens(db, user)
    write_audit(
        db,
        action="auth.login",
        tenant_id=user.tenant_id,
        actor_user_id=user.id,
        request=request,
    )
    db.commit()
    return tokens


@router.post("/refresh", response_model=LoginResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> LoginResponse:
    try:
        data = decode_token(payload.refresh_token)
    except jwt.ExpiredSignatureError as exc:
        raise ApiError("token_expired", "Refresh token expired", 401) from exc
    except jwt.InvalidTokenError as exc:
        raise ApiError("unauthorized", "Invalid refresh token", 401) from exc
    if data.get("type") != "refresh":
        raise ApiError("unauthorized", "Invalid token type", 401)
    stored = db.scalar(select(RefreshToken).where(RefreshToken.jti == data["jti"]))
    if stored is None or stored.revoked:
        raise ApiError("unauthorized", "Refresh token revoked", 401)
    stored.revoked = True
    user = db.get(User, UUID(data["sub"]))
    if user is None or not user.is_active:
        raise ApiError("unauthorized", "User is inactive", 401)
    tokens = _issue_tokens(db, user)
    db.commit()
    return tokens


@router.post("/logout", status_code=204)
def logout(
    payload: RefreshRequest,
    auth: AuthContext = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    try:
        data = decode_token(payload.refresh_token)
        stored = db.scalar(select(RefreshToken).where(RefreshToken.jti == data.get("jti")))
        if stored:
            stored.revoked = True
    except jwt.InvalidTokenError:
        pass
    write_audit(
        db,
        action="auth.logout",
        tenant_id=auth.tenant_id,
        actor_user_id=auth.user.id if auth.user else None,
    )
    db.commit()
    return Response(status_code=204)


@router.get("/me", response_model=MeResponse)
def me(auth: AuthContext = Depends(get_current_user)) -> MeResponse:
    user = auth.user
    assert user is not None
    return MeResponse(
        id=user.id,
        tenant_id=user.tenant_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
    )
