# VisionGuard AI — Архитектура проекта

**Версия документа:** 0.1 (Phase 1 — Architecture)
**Дата:** 19.12.2026 (Бишкек, UTC+6)
**Владелец документа:** AI Project Manager / Software Architect (PM)
**Статус:** Подготовлено, ожидает утверждения владельцем (Арген)

---

## 1. Обзор и коммерческие цели

**VisionGuard AI** — коммерческая AI-система видеонаблюдения для бизнеса, которая подключается к **уже установленным** камерам и видеорегистраторам (DVR/NVR) клиента, без замены оборудования.

Основные функции продукта:

1. **Подключение** к существующим IP-камерам, DVR/NVR (Hikvision, Dahua и ONVIF-совместимым устройствам) по RTSP/ONVIF.
2. **Анализ видеопотока** на CPU: обнаружение людей, трекинг объектов, анализ активности в заданных зонах.
3. **Фиксация событий**: вход/выход из зоны, присутствие вне рабочих часов, длительное пребывание (loitering), подсчёт людей и т. п.
4. **Сохранение доказательств**: снимок (snapshot) и видеоклип события (pre-event + post-event).
5. **Отчёты**: ежедневные отчёты и недельная статистика по объектам и камерам.
6. **Доставка в Telegram**: мгновенные уведомления с фото/видео, ежедневные и недельные отчёты.
7. **Веб-панель (Dashboard)**: управление камерами и зонами, лента событий, аналитика, отчёты, настройки Telegram.
8. **Мультитенантность**: несколько компаний-клиентов в одной установке с полной изоляцией данных.

### 1.1 Коммерческие цели MVP

| Цель | Критерий успеха MVP |
|---|---|
| Работа на дешёвом оборудовании клиента | Стабильный анализ 4–8 камер на типичном офисном CPU (Intel Core i5 / AMD Ryzen 5, без GPU) — целевое значение, подтверждается бенчмарком QA |
| Совместимость с парком регистраторов | Подключение к Hikvision/Dahua DVR/NVR через RTSP-каналы и ONVIF |
| Юридически чистая коммерческая дистрибуция | Только зависимости с permissive-лицензиями (MIT / Apache-2.0 / BSD / ISC / PSF / Public Domain) либо LGPL при соблюдении условий динамической линковки |
| Достоверность данных | Любое событие, снимок, отчёт формируется **только** из реального видеопотока |
| Готовность к продаже SaaS/on-premise | Multi-tenancy, RBAC, аудит, защищённые учётные данные камер |

### 1.2 Что НЕ входит в MVP

- Распознавание лиц, биометрия, идентификация личности (**запрещено в MVP**).
- Распознавание автомобильных номеров (ANPR).
- Облачные GPU-сервисы, NVIDIA CUDA.
- Генерация «демонстрационных» или синтетических событий в продуктивной системе.
- Мобильные приложения (только веб-панель + Telegram).

---

## 2. Ограничения (обязательные для всех агентов)

| Ограничение | Следствие для архитектуры |
|---|---|
| Windows 11 | Пути через `pathlib`, запуск сервисов как Windows-процессов/служб, без жёсткой зависимости от Docker/Linux-only API; Media Foundation как вариант кодирования видео |
| VS Code | Конфигурации `.vscode/` (launch/tasks), единый `pyproject.toml`, workspace-настройки |
| **CPU only, без NVIDIA GPU** | Лёгкие модели (YOLOX-Nano/Tiny/S), ONNX Runtime / OpenVINO (CPU), низкий FPS анализа, motion pre-filter |
| Имеется видеорегистратор (DVR/NVR) | Работа через RTSP-каналы регистратора (Hikvision: `/Streaming/Channels/<ch>02` sub-stream; Dahua: `/cam/realmonitor?channel=<ch>&subtype=1`) |
| Минимальный бюджет | Open-source permissive-стек, SQLite для MVP, локальное хранение медиа на диске |
| **Без распознавания лиц в MVP** | Детектор выдаёт только класс «person» (и при необходимости объекты), без биометрических признаков и эмбеддингов лиц |
| **Без фиктивных результатов наблюдения** | Запрещены mock-события в prod-пути; тестовые данные допустимы только в `tests/` и помечены как тестовые; UI показывает «нет данных», а не выдуманные значения |

