# VisionGuard AI — API Contract

**Версия контракта:** v1 (0.1 draft)
**Дата:** 19.12.2026 (Бишкек, UTC+6)
**Владелец:** PM. Изменения — только через PM; агенты присылают предложения.

Этот документ — единый источник истины для Backend (Agent 3), Frontend (Agent 4), Telegram (Agent 5), Camera (Agent 2), CV (Agent 1), QA (Agent 6) и Security (Agent 7).

---

## 1. Общие соглашения

| Параметр | Значение |
|---|---|
| Base URL | `/api/v1` |
| Версионирование | В пути (`/api/v1`); ломающие изменения → `/api/v2` |
| Формат | `application/json; charset=utf-8` (кроме загрузки/скачивания медиа — `multipart/form-data` / бинарный ответ) |
| Имена полей JSON | `snake_case` |
| Время | ISO-8601 **UTC** с суффиксом `Z`, например `2026-12-19T04:45:00Z`. Локальное время тенанта вычисляется по `tenant.timezone` |
| Идентификаторы | UUID v4, строкой |
| Даты отчётов | `YYYY-MM-DD` в часовом поясе тенанта |

### 1.1 Пагинация

Запрос: `?page=1&page_size=20` (максимум `page_size=100`), опционально `sort=-occurred_at`.

Ответ списков:

```json
{
  "items": [],
  "page": 1,
  "page_size": 20,
  "total": 0
}
```

### 1.2 Формат ошибок

Все ошибки (4xx/5xx) возвращаются в едином формате:

```json
{
  "error": {
    "code": "camera_not_found",
    "message": "Камера не найдена",
    "details": { "camera_id": "3f1c..." },
    "request_id": "req_01J..."
  }
}
```

| HTTP | Примеры `code` |
|---|---|
| 400 | `validation_error`, `invalid_request` |
| 401 | `unauthorized`, `token_expired`, `invalid_credentials` |
| 403 | `forbidden`, `tenant_mismatch`, `role_required` |
| 404 | `not_found`, `camera_not_found`, `event_not_found`, `media_not_found` |
| 409 | `conflict`, `duplicate_event` |
| 413 | `payload_too_large` |
| 422 | `validation_error` |
| 429 | `rate_limited` |
| 500 | `internal_error` |
| 503 | `service_unavailable` |

Каждый ответ содержит заголовок `X-Request-ID`; значение дублируется в `error.request_id`.

---

## 2. Аутентификация и мультитенантность

### 2.1 Пользовательская аутентификация

- `Authorization: Bearer <access_token>` — JWT, срок жизни 15 минут.
- Refresh token — JWT, срок жизни 7 дней, ротация при каждом обновлении, отзыв при logout/смене пароля.
- Claims access token: `sub` (user id), `tenant_id` (null для `superadmin`), `role`, `type: "access"`, `exp`, `iat`, `jti`.

### 2.2 Тенант

- Основной источник тенанта — claim `tenant_id` в JWT.
- Заголовок `X-Tenant-ID` допускается **только** для `superadmin` (переключение контекста компании) и для сервисных вызовов. Если заголовок не совпадает с `tenant_id` токена обычного пользователя → `403 tenant_mismatch`.
- Любой запрос к тенантной сущности фильтруется по `tenant_id`; объект другого тенанта возвращает `404`, а не `403` (чтобы не раскрывать существование).

### 2.3 Роли (RBAC)

| Роль | Права |
|---|---|
| `superadmin` | Все тенанты: создание компаний, системные метрики |
| `company_admin` | Всё внутри своей компании: пользователи, камеры, зоны, Telegram, аудит |
| `operator` | Камеры/зоны (чтение, тест), события (просмотр, подтверждение), отчёты |
| `viewer` | Только чтение: события, медиа, отчёты, аналитика |

### 2.4 Сервисная аутентификация (workers)

- CV-, Camera- и Telegram-воркеры используют отдельный внутренний токен: заголовок `X-Service-Token: <token>` + `X-Service-Name: cv-worker | camera-worker | telegram-worker`.
- Сервисные токены хранятся в секретах (`VG_SERVICE_TOKEN_*`), различны для каждого сервиса, ротируются.
- Внутренние endpoints находятся под `/api/v1/internal/*` и **не доступны** пользовательским JWT; в production рекомендуется ограничить их localhost/внутренней сетью.

