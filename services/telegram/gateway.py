"""Telegram send gateway. Aiogram implementation plus a protocol for tests."""

from __future__ import annotations

import logging
from typing import Any, Protocol

from services.telegram.retry import PermanentSendError, RetryableSendError

logger = logging.getLogger(__name__)


class TelegramGateway(Protocol):
    async def send_message(
        self,
        chat_id: str,
        text: str,
        *,
        reply_markup: Any | None = None,
    ) -> Any: ...

    async def send_photo(
        self,
        chat_id: str,
        photo: bytes,
        *,
        caption: str | None = None,
        reply_markup: Any | None = None,
        filename: str = "snapshot.jpg",
    ) -> Any: ...

    async def send_video(
        self,
        chat_id: str,
        video: bytes,
        *,
        caption: str | None = None,
        filename: str = "clip.mp4",
    ) -> Any: ...

    async def answer_callback(self, callback_id: str, text: str | None = None) -> Any: ...

    async def edit_message_text(
        self,
        chat_id: str,
        message_id: int,
        text: str,
        *,
        reply_markup: Any | None = None,
    ) -> Any: ...


class NullGateway:
    """Used when the bot token is missing: never talks to Telegram, never crashes."""

    def __init__(self) -> None:
        self.dropped: list[dict[str, Any]] = []

    async def send_message(self, chat_id: str, text: str, *, reply_markup: Any | None = None) -> Any:
        self.dropped.append({"kind": "message", "chat_id": chat_id, "text": text})
        logger.warning("Telegram token missing; skipped message to chat %s", chat_id)
        return None

    async def send_photo(
        self,
        chat_id: str,
        photo: bytes,
        *,
        caption: str | None = None,
        reply_markup: Any | None = None,
        filename: str = "snapshot.jpg",
    ) -> Any:
        self.dropped.append({"kind": "photo", "chat_id": chat_id, "caption": caption, "size": len(photo)})
        logger.warning("Telegram token missing; skipped photo to chat %s", chat_id)
        return None

    async def send_video(
        self,
        chat_id: str,
        video: bytes,
        *,
        caption: str | None = None,
        filename: str = "clip.mp4",
    ) -> Any:
        self.dropped.append({"kind": "video", "chat_id": chat_id, "caption": caption, "size": len(video)})
        logger.warning("Telegram token missing; skipped video to chat %s", chat_id)
        return None

    async def answer_callback(self, callback_id: str, text: str | None = None) -> Any:
        return None

    async def edit_message_text(
        self,
        chat_id: str,
        message_id: int,
        text: str,
        *,
        reply_markup: Any | None = None,
    ) -> Any:
        return None


class AiogramGateway:
    def __init__(self, bot: Any) -> None:
        self.bot = bot

    async def send_message(self, chat_id: str, text: str, *, reply_markup: Any | None = None) -> Any:
        return await self._call(
            self.bot.send_message(chat_id=chat_id, text=text, reply_markup=reply_markup)
        )

    async def send_photo(
        self,
        chat_id: str,
        photo: bytes,
        *,
        caption: str | None = None,
        reply_markup: Any | None = None,
        filename: str = "snapshot.jpg",
    ) -> Any:
        from aiogram.types import BufferedInputFile

        file = BufferedInputFile(photo, filename=filename)
        return await self._call(
            self.bot.send_photo(
                chat_id=chat_id,
                photo=file,
                caption=caption,
                reply_markup=reply_markup,
            )
        )

    async def send_video(
        self,
        chat_id: str,
        video: bytes,
        *,
        caption: str | None = None,
        filename: str = "clip.mp4",
    ) -> Any:
        from aiogram.types import BufferedInputFile

        file = BufferedInputFile(video, filename=filename)
        return await self._call(self.bot.send_video(chat_id=chat_id, video=file, caption=caption))

    async def answer_callback(self, callback_id: str, text: str | None = None) -> Any:
        return await self._call(self.bot.answer_callback_query(callback_id, text=text))

    async def edit_message_text(
        self,
        chat_id: str,
        message_id: int,
        text: str,
        *,
        reply_markup: Any | None = None,
    ) -> Any:
        return await self._call(
            self.bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=text,
                reply_markup=reply_markup,
            )
        )

    async def _call(self, awaitable: Any) -> Any:
        try:
            return await awaitable
        except Exception as exc:
            raise _map_telegram_error(exc) from exc


def _map_telegram_error(exc: Exception) -> Exception:
    retry_after = getattr(exc, "retry_after", None)
    name = type(exc).__name__
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    text = str(exc)
    if retry_after is not None or status == 429 or "retry after" in text.lower() or name == "TelegramRetryAfter":
        return RetryableSendError(text, retry_after=float(retry_after) if retry_after else None, status=429)
    if status in {500, 502, 503, 504} or name in {"TelegramNetworkError", "TelegramServerError"}:
        return RetryableSendError(text, status=int(status) if status else None)
    if name in {"TelegramBadRequest", "TelegramForbiddenError", "TelegramUnauthorizedError"}:
        return PermanentSendError(text)
    return RetryableSendError(text, status=int(status) if isinstance(status, int) else None)


def acknowledge_keyboard(event_id: str) -> Any:
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

    from services.telegram.i18n import ACK_BUTTON, ACK_CALLBACK_PREFIX

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=ACK_BUTTON, callback_data=f"{ACK_CALLBACK_PREFIX}{event_id}")]
        ]
    )