---

## 3. Аудит коммерческих лицензий (КРИТИЧНО)

> ⚠️ **Главное предупреждение:** пакет **`ultralytics` (YOLOv8 / YOLO11)** распространяется под **AGPL-3.0**. Для закрытого коммерческого продукта (SaaS или on-premise дистрибуция) требуется **платная коммерческая лицензия Ultralytics Enterprise**, иначе необходимо открыть исходный код всего производного продукта под AGPL-3.0. **YOLOv5, YOLOv7, YOLOv9** также распространяются под **GPL-3.0 / AGPL-3.0**. Поэтому в VisionGuard AI **запрещено** использовать `ultralytics` и модели YOLOv5/v7/v8/v9/v11 без отдельного решения владельца о покупке лицензии.

### 3.1 Рекомендуемый CV-стек (коммерчески безопасный)

| Компонент | Выбор | Лицензия | Комментарий |
|---|---|---|---|
| Инференс-движок | **ONNX Runtime** | MIT | Кроссплатформенно, CPU Execution Provider |
| Инференс-движок (альт.) | **OpenVINO Runtime** | Apache-2.0 | Хорошо оптимизирован под Intel CPU, INT8 через NNCF |
| Детектор | **YOLOX-Nano / YOLOX-Tiny / YOLOX-S** | Apache-2.0 | Экспорт в ONNX; класс COCO «person» |
| Детектор (альт.) | **RT-DETR** | Apache-2.0 | Точнее, но тяжелее; только если хватит CPU-бюджета |
| Обработка изображений/видео | **OpenCV** (`opencv-python-headless`) | Apache-2.0 | Для 4.5+; проверить лицензию сборки FFmpeg внутри wheel |
| Трекинг | **ByteTrack** (оригинальная реализация) | MIT | Можно использовать собственный портированный код |
| Трекинг (альт.) | **Norfair** | BSD-3-Clause | Простой CPU-friendly трекер |
| Численные вычисления | NumPy | BSD-3-Clause | |
| Экспорт/квантование | `onnx`, `onnxsim`, NNCF | Apache-2.0 | Только на этапе подготовки модели |

**Примечание о YOLO в ТЗ:** формулировка «YOLO» в задачах Agent 1 трактуется как «семейство одностадийных детекторов». В реализации используется **YOLOX** (Apache-2.0) или **RT-DETR** (Apache-2.0), а не `ultralytics`.

> ⚠️ Веса моделей, загруженные со сторонних хабов, нужно проверять отдельно: лицензия весов может отличаться от лицензии кода. Конвертированные из `ultralytics` веса наследуют AGPL. Используются только официальные веса YOLOX (Megvii) / RT-DETR с лицензией Apache-2.0. Agent 7 фиксирует источник и хэш каждого файла весов.

### 3.2 FFmpeg / кодирование видео

- FFmpeg распространяется под **LGPL-2.1+** только если собран **без** `--enable-gpl`. Сборки с `--enable-gpl` и **libx264** становятся **GPL-2.0+** — **избегать**.
- PyPI-пакеты `opencv-python` поставляют собственную сборку FFmpeg; лицензию этой сборки и файл `LICENSE-3RD-PARTY.txt` обязан проверить **Agent 7** для конкретной зафиксированной версии.
- Для записи клипов предпочтительно:
  1. **Stream copy (remux)** исходного H.264/H.265 потока регистратора в MP4-контейнер — без перекодирования, без кодера;
  2. либо **OpenH264** (BSD-2-Clause) — с учётом условий патентного пула Cisco (для бинарников Cisco);
  3. либо системный **Media Foundation** на Windows (через FFmpeg `-c:v h264_mf` в LGPL-сборке) — при наличии кодека в системе;
  4. H.265 от регистратора — хранить как есть (remux) и при необходимости отдавать снимок в JPEG.

### 3.3 Backend

