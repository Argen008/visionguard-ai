# VisionGuard AI — dependency license register

Wave 0 + Phase 2 + Phase 3. Only commercially permissive licenses are allowed.

| Package | License | Role |
|---|---|---|
| FastAPI | MIT | REST API |
| Starlette | BSD-3-Clause | ASGI |
| Uvicorn | BSD-3-Clause | Server |
| SQLAlchemy | MIT | ORM |
| Alembic | MIT | Migrations |
| Pydantic / pydantic-settings | MIT | DTOs / config |
| PyJWT | MIT | JWT |
| argon2-cffi | MIT | Password hashing |
| cryptography | Apache-2.0 / BSD-3-Clause | AES-GCM camera credentials |
| httpx | BSD-3-Clause | HTTP client / tests |
| NumPy | BSD-3-Clause | Arrays |
| opencv-python-headless | Apache-2.0 | Decode, motion, JPEG |
| onnxruntime | MIT | CPU inference |
| onvif-zeep | MIT | ONVIF client |
| pytest | MIT | Tests |
| YOLOX-Nano weights | Apache-2.0 | Person detector |
| RT-DETR (optional) | Apache-2.0 | Alternative detector |

**Forbidden:** `ultralytics` (AGPL-3.0), YOLOv5/v7/v8/v9/v11 (GPL/AGPL).

psycopg (LGPL-3.0) is an optional production extra and is dynamically linked.
