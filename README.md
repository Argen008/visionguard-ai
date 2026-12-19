# VisionGuard AI

Commercial AI video surveillance that connects to **already installed** IP cameras and DVR/NVR devices (Hikvision, Dahua, ONVIF, generic RTSP). Analysis runs on **CPU only** — no NVIDIA GPU required.

This repository contains:

- **Wave 0** — shared contracts (`shared/`)
- **Phase 2** — camera integration (`services/camera/`) and computer vision (`services/cv/`)
- **Phase 3** — FastAPI backend and database (`backend/`)
- **Phase 4** — Telegram worker (`services/telegram/`)
- **Phase 5** — React dashboard (`frontend/`)
- **Phase 6 / 7A** — integration seams, E2E tests, Windows 11 launch scripts

## Constraints

- Commercially permissive licenses only (MIT / Apache-2.0 / BSD). **Do not install `ultralytics`** (AGPL-3.0).
- Person detection uses **YOLOX-Nano ONNX** (Apache-2.0) via **ONNX Runtime** (MIT). RT-DETR ONNX is supported as an alternative backend.
- **No face recognition** in the MVP.
- Production events, snapshots, and reports come only from real camera streams. Synthetic frames in tests are marked `source="test"`.

## Windows 11 / VS Code setup (CPU-only)

Target machine: Windows 11, office CPU (Intel Core i5 / AMD Ryzen 5 class), no discrete GPU required.

### 1. Install tools