---

## 3. Auth

### 3.1 `POST /api/v1/auth/login`

Запрос:
```json
{ "email": "admin@example.kg", "password": "********", "tenant_slug": "example-company" }
```

Ответ `200`:
```json
{
  "access_token": "<jwt>",
  "refresh_token": "<jwt>",
  "token_type": "bearer",
  "expires_in": 900
}
```

Ошибки: `401 invalid_credentials`, `429 rate_limited`. Неудачные попытки пишутся в аудит.

### 3.2 `POST /api/v1/auth/refresh`

Запрос: `{ "refresh_token": "<jwt>" }`
Ответ `200`: как в 3.1 (новая пара токенов).

### 3.3 `GET /api/v1/auth/me`

Ответ `200`:
```json
{
  "id": "0b7e9d7e-5d0c-4a53-9c8e-1d2f3a4b5c6d",
  "tenant_id": "a1b2c3d4-0000-4000-8000-000000000001",
  "email": "admin@example.kg",
  "full_name": "Администратор",
  "role": "company_admin",
  "is_active": true
}
```

### 3.4 `POST /api/v1/auth/logout`
Отзывает refresh token. Ответ `204`.

---

## 4. Tenants & Users

### 4.1 `GET /api/v1/tenants` — только `superadmin`

Ответ `200`: пагинированный список:
```json
{
  "items": [
    {
      "id": "a1b2c3d4-0000-4000-8000-000000000001",
      "name": "Example Company",
      "slug": "example-company",
      "timezone": "Asia/Bishkek",
      "is_active": true,
      "retention_days": 30,
      "created_at": "2026-12-19T04:00:00Z",
      "updated_at": "2026-12-19T04:00:00Z"
    }
  ],
  "page": 1, "page_size": 20, "total": 1
}
```

### 4.2 `POST /api/v1/tenants` — `superadmin`
```json
{ "name": "Example Company", "slug": "example-company", "timezone": "Asia/Bishkek", "retention_days": 30 }
```
Ответ `201`: объект тенанта.

### 4.3 `GET /api/v1/tenants/{tenant_id}`, `PATCH /api/v1/tenants/{tenant_id}`
`superadmin`; `company_admin` — только свой тенант и только часть полей (`name`, `timezone`).

### 4.4 `GET /api/v1/users` — `company_admin`, `superadmin`
Список пользователей своего тенанта.

### 4.5 `POST /api/v1/users` — `company_admin`
```json
{
  "email": "operator@example.kg",
  "password": "********",
  "full_name": "Оператор",
  "role": "operator"
}
```
Ответ `201`:
```json
{
  "id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "tenant_id": "a1b2c3d4-0000-4000-8000-000000000001",
  "email": "operator@example.kg",
  "full_name": "Оператор",
  "role": "operator",
  "is_active": true,
  "last_login_at": null,
  "created_at": "2026-12-19T04:10:00Z",
  "updated_at": "2026-12-19T04:10:00Z"
}
```
`company_admin` не может создать `superadmin`.

### 4.6 `GET|PATCH|DELETE /api/v1/users/{user_id}`
Удаление — мягкое (`is_active=false`). Все изменения — в аудит.

---

## 5. Cameras & DVR/NVR

### 5.1 Объект камеры (ответ)

```json
{
  "id": "c0ffee00-0000-4000-8000-000000000001",
  "tenant_id": "a1b2c3d4-0000-4000-8000-000000000001",
  "name": "Вход, канал 1",
  "location": "Главный вход",
  "vendor": "hikvision",
  "device_type": "nvr",
  "host": "192.168.1.64",
  "rtsp_port": 554,
  "onvif_port": 80,
  "channel": 1,
  "stream_profile": "sub",
  "rtsp_path": null,
  "username": "admin",
  "has_password": true,
  "analysis_fps": 3,
  "is_enabled": true,
  "status": "online",
  "last_seen_at": "2026-12-19T04:44:50Z",
  "created_at": "2026-12-19T04:00:00Z",
  "updated_at": "2026-12-19T04:44:50Z"
}
```

