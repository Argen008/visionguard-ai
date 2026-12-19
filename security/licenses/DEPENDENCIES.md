# VisionGuard AI — dependency license register

Phase 7B audit, 19.12.2026. Only commercially permissive licenses are allowed.
Scanner: `python security/check_licenses.py` (exit 0 on this revision).

## Direct Python dependencies

| Package | License | Role |
|---|---|---|
| FastAPI | MIT | REST API |
| Starlette | BSD-3-Clause | ASGI |
| Uvicorn | BSD-3-Clause | Server |
| SQLAlchemy | MIT | ORM |
| Alembic | MIT | Migrations |
| Pydantic / pydantic-settings | MIT | DTOs / config |
| email-validator | Unlicense | EmailStr |
| PyJWT | MIT | JWT |
| argon2-cffi | MIT | Password hashing |
| cryptography | Apache-2.0 / BSD-3-Clause | AES-GCM camera credentials |
| python-multipart | Apache-2.0 | Upload parsing |
| httpx | BSD-3-Clause | HTTP client / tests |
| NumPy | BSD-3-Clause | Arrays |
| opencv-python-headless | Apache-2.0 | Decode, motion, JPEG |
| onnxruntime | MIT | CPU inference |
| onvif-zeep | MIT | ONVIF client |
| python-dotenv | BSD-3-Clause | `.env` loading |
| aiogram | MIT | Telegram bot |
| APScheduler | MIT | Report scheduler |
| pytest / pytest-cov | MIT | Tests |
| psycopg (optional extra) | LGPL-3.0 | PostgreSQL, dynamic linking only |

## Direct npm dependencies

| Package | License |
|---|---|
| react / react-dom | MIT |
| react-router-dom | MIT |
| @tanstack/react-query | MIT |
| recharts | MIT |
| Vite / Vitest / Tailwind CSS / oxlint | MIT |
| TypeScript | Apache-2.0 |

Transitive npm MPL-2.0: `lightningcss` (Tailwind build tool, unmodified).

## Models

| Artifact | License | Role |
|---|---|---|
| YOLOX-Nano weights | Apache-2.0 | Person detector |
| RT-DETR (optional) | Apache-2.0 | Alternative detector |

## Native notes

- FFmpeg inside `opencv-python-headless` wheels: LGPLv2.1, dynamic linking, keep `LICENSE-3RD-PARTY.txt`.
- Do not ship FFmpeg builds with `--enable-gpl` / libx264.

**Forbidden:** `ultralytics` (AGPL-3.0), YOLOv5/v7/v8/v9/v11 (GPL/AGPL), GPL, AGPL, SSPL.

See `security/LICENSE_AUDIT.md`.
