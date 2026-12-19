# VisionGuard AI — PROJECT STATUS

**Обновлено:** 19.12.2026 (UTC)
**Текущая фаза:** **Wave 0 + Phase 2 + Phase 3 реализованы в коде; Phase 4–8 не начаты**
**Активные агенты разработки:** работа выполнена одним исполнителем последовательно (специализированные субагенты не запускались)
**Руководитель:** AI Project Manager / Software Architect (PM)

---

## 1. Сводка

| Показатель | Значение |
|---|---|
| Phase 1 документы | 4 из 4 в корне репозитория |
| Git-репозиторий | Инициализирован: `Argen008/visionguard-ai` |
| Wave 0 (`shared/`) | Реализовано |
| Phase 2 Camera + CV | Реализовано |
| Phase 3 Backend + DB | Реализовано |
| Phase 4 Telegram worker | Не начата (есть REST-заготовки `/telegram/*` и internal notifications) |
| Phase 5 Frontend | Не начата (каталог-заглушка) |
| Автотесты | `python -m pytest` → **44 passed**, 0 failed |
| Alembic | `alembic -c backend/alembic.ini upgrade head` → `0001_initial` на SQLite |
| Публикация веб-приложения | Не выполнялась (по заданию) |

---

## 2. Статус направлений

| Направление | Статус | Выполнено | Осталось |
|---|---|---|---|
| **PM / Wave 0** | done | Контракты Pydantic v2, enums, error envelope, каркас репозитория | Интеграция pipeline (Phase 6) |
| **Camera** | done (код + unit-тесты) | RTSP URL Hikvision/Dahua/ONVIF/generic, маскирование паролей, reconnect, health, FrameQueue, FPS throttle, motion pre-filter, ONVIF discovery wrapper | Проверка на реальном регистраторе владельца |
| **CV** | done (код + unit-тесты) | PersonDetector, YOLOX/RT-DETR ONNX CPU, ByteTrack IoU tracker, zone/loiter/line/cooldown, snapshot/clip writer | Скачать веса YOLOX-Nano; бенчмарк на целевом CPU |
| **Backend** | done (код + integration tests) | FastAPI `/api/v1`, SQLite/PostgreSQL URL, JWT, Argon2id, RBAC, tenant isolation, AES-GCM credentials, ingest, media, analytics, reports, audit | Phase 4 worker; PDF-экспорт упрощён |
| **Telegram** | not started | Placeholder `services/telegram/` | Бот aiogram 3 |
| **Frontend** | not started | Placeholder `frontend/` | Dashboard |
| **QA** | partial | pytest suite Wave 0/2/3 | E2E на реальном потоке, perf |
| **Security** | partial | Шифрование, RBAC, audit, license register | Полный аудит Phase 7 |

---

## 3. Дорожная карта Phases 1–8

- [x] **Phase 1 — Architecture**
- [x] **Wave 0 — Shared contracts**
- [x] **Phase 2 — Camera Integration и Computer Vision**
- [x] **Phase 3 — Backend и Database**
- [ ] **Phase 4 — Telegram и Reports** (worker)
- [ ] **Phase 5 — Frontend Dashboard**
- [ ] **Phase 6 — Integration**
- [ ] **Phase 7 — QA и Security Audit**
- [ ] **Phase 8 — Release**

---

## 4. Выполненные задачи (Wave 0 + Phase 2 + Phase 3)

| # | Задача | Результат |
|---|---|---|
| 1 | Корневые документы Phase 1 | `ARCHITECTURE.md`, `API_CONTRACT.md`, `AGENT_TASKS.md`, `PROJECT_STATUS.md` |
| 2 | Каркас репозитория | `pyproject.toml`, `.gitignore`, `.env.example`, `README.md`, каталоги сервисов |
| 3 | Shared DTO/enums | `shared/` |
| 4 | Camera service | `services/camera/` |
| 5 | CV service | `services/cv/`, `scripts/download_yolox_nano.py` |
| 6 | Backend API + DB | `backend/` FastAPI, SQLAlchemy 2.0, Alembic |
| 7 | Тесты | `tests/` — 44 passed |

Фактический вывод тестов:

```
python -m pytest
............................................                             [100%]
44 passed, 1 warning in 5.77s
```

---

## 5. Ошибки

| # | Дата | Описание | Статус |
|---|---|---|---|
| 1 | 19.12.2026 | SQLite UUID bind требовал `uuid.UUID`, не `str` — исправлено в фикстурах тестов | closed |
| 2 | 19.12.2026 | Line-cross не срабатывал при касании линии (`orient` строгое неравенство) — inclusive intersection | closed |

---

## 6. Интеграционные проблемы

| # | Дата | Описание | Статус |
|---|---|---|---|
| 1 | 19.12.2026 | Нет доступа исполнителя к Windows 11 и реальному DVR/NVR; RTSP/ONVIF проверены unit-тестами и отрицательным test-connection | open — проверка владельцем |
| 2 | 19.12.2026 | Веса YOLOX-Nano не скачивались в этой среде; детектор без файла поднимает `MissingModelError` и не выдумывает bbox | open — `python scripts/download_yolox_nano.py` |

---

## 7. Известные риски

См. исходный список R1–R10. Дополнительно: клипы MVP пишутся через OpenCV `mp4v` fallback, если нет encoded remux; лицензию FFmpeg внутри wheel OpenCV должен подтвердить Agent 7.

---

## 8. Журнал лицензионных решений

| # | Дата | Решение | Статус |
|---|---|---|---|
| L1 | 19.12.2026 | Не использовать `ultralytics` / YOLO AGPL/GPL | Применено в коде |
| L2 | 19.12.2026 | YOLOX-Nano / RT-DETR ONNX | Применено |
| L3 | 19.12.2026 | ONNX Runtime + OpenCV headless | Применено |
| L4 | 19.12.2026 | Собственный ByteTrack-style IoU tracker | Применено |
| L7 | 19.12.2026 | Реестр зависимостей | `security/licenses/DEPENDENCIES.md` |

---

## 9. Интеграционные контрольные точки

| Gate | Статус |
|---|---|
| G0 | Документы Phase 1 в репозитории; реализация Wave 0/2/3 выполнена по ним |
| G1 | Код Camera/CV готов; реальный поток регистратора не проверялся в этой среде |
| G2 | `POST /api/v1/internal/events` принимает события; `/internal/cameras/config` отдаёт конфиг (покрыто тестами) |
| G3–G7 | Не начаты |

---

## 10. Следующие действия

1. Владелец: проверить установку на Windows 11 и подключение к реальному регистратору.
2. Скачать YOLOX-Nano: `python scripts/download_yolox_nano.py`.
3. Phase 4: Telegram worker.
4. Phase 5: Frontend dashboard.
5. Не публиковать веб-приложение до готовности frontend и приёмки.