> Пароль камеры **никогда** не возвращается API. В БД хранится только в зашифрованном виде.

### 5.2 `GET /api/v1/cameras`
Фильтры: `status`, `is_enabled`, `vendor`. Роли: все роли тенанта (чтение).

### 5.3 `POST /api/v1/cameras` — `company_admin`
```json
{
  "name": "Вход, канал 1",
  "location": "Главный вход",
  "vendor": "hikvision",
  "device_type": "nvr",
  "host": "192.168.1.64",
  "rtsp_port": 554,
  "onvif_port": 80,
  "channel": 1,
  "stream_profile": "sub",
  "username": "admin",
  "password": "********",
  "analysis_fps": 3
}
```
Ответ `201`: объект камеры.

### 5.4 `GET|PATCH|DELETE /api/v1/cameras/{camera_id}`
`PATCH` может содержать `password` для замены; пустое значение — не менять.

### 5.5 `POST /api/v1/cameras/discover-onvif` — `company_admin`, `operator`

Запрос:
```json
{ "timeout_seconds": 5, "network_cidr": "192.168.1.0/24" }
```

Ответ `200` (только реально обнаруженные устройства):
```json
{
  "devices": [
    {
      "host": "192.168.1.64",
      "onvif_port": 80,
      "manufacturer": "HIKVISION",
      "model": "DS-xxxx",
      "xaddr": "http://192.168.1.64/onvif/device_service"
    }
  ],
  "scanned_at": "2026-12-19T04:40:00Z"
}
```
Если ничего не найдено — `devices: []`.

### 5.6 `POST /api/v1/cameras/{camera_id}/test-connection`

Ответ `200`:
```json
{
  "camera_id": "c0ffee00-0000-4000-8000-000000000001",
  "success": true,
  "status": "online",
  "stream": { "codec": "h264", "width": 640, "height": 360, "fps": 15 },
  "latency_ms": 320,
  "error_code": null,
  "checked_at": "2026-12-19T04:41:00Z"
}
```
При неудаче: `success: false`, `status: "auth_failed" | "offline"`, `error_code`: `rtsp_auth_failed`, `rtsp_timeout`, `rtsp_not_found`, `decode_error`.

### 5.7 `GET /api/v1/cameras/{camera_id}/health`

```json
{
  "camera_id": "c0ffee00-0000-4000-8000-000000000001",
  "status": "online",
  "last_frame_at": "2026-12-19T04:44:59Z",
  "reconnect_count": 2,
  "measured_fps": 3.0,
  "last_error": null,
  "updated_at": "2026-12-19T04:45:00Z"
}
```

### 5.8 Зоны — `/api/v1/cameras/{camera_id}/zones`

`GET` — список зон; `POST` — создать (`company_admin`, `operator`):
```json
{
  "name": "Зона входа",
  "polygon": [[0.10, 0.20], [0.60, 0.20], [0.60, 0.90], [0.10, 0.90]],
  "rule_type": "intrusion",
  "schedule": { "days": [1, 2, 3, 4, 5], "from": "20:00", "to": "08:00" },
  "params": { "min_dwell_seconds": 2, "cooldown_seconds": 60 },
  "is_enabled": true
}
```

Ответ `201`:
```json
{
  "id": "d00d0000-0000-4000-8000-000000000001",
  "tenant_id": "a1b2c3d4-0000-4000-8000-000000000001",
  "camera_id": "c0ffee00-0000-4000-8000-000000000001",
  "name": "Зона входа",
  "polygon": [[0.10, 0.20], [0.60, 0.20], [0.60, 0.90], [0.10, 0.90]],
  "rule_type": "intrusion",
  "schedule": { "days": [1, 2, 3, 4, 5], "from": "20:00", "to": "08:00" },
  "params": { "min_dwell_seconds": 2, "cooldown_seconds": 60 },
  "is_enabled": true,
  "created_at": "2026-12-19T04:42:00Z",
  "updated_at": "2026-12-19T04:42:00Z"
}
```

