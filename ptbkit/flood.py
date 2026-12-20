"""Telegram calls that survive flood limits.

Telegram answers ``429 Too Many Requests`` with a ``retry_after`` when a bot
sends too fast. PTB raises :class:`~telegram.error.RetryAfter` for that;
without handling it the caller treats it like any other error and e.g. a
channel post is lost for good.

:class:`FloodSafeBot` retries every API request at the single choke point
(``Bot._do_post``), so sending, editing, copying, deleting and pinning all
wait out the limit instead of each call site having to remember it.

Needs the ``telegram`` extra: ``pip install ptbkit[telegram]``.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Awaitable, Callable, TypeVar

from telegram.error import RetryAfter
from telegram.ext import ExtBot

T = TypeVar("T")

FLOOD_WAIT_ATTEMPTS = 4


def retry_after_seconds(retry_after: Any) -> float:
    """Seconds of a ``RetryAfter.retry_after`` - int in older PTB, timedelta in newer."""
    return retry_after.total_seconds() if hasattr(retry_after, "total_seconds") else float(retry_after)


async def retry_on_flood(
    call: Callable[..., Awaitable[T]],
    *args,
    attempts: int = FLOOD_WAIT_ATTEMPTS,
    **kwargs,
) -> T:
    """Await ``call(*args, **kwargs)``, sleeping through ``RetryAfter`` responses.

    The last attempt re-raises, so a permanently limited call still fails
    instead of hanging forever.
    """
    for attempt in range(1, attempts + 1):
        try:
            return await call(*args, **kwargs)
        except RetryAfter as e:
            if attempt == attempts:
                raise
            delay = retry_after_seconds(e.retry_after) + 1
            logging.warning(
                f"Telegram flood limit hit: retrying in {delay:.0f}s ({attempt}/{attempts})")
            await asyncio.sleep(delay)


class FloodSafeBot(ExtBot):
    """An ``ExtBot`` whose API requests are retried after flood limits."""

    async def _do_post(self, endpoint: str, data: dict, **kwargs: Any):
        return await retry_on_flood(self._post_once, endpoint, data, **kwargs)

    async def _post_once(self, endpoint: str, data: dict, **kwargs: Any):
        """One API request - the seam tests replace with a fake network."""
        return await super()._do_post(endpoint, data, **kwargs)
