"""Governor contract: serialise, retry only what is safe, translate refusals."""

from __future__ import annotations

import asyncio
import builtins
import random
from typing import Any

import discord
import pytest

from conftest import FakeResponse, http_error
from uniqloner.errors import PermissionError, UniQlonerError
from uniqloner.rate import DEFAULT_JITTER, RateGovernor, backoff


def test_rejects_bad_construction() -> None:
    with pytest.raises(ValueError):
        RateGovernor(concurrency=0)
    with pytest.raises(ValueError):
        RateGovernor(max_retries=-1)


def test_custom_permission_error_is_not_the_builtin() -> None:
    assert not issubclass(PermissionError, builtins.PermissionError)


async def test_passes_arguments_and_returns_value(governor: RateGovernor) -> None:
    async def add(a: int, *, b: int) -> int:
        return a + b

    assert await governor.run(add, 1, b=2) == 3


async def test_forbidden_becomes_permission_error(governor: RateGovernor) -> None:
    async def refuse() -> None:
        raise discord.Forbidden(FakeResponse(403), "missing access")

    with pytest.raises(PermissionError, match="delete role 'x'") as caught:
        await governor.run(refuse, label="delete role 'x'")
    assert "missing access" in str(caught.value)


async def test_not_found_becomes_typed_error(governor: RateGovernor) -> None:
    async def vanish() -> None:
        raise discord.NotFound(FakeResponse(404), "unknown role")

    with pytest.raises(UniQlonerError, match="no longer exists"):
        await governor.run(vanish)


async def test_client_error_is_not_retried(governor_factory: Any) -> None:
    governor, delays = governor_factory()
    calls = 0

    async def bad_request() -> None:
        nonlocal calls
        calls += 1
        raise http_error(400)

    with pytest.raises(UniQlonerError, match="gave up after 0 retries"):
        await governor.run(bad_request, label="edit guild")
    assert calls == 1
    assert delays == []


async def test_rate_limit_sleeps_then_succeeds(governor_factory: Any) -> None:
    governor, delays = governor_factory()
    calls = 0

    async def flaky() -> str:
        nonlocal calls
        calls += 1
        if calls < 3:
            exc = http_error(429)
            exc.retry_after = 0.5  # type: ignore[attr-defined]
            raise exc
        return "ok"

    assert await governor.run(flaky) == "ok"
    assert calls == 3
    assert len(delays) == 2
    for delay in delays:
        assert 0.5 <= delay <= 0.5 + DEFAULT_JITTER


async def test_server_error_retried_until_exhausted(governor_factory: Any) -> None:
    governor, delays = governor_factory(max_retries=1)
    calls = 0

    async def broken() -> None:
        nonlocal calls
        calls += 1
        raise http_error(502)

    with pytest.raises(UniQlonerError, match="gave up after 1 retries"):
        await governor.run(broken)
    assert calls == 2
    assert len(delays) == 1


async def test_zero_retries_surfaces_immediately(governor_factory: Any) -> None:
    governor, delays = governor_factory(max_retries=0)

    async def limited() -> None:
        raise http_error(429)

    with pytest.raises(UniQlonerError):
        await governor.run(limited)
    assert delays == []


def test_jitter_is_bounded() -> None:
    governor = RateGovernor(rng=random.Random(7))
    values = [governor._jitter() for _ in range(50)]
    assert all(0.0 <= value <= DEFAULT_JITTER for value in values)
    assert len(set(values)) > 1


async def test_semaphore_serialises_writes() -> None:
    governor = RateGovernor(concurrency=1)
    active = 0
    peak = 0

    async def work() -> None:
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0)
        active -= 1

    await asyncio.gather(*(governor.run(work) for _ in range(5)))
    assert peak == 1


async def test_concurrency_above_one_allows_overlap() -> None:
    governor = RateGovernor(concurrency=3)
    active = 0
    peak = 0

    async def work() -> None:
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0)
        active -= 1

    await asyncio.gather(*(governor.run(work) for _ in range(6)))
    assert peak == 3


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (0.0, 0.0),
        (1.5, 1.5),
        (-2.0, 0.0),
        (None, 1.0),
        ("nonsense", 1.0),
    ],
)
def test_backoff_reads_retry_after(value: object, expected: float) -> None:
    exc = http_error(429)
    exc.retry_after = value  # type: ignore[attr-defined]
    assert backoff(exc) == expected
