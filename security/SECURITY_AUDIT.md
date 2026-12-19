# VisionGuard AI — аудит безопасности (Phase 7B)

**Роль:** Agent 7 — Security & License Engineer  
**Ветка:** `cursor/security-license-audit-fae7`  
**База:** `main` (`1094390`)  
**Дата:** 19.12.2026 (UTC)  
**Область:** код `backend/`, `services/camera/`, `services/cv/`, `services/telegram/`, `frontend/`, `shared/`  
**Метод:** чтение исходников + прогон реального FastAPI-приложения через `security/test_security.py`  
**Ограничение:** этот PR меняет только `security/`. Исправления в чужих модулях не вносились.

Все пункты ниже проверены по коду. Если поведение воспроизведено запросом к приложению, это указано явно.

---

## 1. Краткий вердикт

Критических уязвимостей с немедленным неаутентифицированным доступом к чужим данным **не обнаружено**.

Базовые контроли MVP работают:

- JWT HS256 с проверкой `exp` и `type`;
- Argon2id для паролей пользователей;
- RBAC на сервере для четырёх ролей;
- изоляция тенантов на камерах, зонах, событиях, медиа, отчётах, пользователях и журнале аудита;
- AES-GCM для паролей камер;
- пароль камеры не возвращается публичным API.

Релиз блокируют **высокие** находки: отсутствие канонизации пути медиа, отсутствие отказа от секретов по умолчанию в production, выдача расшифрованных RTSP URL внутренним воркерам без обязательного tenant-scope.

| Severity | Количество |
|---|---|
| Critical | 0 |
| High | 3 |
| Medium | 4 |
| Low | 7 |

Автотесты: `python -m pytest security/test_security.py` → **15 passed, 1 xfailed**.  
XFail относится к VG-SEC-001 и подтверждает реальный дефект в `backend/`.

---

## 2. Аутентификация API

### 2.1 JWT

Файл: `backend/app/tokens.py`.

- Алгоритм подписи: `HS256` (`ALGORITHM = "HS256"`, строки 13, 32, 49).
- Проверка: `jwt.decode(..., algorithms=[ALGORITHM])` (строка 55) — алгоритм `none` и чужие алгоритмы отвергаются.
- Access token: `type=access`, `exp` = `VG_ACCESS_TOKEN_MINUTES` (по умолчанию 15), `jti`, `sub`, `tenant_id`, `role`.
- Refresh token: `type=refresh`, TTL `VG_REFRESH_TOKEN_DAYS` (по умолчанию 7), `jti` сохраняется в таблице `refresh_tokens`.

`backend/app/deps.py` `get_current_user` (строки 41–70):

- без Bearer → `401`;
- просроченный токен → `401 token_expired`;
- неверный токен → `401`;
- `type != access` → `401` (refresh нельзя использовать как access);
- роль и `tenant_id` берутся из БД, а не из claim `role` токена.

Проверено тестами:

- `test_forged_and_invalid_jwts_are_rejected` — подпись чужим секретом, `alg=none`, мусор, refresh вместо access → `401`;
- `test_refresh_rotation_and_logout_revoke_refresh_token` — повторное использование refresh после ротации и после logout → `401`.

### 2.2 Refresh token

Файл: `backend/app/api/auth.py`.

- `POST /auth/refresh` проверяет `type=refresh`, наличие `jti` в БД и флаг `revoked` (строки 96–114).
- При успешном refresh старый `jti` помечается `revoked=True` (ротация).
- `POST /auth/logout` отзывает refresh (строки 118–138).

Замечание: access token после logout остаётся действительным до `exp` (обычно ≤ 15 минут). Это Low, см. VG-SEC-013.

Смена пароля **не** отзывает refresh-токены — см. VG-SEC-004.

### 2.3 Пароли пользователей

Файл: `backend/app/passwords.py`.

- `argon2.PasswordHasher()` — Argon2id.
- Фактически созданный bootstrap-хеш начинается с `$argon2id$v=19$m=65536,t=3,p=4`.
- `verify_password` возвращает `False` при несовпадении и при повреждённом хеше.

Политика сложности/длины пароля отсутствует — см. VG-SEC-005.

### 2.4 Rate limit логина

