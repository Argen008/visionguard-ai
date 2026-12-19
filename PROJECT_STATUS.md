# VisionGuard AI — PROJECT STATUS

**Обновлено:** 19.12.2026 (UTC)
**Текущая фаза:** **Phase 7 завершена (0 Critical, 0 High, чистые коммерческие лицензии). Репозиторий готов к Phase 8 Release.**
**Активные агенты разработки:** Agent 3 + Agent 7 (Security Hardening & Release Prep) на ветке `cursor/security-hardening-release-prep-ad6d`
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
| Phase 7B Security | Аудит выполнен; VG-SEC-001/002/003 исправлены; **0 Critical, 0 High** |
| Лицензии | `python security/check_licenses.py` → exit 0, коммерчески чистые |
| Автотесты Python | `python -m pytest` → **121 passed**, 0 failed, 0 xfailed |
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
| **Backend** | done + Phase 7 hardening | JWT/RBAC, ingest, media confinement, production secret checks, camera-worker-only config | PDF-экспорт упрощён |
| **Telegram** | done | aiogram 3, alerts, reports, bind через Backend | Живая доставка без токена бота в этой среде не проверялась |
| **Frontend** | done | Dashboard, камеры, зоны, события, аналитика, Telegram settings | Проверка владельцем на Windows 11 |
| **QA** | Phase 7A done | pytest, E2E CV→Backend→Telegram, report math, Linux CI CPU smoke | Реальный RTSP-поток и Windows 11 hardware bench — владелец |
| **Security** | Phase 7B done | 0 Critical, 0 High; VG-SEC-001/002/003 Fixed / Remediated; лицензии чистые | Medium/Low backlog; Windows 11 hardening checklist владельца |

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
- [x] **Phase 7B — Security Audit** (0 Critical, 0 High, clean commercial licenses)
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

## 5. Phase 7B security remediation

| ID | Severity | Status | Fix |
|---|---|---|---|
| VG-SEC-001 | High | Fixed / Remediated | `_resolve_path` удерживает файл внутри `VG_STORAGE_ROOT` через `.resolve()` и `is_relative_to`; `..` и абсолютный escape → 403/404 |
| VG-SEC-002 | High | Fixed / Remediated | Вне development/test старт отвергает дефолтные/слабые `VG_SECRET_KEY`, service tokens, bootstrap password, media signing key и пустой `VG_CAMERA_CRED_KEY` |
| VG-SEC-003 | High | Fixed / Remediated | `/internal/cameras/config` только для `camera-worker`; обязательный `X-Tenant-ID`; `cv-worker` → 403; cross-tenant config не отдаётся |

Medium VG-SEC-004…007 и Low VG-SEC-008…014 остаются в `security/SECURITY_AUDIT.md` как рекомендации и не блокируют Phase 8.

---

## 6. Фактические результаты тестов (19.12.2026)

```
python security/check_licenses.py
OK: no ultralytics / AGPL / GPL packages or licenses found.
# exit 0
```

```
python -m pytest
........................................................................ [ 59%]
.................................................                        [100%]
121 passed, 1 warning in 19.86s
```

Состав: 90 прежних pytest + 31 security (включая регрессии VG-SEC-001/002/003) = **121 passed**, 0 failed, 0 xfailed.

```
python -m pytest security/test_security.py --tb=short -ra
31 passed
```

```
cd frontend && npm ci && npm run build && npm test
✓ built
Test Files  4 passed (4)
Tests  8 passed (8)
```

CPU smoke (**Linux CI**, synthetic stub detector + tracker + zone rule, **не** замер Windows 11 / реального YOLOX) остаётся измерением Phase 7A и не выдаётся за FPS YOLOX-Nano на целевом Windows 11 CPU.

---

## 7. Ошибки