| Библиотека | Лицензия |
|---|---|
| FastAPI | MIT |
| Starlette | BSD-3-Clause |
| Uvicorn | BSD-3-Clause |
| SQLAlchemy | MIT |
| SQLite (MVP) | Public Domain |
| PostgreSQL (production) | PostgreSQL License |
| psycopg (v3) | LGPL-3.0 — допустимо при динамической линковке и соблюдении условий LGPL; проверить Agent 7 |
| Alembic | MIT |
| Pydantic / pydantic-settings | MIT |
| onvif-zeep (ONVIF-клиент, Agent 2) | MIT (проверить зависимости zeep — MIT/BSD) |
| av (PyAV, опционально) | BSD-3-Clause; проверить FFmpeg внутри wheel |

### 3.4 Frontend

| Библиотека | Лицензия |
|---|---|
| React / React DOM | MIT |
| TypeScript | Apache-2.0 |
| Tailwind CSS | MIT |
| Vite | MIT |
| React Router | MIT |
| TanStack Query | MIT |
| Recharts (графики) | MIT |

### 3.5 Telegram

| Библиотека | Лицензия |
|---|---|
| aiogram 3 | MIT |
| APScheduler (планировщик отчётов) | MIT |
| httpx | BSD-3-Clause |

### 3.6 Security

| Библиотека | Лицензия |
|---|---|
| cryptography | Apache-2.0 / BSD-3-Clause |
| PyJWT | MIT |
| argon2-cffi | MIT |
| pip-licenses / pip-audit (инструменты аудита) | MIT / Apache-2.0 |

### 3.7 Правила лицензионной политики

1. Разрешены: MIT, Apache-2.0, BSD-2/3-Clause, ISC, PSF, Public Domain, PostgreSQL License, Zlib.
2. Условно разрешены (после ревью Agent 7): LGPL-2.1/3.0 при динамической линковке, MPL-2.0.
3. Запрещены без письменного решения владельца: GPL-2.0/3.0, AGPL-3.0, SSPL, некоммерческие лицензии, модели с ограничением «research only».
4. Каждая новая зависимость добавляется только через PR с записью в `security/licenses/DEPENDENCIES.md` и одобрением Agent 7 + PM.
5. Перед релизом (Phase 8) формируется `THIRD_PARTY_LICENSES` и SBOM.

---

## 4. Архитектура компонентов

### 4.1 Диаграмма компонентов

```mermaid
flowchart LR
    subgraph SITE["Объект клиента"]
        CAM["IP-камеры"]
        DVR["DVR / NVR<br/>Hikvision / Dahua / ONVIF"]
        CAM --> DVR
    end

    subgraph CAMERA["services/camera — Agent 2"]
        RTSP["RTSP Reader<br/>(sub-stream)"]
        ONVIF["ONVIF Discovery<br/>& Health"]
        RECON["Reconnect &<br/>Connection Monitor"]
        RTSP --- RECON
    end

    subgraph PIPE["services/pipeline — PM (интеграция)"]
        FQ["Frame Queue<br/>ring buffer, FPS throttle,<br/>motion pre-filter"]
    end

    subgraph CV["services/cv — Agent 1"]
        DET["Person Detection<br/>YOLOX ONNX / OpenVINO"]
        TRK["Tracking<br/>ByteTrack / Norfair"]
        RULES["Zone & Activity Rules"]
        MEDIA["Clip & Snapshot Writer"]
        DET --> TRK --> RULES --> MEDIA
    end

    subgraph BACK["backend — Agent 3"]
        API["FastAPI REST /api/v1"]
        ING["Internal Ingest<br/>POST /internal/events"]
        DB[("SQLite MVP /<br/>PostgreSQL Prod")]
        STORE[("Media Storage<br/>локальный диск")]
        API --- DB
        ING --- DB
        ING --- STORE
    end

    subgraph TG["services/telegram — Agent 5"]
        BOT["aiogram 3 Bot"]
        SCHED["Report Scheduler<br/>daily / weekly"]
    end

    subgraph FE["frontend — Agent 4"]
        UI["React + TS + Tailwind<br/>Dashboard"]
    end

    DVR -- "RTSP" --> RTSP
    DVR -. "ONVIF" .- ONVIF
    RTSP -- "FramePacket" --> FQ
    FQ -- "FramePacket" --> DET
    RULES -- "EventDTO" --> ING
    MEDIA -- "snapshot / clip files" --> ING
    API -- "REST + JWT" --> UI
    API -- "events / reports" --> BOT
    SCHED -- "report data" --> API
    BOT -- "alerts, photo, video, reports" --> TGUSER["Telegram-пользователи клиента"]
    UI --> WEBUSER["Оператор / администратор компании"]
```

