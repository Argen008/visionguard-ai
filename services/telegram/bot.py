"""aiogram 3 dispatcher and Russian command handlers."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from services.telegram.backend import BackendClient, BackendError
from services.telegram.formatting import format_cameras, format_status
from services.telegram.i18n import (
    ACK_CALLBACK_PREFIX,
    BACKEND_UNAVAILABLE,
    HELP_TEXT,
    START_TEXT,
    UNLINKED_CHAT,
)
from services.telegram.notifier import NotificationDispatcher
from services.telegram.reports import ReportBuilder

logger = logging.getLogger(__name__)


class ChatRegistry:
    """Maps Telegram chat_id to tenant_id after a successful bind or subscription lookup."""

    def __init__(self, default_tenant_id: UUID | None = None) -> None:
        self.default_tenant_id = default_tenant_id
        self._by_chat: dict[str, UUID] = {}

    def remember(self, chat_id: str, tenant_id: UUID) -> None:
        self._by_chat[str(chat_id)] = tenant_id

    def tenant_for(self, chat_id: str) -> UUID | None:
        return self._by_chat.get(str(chat_id)) or self.default_tenant_id


class BotHandlers:
    def __init__(
        self,
        *,
        backend: BackendClient,
        reports: ReportBuilder,
        dispatcher: NotificationDispatcher,
        registry: ChatRegistry,
        timezone_name: str = "Asia/Bishkek",
    ) -> None:
        self.backend = backend
        self.reports = reports
        self.dispatcher = dispatcher
        self.registry = registry
        self.timezone_name = timezone_name

    async def resolve_tenant(self, chat_id: str) -> UUID | None:
        remembered = self.registry._by_chat.get(str(chat_id))
        if remembered is not None:
            return remembered
        tenant_id = self.registry.default_tenant_id
        if tenant_id is None:
            return None
        try:
            subscriptions = await self.backend.subscriptions(tenant_id)
        except BackendError:
            return None
        for subscription in subscriptions:
            self.registry.remember(subscription.chat_id, subscription.tenant_id)
            if subscription.chat_id == str(chat_id):
                return subscription.tenant_id
        return None

    async def cmd_start(self, chat_id: str, text: str, chat_title: str | None = None) -> str:
        parts = (text or "").split(maxsplit=1)
        if len(parts) == 1:
            return START_TEXT
        code = parts[1].strip()
        try:
            result = await self.backend.bind_chat(code=code, chat_id=str(chat_id), chat_title=chat_title)
        except BackendError as exc:
            if exc.status_code == 404:
                return (
                    "Код получен, но Backend ещё не принимает привязку чата. "
                    "Обратитесь к администратору VisionGuard."
                )
            return f"Не удалось привязать чат: {exc}"
        tenant_raw = result.get("tenant_id")
        if tenant_raw:
            self.registry.remember(str(chat_id), UUID(str(tenant_raw)))
        return "Чат привязан. Уведомления и отчёты будут приходить сюда."

    async def cmd_help(self) -> str:
        return HELP_TEXT

    async def cmd_stop(self) -> str:
        return (
            "Чтобы отключить уведомления, попросите администратора компании "
            "отвязать этот чат в панели VisionGuard (Настройки Telegram)."
        )

    async def cmd_status(self, chat_id: str) -> str:
        tenant_id = await self.resolve_tenant(chat_id)
        if tenant_id is None and self.registry.default_tenant_id is None:
            # Status can still show public health without a linked chat.
            pass
        health = None
        metrics = None
        try:
            health = await self.backend.health()
        except BackendError:
            health = None
        try:
            metrics = await self.backend.metrics()
        except BackendError:
            metrics = None
        if health is None and metrics is None:
            return BACKEND_UNAVAILABLE
        return format_status(health=health, metrics=metrics)

    async def cmd_cameras(self, chat_id: str) -> str:
        tenant_id = await self.resolve_tenant(chat_id)
        if tenant_id is None:
            return UNLINKED_CHAT
        try:
            items = await self.backend.list_cameras(tenant_id)
        except BackendError as exc:
            if exc.status_code in {401, 403}:
                return "Список камер недоступен: Backend отклонил авторизацию сервиса."
            return BACKEND_UNAVAILABLE
        return format_cameras(items)

    async def cmd_today(self, chat_id: str) -> str:
        tenant_id = await self.resolve_tenant(chat_id)
        if tenant_id is None:
            return UNLINKED_CHAT
        try:
            return await self.reports.daily_text(tenant_id, timezone_name=self.timezone_name)
        except BackendError:
            return BACKEND_UNAVAILABLE

    async def cmd_week(self, chat_id: str) -> str:
        tenant_id = await self.resolve_tenant(chat_id)
        if tenant_id is None:
            return UNLINKED_CHAT
        try:
            return await self.reports.weekly_text(tenant_id, timezone_name=self.timezone_name)
        except BackendError:
            return BACKEND_UNAVAILABLE

    async def on_acknowledge(self, chat_id: str, callback_data: str, callback_id: str | None = None) -> str:
        if not callback_data.startswith(ACK_CALLBACK_PREFIX):
            return "Неизвестная команда."
        event_raw = callback_data[len(ACK_CALLBACK_PREFIX) :]
        try:
            event_id = UUID(event_raw)
        except ValueError:
            return "Некорректный идентификатор события."
        tenant_id = await self.resolve_tenant(chat_id)
        try:
            event = await self.dispatcher.acknowledge(event_id, tenant_id=tenant_id)
        except BackendError as exc:
            if callback_id:
                try:
                    await self.dispatcher.gateway.answer_callback(callback_id, "Не удалось подтвердить")
                except Exception:
                    pass
            return f"Не удалось подтвердить событие: {exc}"
        if callback_id:
            try:
                await self.dispatcher.gateway.answer_callback(callback_id, "Событие подтверждено")
            except Exception:
                pass
        status = getattr(event.status, "value", event.status)
        return f"Событие {event_id} подтверждено (статус: {status})."


def create_dispatcher(handlers: BotHandlers) -> Any:
    from aiogram import Dispatcher, F
    from aiogram.filters import Command, CommandObject, CommandStart
    from aiogram.types import CallbackQuery, Message

    dp = Dispatcher()

    @dp.message(CommandStart())
    async def _start(message: Message, command: CommandObject) -> None:
        text = "/start" + (f" {command.args}" if command.args else "")
        title = message.chat.title or message.chat.full_name
        reply = await handlers.cmd_start(str(message.chat.id), text, title)
        await message.answer(reply)

    @dp.message(Command("help"))
    async def _help(message: Message) -> None:
        await message.answer(await handlers.cmd_help())

    @dp.message(Command("status"))
    async def _status(message: Message) -> None:
        await message.answer(await handlers.cmd_status(str(message.chat.id)))

    @dp.message(Command("cameras"))
    async def _cameras(message: Message) -> None:
        await message.answer(await handlers.cmd_cameras(str(message.chat.id)))

    @dp.message(Command("today"))
    async def _today(message: Message) -> None:
        await message.answer(await handlers.cmd_today(str(message.chat.id)))

    @dp.message(Command("week"))
    async def _week(message: Message) -> None:
        await message.answer(await handlers.cmd_week(str(message.chat.id)))

    @dp.message(Command("stop"))
    async def _stop(message: Message) -> None:
        await message.answer(await handlers.cmd_stop())

    @dp.callback_query(F.data.startswith(ACK_CALLBACK_PREFIX))
    async def _ack(callback: CallbackQuery) -> None:
        chat_id = str(callback.message.chat.id) if callback.message else ""
        reply = await handlers.on_acknowledge(chat_id, callback.data or "", callback.id)
        if callback.message:
            try:
                await callback.message.answer(reply)
            except Exception:
                logger.exception("Failed to answer acknowledge callback")

    return dp


def create_bot(token: str) -> Any:
    from aiogram import Bot
    from aiogram.client.default import DefaultBotProperties

    return Bot(token=token, default=DefaultBotProperties())
