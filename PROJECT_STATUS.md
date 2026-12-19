# VisionGuard AI — PROJECT STATUS

**Обновлено:** 19.12.2026 (UTC)
**Текущая фаза:** **Phase 1–6 реализованы; Phase 7A QA/E2E выполнена в этой ветке; Phase 7B Security Audit и Phase 8 Release не закрыты**
**Активные агенты разработки:** Agent 6 (QA & Integration) на ветке `cursor/phase6-qa-integration-7d64`; Agent 7 параллельно работает в `security/`
**Руководитель:** AI Project Manager / Software Architect (PM)

---

## 1. Сводка

| Показатель | Значение |
|---|---|
| Phase 1 документы | 4 из 4 в корне репозитория |
| Git-репозиторий | `Argen008/visionguard-ai`, базовая ветка `main` |
| Wave 0 (`shared/`) | Реализовано |
| Phase 2 Camera + CV | Реализовано |
| Phase 3 Backend + DB | Реализовано |
| Phase 4 Telegram worker | Реализовано; Backend принимает service-token Telegram |
| Phase 5 Frontend | Реализовано |
| Phase 6 Integration | Реализовано: Telegram↔Backend, bind, tenant scope, E2E |
| Phase 7A QA | E2E, report math, CPU smoke, Windows launch scripts |
| Автотесты Python | `python -m pytest` → **90 passed**, 0 failed |
| Автотесты Frontend | `npm test` → **8 passed**, 0 failed; `npm run build` успешен |
| Alembic | SQLite MVP, `0001_initial` |
| Публикация веб-приложения | Не выполнялась (по заданию) |

---

## 2. Статус направлений

| Направление | Статус | Выполнено | Осталось |
|---|---|---|---|
| **PM / Wave 0** | done | Контракты Pydantic v2, enums, error envelope | — |
| **Camera** | done (код + unit-тесты) | RTSP URL Hikvision/Dahua/ONVIF/generic, reconnect, health, ONVIF | Проверка на реальном регистраторе владельца |
| **CV** | done (код + unit-тесты) | PersonDetector, YOLOX/RT-DETR, tracker, zone rules, snapshot/clip | Скачать веса YOLOX-Nano на машине владельца |
| **Backend** | done + Phase 6 seams | JWT/RBAC, ingest, media, reports; telegram-worker service token + `POST /internal/telegram/bind` | PDF-экспорт упрощён |
| **Telegram** | done | aiogram 3, alerts, reports, bind через Backend | Живая доставка без токена бота в этой среде не проверялась |
| **Frontend** | done | Dashboard, камеры, зоны, события, аналитика, Telegram settings | Проверка владельцем на Windows 11 |
| **QA** | Phase 7A done | 90 pytest, E2E CV→Backend→Telegram, report math, Linux CI CPU smoke | Реальный RTSP-поток и Windows 11 hardware bench — владелец |
| **Security** | parallel | Agent 7 аудирует `security/` | Полный аудит Phase 7B |

---

## 3. Дорожная карта Phases 1–8

- [x] **Phase 1 — Architecture**
- [x] **Wave 0 — Shared contracts**
- [x] **Phase 2 — Camera Integration и Computer Vision**
- [x] **Phase 3 — Backend и Database**
- [x] **Phase 4 — Telegram и Reports**
- [x] **Phase 5 — Frontend Dashboard**
- [x] **Phase 6 — Integration**
- [x] **Phase 7A — QA и E2E Verification**
- [ ] **Phase 7B — Security Audit** (Agent 7, каталог `security/`)
- [ ] **Phase 8 — Release**

---

## 4. Phase 6 integration fixes

| # | Проблема | Исправление |
|---|---|---|
| 1 | Telegram worker вызывал `/cameras`, `/reports/*`, `/analytics/summary`, `/events/{id}/acknowledge`, media download с service token, а Backend требовал user JWT | Маршруты принимают `telegram-worker` + обязательный `X-Tenant-ID`; чужой тенант → 404 |
| 2 | `POST /api/v1/internal/telegram/bind` отсутствовал | Реализован: одноразовый код, подписка чата, аудит `telegram.bind` |
| 3 | `source="test"` отклонялся только при `VG_ENV=production` | Отклоняется вне явного `development`/`test`; pytest работает в `VG_ENV=test` |
| 4 | Пути evidence CV и Backend нужно было сверить | Оба используют `storage/<tenant_id>/<camera_id>/<yyyy>/<mm>/<dd>/<event_id>/{snapshot.jpg,clip.mp4}` |
| 5 | Отчёты не отдавали `unacknowledged` | Daily/weekly считают `acknowledged`, `false_positive`, `unacknowledged` из БД |