### 4.2 Поток данных

1. **Camera Ingestion (RTSP/ONVIF).** Agent 2 получает sub-stream с регистратора, декодирует кадры, следит за соединением, переподключается с экспоненциальной задержкой, публикует состояние камеры (`online`, `offline`, `reconnecting`, `auth_failed`).
2. **Frame Queue.** Кольцевой буфер ограниченного размера (drop-oldest), прореживание до 2–5 FPS анализа, предварительный фильтр движения (OpenCV background subtraction / frame diff) — инференс запускается только если в кадре есть движение.
3. **CV Pipeline.** Детекция людей → трекинг (стабильные `track_id`) → правила зон и активности → формирование `EventDTO` → запись снимка и клипа из кольцевого буфера pre-event/post-event.
4. **Backend Core API & DB.** Приём события через внутренний endpoint `POST /api/v1/internal/events`, сохранение в БД с `tenant_id`, регистрация медиафайлов, выдача REST API для UI и Telegram.
5. **Telegram Bot & Report Scheduler.** Получает новые события (polling внутреннего API или очередь уведомлений), отправляет фото/видео подписчикам; по расписанию формирует и отправляет ежедневные/недельные отчёты.
6. **React Dashboard.** Отображает камеры, их состояние, зоны, события, медиа, аналитику и отчёты — только реальные данные из API.

### 4.3 Процессы и развёртывание (MVP, Windows 11)

| Процесс | Назначение | Порт (по умолчанию) |
|---|---|---|
| `backend` (uvicorn) | REST API, БД, раздача медиа, статика frontend | 8000 |
| `camera-worker` | RTSP/ONVIF, публикация кадров | — |
| `cv-worker` | детекция, трекинг, события, медиа | — |
| `telegram-worker` | бот + планировщик отчётов | — |

Связь camera-worker → cv-worker в MVP: внутрипроцессная очередь при объединённом запуске (`pipeline`) либо локальный IPC; контракт кадров зафиксирован в `API_CONTRACT.md` §10. Внешние брокеры (Redis/RabbitMQ) — не требуются для MVP.

---

## 5. CPU-бюджет и стратегия оптимизации (Windows 11)

### 5.1 Бюджет

| Параметр | Целевое значение MVP |
|---|---|
| Разрешение анализа | sub-stream 640×360 / 704×576 (D1) |
| Частота анализа | 2–5 FPS на камеру (адаптивно) |
| Модель | YOLOX-Nano (по умолчанию), YOLOX-Tiny/S — если хватает бюджета |
| Точность | FP32 или INT8 (после проверки качества детекции) |
| Потоки инференса | `intra_op_num_threads` ограничено (например, половина логических ядер), чтобы не душить декодирование |
| Целевая задержка события | ≤ 3–5 с от появления человека до фиксации |
| Pre-event / post-event буфер | 5 с до / 10 с после (настраивается) |

> Все значения — **целевые проектные**, а не измеренные. Фактические цифры появляются только после бенчмарка Agent 6 на реальном оборудовании и реальных потоках. Запрещено указывать непроверенные показатели производительности как достигнутые.

### 5.2 Стратегия оптимизации

1. **Sub-stream вместо main-stream** для анализа; main-stream используется только для качественного клипа, если регистратор это позволяет.
2. **Прореживание FPS**: декодировать/анализировать каждый N-й кадр.
3. **Motion gating**: дешёвый детектор движения на уменьшенном кадре в оттенках серого; при отсутствии движения инференс не выполняется (периодический «heartbeat»-кадр раз в N секунд).
4. **Один общий экземпляр модели** на процесс с пакетной обработкой кадров с разных камер (batch 2–4), если это выгодно по замерам.
5. **ONNX Runtime / OpenVINO**, графовые оптимизации, INT8-квантование с калибровкой на реальных кадрах клиента.
6. **Кольцевой буфер закодированных пакетов** для клипов: запись клипа через remux без перекодирования, где это возможно.
7. **Снимок** — JPEG из декодированного кадра события (дёшево).
8. **Graceful degradation**: при перегрузке CPU автоматически снижать FPS анализа и логировать это в метрики.
9. Замеры CPU/RAM/FPS публикуются в `/api/v1/metrics`.