`backend/app/api/auth.py` `_rate_limit` (строки 29–38): in-memory лимит по IP, по умолчанию 20 попыток / 60 с. Для MVP достаточно; при нескольких процессах uvicorn лимит не общий.

Неудачный логин пишется в аудит (`auth.login_failed`).

---

## 3. RBAC (4 роли)

Роли: `superadmin`, `company_admin`, `operator`, `viewer` (`shared/models/enums.py`).  
Сервер — источник авторизации; UI-матрица во `frontend/src/lib/rbac.ts` совпадает с backend.

| Действие | superadmin | company_admin | operator | viewer |
|---|---|---|---|---|
| Чтение камер / зон / событий / медиа / отчётов / аналитики | да (с `X-Tenant-ID`) | свой тенант | свой тенант | свой тенант |
| Создание/изменение/удаление камер | да | да | нет | нет |
| Зоны: запись | да | да | да | нет |
| Acknowledge события | да | да | да | нет |
| Пользователи | да | свой тенант | нет | нет |
| Telegram settings | да | да | нет | нет |
| Audit logs | да | свой тенант | нет | нет |
| Список всех tenants / metrics | да | нет | нет | нет |

Проверено тестами `test_viewer_cannot_mutate_cameras_users_or_settings`, `test_operator_cannot_manage_users_or_create_cameras`, `test_company_admin_cannot_create_superadmin_or_list_all_tenants`, `test_viewer_cannot_acknowledge_events`, `test_unauthenticated_requests_are_rejected`.

`company_admin` не может создать `superadmin` (`backend/app/api/users.py`, строки 60–61).

---

## 4. Мультитенантная изоляция (IDOR)

Источник тенанта для обычного пользователя — `user.tenant_id` из БД (`backend/app/deps.py`, строки 64–68). Чужой `X-Tenant-ID` → `403 tenant_mismatch`.

Проверки владения возвращают `404`, а не `403`, что соответствует `API_CONTRACT.md` §2.2.

| Ресурс | Фильтр | Файл |
|---|---|---|
| cameras | `Camera.tenant_id == auth.tenant_id` | `backend/app/api/cameras.py` `_camera_or_404` (46–49) |
| zones | `zone.tenant_id` и `zone.camera_id` | `backend/app/api/cameras.py` `_zone_or_404` (315–319) |
| events | `event.tenant_id` | `backend/app/api/events.py` `_event_or_404` (23–29) |
| media | `media.tenant_id` | `backend/app/api/media.py` `_media_or_404` (32–36) |
| reports | `report.tenant_id` | `backend/app/api/analytics.py` (92–94) |
| users | `user.tenant_id` для не-superadmin | `backend/app/api/users.py` `_get_user` (96–102) |
| audit logs | `AuditLog.tenant_id` | `backend/app/api/audit.py` (33–36) |
| tenants | свой id для `company_admin` | `backend/app/api/tenants.py` (71–77) |

Проверено тестом `test_cross_tenant_cannot_read_or_modify_cameras_zones_events_media_reports`: Tenant B получает `404` на чтение/изменение/acknowledge/export объектов Tenant A; список камер и событий A не содержит объектов B; audit B не содержит `camera.create` камеры A.

Отдельно: `GET /api/v1/internal/cameras/config` без `X-Tenant-ID` отдаёт камеры всех тенантов — см. VG-SEC-003. Это внутренний контур, не пользовательский IDOR.

---

## 5. Защита RTSP-учётных данных камер

### 5.1 Шифрование at rest

`backend/app/crypto.py`:

- AES-GCM, nonce 12 байт, префикс `gcm:` (строки 34–39);
- ключ из `VG_CAMERA_CRED_KEY` (32 байта url-safe base64);
- fallback Fernet для старых blob.

`POST /cameras` и `PATCH /cameras/{id}` пишут `username_enc` / `password_enc` через `encrypt_secret` (`backend/app/api/cameras.py`, строки 103–104, 159–162).

Проверено: в БД `password_enc` начинается с `gcm:` и не содержит plaintext `camera-secret-XyZ-991`.

### 5.2 API-ответы

`backend/app/serializers.py` `camera_to_api` (строки 18–41): в ответ входят `username` и `has_password`, поля `password` нет. Контракт `API_CONTRACT.md` §5.1 это допускает.