`GET|PATCH|DELETE /api/v1/cameras/{camera_id}/zones/{zone_id}`.

---

## 6. Events & Media

### 6.1 Объект события

```json
{
  "id": "e0e00000-0000-4000-8000-000000000001",
  "tenant_id": "a1b2c3d4-0000-4000-8000-000000000001",
  "camera_id": "c0ffee00-0000-4000-8000-000000000001",
  "camera_name": "Вход, канал 1",
  "zone_id": "d00d0000-0000-4000-8000-000000000001",
  "zone_name": "Зона входа",
  "event_type": "zone_intrusion",
  "severity": "warning",
  "occurred_at": "2026-12-19T04:30:12Z",
  "ended_at": "2026-12-19T04:30:25Z",
  "track_ids": [17],
  "person_count": 1,
  "confidence": 0.87,
  "status": "new",
  "source": "live",
  "media": [
    { "id": "aa000000-0000-4000-8000-000000000001", "kind": "snapshot" },
    { "id": "aa000000-0000-4000-8000-000000000002", "kind": "clip" }
  ],
  "metadata": { "model": "yolox_nano", "runtime": "onnxruntime" },
  "created_at": "2026-12-19T04:30:27Z"
}
```

### 6.2 `GET /api/v1/events`
Фильтры: `camera_id`, `zone_id`, `event_type`, `severity`, `status`, `from`, `to`, пагинация. По умолчанию `sort=-occurred_at`.

### 6.3 `GET /api/v1/events/{event_id}`
Детали события.

### 6.4 `POST /api/v1/events/{event_id}/acknowledge` — `operator`, `company_admin`
```json
{ "status": "acknowledged", "comment": "Сотрудник охраны проверил" }
```
`status`: `acknowledged` | `false_positive`. Ответ `200`: обновлённое событие. Действие пишется в аудит.

### 6.5 `GET /api/v1/media/{media_id}/snapshot`
Возвращает `image/jpeg`. Доступ: роли тенанта-владельца. Заголовки: `Content-Disposition: inline`, `X-Content-SHA256`.

### 6.6 `GET /api/v1/media/{media_id}/clip`
Возвращает `video/mp4`, поддержка `Range` для перемотки в браузере.

> Альтернатива для `<img>`/`<video>`: короткоживущий подписанный URL `?token=<signed>` (TTL ≤ 5 мин), выдаваемый `GET /api/v1/media/{media_id}/signed-url`. Каждый просмотр медиа пишется в аудит (`media.view`).

### 6.7 Internal ingest — `POST /api/v1/internal/events`

Вызывает **cv-worker** (или camera-worker для `camera_offline`/`camera_online`). Аутентификация: `X-Service-Token`.
Формат: `multipart/form-data`:
- часть `event` — JSON (`EventDTO`);
- часть `snapshot` — файл JPEG (опционально);
- часть `clip` — файл MP4 (опционально).

```json
{
  "idempotency_key": "cv-worker:c0ffee00-...:17:2026-12-19T04:30:12Z",
  "tenant_id": "a1b2c3d4-0000-4000-8000-000000000001",
  "camera_id": "c0ffee00-0000-4000-8000-000000000001",
  "zone_id": "d00d0000-0000-4000-8000-000000000001",
  "event_type": "zone_intrusion",
  "severity": "warning",
  "occurred_at": "2026-12-19T04:30:12Z",
  "ended_at": "2026-12-19T04:30:25Z",
  "track_ids": [17],
  "person_count": 1,
  "confidence": 0.87,
  "source": "live",
  "metadata": { "model": "yolox_nano", "runtime": "onnxruntime" }
}
```

Ответ `201`: `{ "event_id": "e0e00000-...", "media_ids": ["aa000000-...0001", "aa000000-...0002"] }`.
Повтор с тем же `idempotency_key` → `200` с существующим `event_id` (без дубля).
Если `source = "test"` и сервер работает в production-режиме → `400 invalid_request`.

