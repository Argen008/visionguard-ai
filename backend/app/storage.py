"""Persist ingested media under tenant-isolated storage paths."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from backend.app.config import get_settings


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def save_media_file(
    *,
    tenant_id: UUID,
    camera_id: UUID,
    event_id: UUID,
    occurred_at: datetime,
    kind: str,
    data: bytes,
    suffix: str,
) -> tuple[str, int, str]:
    settings = get_settings()
    when = occurred_at.astimezone(timezone.utc) if occurred_at.tzinfo else occurred_at.replace(tzinfo=timezone.utc)
    relative = (
        Path(str(tenant_id))
        / str(camera_id)
        / f"{when:%Y}"
        / f"{when:%m}"
        / f"{when:%d}"
        / str(event_id)
        / f"{kind}{suffix}"
    )
    dest = settings.storage_path / relative
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return str(relative).replace("\\", "/"), len(data), sha256_bytes(data)
