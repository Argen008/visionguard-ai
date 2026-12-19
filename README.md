# VisionGuard AI

Commercial AI video surveillance that connects to **already installed** IP cameras and DVR/NVR devices (Hikvision, Dahua, ONVIF, generic RTSP). Analysis runs on **CPU only** — no NVIDIA GPU required.

This repository currently contains:

- **Wave 0** — shared contracts (`shared/`)
- **Phase 2** — camera integration (`services/camera/`) and computer vision (`services/cv/`)
- **Phase 3** — FastAPI backend and database (`backend/`)

Telegram (`services/telegram/`) and the React dashboard (`frontend/`) are reserved for later phases.

## Constraints

- Commercially permissive licenses only (MIT / Apache-2.0 / BSD). **Do not install `ultralytics`** (AGPL-3.0).
- Person detection uses **YOLOX-Nano ONNX** (Apache-2.0) via **ONNX Runtime** (MIT). RT-DETR ONNX is supported as an alternative backend.
- **No face recognition** in the MVP.
- Production events, snapshots, and reports come only from real camera streams. Synthetic frames in tests are marked `source="test"`.

## Windows 11 CPU-only setup

1. Install [Python 3.11 or 3.12](https://www.python.org/downloads/windows/) (64-bit). Enable **Add python.exe to PATH**.
2. Open **PowerShell** in the repository folder:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
pip install -e ".[dev]"
copy .env.example .env
```

3. Edit `.env`:
   - Set `VG_SECRET_KEY`, `VG_CAMERA_CRED_KEY`, and the `VG_SERVICE_TOKEN_*` values.
   - Generate a camera key:

```powershell
python -c "import os,base64; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
```

4. Optional: download official YOLOX-Nano ONNX weights (Apache-2.0):

```powershell
python scripts\download_yolox_nano.py
```

5. Apply database migrations (SQLite, zero extra services):

```powershell
alembic -c backend\alembic.ini upgrade head
```

## Quick start (backend)

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

- Health: [http://127.0.0.1:8000/api/v1/health](http://127.0.0.1:8000/api/v1/health)
- OpenAPI: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

On first start, if the database has no users, a superadmin is created from `VG_BOOTSTRAP_SUPERADMIN_EMAIL` / `VG_BOOTSTRAP_SUPERADMIN_PASSWORD`.

Login:

```powershell
curl -X POST http://127.0.0.1:8000/api/v1/auth/login -H "Content-Type: application/json" -d "{\"email\":\"admin@example.kg\",\"password\":\"ChangeMeNow!123\"}"
```

## Tests

```powershell
python -m pytest
```

## PostgreSQL (production)

```powershell
pip install -e ".[postgres]"
```

Set `VG_DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/visionguard` and run `alembic -c backend\alembic.ini upgrade head`.

## Repository layout

```
shared/              Wave 0 contracts and DTOs
services/camera/     RTSP/ONVIF ingest, reconnect, frame queue
services/cv/         YOLOX/RT-DETR detection, tracking, zone rules, media
backend/             FastAPI, SQLAlchemy, Alembic, auth, REST API
services/telegram/   Phase 4 (placeholder)
frontend/            Phase 5 (placeholder)
tests/               pytest suite
security/            license register and policies
scripts/             Windows-friendly helper scripts
```

## License notes

See `ARCHITECTURE.md` §3 and `security/licenses/DEPENDENCIES.md`. Model weights are **not** committed; `services/cv/models/manifest.json` records source, license, and SHA-256 after download.