Публичные list/get/create ответы не содержат пароль — тест `test_camera_password_encrypted_in_db_and_absent_from_api_and_audit`.

### 5.3 Логи

- `services/camera/urls.py` `mask_rtsp_url` маскирует пароль как `***`.
- `services/camera/rtsp.py` логирует только `masked_url`.
- `services/camera/session.py` reconnect-лог тоже использует `mask_rtsp_url`.
- `backend/app/audit.py` вычищает ключи, содержащие `password` / `token` / `secret`.
- Аудит `camera.create` пишет только `name` и `host`.

Расшифрованный RTSP URL с паролем уходит только во внутренний `GET /internal/cameras/config` — см. VG-SEC-003.

---

## 6. Защита медиа / видеозаписей

Положительные контроли:

- без JWT и без signed URL → `401` (`backend/app/api/media.py` `_auth_media`);
- чужой тенант → `404`;
- signed URL: HMAC-SHA256 от `media_id:expires`, TTL 300 с (`shared/constants.py`);
- просроченный или поддельный token → `401`;
- каждый просмотр пишет `media.view` в аудит;
- каталог `storage/` не смонтирован как static files;
- путь при ingest строится из UUID (`backend/app/storage.py`), пользовательский filename не используется.

Отрицательный контроль: `_resolve_path` не удерживает файл внутри `VG_STORAGE_ROOT` — см. VG-SEC-001.

`retention_days` хранится у тенанта, фоновой очистки медиа в коде нет — см. VG-SEC-007.

---

## 7. Покрытие аудита

Пишутся действия:

| action | где |
|---|---|
| `auth.login` / `auth.login_failed` / `auth.logout` | `backend/app/api/auth.py` |
| `tenant.create` / `tenant.update` | `backend/app/api/tenants.py` |
| `user.create` / `user.update` / `user.delete` | `backend/app/api/users.py` |
| `camera.create` / `camera.update` / `camera.delete` | `backend/app/api/cameras.py` |
| `zone.create` / `zone.update` / `zone.delete` | `backend/app/api/cameras.py` |
| `event.acknowledge` | `backend/app/api/events.py` |
| `event.ingest` | `backend/app/api/internal.py` |
| `media.view` | `backend/app/api/media.py` |
| `telegram.settings_update` / `telegram.unsubscribe` | `backend/app/api/telegram.py` |

Журнал читают только `company_admin` и `superadmin`. Пароль камеры в audit JSON не попадает.

Не пишутся: `auth.refresh`, `camera.test_connection`, `telegram.link_code`, выдача signed URL. Это Low (VG-SEC-009).

Модель `audit_logs` не имеет API на изменение/удаление — фактически append-only на уровне приложения.

---

## 8. Секреты и переменные окружения

Все секреты читаются из `VG_*` (`backend/app/config.py`, `.env.example`). `.env` указан в `.gitignore`. В репозитории нет закоммиченных `.env`, `.pem`, `.key`.

Проблема: у секретов есть рабочие значения по умолчанию, и production-старт их не отвергает — см. VG-SEC-002.

`services/telegram/config.py` при отсутствии `VG_SERVICE_TOKEN_TELEGRAM` подставляет `dev-telegram-token` (строка 72).

---

## 9. Находки

### Critical

Нет подтверждённых Critical.

### High

#### VG-SEC-001 — выход за каталог хранения медиа при подмене `storage_path`

- **Severity:** High
- **Файлы:** `backend/app/api/media.py`, строки 39–49
- **Суть:** `_resolve_path` принимает относительный путь с `..` и абсолютный путь. Проверка `"tenant_id" in str(path)` обходится, если UUID тенанта просто присутствует в строке пути. `Path.resolve()` и проверка `is_relative_to(storage_root)` отсутствуют.
- **Воспроизведение (подтверждено):**
  1. Создать камеру и событие со snapshot от имени Tenant A.
  2. Записать файл вне storage, например `<runtime>/outside-secret.txt` с содержимым `TOP-SECRET-OUTSIDE`.
  3. В БД выставить `media_assets.storage_path = "<tenant_a_id>/../../outside-secret.txt"`.
  4. `GET /api/v1/media/{media_id}/snapshot` с JWT Tenant A возвращает `200` и тело `TOP-SECRET-OUTSIDE`.
  5. Абсолютный путь `<runtime>/abs-<tenant_a_id>-secret.txt` тоже отдаётся с `200`.
