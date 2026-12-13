"""Shared fakes.

No test in this suite talks to Discord. These objects implement only the
attributes and coroutines the clone modules actually touch, which keeps the
tests honest about the call surface and fast enough to run on every save.
"""

from __future__ import annotations

import logging
import random
from collections.abc import Callable, Iterator
from types import SimpleNamespace
from typing import Any

import discord
import pytest

from uniqloner.rate import RateGovernor


class Recorder:
    """Ordered log of the mutations a fake guild received."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def add(self, action: str, **kwargs: Any) -> None:
        self.calls.append((action, kwargs))

    def names(self) -> list[str]:
        return [name for name, _ in self.calls]


class FakeRole:
    def __init__(
        self,
        *,
        id: int,
        name: str,
        position: int = 0,
        managed: bool = False,
        guild_id: int = 1,
        permissions: int = 0,
        colour: int = 0,
        hoist: bool = False,
        mentionable: bool = False,
    ) -> None:
        self.id = id
        self.name = name
        self.position = position
        self.managed = managed
        self.guild_id = guild_id
        self.permissions = discord.Permissions(permissions)
        self.colour = discord.Colour(colour)
        self.hoist = hoist
        self.mentionable = mentionable
        self.deleted = False

    def is_default(self) -> bool:
        return self.id == self.guild_id

    async def delete(self) -> None:
        self.deleted = True


class FakeCategory:
    def __init__(self, *, id: int, name: str, position: int = 0) -> None:
        self.id = id
        self.name = name
        self.position = position
        self.type = discord.ChannelType.category
        self.overwrites: dict[Any, discord.PermissionOverwrite] = {}
        self.deleted = False

    async def delete(self) -> None:
        self.deleted = True


class FakeChannel:
    def __init__(
        self,
        *,
        id: int,
        name: str,
        kind: discord.ChannelType = discord.ChannelType.text,
        position: int = 0,
        category: FakeCategory | None = None,
        topic: str | None = None,
        nsfw: bool = False,
        slowmode_delay: int = 0,
        bitrate: int | None = None,
        user_limit: int | None = None,
    ) -> None:
        self.id = id
        self.name = name
        self.type = kind
        self.position = position
        self.category = category
        self.topic = topic
        self.nsfw = nsfw
        self.slowmode_delay = slowmode_delay
        self.bitrate = bitrate
        self.user_limit = user_limit
        self.overwrites: dict[Any, discord.PermissionOverwrite] = {}
        self.deleted = False

    @property
    def category_id(self) -> int | None:
        return self.category.id if self.category else None

    async def delete(self) -> None:
        self.deleted = True


class FakeEmoji:
    def __init__(self, *, name: str, image: bytes = b"\x89PNG") -> None:
        self.name = name
        self._image = image
        self.deleted = False

    async def read(self) -> bytes:
        return self._image

    async def delete(self) -> None:
        self.deleted = True


class FakeEmojiAsset:
    def __init__(self, payload: bytes) -> None:
        self._payload = payload

    async def read(self) -> bytes:
        return self._payload


class FakeGuild:
    """A guild that records every mutating call instead of performing it."""

    def __init__(
        self,
        *,
        id: int = 1,
        name: str = "Destination",
        roles: list[FakeRole] | None = None,
        categories: list[FakeCategory] | None = None,
        channels: list[FakeChannel] | None = None,
        emojis: list[FakeEmoji] | None = None,
        icon: Any = None,
        banner: Any = None,
    ) -> None:
        self.id = id
        self.name = name
        self.roles = roles if roles is not None else [FakeRole(id=1, name="@everyone")]
        self.categories = categories or []
        self.channels = channels or []
        self.emojis = emojis or []
        self.icon = icon
        self.banner = banner
        self.verification_level = discord.VerificationLevel.low
        self.explicit_content_filter = discord.ContentFilter.disabled
        self.default_notifications = discord.NotificationLevel.all_messages
        self.afk_timeout = 300
        self.afk_channel: FakeChannel | None = None
        self.system_channel: FakeChannel | None = None
        self.recorder = Recorder()
        self._next_id = 1000

    def _mint(self) -> int:
        self._next_id += 1
        return self._next_id

    async def edit(self, **kwargs: Any) -> None:
        self.recorder.add("edit", **kwargs)
        if "name" in kwargs:
            self.name = str(kwargs["name"])

    async def create_role(self, **kwargs: Any) -> FakeRole:
        self.recorder.add("create_role", **kwargs)
        role = FakeRole(
            id=self._mint(),
            name=str(kwargs["name"]),
            permissions=getattr(kwargs.get("permissions"), "value", 0),
            colour=getattr(kwargs.get("colour"), "value", 0),
            hoist=bool(kwargs.get("hoist")),
            mentionable=bool(kwargs.get("mentionable")),
        )
        self.roles.append(role)
        return role

    async def create_category(self, **kwargs: Any) -> FakeCategory:
        self.recorder.add("create_category", **kwargs)
        category = FakeCategory(id=self._mint(), name=str(kwargs["name"]))
        category.overwrites = dict(kwargs.get("overwrites") or {})
        self.categories.append(category)
        return category

    async def create_text_channel(self, **kwargs: Any) -> FakeChannel:
        self.recorder.add("create_text_channel", **kwargs)
        news = bool(kwargs.get("news"))
        channel = FakeChannel(
            id=self._mint(),
            name=str(kwargs["name"]),
            kind=discord.ChannelType.news if news else discord.ChannelType.text,
            category=kwargs.get("category"),
        )
        channel.overwrites = dict(kwargs.get("overwrites") or {})
        self.channels.append(channel)
        return channel

    async def create_voice_channel(self, **kwargs: Any) -> FakeChannel:
        self.recorder.add("create_voice_channel", **kwargs)
        channel = FakeChannel(
            id=self._mint(),
            name=str(kwargs["name"]),
            kind=discord.ChannelType.voice,
            category=kwargs.get("category"),
        )
        channel.overwrites = dict(kwargs.get("overwrites") or {})
        self.channels.append(channel)
        return channel

    async def create_custom_emoji(self, **kwargs: Any) -> FakeEmoji:
        self.recorder.add("create_custom_emoji", **kwargs)
        emoji = FakeEmoji(name=str(kwargs["name"]))
        self.emojis.append(emoji)
        return emoji


@pytest.fixture
def governor() -> RateGovernor:
    """A real governor with time stubbed out and jitter made deterministic."""

    async def no_sleep(_: float) -> None:
        return None

    return RateGovernor(sleep=no_sleep, rng=random.Random(1234))


@pytest.fixture
def governor_factory() -> Callable[..., tuple[RateGovernor, list[float]]]:
    """Build a governor that records every sleep instead of performing it."""

    def build(**kwargs: Any) -> tuple[RateGovernor, list[float]]:
        delays: list[float] = []

        async def record(delay: float) -> None:
            delays.append(delay)

        settings: dict[str, Any] = {
            "sleep": record,
            "rng": random.Random(1234),
        }
        settings.update(kwargs)
        return RateGovernor(**settings), delays

    return build


class _Capture(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.fixture
def log_capture() -> Iterator[Callable[[str], _Capture]]:
    """Attach a handler directly to one package logger.

    Direct attachment matters: the CLI calls ``logging.configure()``, which
    turns off propagation for the package logger, so ``caplog`` is unreliable
    once that has run.
    """
    handlers: list[tuple[logging.Logger, _Capture]] = []

    def attach(name: str) -> _Capture:
        logger = logging.getLogger(f"uniqloner.{name}")
        capture = _Capture()
        logger.addHandler(capture)
        logger.setLevel(logging.DEBUG)
        handlers.append((logger, capture))
        return capture

    yield attach

    for logger, capture in handlers:
        logger.removeHandler(capture)


class FakeResponse:
    """Minimal stand-in for ``aiohttp.ClientResponse`` in HTTPException."""

    def __init__(self, status: int, reason: str = "stub") -> None:
        self.status = status
        self.reason = reason


def http_error(status: int) -> discord.HTTPException:
    return discord.HTTPException(FakeResponse(status), "stub failure")


def make_role(
    *,
    id: int,
    name: str,
    guild_id: int = 1,
    position: int = 0,
    permissions: int = 0,
) -> discord.Role:
    """A real ``discord.Role`` so ``isinstance`` checks in snapshot behave."""
    guild = SimpleNamespace(id=guild_id)
    return discord.Role(
        guild=guild,  # type: ignore[arg-type]
        state=None,  # type: ignore[arg-type]
        data={
            "id": id,
            "name": name,
            "color": 0,
            "hoist": False,
            "position": position,
            "permissions": str(permissions),
            "managed": False,
            "mentionable": False,
        },
    )


@pytest.fixture
def guild() -> FakeGuild:
    return FakeGuild()