### 6.8 Internal camera config — `GET /api/v1/internal/cameras/config`
Только для `camera-worker`: список активных камер с **расшифрованными только для camera-worker** параметрами подключения и зонами. Обязателен `X-Tenant-ID`, кроме явно включённого single-tenant local runner (`VG_INTERNAL_ALLOW_UNSCOPED_CAMERA_CONFIG=true`). `cv-worker` и `telegram-worker` получают `403`. Передаётся только по localhost; ответ не логируется.

### 6.9 Internal camera status — `POST /api/v1/internal/cameras/{camera_id}/status`
Camera-worker сообщает состояние:
```json
{ "status": "reconnecting", "reconnect_count": 3, "last_error": "rtsp_timeout", "measured_fps": 0.0, "reported_at": "2026-12-19T04:45:00Z" }
```

---

## 7. Analytics & Reports

### 7.1 `GET /api/v1/analytics/summary?from=2026-12-12T00:00:00Z&to=2026-12-19T00:00:00Z&camera_id=...`

```json
{
  "period": { "from": "2026-12-12T00:00:00Z", "to": "2026-12-19T00:00:00Z" },
  "total_events": 42,
  "by_type": { "zone_intrusion": 10, "person_detected": 30, "camera_offline": 2 },
  "by_severity": { "info": 30, "warning": 10, "critical": 2 },
  "by_camera": [ { "camera_id": "c0ffee00-...", "camera_name": "Вход, канал 1", "events": 25 } ],
  "by_hour": [ { "hour": 0, "events": 1 } ],
  "by_day": [ { "date": "2026-12-12", "events": 5 } ],
  "acknowledged": 30,
  "false_positive": 3
}
```
> Числа в примерах — **иллюстрация формата**, не реальные данные. При отсутствии данных возвращаются нули и пустые списки.

### 7.2 `GET /api/v1/reports/daily?date=2026-12-18`
### 7.3 `GET /api/v1/reports/weekly?week_start=2026-12-14`

Ответ `200`:
```json
{
  "id": "4e000000-0000-4000-8000-000000000001",
  "tenant_id": "a1b2c3d4-0000-4000-8000-000000000001",
  "report_type": "daily",
  "period_start": "2026-12-17T18:00:00Z",
  "period_end": "2026-12-18T18:00:00Z",
  "timezone": "Asia/Bishkek",
  "status": "ready",
  "data": {
    "total_events": 12,
    "by_type": { "person_detected": 9, "zone_intrusion": 3 },
    "by_camera": [ { "camera_id": "c0ffee00-...", "camera_name": "Вход, канал 1", "events": 12 } ],
    "peak_hour": 21,
    "camera_downtime": [ { "camera_id": "c0ffee00-...", "offline_minutes": 4 } ],
    "comparison_previous_period_pct": -8.0
  },
  "generated_at": "2026-12-18T18:05:00Z"
}
```
Границы периода — в часовом поясе тенанта, хранятся в UTC. Отчёт строится **только** из событий БД. Если событий нет — отчёт с нулями и текстом «Событий не зафиксировано».

### 7.4 `GET /api/v1/reports/{report_id}/export?format=pdf|csv`
Возвращает файл (`application/pdf` / `text/csv`).

### 7.5 Internal — `GET /api/v1/internal/notifications/pending?limit=50`
Telegram-worker получает события, ещё не отправленные подписчикам.
`POST /api/v1/internal/notifications/{event_id}/delivered` — отметка доставки:
```json
{ "chat_id": "123456789", "status": "sent", "delivered_at": "2026-12-19T04:30:30Z", "error": null }
```

### 7.6 Internal — `GET /api/v1/internal/telegram/subscriptions?tenant_id=...`
Список активных подписок тенанта для рассылки.

---

## 8. Telegram Integration

### 8.1 `GET /api/v1/telegram/settings` — `company_admin`
```json
{
  "tenant_id": "a1b2c3d4-0000-4000-8000-000000000001",
  "is_enabled": true,
  "bot_username": "VisionGuardBot",
  "language": "ru",
  "daily_report_time": "09:00",
  "weekly_report_day": 1,
  "weekly_report_time": "09:30",
  "send_snapshot": true,
  "send_clip": true,
  "subscriptions": [
    {
      "id": "7e100000-0000-4000-8000-000000000001",
      "chat_id": "123456789",
      "chat_title": "Охрана",
      "notify_events": true,
      "notify_daily": true,
      "notify_weekly": true,
      "min_severity": "warning",
      "camera_ids": null,
      "is_active": true,
      "linked_at": "2026-12-19T04:00:00Z"
    }
  ]
}
```

