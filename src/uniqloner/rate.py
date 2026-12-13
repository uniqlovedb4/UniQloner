"""One governor for every Discord write.

The reference tool issued mutating calls straight at the library: a 429 became
an unhandled ``HTTPException`` in the middle of a wipe, and a forbidden delete
was printed and stepped over.

Every mutating call in UniQloner goes through :meth:`RateGovernor.run`:

* a semaphore caps concurrent writes (default one, so output stays readable);
* retryable failures read ``retry_after`` and sleep that long plus jitter;
* at most ``max_retries`` retries, then a typed error is raised;
* a Discord refusal becomes :class:`uniqloner.errors.PermissionError`, anything
  else from the API becomes :class:`uniqloner.errors.UniQlonerError`.

Time is injected so tests can prove the exact delays without waiting.
"""

from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable
from typing import TypeVar

import discord

from uniqloner import logging
from uniqloner.errors import PermissionError, UniQlonerError

T = TypeVar("T")

log = logging.get_logger("rate")

DEFAULT_ATTEMPTS = 3
DEFAULT_JITTER = 0.25


class RateGovernor:
    """Serialise writes, retry rate limits, translate refusals."""

    def __init__(
        self,
        *,
        concurrency: int = 1,
        max_retries: int = DEFAULT_ATTEMPTS,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        rng: random.Random | None = None,
    ) -> None:
        if concurrency < 1:
            raise ValueError("concurrency must be at least 1")
        if max_retries < 0:
            raise ValueError("max_retries cannot be negative")
        self._limit = asyncio.Semaphore(concurrency)
        self._max_retries = max_retries
        self._sleep = sleep
        self._rng = rng or random.Random()

    async def run(
        self,
        operation: Callable[..., Awaitable[T]],
        *args: object,
        label: str = "request",
        **kwargs: object,
    ) -> T:
        """Execute one mutating coroutine function under the governor."""
        async with self._limit:
            return await self._attempt(operation, args, kwargs, label)

    async def _attempt(
        self,
        operation: Callable[..., Awaitable[T]],
        args: tuple[object, ...],
        kwargs: dict[str, object],
        label: str,
    ) -> T:
        attempt = 0
        while True:
            try:
                return await operation(*args, **kwargs)
            except discord.Forbidden as exc:
                raise PermissionError(f"{label}: Discord refused the operation ({exc})") from exc
            except discord.NotFound as exc:
                # A resource vanished between snapshot and write. Retrying cannot
                # fix it and the caller needs a typed failure, not a traceback.
                raise UniQlonerError(f"{label}: resource no longer exists ({exc})") from exc
            except discord.HTTPException as exc:
                if not self._retryable(exc) or attempt >= self._max_retries:
                    message = f"{label}: gave up after {attempt} retries ({exc})"
                    raise UniQlonerError(message) from exc
                delay = backoff(exc) + self._jitter()
                log.debug("%s: HTTP %s, sleeping %.2fs", label, exc.status, delay)
                await self._sleep(delay)
                attempt += 1

    @staticmethod
    def _retryable(exc: discord.HTTPException) -> bool:
        """429 always; 5xx is Discord's problem, 4xx is ours."""
        return exc.status == 429 or 500 <= exc.status < 600

    def _jitter(self) -> float:
        return self._rng.uniform(0.0, DEFAULT_JITTER)


def backoff(exc: discord.HTTPException) -> float:
    """Seconds to wait according to the response, never negative."""
    retry_after = getattr(exc, "retry_after", None)
    if retry_after is None:
        return 1.0
    try:
        delay = float(retry_after)
    except (TypeError, ValueError):
        return 1.0
    return max(delay, 0.0)
