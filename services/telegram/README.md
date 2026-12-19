# Telegram worker (Phase 4)

aiogram 3 bot, real-time event alerts, and APScheduler daily/weekly reports.

## Run

```powershell
$env:VG_TELEGRAM_BOT_TOKEN = "<token from BotFather>"
$env:VG_SERVICE_TOKEN_TELEGRAM = "<same value as backend>"
$env:VG_API_BASE_URL = "http://127.0.0.1:8000"
python -m services.telegram
```

If `VG_TELEGRAM_BOT_TOKEN` / `TELEGRAM_BOT_TOKEN` is empty, the worker logs a warning and stays in degraded mode. Tests and local imports do not crash.

Optional: `VG_API_ACCESS_TOKEN` (JWT) for Backend routes that currently require a user session (`/cameras`, `/reports/*`, `/events/{id}/acknowledge`, media download). Internal notification routes use `X-Service-Token`.

## Commands (Russian)

`/start`, `/status`, `/cameras`, `/today`, `/week`, `/help`, `/stop`

Reports and alerts are formatted only from Backend payloads. Empty periods render «Событий не зафиксировано».