- **Ограничение эксплуатации:** публичный API не позволяет клиенту задать `storage_path`; ingest пишет путь сам. Дефект проявляется при порче БД, будущем коде записи пути или компрометации internal ingest. Защита в глубину для видеоархива отсутствует.
- **Тест:** `test_poisoned_media_storage_path_cannot_escape_storage_root` помечен `xfail` (strict).
- **URL-traversal** вида `/media/../../etc/passwd` отвергается из-за UUID-типа `media_id` (`404`/`422`) — тест `test_media_path_traversal_in_url_is_rejected` проходит.
- **Исправление (Agent 3):**
  1. `root = settings.storage_path.resolve()`.
  2. `candidate = (root / media.storage_path).resolve()`; абсолютный `storage_path` принимать только если он уже внутри `root`.
  3. Отклонять путь, если `not candidate.is_relative_to(root)` (Python 3.12) либо `root not in candidate.parents and candidate != root`.
  4. Дополнительно проверять, что первый сегмент относительного пути равен `str(media.tenant_id)`.
  5. Добавить регрессионный тест на `..` и абсолютный путь.

#### VG-SEC-002 — production не отвергает секреты по умолчанию

- **Severity:** High (становится Critical, если production запущен с этими значениями)
- **Файлы:**
  - `backend/app/config.py`, строки 24–35
  - `backend/app/crypto.py`, строки 19–21
  - `backend/app/bootstrap.py`, строки 16–30
  - `backend/app/main.py` — нет проверки секретов на startup
  - `services/telegram/config.py`, строка 72
- **Значения по умолчанию, подтверждённые `Settings()` без env:**
  - `secret_key = "dev-only-change-me"`
  - `camera_cred_key = ""` → ключ выводится из `secret_key`
  - `service_token_cv/camera/telegram = "dev-*-token"`
  - `bootstrap_superadmin_password = "ChangeMeNow!123"`
  - `media_signing_key = "dev-media-signing-key"`
- **Суть:** `is_production` используется только чтобы отвергнуть `source=test` при ingest. Приложение стартует в `VG_ENV=production` с предсказуемыми JWT/service/media секретами. Зная дефолтный `VG_SECRET_KEY`, можно подписать access token любого пользователя.
- **Воспроизведение:**
  1. Не задавать `VG_SECRET_KEY` / `VG_SERVICE_TOKEN_*` / `VG_MEDIA_SIGNING_KEY`.
  2. Запустить backend.
  3. Подписать JWT секретом `dev-only-change-me` либо вызвать `/internal/*` с `dev-cv-token`.
- **Исправление:** при `settings.is_production` завершать старт, если любой из секретов пуст, равен дефолту или короче 32 байт; запретить bootstrap-пароль из `.env.example`; требовать явный `VG_CAMERA_CRED_KEY`.

#### VG-SEC-003 — внутренний config отдаёт RTSP URL с паролем, tenant-фильтр необязателен

- **Severity:** High
- **Файл:** `backend/app/api/internal.py`, строки 146–202
- **Суть:**
  - `GET /api/v1/internal/cameras/config` расшифровывает username/password и кладёт их в `rtsp_url`.
  - Фильтр `Camera.tenant_id` применяется только если передан `X-Tenant-ID` (строки 153–155). Без заголовка возвращаются камеры **всех** тенантов.
  - Endpoint доступен не только `camera-worker`, но и `cv-worker` (строка 151), хотя CV получает кадры, а не обязан знать RTSP-пароль.
- **Воспроизведение (подтверждено):**
  1. Создать камеру с паролем `camera-secret`.
  2. `GET /api/v1/internal/cameras/config` с заголовками `X-Service-Name: camera-worker`, `X-Service-Token: <token>` **без** `X-Tenant-ID`.
  3. Ответ `200`, в `items[].rtsp_url` присутствует plaintext-пароль.
  4. Тот же результат с токеном `cv-worker`.
