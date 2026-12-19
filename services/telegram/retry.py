"""Exponential backoff retry queue for Telegram API failures and HTTP 429."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


class RetryableSendError(Exception):
    def __init__(self, message: str, *, retry_after: float | None = None, status: int | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after
        self.status = status


class PermanentSendError(Exception):
    pass


@dataclass
class RetryPolicy:
    max_attempts: int = 5
    base_seconds: float = 0.5
    max_seconds: float = 30.0
    sleeper: Callable[[float], Awaitable[None]] = field(default=asyncio.sleep)

    def delay_for(self, attempt: int, retry_after: float | None = None) -> float:
        if retry_after is not None and retry_after > 0:
            return min(self.max_seconds, float(retry_after))
        expo = self.base_seconds * (2 ** max(0, attempt - 1))
        return min(self.max_seconds, expo)


async def call_with_retry(
    operation: Callable[[], Awaitable[T]],
    policy: RetryPolicy,
    *,
    retry_on: tuple[type[BaseException], ...] = (RetryableSendError,),
) -> T:
    last_error: BaseException | None = None
    for attempt in range(1, policy.max_attempts + 1):
        try:
            return await operation()
        except retry_on as exc:
            last_error = exc
            if attempt >= policy.max_attempts:
                break
            retry_after = getattr(exc, "retry_after", None)
            delay = policy.delay_for(attempt, retry_after)
            logger.warning("Telegram send failed (attempt %s/%s): %s; retry in %.2fs", attempt, policy.max_attempts, exc, delay)
            await policy.sleeper(delay)
    assert last_error is not None
    raise last_error


@dataclass
class RetryItem:
    payload: Any
    attempts: int = 0
    last_error: str | None = None


class RetryQueue:
    """In-memory queue of failed sends. Production path never invents payloads."""

    def __init__(self) -> None:
        self._items: list[RetryItem] = []

    def push(self, payload: Any, error: str | None = None) -> None:
        self._items.append(RetryItem(payload=payload, last_error=error))

    def pop_all(self) -> list[RetryItem]:
        items = list(self._items)
        self._items.clear()
        return items

    def __len__(self) -> int:
        return len(self._items)