### 8.2 `PATCH /api/v1/telegram/settings`
Частичное обновление полей настроек.

### 8.3 `POST /api/v1/telegram/link-code`
Генерирует одноразовый код привязки чата (TTL 10 минут): `{ "code": "VG-4F82KD", "expires_at": "2026-12-19T04:55:00Z" }`. Пользователь отправляет боту `/start VG-4F82KD`.

### 8.4 `DELETE /api/v1/telegram/subscriptions/{subscription_id}`
Отвязка чата. Ответ `204`.

### 8.5 `POST /api/v1/telegram/test-notification`
```json
{ "subscription_id": "7e100000-0000-4000-8000-000000000001" }
```
Ответ `200`: `{ "success": true, "sent_at": "2026-12-19T04:46:00Z", "error": null }`.
Тестовое уведомление явно помечено текстом **«ТЕСТ»** и не создаёт событие.

---

## 9. Audit Logs & System Health

### 9.1 `GET /api/v1/audit-logs` — `company_admin` (свой тенант), `superadmin`
Фильтры: `actor_user_id`, `action`, `resource_type`, `from`, `to`.
```json
{
  "items": [
    {
      "id": "a0d00000-0000-4000-8000-000000000001",
      "tenant_id": "a1b2c3d4-0000-4000-8000-000000000001",
      "actor_user_id": "0b7e9d7e-5d0c-4a53-9c8e-1d2f3a4b5c6d",
      "actor_type": "user",
      "action": "camera.update",
      "resource_type": "camera",
      "resource_id": "c0ffee00-0000-4000-8000-000000000001",
      "ip_address": "192.168.1.10",
      "details": { "changed_fields": ["name"] },
      "created_at": "2026-12-19T04:20:00Z"
    }
  ],
  "page": 1, "page_size": 20, "total": 1
}
```

### 9.2 `GET /api/v1/health` — без авторизации
```json
{ "status": "ok", "version": "0.1.0", "db": "ok", "time": "2026-12-19T04:45:00Z" }
```

### 9.3 `GET /api/v1/metrics` — `superadmin` или сервисный токен
```json
{
  "cameras_total": 4,
  "cameras_online": 4,
  "events_last_hour": 3,
  "cv": { "avg_inference_ms": null, "analysis_fps": null, "frames_dropped": null },
  "system": { "cpu_percent": null, "ram_used_mb": null },
  "queues": { "frame_queue_size": null, "notification_backlog": null }
}
```
> `null` означает «метрика ещё не измерена». Запрещено подставлять вымышленные значения.

---

## 10. Внутренние Python-интерфейсы и DTO (для параллельной разработки)

Расположение: `shared/contracts/` (владелец — PM). Каждый агент разрабатывает против этих контрактов и типизированных mock-реализаций в своей ветке. Mock-реализации используются **только** в тестах и локальной разработке, никогда — в production-пути.

### 10.1 Agent 2 (Camera) → Agent 1 (CV): кадры

```python
# shared/contracts/frames.py
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Protocol, Iterator
from uuid import UUID
import numpy as np

class CameraStatus(str, Enum):
    UNKNOWN = "unknown"
    ONLINE = "online"
    OFFLINE = "offline"
    RECONNECTING = "reconnecting"
    AUTH_FAILED = "auth_failed"

@dataclass(frozen=True)
class FramePacket:
    tenant_id: UUID
    camera_id: UUID
    frame_index: int          # монотонный счётчик в рамках сессии
    captured_at: datetime     # UTC, время получения кадра
    image: np.ndarray         # BGR, HxWx3, uint8
    width: int
    height: int
    is_keyframe: bool
    source: str = "live"      # "live" | "test" (test — только тестовая среда)

@dataclass(frozen=True)
class EncodedPacket:
    camera_id: UUID
    pts: datetime             # UTC
    codec: str                # "h264" | "h265"
    data: bytes               # закодированный пакет для remux клипа
    is_keyframe: bool

@dataclass(frozen=True)
class CameraStatusEvent:
    tenant_id: UUID
    camera_id: UUID
    status: CameraStatus
    reconnect_count: int
    last_error: str | None
    reported_at: datetime

class FrameSource(Protocol):
    def frames(self, camera_id: UUID) -> Iterator[FramePacket]: ...
    def encoded_packets(self, camera_id: UUID) -> Iterator[EncodedPacket]: ...
    def status(self, camera_id: UUID) -> CameraStatusEvent: ...
```

