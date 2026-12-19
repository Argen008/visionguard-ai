# VisionGuard AI — лицензионный аудит (Phase 7B)

**Роль:** Agent 7 — Security & License Engineer  
**Дата:** 19.12.2026 (UTC)  
**Политика:** `ARCHITECTURE.md` §3.7  
**Сканер:** `security/check_licenses.py`

Коммерческая поставка (SaaS / on-premise, закрытый код) допускает MIT / Apache-2.0 / BSD / ISC / PSF / Unlicense / Public Domain / Zlib / CC0.  
Условно: LGPL при динамической линковке, MPL-2.0 после ревью.  
Запрещены без письменного решения владельца: **GPL, AGPL, SSPL**, пакет **`ultralytics`**, веса YOLOv5/v7/v8/v9/v11.

---

## 1. Результат сканера

Команда:

```text
python security/check_licenses.py
```

Фактический вывод в этой среде:

```text
VisionGuard AI license scan
Repository: /agent/repos/visionguard-ai
NOTE: Inspected 67 installed Python distributions from the project dependency tree.
NOTE: Declared but not installed: psycopg
NOTE: Inspected 237 packages in frontend/package-lock.json.
NOTE: frontend/node_modules is absent; skipped installed npm scan.
NOTE: No ultralytics/YOLOv5/v8/v11 imports found in sources.
Checked entries: 349
OK: no ultralytics / AGPL / GPL packages or licenses found.
```

Код выхода: **0**.

Сканер проверяет `pyproject.toml`, `frontend/package.json`, дерево установленных Python-пакетов проекта, `frontend/package-lock.json`, `frontend/node_modules` (если есть), исходники на импорт `ultralytics`, манифест весов. Системные пакеты ОС (например Ansible GPL) в выборку не входят.

---

## 2. Python-зависимости (`pyproject.toml`)

Версии — фактически установленные в среде аудита 19.12.2026.

| Package | Version | License | Вердикт |
|---|---|---|---|
| fastapi | 0.168.3 | MIT | разрешено |
| uvicorn | 0.58.0 | BSD-3-Clause | разрешено |
| starlette | 1.11.1 | BSD-3-Clause | разрешено |
| sqlalchemy | 2.1.10 | MIT | разрешено |
| alembic | 1.20.1 | MIT | разрешено |
| pydantic | 2.14.4 | MIT | разрешено |
| pydantic-settings | 2.16.4 | MIT | разрешено |
| email-validator | 2.4.0 | Unlicense | разрешено |
| PyJWT | 2.15.1 | MIT | разрешено |
| argon2-cffi | 25.1.0 | MIT | разрешено |
| cryptography | 51.0.1 | Apache-2.0 OR BSD-3-Clause | разрешено |
| python-multipart | 0.0.37 | Apache-2.0 | разрешено |
| httpx | 0.29.0 | BSD-3-Clause | разрешено |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | разрешено |
| opencv-python-headless | 5.1.0.95 | Apache-2.0 (OpenCV); packaging MIT | разрешено, см. §5 |
| onnxruntime | 1.32.0 | MIT | разрешено |
| onvif-zeep | 0.2.12 | MIT | разрешено |
| python-dotenv | 1.2.4 | BSD-3-Clause | разрешено |
| aiogram | 3.13+ / 3.34.0 | MIT | разрешено |
| APScheduler | 3.11.3 | MIT | разрешено |
| pytest | 9.2.0 | MIT | dev, разрешено |
| pytest-cov | 7.1.0 | MIT | dev, разрешено |
| psycopg | extra `postgres`, не установлен | LGPL-3.0 | условно, см. §6 |

Транзитивные пакеты дерева проекта (67 distributions) просмотрены сканером: GPL/AGPL не найдены. Среди транзитивных: `certifi` (MPL-2.0) — условно разрешён как data-пакет сертификатов, без модификации исходников.

`ultralytics` в `pyproject.toml` отсутствует.

---

## 3. npm-зависимости (`frontend/package.json`)

Прямые зависимости:

| Package | License (lockfile / upstream) | Вердикт |
|---|---|---|
| react | MIT | разрешено |
| react-dom | MIT | разрешено |
| react-router-dom | MIT | разрешено |
| @tanstack/react-query | MIT | разрешено |
| recharts | MIT | разрешено |
| vite | MIT | dev, разрешено |
| vitest | MIT | dev, разрешено |
| typescript | Apache-2.0 | dev, разрешено |
| tailwindcss | MIT | dev, разрешено |
| @tailwindcss/vite | MIT | dev, разрешено |
| @vitejs/plugin-react | MIT | dev, разрешено |
| oxlint | MIT | dev, разрешено |
| jsdom | MIT | dev, разрешено |
| @testing-library/react | MIT | dev, разрешено |
| @testing-library/jest-dom | MIT | dev, разрешено |
| @testing-library/user-event | MIT | dev, разрешено |
| @types/react | MIT | dev, разрешено |
| @types/react-dom | MIT | dev, разрешено |
| @types/node | MIT | dev, разрешено |

`frontend/package-lock.json`: 237 пакетов. Распределение лицензий:

| License | Count |
|---|---|
| MIT | 178 |
| Apache-2.0 | 25 |
| ISC | 13 |
| MPL-2.0 | 12 |
| BSD-3-Clause | 3 |
| BSD-2-Clause | 2 |
| BlueOak-1.0.0 | 2 |
| 0BSD | 1 |
| MIT AND ISC AND BSD-3-Clause | 1 |

