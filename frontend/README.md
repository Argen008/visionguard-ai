# VisionGuard AI — frontend dashboard

React 19 + TypeScript + Vite + Tailwind CSS панель оператора. Данные приходят только из REST `/api/v1`. При пустом ответе API интерфейс показывает пустые состояния, без демонстрационных камер и событий.

## Запуск

Backend должен слушать `http://127.0.0.1:8000`. Оставьте `VITE_API_BASE_URL` пустым: браузер вызывает относительный `/api/v1`, а Vite проксирует `/api` на Backend. Так телефон в той же Wi-Fi сети не обращается к собственному `localhost`.

```powershell
cd frontend
copy .env.example .env
npm install
npm run dev
```

Откройте [http://127.0.0.1:5173](http://127.0.0.1:5173). Для доступа с телефона используйте `scripts\run_phone_and_pc.bat` и адрес `http://<LAN-IP>:8000` или `:5173`.

## Сборка и тесты

```powershell
npm run build
npm test
```

## Лицензии

Все прямые зависимости — MIT или Apache-2.0: React, React Router, TanStack Query, Recharts, Tailwind CSS, Vite, TypeScript, Vitest, Testing Library.