---

## 6. Структура репозитория и матрица владения файлами

```
visionguard-ai/
├── ARCHITECTURE.md            # PM
├── API_CONTRACT.md            # PM
├── AGENT_TASKS.md             # PM
├── PROJECT_STATUS.md          # PM
├── README.md                  # PM
├── pyproject.toml             # PM (общие зависимости; изменения через PM)
├── .gitignore                 # PM
├── .vscode/                   # PM
├── shared/                    # PM — общие модели, DTO, константы (только через PM)
│   ├── models/                #   доменные модели / схемы
│   ├── contracts/             #   DTO между сервисами
│   └── constants.py
├── services/
│   ├── camera/                # Agent 2
│   ├── cv/                    # Agent 1
│   │   └── models/            #   веса ONNX (не коммитятся; хранится manifest с хэшами)
│   ├── pipeline/              # PM — склейка camera → queue → cv → backend
│   └── telegram/              # Agent 5
├── backend/                   # Agent 3
│   ├── app/
│   ├── migrations/            #   Alembic
│   └── storage/               #   медиафайлы (в .gitignore)
├── frontend/                  # Agent 4
├── tests/                     # Agent 6
│   ├── unit/
│   ├── integration/
│   ├── performance/
│   └── fixtures/              #   тестовые данные, помеченные как TEST
├── security/                  # Agent 7
│   ├── audits/
│   ├── licenses/
│   └── policies/
├── docs/                      # общая документация, каждый агент — свой файл docs/<agent>.md
└── scripts/                   # PM — запуск/сборка под Windows
```

### 6.1 Матрица владения (Strict File Ownership Matrix)

| Путь | Владелец | Кто может изменять |
|---|---|---|
| `ARCHITECTURE.md`, `API_CONTRACT.md`, `AGENT_TASKS.md`, `PROJECT_STATUS.md` | PM | Только PM (агенты присылают предложения PM) |
| `shared/**` | PM | Только через одобрение PM |
| `pyproject.toml`, `.gitignore`, `.vscode/**`, `scripts/**` | PM | Только через одобрение PM; запрос на новую зависимость — через Agent 7 |
| `services/cv/**` | Agent 1 | Agent 1; Agent 6 — только тесты в `tests/` |
| `services/camera/**` | Agent 2 | Agent 2 |
| `backend/**` | Agent 3 | Agent 3; security-правки Agent 7 — через согласованный PR |
| `frontend/**` | Agent 4 | Agent 4 |
| `services/telegram/**` | Agent 5 | Agent 5 |
| `services/pipeline/**` | PM | PM при интеграции (Phase 6) |
| `tests/**` | Agent 6 | Agent 6; агенты могут предлагать unit-тесты своих модулей в `tests/unit/<agent>/` через PR к Agent 6 |
| `security/**` | Agent 7 | Agent 7 |
| `docs/<agent>.md` | Соответствующий агент | Соответствующий агент |

**Правило:** один файл — один владелец. Изменение чужого или общего файла — только после согласования с PM и владельцем, отдельным PR.

---

## 7. Общие модели данных

Все сущности содержат `id: UUID`, `created_at`, `updated_at` (UTC). Все тенантные сущности содержат `tenant_id: UUID` и фильтруются по нему на уровне запросов.

### 7.1 `tenants` (Company)

| Поле | Тип | Описание |
|---|---|---|
| `id` | UUID | PK |
| `name` | str | Название компании |
| `slug` | str | Уникальный короткий идентификатор |
| `timezone` | str | IANA, например `Asia/Bishkek` — для отчётов |
| `is_active` | bool | |
| `retention_days` | int | Срок хранения медиа |

### 7.2 `users` + RBAC