GPL/AGPL в lockfile **нет**.

MPL-2.0 относится к `lightningcss` и платформенным optional-пакетам `lightningcss-*` (dev-зависимость Tailwind CSS 4). Это инструменты сборки, не линкуются в production JS dashboard. Исходники lightningcss не модифицируются. Для коммерческой поставки приемлемо при сохранении уведомления MPL-2.0 в `THIRD_PARTY_LICENSES` на Phase 8.

`frontend/node_modules` в среде аудита не устанавливался; lockfile достаточен для проверки заявленного дерева.

---

## 4. Веса моделей

Файл: `services/cv/models/manifest.json`.

| Model | Source | License | SHA-256 |
|---|---|---|---|
| yolox_nano | https://github.com/Megvii-BaseDetection/YOLOX | Apache-2.0 | `null` (веса не скачаны в этой среде) |
| rtdetr | official Apache-2.0 export | Apache-2.0 | `null` (опциональный backend) |

Код детекторов: `services/cv/yolox.py`, `services/cv/rtdetr.py` — ONNX Runtime, без `ultralytics`.  
Скрипт `scripts/download_yolox_nano.py` качает официальный YOLOX-Nano ONNX Megvii и явно запрещает ultralytics-экспорт.

Трекер — собственная IoU-реализация ByteTrack-style (`services/cv/tracker.py`), без GPL-кода.

Запрещено подменять веса файлами, экспортированными из `ultralytics`: такие веса наследуют AGPL.

Перед релизом нужно скачать YOLOX-Nano, записать SHA-256 в manifest и сверять хеш при загрузке (см. VG-SEC-014 в `security/SECURITY_AUDIT.md`).

---

## 5. OpenCV и FFmpeg

Проверен wheel `opencv-python-headless==5.1.0.95`, установленный в среде аудита.

- OpenCV: Apache-2.0 (`cv2/LICENSE-3RD-PARTY.txt`, METADATA).
- Packaging scripts opencv-python: MIT (`cv2/LICENSE.txt`).
- METADATA wheel: *«All wheels ship with FFmpeg licensed under the LGPLv2.1»*.
- В `LICENSE-3RD-PARTY.txt` FFmpeg приведён с текстом GNU LGPL 2.1.
- В `opencv_python_headless.libs` присутствуют `libavcodec`, `libavformat`, `libavutil`; отдельных `libx264` / `libx265` / `libfdk-aac` **нет**.
- В `libavcodec` нет строк `--enable-gpl` / `enable-nonfree`. Вхождение `x264` согласуется с декодером H.264, не с GPL-кодировщиком libx264.
- Сборка OpenCV: `Non-free algorithms: NO`, GUI: NONE (headless).

Условия LGPL для динамически загружаемых FFmpeg DLL/SO внутри wheel:

1. Не модифицировать FFmpeg без публикации изменений.
2. Сохранить уведомления лицензии в дистрибутиве (`LICENSE-3RD-PARTY.txt`).
3. Не перелинковывать продукт статически с GPL-сборкой FFmpeg.

Запись клипов:

- целевой путь — remux без перекодирования;
- fallback MVP: OpenCV `VideoWriter` fourcc `mp4v` (`services/cv/media.py`) — не libx264;
- не использовать системный FFmpeg, собранный с `--enable-gpl` / libx264, для поставки продукта.

На Windows 11 перед релизом повторить проверку конкретного wheel: наличие `LICENSE-3RD-PARTY.txt` и отсутствие `x264` DLL рядом с приложением.

PyAV (`av`) в текущих зависимостях **нет**.

---

## 6. psycopg (optional extra)

`pyproject.toml`: `postgres = ["psycopg[binary]>=3.2.0"]`.  
Лицензия psycopg 3: **LGPL-3.0**. В среде аудита пакет не установлен.

Условия допуска:

- динамическая линковка / отдельный Python-пакет;
- не модифицировать исходники psycopg без выполнения LGPL;
- включить текст LGPL-3.0 в `THIRD_PARTY_LICENSES`.

Для SQLite MVP extra не нужен.

---

## 7. Запрещённые компоненты — статус

| Компонент | Статус |
|---|---|
| `ultralytics` | не объявлен, не установлен, импортов нет |
| YOLOv5/v7/v8/v9/v11 weights | не используются |
| GPL / AGPL Python packages в дереве проекта | не найдены |
| GPL / AGPL npm packages в lockfile | не найдены |
| libx264 в OpenCV wheel | не найден |

---

## 8. Обязанности перед Phase 8

1. Повторить `python security/check_licenses.py` после любых новых зависимостей.
2. Скачать YOLOX-Nano и зафиксировать SHA-256.
3. Собрать `THIRD_PARTY_LICENSES` + SBOM, включая FFmpeg LGPLv2.1, lightningcss MPL-2.0, certifi MPL-2.0, psycopg LGPL-3.0 (если extra установлен).
4. Не добавлять `ultralytics` и GPL-кодеры без письменного решения владельца.

Лицензионный вердикт Phase 7B: **разрешено продолжать коммерческую разработку** при соблюдении условий LGPL/MPL выше. Запрещённых пакетов в текущем дереве нет.
