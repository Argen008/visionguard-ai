# VisionGuard AI — frontend dashboard

React 19 + TypeScript + Vite + Tailwind CSS панель оператора. Данные приходят только из REST `/api/v1`. При пустом ответе API интерфейс показывает пустые состояния, без демонстрационных камер и событий.

## Запуск

Backend должен слушать `http://localhost:8000`.

```powershell
cd frontend
copy .env.example .env
npm install
npm run dev
```

Откройте [http://localhost:5173](http://localhost:5173). Vite проксирует `/api/v1` на `VITE_API_BASE_URL` (по умолчанию `http://localhost:8000`).

## Сборка и тесты

```powershell
npm run build
npm test
```

## Лицензии

Все прямые зависимости — MIT или Apache-2.0: React, React Router, TanStack Query, Recharts, Tailwind CSS, Vite, TypeScript, Vitest, Testing Library.
