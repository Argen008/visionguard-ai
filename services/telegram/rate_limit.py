"""Per-chat rate limiting and duplicate-event cooldown."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable


class SendGate:
    """Serialize Telegram sends and suppress duplicate alerts within a cooldown."""

    def __init__(
        self,
        *,
        cooldown_seconds: float = 60.0,
        per_chat_interval_seconds: float = 1.0,
        global_interval_seconds: float = 0.05,
        clock: Callable[[], float] | None = None,
        sleeper: Callable | None = None,
    ) -> None:
        self.cooldown_seconds = cooldown_seconds
        self.per_chat_interval_seconds = per_chat_interval_seconds
        self.global_interval_seconds = global_interval_seconds
        self._clock = clock or time.monotonic
        self._sleeper = sleeper or asyncio.sleep
        self._last_chat: dict[str, float] = {}
        self._last_global = 0.0
        self._seen_events: dict[tuple[str, str], float] = {}
        self._cooldown_keys: dict[tuple[str, str, str], float] = {}
        self._lock = asyncio.Lock()

    def is_duplicate(
        self,
        chat_id: str,
        event_id: str,
        camera_name: str,
        event_type: str,
    ) -> bool:
        now = self._clock()
        event_key = (chat_id, event_id)
        seen_at = self._seen_events.get(event_key)
        if seen_at is not None and now - seen_at < self.cooldown_seconds:
            return True
        cool_key = (chat_id, camera_name, event_type)
        cool_at = self._cooldown_keys.get(cool_key)
        if cool_at is not None and now - cool_at < self.cooldown_seconds:
            return True
        return False

    def mark_sent(self, chat_id: str, event_id: str, camera_name: str, event_type: str) -> None:
        now = self._clock()
        self._seen_events[(chat_id, event_id)] = now
        self._cooldown_keys[(chat_id, camera_name, event_type)] = now

    async def wait_slot(self, chat_id: str) -> None:
        async with self._lock:
            now = self._clock()
            wait_chat = self.per_chat_interval_seconds - (now - self._last_chat.get(chat_id, 0.0))
            wait_global = self.global_interval_seconds - (now - self._last_global)
            delay = max(0.0, wait_chat, wait_global)
            if delay > 0:
                await self._sleeper(delay)
                now = self._clock()
            self._last_chat[chat_id] = now
            self._last_global = now