### 10.2 Agent 1 (CV) → Agent 3 (Backend): события

```python
# shared/contracts/events.py
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Protocol
from uuid import UUID

class EventType(str, Enum):
    PERSON_DETECTED = "person_detected"
    ZONE_INTRUSION = "zone_intrusion"
    AFTER_HOURS_PRESENCE = "after_hours_presence"
    LOITERING = "loitering"
    LINE_CROSSED = "line_crossed"
    CAMERA_OFFLINE = "camera_offline"
    CAMERA_ONLINE = "camera_online"

class Severity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"

@dataclass
class EventDTO:
    idempotency_key: str
    tenant_id: UUID
    camera_id: UUID
    event_type: EventType
    severity: Severity
    occurred_at: datetime
    zone_id: UUID | None = None
    ended_at: datetime | None = None
    track_ids: list[int] = field(default_factory=list)
    person_count: int | None = None
    confidence: float | None = None
    source: str = "live"
    metadata: dict = field(default_factory=dict)

@dataclass
class MediaFileDTO:
    kind: str                 # "snapshot" | "clip"
    path: Path
    mime_type: str            # "image/jpeg" | "video/mp4"
    sha256: str
    width: int
    height: int
    duration_seconds: float | None = None

@dataclass
class IngestResult:
    event_id: UUID
    media_ids: list[UUID]
    duplicate: bool

class EventSink(Protocol):
    """Реализация в prod: HTTP-клиент к POST /api/v1/internal/events.
    Реализация в тестах: InMemoryEventSink (только tests/)."""
    def publish(self, event: EventDTO, media: list[MediaFileDTO]) -> IngestResult: ...
```

### 10.3 Backend → Agent 1/2: конфигурация

```python
# shared/contracts/config.py
from dataclasses import dataclass
from uuid import UUID

@dataclass(frozen=True)
class ZoneConfigDTO:
    zone_id: UUID
    name: str
    polygon: list[tuple[float, float]]   # нормированные 0..1
    rule_type: str
    schedule: dict | None
    params: dict
    is_enabled: bool

@dataclass(frozen=True)
class CameraConfigDTO:
    tenant_id: UUID
    camera_id: UUID
    name: str
    vendor: str
    rtsp_url: str              # собирается воркером; не логировать (содержит пароль)
    analysis_fps: float
    stream_profile: str
    timezone: str
    zones: list[ZoneConfigDTO]

class ConfigProvider(Protocol):
    def list_cameras(self) -> list[CameraConfigDTO]: ...
```

### 10.4 Agent 3 (Backend) → Agent 5 (Telegram): уведомления и отчёты

```python
# shared/contracts/notifications.py
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

@dataclass(frozen=True)
class NotificationDTO:
    event_id: UUID
    tenant_id: UUID
    camera_name: str
    zone_name: str | None
    event_type: str
    severity: str
    occurred_at: datetime
    timezone: str
    snapshot_media_id: UUID | None
    clip_media_id: UUID | None

@dataclass(frozen=True)
class SubscriptionDTO:
    subscription_id: UUID
    tenant_id: UUID
    chat_id: str
    notify_events: bool
    notify_daily: bool
    notify_weekly: bool
    min_severity: str
    camera_ids: list[UUID] | None

@dataclass(frozen=True)
class ReportDTO:
    report_id: UUID
    tenant_id: UUID
    report_type: str           # "daily" | "weekly"
    period_start: datetime
    period_end: datetime
    timezone: str
    status: str
    data: dict                 # агрегаты из реальных событий

class NotificationSource(Protocol):
    def pending(self, limit: int = 50) -> list[NotificationDTO]: ...
    def mark_delivered(self, event_id: UUID, chat_id: str, status: str, error: str | None) -> None: ...
    def subscriptions(self, tenant_id: UUID) -> list[SubscriptionDTO]: ...
    def download_media(self, media_id: UUID, kind: str) -> bytes: ...

class ReportSource(Protocol):
    def daily(self, tenant_id: UUID, date: str) -> ReportDTO: ...
    def weekly(self, tenant_id: UUID, week_start: str) -> ReportDTO: ...
```