| Поле | Тип | Описание |
|---|---|---|
| `id` | UUID | PK |
| `tenant_id` | UUID \| null | `null` только для `superadmin` |
| `email` | str | Уникален в пределах тенанта |
| `password_hash` | str | Argon2id |
| `full_name` | str | |
| `role` | enum | `superadmin`, `company_admin`, `operator`, `viewer` |
| `is_active` | bool | |
| `last_login_at` | datetime \| null | |

### 7.3 `cameras`

| Поле | Тип | Описание |
|---|---|---|
| `id` | UUID | PK |
| `tenant_id` | UUID | |
| `name`, `location` | str | |
| `vendor` | enum | `hikvision`, `dahua`, `onvif`, `generic_rtsp` |
| `device_type` | enum | `ip_camera`, `dvr`, `nvr` |
| `host`, `rtsp_port`, `onvif_port` | str / int | |
| `channel` | int \| null | Номер канала на регистраторе |
| `stream_profile` | enum | `sub`, `main` |
| `rtsp_path` | str \| null | Переопределение пути |
| `username_enc`, `password_enc` | bytes | **Зашифрованы** (AES-GCM, ключ из секрета окружения); никогда не возвращаются в API |
| `analysis_fps` | float | 2–5 |
| `is_enabled` | bool | |
| `status` | enum | `unknown`, `online`, `offline`, `reconnecting`, `auth_failed` |
| `last_seen_at` | datetime \| null | |

### 7.4 `detection_zones`

| Поле | Тип | Описание |
|---|---|---|
| `id`, `tenant_id`, `camera_id` | UUID | |
| `name` | str | |
| `polygon` | JSON | Нормированные точки `[[x, y], ...]`, 0..1 |
| `rule_type` | enum | `intrusion`, `presence`, `loitering`, `line_cross`, `count` |
| `schedule` | JSON \| null | Активные интервалы/дни недели |
| `params` | JSON | Например, `min_dwell_seconds`, `cooldown_seconds` |
| `is_enabled` | bool | |

### 7.5 `events`

| Поле | Тип | Описание |
|---|---|---|
| `id`, `tenant_id`, `camera_id` | UUID | |
| `zone_id` | UUID \| null | |
| `event_type` | enum | `person_detected`, `zone_intrusion`, `after_hours_presence`, `loitering`, `line_crossed`, `camera_offline`, `camera_online` |
| `severity` | enum | `info`, `warning`, `critical` |
| `occurred_at` | datetime | Время кадра (UTC) |
| `ended_at` | datetime \| null | |
| `track_ids` | JSON | Список ID треков (анонимные, без личности) |
| `person_count` | int \| null | |
| `confidence` | float \| null | |
| `metadata` | JSON | Технические детали (модель, версия, FPS) |
| `status` | enum | `new`, `acknowledged`, `false_positive` |
| `acknowledged_by`, `acknowledged_at` | UUID / datetime \| null | |
| `source` | enum | `live` (prod), `test` (только тестовая среда) |

### 7.6 `media_assets`

| Поле | Тип | Описание |
|---|---|---|
| `id`, `tenant_id`, `event_id` | UUID | |
| `kind` | enum | `snapshot`, `clip` |
| `storage_path` | str | Относительный путь, изолирован по `tenant_id` |
| `mime_type` | str | `image/jpeg`, `video/mp4` |
| `size_bytes` | int | |
| `sha256` | str | Контроль целостности |
| `duration_seconds` | float \| null | |
| `width`, `height` | int | |
| `expires_at` | datetime \| null | По retention |

### 7.7 `reports`

| Поле | Тип | Описание |
|---|---|---|
| `id`, `tenant_id` | UUID | |
| `report_type` | enum | `daily`, `weekly` |
| `period_start`, `period_end` | datetime | |
| `status` | enum | `pending`, `ready`, `failed`, `sent` |
| `data` | JSON | Агрегаты, посчитанные из реальных событий |
| `file_path` | str \| null | Экспорт PDF/CSV |
| `generated_at` | datetime \| null | |

### 7.8 `audit_logs`

