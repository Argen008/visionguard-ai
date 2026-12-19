"""Create tables and optional bootstrap superadmin. No fake events."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.db import Base, engine
from backend.app.models import User
from backend.app.passwords import hash_password


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def bootstrap_superadmin(db: Session) -> None:
    settings = get_settings()
    existing = db.scalar(select(User).limit(1))
    if existing is not None:
        return
    user = User(
        tenant_id=None,
        email=settings.bootstrap_superadmin_email.lower(),
        password_hash=hash_password(settings.bootstrap_superadmin_password),
        full_name=settings.bootstrap_superadmin_name,
        role="superadmin",
        is_active=True,
    )
    db.add(user)
    db.commit()