| # | Дата | Описание | Статус |
|---|---|---|---|
| 1 | 19.12.2026 | SQLite UUID bind требовал `uuid.UUID`, не `str` | closed |
| 2 | 19.12.2026 | Line-cross не срабатывал при касании линии | closed |
| 3 | 19.12.2026 | Telegram worker не мог читать камеры/отчёты и подтверждать события без user JWT | closed in Phase 6 |
| 4 | 19.12.2026 | `/internal/telegram/bind` отсутствовал | closed in Phase 6 |
| 5 | 19.12.2026 | VG-SEC-001 media path escape from `VG_STORAGE_ROOT` | closed in Phase 7 |
| 6 | 19.12.2026 | VG-SEC-002 production accepted default secrets | closed in Phase 7 |
| 7 | 19.12.2026 | VG-SEC-003 camera config leaked RTSP credentials without least privilege / tenant scope | closed in Phase 7 |

---

## 8. Интеграционные проблемы

| # | Дата | Описание | Статус |
|---|---|---|---|
| 1 | 19.12.2026 | Нет доступа исполнителя к Windows 11 и реальному DVR/NVR | open — проверка владельцем |
| 2 | 19.12.2026 | Веса YOLOX-Nano не скачивались в среде Phase 2/3 | open — `python scripts/download_yolox_nano.py` |
| 3 | 19.12.2026 | Живая доставка Telegram без bot token в CI не проверялась | open — владелец задаёт `VG_TELEGRAM_BOT_TOKEN` |

---

## 9. Известные риски

Клипы MVP пишутся через OpenCV `mp4v` fallback, если нет encoded remux. Лицензию FFmpeg внутри wheel OpenCV подтверждает Agent 7. Скрипты `scripts/run_local.ps1` / `run_local.bat` рассчитаны на Windows 11; в этой Linux CI среде они не исполнялись.

Перед production-стартом владелец задаёт уникальные секреты из `.env.example` и выполняет чеклист `security/SECURITY_AUDIT.md` §11.

---

## 10. Журнал лицензионных решений

| # | Дата | Решение | Статус |
|---|---|---|---|
| L1 | 19.12.2026 | Не использовать `ultralytics` / YOLO AGPL/GPL | Применено в коде |
| L2 | 19.12.2026 | YOLOX-Nano / RT-DETR ONNX | Применено |
| L3 | 19.12.2026 | ONNX Runtime + OpenCV headless | Применено |
| L4 | 19.12.2026 | Собственный ByteTrack-style IoU tracker | Применено |
| L7 | 19.12.2026 | Реестр зависимостей | `security/licenses/DEPENDENCIES.md` (Agent 7) |
| L8 | 19.12.2026 | Повторный `python security/check_licenses.py` после remediation | exit 0, clean commercial licenses |

Новых зависимостей в Phase 7 не добавлялось.

---

## 11. Интеграционные контрольные точки

| Gate | Статус |
|---|---|
| G0 | Документы Phase 1 в репозитории |
| G1 | Код Camera/CV готов; реальный поток регистратора не проверялся в этой среде |
| G2 | `POST /api/v1/internal/events` принимает события; `/internal/cameras/config` отдаёт конфиг только `camera-worker` с tenant scope |
| G3 | Daily/weekly reports считаются из БД; Telegram форматирует ответы Backend |
| G4 | Frontend собирается и проходит 8 тестов |
| G5 | E2E: synthetic TEST frame → CV stub → ingest → SQLite → reports → Telegram ack → audit |
| G6 | QA 7A зелёный; security 7B закрыт: 0 Critical, 0 High, лицензии чистые |
| G7 | Phase 8 Release — следующий шаг, приёмка владельцем |

---

## 12. Следующие действия

1. Phase 8: сборка под Windows 11, документация установки, `THIRD_PARTY_LICENSES`, тег `v0.1.0-mvp`.
2. Владелец: Windows 11 + `scripts/run_local.ps1`, реальный Hikvision/Dahua, `python scripts/download_yolox_nano.py`.
3. Задать уникальные production-секреты и `VG_TELEGRAM_BOT_TOKEN`, проверить `/start VG-...` на живом боте.
4. Не публиковать веб-приложение до приёмки.
