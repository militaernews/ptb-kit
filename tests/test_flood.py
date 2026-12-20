"""Tests for ptbkit.flood (needs the telegram extra)."""

from unittest.mock import AsyncMock, patch

import pytest

pytest.importorskip("telegram")

from telegram.error import RetryAfter  # noqa: E402
from telegram.ext import ExtBot  # noqa: E402

from ptbkit.flood import FloodSafeBot, retry_after_seconds, retry_on_flood  # noqa: E402


def test_retry_after_seconds_accepts_int_and_timedelta():
    from datetime import timedelta

    assert retry_after_seconds(7) == 7
    assert retry_after_seconds(timedelta(seconds=7.5)) == 7.5


async def test_a_successful_call_is_not_retried():
    call = AsyncMock(return_value="ok")

    assert await retry_on_flood(call, 1, key="value") == "ok"
    call.assert_awaited_once_with(1, key="value")


async def test_flood_wait_is_slept_through_and_retried():
    call = AsyncMock(side_effect=[RetryAfter(retry_after=7), "ok"])

    with patch("asyncio.sleep", AsyncMock()) as sleep:
        assert await retry_on_flood(call) == "ok"

    sleep.assert_awaited_once_with(8)
    assert call.await_count == 2


async def test_a_permanent_flood_limit_still_fails():
    call = AsyncMock(side_effect=RetryAfter(retry_after=1))

    with patch("asyncio.sleep", AsyncMock()):
        with pytest.raises(RetryAfter):
            await retry_on_flood(call, attempts=3)

    assert call.await_count == 3


async def test_flood_safe_bot_retries_its_api_requests():
    bot = FloodSafeBot(token="0:test")
    request = AsyncMock(side_effect=[RetryAfter(retry_after=0), {"ok": "response"}])

    with patch.object(ExtBot, "_do_post", request), patch("asyncio.sleep", AsyncMock()):
        result = await bot._do_post("sendMessage", {"chat_id": 1})

    assert result == {"ok": "response"}
    assert request.await_count == 2