1. Install [Python 3.11 or 3.12](https://www.python.org/downloads/windows/) (64-bit). Enable **Add python.exe to PATH**.
2. Install [Node.js LTS](https://nodejs.org/) (includes `npm`).
3. Install [Visual Studio Code](https://code.visualstudio.com/) and the **Python** extension.
4. Optional: Git for Windows.

### 2. Open the project in VS Code

1. **File → Open Folder** and select the `visionguard-ai` repository.
2. Open a terminal: **Terminal → New Terminal**.
3. Create and select the virtual environment:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
pip install -e ".[dev]"
copy .env.example .env
```

4. **Ctrl+Shift+P → Python: Select Interpreter → `.venv\Scripts\python.exe`**.
5. Edit `.env`:
   - Set `VG_SECRET_KEY`, `VG_CAMERA_CRED_KEY`, and distinct `VG_SERVICE_TOKEN_*` values.
   - Generate a camera credential key:

```powershell
python -c "import os,base64; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
```

### 3. Download YOLOX-Nano weights

Official Megvii YOLOX-Nano ONNX weights (Apache-2.0). This script does **not** use `ultralytics`.

```powershell
python scripts\download_yolox_nano.py
```

Weights are stored at `services/cv/models/yolox_nano.onnx` and are not committed. Without the file, the production detector raises `MissingModelError` and does not invent bounding boxes.

### 4. One-command local start

From the repository root, either:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\run_local.ps1
```

or double-click / run:

```bat
scripts\run_local.bat
```

The script creates `.venv` if needed, installs Python and frontend dependencies, copies `.env` files, applies SQLite migrations, starts Backend on `http://127.0.0.1:8000`, and starts the Vite dashboard on `http://127.0.0.1:5173`. Leave `frontend/.env` `VITE_API_BASE_URL` empty so the UI calls same-origin `/api/v1`.

Manual start (two terminals):

```powershell
.\.venv\Scripts\Activate.ps1
alembic -c backend\alembic.ini upgrade head
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

```powershell
cd frontend
copy .env.example .env
npm ci
npm run dev
```

- Dashboard: [http://127.0.0.1:5173](http://127.0.0.1:5173)
- Health: [http://127.0.0.1:8000/api/v1/health](http://127.0.0.1:8000/api/v1/health)
- OpenAPI: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

On first start, if the database has no users, a superadmin is created from `VG_BOOTSTRAP_SUPERADMIN_EMAIL` / `VG_BOOTSTRAP_SUPERADMIN_PASSWORD` (defaults in `.env.example`: `admin@example.kg` / `ChangeMeNow!123`). Change these before any real deployment.

## Phone and PC (PWA + same Wi-Fi)

VisionGuard AI is a Progressive Web App. After the dashboard is open, Android Chrome / Windows Edge can use **Установить приложение**. On iPhone Safari: **Поделиться → На экран «Домой»**.

The UI talks to relative `/api/v1`. A phone must open the **PC LAN address**, never `127.0.0.1` (that would be the phone itself).

### Open from a phone on the same Wi-Fi

1. Connect the Windows 11 PC and the phone to the **same Wi-Fi**.
2. From the repository root, start LAN mode:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\run_local.ps1 -Lan
```

or:

```bat
scripts\run_phone_and_pc.bat
```

3. The console prints the PC Wi-Fi address, for example `http://192.168.1.20:8000` and `http://192.168.1.20:5173`.
4. On the phone browser, open `http://<LAN-IP>:8000` (built UI served by Backend) or `http://<LAN-IP>:5173` (Vite dev server). Log in with the same account as on the PC.
5. Install the PWA:
   - **Android (Chrome):** menu → **Установить приложение** / Add to Home screen, or the in-app banner.
   - **iPhone (Safari):** Share → **На экран «Домой»**.
   - **Windows 11 (Edge/Chrome):** address-bar install icon, or the in-app **Установить приложение** button.

If the phone cannot connect, allow inbound TCP **8000** and **5173** in Windows Firewall (Private network). Do not expose these ports to the internet.

`frontend/.env.example` leaves `VITE_API_BASE_URL` empty. If an old `.env` still contains `http://localhost:8000`, the client rewrites loopback API URLs to `/api/v1` when the page itself was opened via a LAN IP.

VS Code tasks: **Terminal → Run Task → pytest** or **alembic upgrade**. Launch configuration **VisionGuard Backend** starts uvicorn with `.env`.

## DVR / NVR connection

VisionGuard reads the recorder **sub-stream** over RTSP. Keep the recorder and the Windows PC on the same LAN.

1. On the recorder, create a dedicated user with live-view rights. Do not use the default password.
2. Note the LAN IP, RTSP port (usually `554`), and channel numbers.
3. In the dashboard: **Камеры → Добавить**. Choose vendor and device type (`nvr` / `dvr` / `ip_camera`).
4. RTSP path presets:
   - **Hikvision:** main `/Streaming/Channels/<channel>01`, sub `/Streaming/Channels/<channel>02`
   - **Dahua:** main `/cam/realmonitor?channel=<channel>&subtype=0`, sub `subtype=1`
   - **ONVIF / generic:** use **Discover ONVIF** or enter a custom `rtsp_path`
5. Click **Проверить соединение**. A successful probe returns codec, resolution, and FPS. Failures stay `offline` / `auth_failed` — the UI does not invent an online camera.
6. Draw detection zones on the camera page. Analysis FPS is typically 2–5 on CPU.

Camera passwords are encrypted at rest (`VG_CAMERA_CRED_KEY`) and never returned by the API.

## Telegram bot

1. In Telegram, open [@BotFather](https://t.me/BotFather), create a bot, and copy the token.
2. Put the token in `.env` (never commit it):

```env
VG_TELEGRAM_BOT_TOKEN=123456:ABC...
VG_SERVICE_TOKEN_TELEGRAM=the-same-value-as-backend
VG_API_BASE_URL=http://127.0.0.1:8000
```

3. Start Backend first, then the worker:

```powershell
.\.venv\Scripts\Activate.ps1
python -m services.telegram
```

4. In the dashboard, open **Telegram**, generate a link code, and send `/start VG-XXXXXX` to the bot.
5. The worker authenticates with `X-Service-Token` + `X-Service-Name: telegram-worker` and scopes tenant data with `X-Tenant-ID`. A user JWT is not required.

If `VG_TELEGRAM_BOT_TOKEN` is empty, the worker logs a warning and stays in degraded mode.

Commands: `/start`, `/status`, `/cameras`, `/today`, `/week`, `/help`, `/stop`. Alerts include an inline **Подтвердить событие** button.

## Tests

```powershell
python -m pytest
cd frontend
npm ci
npm run build
npm test
```

Integration tests live in `tests/integration/` and use synthetic frames marked `source="test"`. CPU smoke numbers printed by pytest are **Linux CI synthetic-stub measurements**, not Windows 11 hardware results.

## PostgreSQL (production)

```powershell
pip install -e ".[postgres]"
```

Set `VG_DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/visionguard`, set `VG_ENV=production`, and run `alembic -c backend\alembic.ini upgrade head`. Outside `development`/`test`, startup raises `ValueError` if `VG_SECRET_KEY`, service tokens, bootstrap password, media signing key, or `VG_CAMERA_CRED_KEY` are empty, default, or weak. In production, `POST /api/v1/internal/events` rejects `source="test"`.

## Repository layout

```
shared/              Wave 0 contracts and DTOs
services/camera/     RTSP/ONVIF ingest, reconnect, frame queue
services/cv/         YOLOX/RT-DETR detection, tracking, zone rules, media
backend/             FastAPI, SQLAlchemy, Alembic, auth, REST API
services/telegram/   aiogram 3 bot, alerts, daily/weekly reports
frontend/            React dashboard
tests/               pytest suite, including E2E integration
security/            license register and policies
scripts/             Windows 11 launch and model-download helpers
```

## License notes

See `ARCHITECTURE.md` §3 and `security/licenses/DEPENDENCIES.md`. Model weights are **not** committed; `services/cv/models/manifest.json` records source, license, and SHA-256 after download.