- **Пользовательский JWT** на этот путь получает `401` (проверено). `telegram-worker` получает `403`.
- **Исправление:**
  1. Требовать `X-Tenant-ID` либо явно выдавать полный список только camera-worker в доверенной сети.
  2. Не отдавать RTSP URL / пароль `cv-worker`.
  3. В production ограничить `/api/v1/internal/*` localhost / allowlist.
  4. Сравнивать service token через `hmac.compare_digest`.

### Medium

#### VG-SEC-004 — смена пароля не отзывает refresh token

- **Severity:** Medium
- **Файл:** `backend/app/api/users.py`, строки 126–127
- **Контракт:** `API_CONTRACT.md` §2.1 — refresh отзывается при logout/**смене пароля**.
- **Воспроизведение (подтверждено):** login → `PATCH /users/{id}` с новым password → старый refresh по-прежнему обменивается на новую пару (`200`).
- **Исправление:** при смене пароля помечать все `RefreshToken` пользователя `revoked=True`.

#### VG-SEC-005 — нет политики паролей пользователей

- **Severity:** Medium
- **Файл:** `shared/contracts/api.py`, `UserCreate.password: str` (строка 85), `UserUpdate.password`
- **Воспроизведение (подтверждено):** `POST /api/v1/users` с `"password": "x"` → `201`.
- **Исправление:** минимальная длина ≥ 12, отказ от пароля bootstrap по умолчанию, запрет слишком коротких значений на `UserCreate`/`UserUpdate`.

#### VG-SEC-006 — CORS разрешает любой origin

- **Severity:** Medium
- **Файл:** `backend/app/main.py`, строки 23–27
- **Воспроизведение (подтверждено):** `GET /api/v1/health` с `Origin: https://evil.example` возвращает `Access-Control-Allow-Origin: *`.
- **Исправление:** в production задать явный allowlist origin dashboard; не использовать `*` вместе с credentialed-запросами.

#### VG-SEC-007 — `retention_days` не применяется к медиа

- **Severity:** Medium
- **Файлы:** `backend/app/models.py` (`Tenant.retention_days`, `MediaAsset.expires_at`); поиск по `backend/` не находит задачу очистки.
- **Суть:** срок хранения задаётся, но файлы и строки `media_assets` автоматически не удаляются. Для видеонаблюдения это риск избыточного хранения записей.
- **Исправление:** периодическая задача: удалять файлы и строки с `expires_at` / старше `retention_days`, писать аудит `media.retention_delete`.

### Low

#### VG-SEC-008 — публичные `/docs` и `/openapi.json`

- **Файлы:** `backend/app/main.py` (`FastAPI(...)` без `docs_url=None`)
- **Факт:** оба пути отвечают `200` без аутентификации.
- **Исправление:** в production отключить Swagger либо закрыть reverse-proxy.

#### VG-SEC-009 — неполное покрытие аудита

- Не журналируются `auth.refresh`, `POST /cameras/{id}/test-connection`, `POST /telegram/link-code`, `GET /media/{id}/signed-url`.
- **Исправление:** добавить `write_audit` для этих действий без секретов в `details`.

#### VG-SEC-010 — refresh token в `sessionStorage`

- **Файл:** `frontend/src/api/tokens.ts`, строки 1–26
- XSS на origin dashboard читает access и refresh. `sessionStorage` лучше `localStorage`, но хуже httpOnly cookie.
- **Исправление:** httpOnly Secure SameSite cookie для refresh либо хранение refresh только в памяти.

#### VG-SEC-011 — signed media token в query string

- **Файл:** `backend/app/api/media.py`, строки 52–64
- Токен попадает в access-логи reverse-proxy и Referer. TTL 5 минут снижает окно.
- **Исправление:** короткоживущий одноразовый token; не логировать query `token`.

#### VG-SEC-012 — сравнение service token не constant-time

- **Файл:** `backend/app/deps.py`, строка 97: `tokens.get(x_service_name) != x_service_token`
- **Исправление:** `hmac.compare_digest`.

#### VG-SEC-013 — access token живёт после logout до истечения `exp`

- **Файлы:** `backend/app/api/auth.py` logout; `backend/app/deps.py` не проверяет denylist access `jti`.
- При TTL 15 минут риск ограничен, но украденный access переживает logout.
- **Исправление:** короткий TTL оставить; опционально denylist `jti` до `exp`.

#### VG-SEC-014 — SHA-256 весов моделей не зафиксирован

- **Файл:** `services/cv/models/manifest.json`, поля `sha256: null`
- Веса не коммитятся; после скачивания хеш не проверен в этой среде.
- **Исправление:** выполнить `python scripts/download_yolox_nano.py` и записать SHA-256; при загрузке модели сверять хеш.

---

## 10. Что проверено и работает

- Неаутентифицированные запросы к защищённым маршрутам → `401`.
- Поддельный JWT, `alg=none`, refresh как access → `401`.
- Неверный / перепутанный service token → `401`; пользовательский JWT на `/internal/*` → `401`.
- `viewer` не создаёт камеры, не меняет пользователей, не читает audit/Telegram settings, не подтверждает события.
- `operator` не управляет пользователями и не создаёт камеры.
- `company_admin` не создаёт `superadmin`, не видит список всех tenants и `/metrics`.
- Cross-tenant IDOR на cameras/zones/events/media/reports/users/tenants/audit → `404`.
- Пароль камеры шифруется AES-GCM, отсутствует в API и audit.
- Медиа без auth → `401`; чужой тенант → `404`; viewer своего тенанта может читать snapshot.
- Поддельный/просроченный signed URL → `401`.
- Refresh rotation и logout отзывают refresh.

---

## 11. Чеклист усиления развёртывания на Windows 11

Выполнить до коммерческой установки. Пункты не заменяют исправление VG-SEC-001…003.

1. Задать уникальные `VG_SECRET_KEY`, `VG_CAMERA_CRED_KEY`, `VG_MEDIA_SIGNING_KEY`, `VG_SERVICE_TOKEN_CV`, `VG_SERVICE_TOKEN_CAMERA`, `VG_SERVICE_TOKEN_TELEGRAM` (≥ 32 случайных байт). Не оставлять значения из `.env.example`.
2. Сменить `VG_BOOTSTRAP_SUPERADMIN_PASSWORD` до первого старта; после создания администратора убрать bootstrap-пароль из окружения службы.
3. Выставить `VG_ENV=production`. Не запускать production, пока Agent 3 не добавит отказ от дефолтных секретов (VG-SEC-002).
4. Слушать `127.0.0.1` либо внутренний интерфейс; наружу — только reverse proxy с TLS (IIS / nginx / Caddy). Не публиковать порт 8000 в интернет.
5. Ограничить `/api/v1/internal/*` loopback. Camera/CV/Telegram workers запускать как службы Windows под отдельной учётной записью без интерактивного входа.
6. ACL на каталоги:
   - `.env`, `visionguard.db`, `visionguard.db-wal`, `visionguard.db-shm` — только учётка backend;
   - `storage\` — backend (RW), workers (RW только на ingest), пользователи ОС без доступа;
   - запретить IIS/static-раздачу `storage\`.
7. Включить Windows Firewall: входящий 8000 только с localhost, RTSP 554 — только в VLAN камер.
8. Не хранить `.env` в профиле пользователя с общими правами; использовать службу с `Environment` в NSSM/WinSW либо DPAPI-хранилище.
9. Ротация: при компрометации refresh/service token сменить секреты и инвалидировать `refresh_tokens`.
10. Резервные копии SQLite и `storage\` шифровать; не класть их в общедоступные share.
11. Включить аудит Windows на каталог `storage\` и файл БД.
12. Обновлять Python 3.11/3.12 и зависимости; перед релизом повторить `python security/check_licenses.py`.
13. После скачивания YOLOX-Nano сверить SHA-256 с `services/cv/models/manifest.json`.
14. Отключить CORS `*` на production origin dashboard.
15. Проверить, что OpenCV/`opencv-python-headless` wheel по-прежнему декларирует FFmpeg LGPLv2.1 и не содержит `libx264`.

---

## 12. Команды проверки

```text
python security/check_licenses.py
# exit 0
# OK: no ultralytics / AGPL / GPL packages or licenses found.

python -m pytest security/test_security.py --tb=short -ra
# 15 passed, 1 xfailed
# XFAIL test_poisoned_media_storage_path_cannot_escape_storage_root — VG-SEC-001
```

Исправления VG-SEC-001…007 должен внести владелец `backend/` (Agent 3) отдельным PR. После исправления VG-SEC-001 снять `xfail` с соответствующего теста.
