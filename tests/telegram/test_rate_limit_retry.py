"""Rate-limit cooldown, duplicate suppression, and 429 exponential backoff."""

import asyncio

from services.telegram.notifier import NotificationDispatcher
from services.telegram.rate_limit import SendGate
from services.telegram.retry import RetryPolicy, RetryableSendError, call_with_retry
from tests.telegram.conftest import CHAT_ID, FakeGateway, sample_notification


def test_duplicate_event_is_suppressed_within_cooldown(backend_client, gateway, fast_retry):
    clock = {"now": 1000.0}

    async def _no_sleep(_delay: float) -> None:
        return None

    gate = SendGate(
        cooldown_seconds=60.0,
        per_chat_interval_seconds=0.0,
        global_interval_seconds=0.0,
        clock=lambda: clock["now"],
        sleeper=_no_sleep,
    )
    dispatcher = NotificationDispatcher(
        backend=backend_client,
        gateway=gateway,
        gate=gate,
        retry_policy=fast_retry,
    )

    async def _run() -> tuple[int, int]:
        first = await dispatcher.dispatch_notification(sample_notification())
        second = await dispatcher.dispatch_notification(sample_notification())
        await backend_client.aclose()
        return first, second

    first, second = asyncio.run(_run())
    assert first == 1
    assert second == 0
    assert len(gateway.photos) + len(gateway.messages) == 1


def test_retry_after_429_then_success():
    attempts = {"n": 0}
    delays: list[float] = []

    async def _sleep(delay: float) -> None:
        delays.append(delay)

    async def _op() -> str:
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise RetryableSendError("flood", retry_after=1.5, status=429)
        return "ok"

    policy = RetryPolicy(max_attempts=5, base_seconds=0.5, max_seconds=10.0, sleeper=_sleep)
    result = asyncio.run(call_with_retry(_op, policy))
    assert result == "ok"
    assert attempts["n"] == 3
    assert delays == [1.5, 1.5]


def test_exponential_backoff_without_retry_after():
    delays: list[float] = []

    async def _sleep(delay: float) -> None:
        delays.append(delay)

    async def _op() -> str:
        raise RetryableSendError("unavailable", status=503)

    policy = RetryPolicy(max_attempts=3, base_seconds=0.5, max_seconds=10.0, sleeper=_sleep)
    try:
        asyncio.run(call_with_retry(_op, policy))
        raised = False
    except RetryableSendError:
        raised = True
    assert raised
    assert delays == [0.5, 1.0]


def test_dispatcher_retries_gateway_429(backend_client, fast_gate, fast_retry):
    gateway = FakeGateway(fail_times=2, retry_after=0.0)
    dispatcher = NotificationDispatcher(
        backend=backend_client,
        gateway=gateway,
        gate=fast_gate,
        retry_policy=fast_retry,
    )

    async def _run() -> int:
        sent = await dispatcher.dispatch_notification(sample_notification())
        await backend_client.aclose()
        return sent

    sent = asyncio.run(_run())
    assert sent == 1
    assert gateway.photos or gateway.messages
    assert gateway._failures == 2


def test_per_chat_rate_limit_waits():
    waits: list[float] = []
    clock = {"now": 0.0}

    async def _sleep(delay: float) -> None:
        waits.append(delay)
        clock["now"] += delay

    gate = SendGate(
        cooldown_seconds=0.0,
        per_chat_interval_seconds=1.0,
        global_interval_seconds=0.0,
        clock=lambda: clock["now"],
        sleeper=_sleep,
    )

    async def _run() -> None:
        await gate.wait_slot(CHAT_ID)
        clock["now"] += 0.2
        await gate.wait_slot(CHAT_ID)

    asyncio.run(_run())
    assert waits
    assert waits[0] >= 0.79