| Поле | Тип | Описание |
|---|---|---|
| `id` | UUID | |
| `tenant_id` | UUID \| null | |
| `actor_user_id` | UUID \| null | Или `service` |
| `actor_type` | enum | `user`, `service`, `system` |
| `action` | str | Например, `camera.create`, `media.view`, `auth.login_failed` |
| `resource_type`, `resource_id` | str / UUID \| null | |
| `ip_address`, `user_agent` | str \| null | |
| `details` | JSON | Без секретов и паролей |
| `created_at` | datetime | Append-only |

### 7.9 `telegram_subscriptions`

| Поле | Тип | Описание |
|---|---|---|
| `id`, `tenant_id` | UUID | |
| `chat_id` | str | Telegram chat/group id |
| `chat_title` | str \| null | |
| `user_id` | UUID \| null | Связанный пользователь системы |
| `notify_events`, `notify_daily`, `notify_weekly` | bool | |
| `min_severity` | enum | |
| `camera_ids` | JSON \| null | Фильтр камер |
| `is_active` | bool | |
| `linked_at` | datetime | Привязка через одноразовый код |

Дополнительно: `telegram_settings` на уровне тенанта (включён ли бот, время отправки отчётов, язык) — конфигурация, токен бота хранится в секретах, а не в БД открытым текстом.

---

## 8. Git-процесс и стратегия ветвления

### 8.1 Ветки

| Ветка | Назначение |
|---|---|
| `main` | Стабильные релизы (Phase 8) |
| `develop` | Интеграционная ветка; сюда сливаются ветки агентов после ревью PM + QA |
| `agent/cv` | Agent 1 — Computer Vision |
| `agent/camera` | Agent 2 — Camera Integration |
| `agent/backend` | Agent 3 — Backend |
| `agent/frontend` | Agent 4 — Frontend |
| `agent/telegram` | Agent 5 — Telegram & Reports |
| `agent/qa` | Agent 6 — QA |
| `agent/security` | Agent 7 — Security |

### 8.2 Правила

1. Каждая ветка агента создаётся от актуального `develop`.
2. Агент коммитит только в свою ветку и только файлы из своей зоны владения.
3. Формат коммитов: `<scope>: <краткое описание>`, scope = `cv`, `camera`, `backend`, `frontend`, `telegram`, `qa`, `security`, `pm`.
4. Слияние в `develop` — через PR, ревью: PM (архитектура/контракт) + Agent 6 (тесты) + Agent 7 (безопасность/лицензии для зависимостей).
5. Регулярная подтяжка `develop` в ветки агентов (rebase/merge) — по указанию PM, чтобы избежать больших конфликтов.
6. Контрактные изменения (`API_CONTRACT.md`, `shared/`) — сначала предложение PM, затем обновление контракта PM, затем адаптация агентов.
7. Теги релизов: `v0.1.0-mvp` и далее по SemVer.

### 8.3 Текущее состояние репозитория

Репозиторий Git в `/workspace/visionguard-ai/` **ещё не инициализирован**; ветки агентов **не созданы**. Инициализация и создание веток — следующий шаг после утверждения Phase 1 владельцем (см. `PROJECT_STATUS.md`).

---

## 9. Соглашения об именовании

- Python: `snake_case` для модулей/функций, `PascalCase` для классов, DTO с суффиксом `DTO`.
- TypeScript: `PascalCase` для компонентов, `camelCase` для переменных; на границе API — `snake_case` как в JSON.
- Таблицы БД: множественное число, `snake_case` (`media_assets`, `audit_logs`).
- Endpoints: множественное число, kebab-case в путях (`/test-connection`, `/discover-onvif`).
- Переменные окружения: префикс `VG_` (например, `VG_DATABASE_URL`, `VG_SECRET_KEY`, `VG_CAMERA_CRED_KEY`, `VG_TELEGRAM_BOT_TOKEN`).

---

## 10. Мультиагентная организация (Phase 1)

На момент Phase 1 исполнитель работает как **один агент-исполнитель** и **не имеет инструмента запуска параллельных специализированных субагентов**. Поэтому:

- подготовлены отдельные ТЗ для каждого из 7 агентов (`AGENT_TASKS.md`) и единый формат отчёта агента;
- организована последовательная передача результатов через ветки и интеграционные ворота (gates);
- **ни один из 7 агентов разработки фактически не запущен** — статус отражён в `PROJECT_STATUS.md`.