Минимальная правка Telegram: `/start` больше не трактует любой 404 bind как «Backend ещё не принимает привязку».

---

## 5. Фактические результаты тестов (19.12.2026)

```
python -m pytest
........................................................................ [ 80%]
..................                                                       [100%]
90 passed, 1 warning in 12.00s
```

Состав: 44 Wave 0/2/3 + 33 Telegram + 13 новых integration/QA = **90**.

```
cd frontend && npm ci && npm run build && npm test
Test Files  4 passed (4)
Tests  8 passed (8)
```

CPU smoke (**Linux CI**, synthetic stub detector + tracker + zone rule, **не** замер Windows 11 / реального YOLOX):

```
frames=40 elapsed_s=0.0155 synthetic_fps=2576.07 avg_latency_ms=0.373 p95_latency_ms=0.402 events=12
```

Эти цифры описывают только дешёвый stub-конвейер в CI. Их нельзя выдавать за FPS YOLOX-Nano на целевом Windows 11 CPU.

---

## 6. Ошибки

| # | Дата | Описание | Статус |
|---|---|---|---|
| 1 | 19.12.2026 | SQLite UUID bind требовал `uuid.UUID`, не `str` | closed |
| 2 | 19.12.2026 | Line-cross не срабатывал при касании линии | closed |
| 3 | 19.12.2026 | Telegram worker не мог читать камеры/отчёты и подтверждать события без user JWT | closed in Phase 6 |
| 4 | 19.12.2026 | `/internal/telegram/bind` отсутствовал | closed in Phase 6 |

---

## 7. Интеграционные проблемы

| # | Дата | Описание | Статус |
|---|---|---|---|
| 1 | 19.12.2026 | Нет доступа исполнителя к Windows 11 и реальному DVR/NVR | open — проверка владельцем |
| 2 | 19.12.2026 | Веса YOLOX-Nano не скачивались в среде Phase 2/3 | open — `python scripts/download_yolox_nano.py` |
| 3 | 19.12.2026 | Живая доставка Telegram без bot token в CI не проверялась | open — владелец задаёт `VG_TELEGRAM_BOT_TOKEN` |

---

## 8. Известные риски

Клипы MVP пишутся через OpenCV `mp4v` fallback, если нет encoded remux. Лицензию FFmpeg внутри wheel OpenCV подтверждает Agent 7. Скрипты `scripts/run_local.ps1` / `run_local.bat` рассчитаны на Windows 11; в этой Linux CI среде они не исполнялись.

---

## 9. Журнал лицензионных решений

| # | Дата | Решение | Статус |
|---|---|---|---|
| L1 | 19.12.2026 | Не использовать `ultralytics` / YOLO AGPL/GPL | Применено в коде |
| L2 | 19.12.2026 | YOLOX-Nano / RT-DETR ONNX | Применено |
| L3 | 19.12.2026 | ONNX Runtime + OpenCV headless | Применено |
| L4 | 19.12.2026 | Собственный ByteTrack-style IoU tracker | Применено |
| L7 | 19.12.2026 | Реестр зависимостей | `security/licenses/DEPENDENCIES.md` (Agent 7) |

Новых зависимостей в Phase 6/7A не добавлялось.

---

## 10. Интеграционные контрольные точки

| Gate | Статус |
|---|---|
| G0 | Документы Phase 1 в репозитории |
| G1 | Код Camera/CV готов; реальный поток регистратора не проверялся в этой среде |
| G2 | `POST /api/v1/internal/events` принимает события; `/internal/cameras/config` отдаёт конфиг |
| G3 | Daily/weekly reports считаются из БД; Telegram форматирует ответы Backend |
| G4 | Frontend собирается и проходит 8 тестов |
| G5 | E2E: synthetic TEST frame → CV stub → ingest → SQLite → reports → Telegram ack → audit |
| G6 | QA 7A зелёный; security audit 7B ещё у Agent 7 |
| G7 | Не начат |

---

## 11. Следующие действия

1. Владелец: Windows 11 + `scripts/run_local.ps1`, реальный Hikvision/Dahua, `python scripts/download_yolox_nano.py`.
2. Задать `VG_TELEGRAM_BOT_TOKEN` и проверить `/start VG-...` на живом боте.
3. Дождаться Phase 7B Security & License Audit в `security/`.
4. Не публиковать веб-приложение до приёмки.