### 10.5 Agent 3 → Agent 4 (Frontend)
Frontend использует только REST `/api/v1` из разделов 3–9. Для параллельной разработки Agent 4 использует mock-сервер, генерируемый из OpenAPI-схемы backend (после её появления) или из примеров этого документа; mock-данные в UI помечаются как демонстрационные и не попадают в production-сборку.

---

## 11. Таблица endpoints (сводка)

| Метод | Путь | Доступ |
|---|---|---|
| POST | `/api/v1/auth/login` | public |
| POST | `/api/v1/auth/refresh` | public (refresh token) |
| POST | `/api/v1/auth/logout` | user |
| GET | `/api/v1/auth/me` | user |
| GET, POST | `/api/v1/tenants` | superadmin |
| GET, PATCH | `/api/v1/tenants/{tenant_id}` | superadmin / company_admin (свой) |
| GET, POST | `/api/v1/users` | company_admin, superadmin |
| GET, PATCH, DELETE | `/api/v1/users/{user_id}` | company_admin, superadmin |
| GET, POST | `/api/v1/cameras` | чтение: все роли; запись: company_admin |
| GET, PATCH, DELETE | `/api/v1/cameras/{camera_id}` | чтение: все; запись: company_admin |
| POST | `/api/v1/cameras/discover-onvif` | company_admin, operator |
| POST | `/api/v1/cameras/{camera_id}/test-connection` | company_admin, operator |
| GET | `/api/v1/cameras/{camera_id}/health` | все роли тенанта |
| GET, POST | `/api/v1/cameras/{camera_id}/zones` | запись: company_admin, operator |
| GET, PATCH, DELETE | `/api/v1/cameras/{camera_id}/zones/{zone_id}` | запись: company_admin, operator |
| GET | `/api/v1/events` | все роли тенанта |
| GET | `/api/v1/events/{event_id}` | все роли тенанта |
| POST | `/api/v1/events/{event_id}/acknowledge` | operator, company_admin |
| GET | `/api/v1/media/{media_id}/snapshot` | все роли тенанта |
| GET | `/api/v1/media/{media_id}/clip` | все роли тенанта |
| GET | `/api/v1/media/{media_id}/signed-url` | все роли тенанта |
| POST | `/api/v1/internal/events` | service (cv-worker, camera-worker) |
| GET | `/api/v1/internal/cameras/config` | service (camera-worker only; requires `X-Tenant-ID`) |
| POST | `/api/v1/internal/cameras/{camera_id}/status` | service (camera-worker) |
| GET | `/api/v1/internal/notifications/pending` | service (telegram-worker) |
| POST | `/api/v1/internal/notifications/{event_id}/delivered` | service (telegram-worker) |
| GET | `/api/v1/internal/telegram/subscriptions` | service (telegram-worker) |
| GET | `/api/v1/analytics/summary` | все роли тенанта |
| GET | `/api/v1/reports/daily` | все роли тенанта |
| GET | `/api/v1/reports/weekly` | все роли тенанта |
| GET | `/api/v1/reports/{report_id}/export` | все роли тенанта |
| GET, PATCH | `/api/v1/telegram/settings` | company_admin |
| POST | `/api/v1/telegram/link-code` | company_admin |
| DELETE | `/api/v1/telegram/subscriptions/{subscription_id}` | company_admin |
| POST | `/api/v1/telegram/test-notification` | company_admin |
| GET | `/api/v1/audit-logs` | company_admin, superadmin |
| GET | `/api/v1/health` | public |
| GET | `/api/v1/metrics` | superadmin / service |
