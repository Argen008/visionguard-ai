"""Russian labels for Telegram alerts, commands, and reports."""

from __future__ import annotations

EVENT_TYPE_RU: dict[str, str] = {
    "person_detected": "Обнаружен человек",
    "zone_intrusion": "Вторжение в зону",
    "after_hours_presence": "Присутствие вне рабочих часов",
    "loitering": "Длительное пребывание",
    "line_crossed": "Пересечение линии",
    "camera_offline": "Камера офлайн",
    "camera_online": "Камера онлайн",
}

SEVERITY_RU: dict[str, str] = {
    "info": "Информация",
    "warning": "Предупреждение",
    "critical": "Критично",
}

CAMERA_STATUS_RU: dict[str, str] = {
    "unknown": "неизвестно",
    "online": "онлайн",
    "offline": "офлайн",
    "reconnecting": "переподключение",
    "auth_failed": "ошибка авторизации",
}

SEVERITY_RANK: dict[str, int] = {
    "info": 0,
    "warning": 1,
    "critical": 2,
}

ACK_BUTTON = "Подтвердить событие"
ACK_CALLBACK_PREFIX = "ack:"

HELP_TEXT = (
    "VisionGuard AI — команды бота:\n"
    "/start — приветствие и привязка чата по коду\n"
    "/status — состояние системы и камер\n"
    "/cameras — список камер объекта\n"
    "/today — ежедневный отчёт\n"
    "/week — недельная статистика\n"
    "/stop — как отключить уведомления\n"
    "/help — эта справка"
)

START_TEXT = (
    "Здравствуйте! Это бот VisionGuard AI.\n"
    "Чтобы привязать чат, получите одноразовый код в панели и отправьте:\n"
    "/start VG-XXXXXX\n\n"
    "Список команд: /help"
)

NO_DATA_EVENTS = "Событий не зафиксировано"
UNLINKED_CHAT = (
    "Этот чат ещё не привязан к компании. "
    "Получите код в панели VisionGuard и отправьте /start VG-XXXXXX."
)
BACKEND_UNAVAILABLE = "Backend временно недоступен. Повторите запрос позже."
TOKEN_MISSING_WARNING = (
    "VG_TELEGRAM_BOT_TOKEN / TELEGRAM_BOT_TOKEN не задан. "
    "Telegram-бот работает в деградированном режиме: сообщения не отправляются, процесс не падает."
)
TEST_MARK = "ТЕСТ"
