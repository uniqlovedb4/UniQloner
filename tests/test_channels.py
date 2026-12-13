"""Channel wipe ordering and per-type creation arguments."""

from __future__ import annotations

from typing import Any

import discord
import pytest

from conftest import FakeCategory, FakeGuild, FakeRole
from uniqloner.clone import channels
from uniqloner.rate import RateGovernor
from uniqloner.snapshot import ChannelSnapshot, OverwriteSnapshot


def snap(
    id: int,
    name: str,
    kind: str = "text",
    *,
    topic: str | None = None,
    nsfw: bool = False,
    slowmode_delay: int = 0,
    bitrate: int | None = None,
    user_limit: int | None = None,
    category_id: int | None = None,
    category_name: str | None = None,
    overwrites: tuple[OverwriteSnapshot, ...] = (),
) -> ChannelSnapshot:
    return ChannelSnapshot(
        id=id,
        name=name,
        kind=kind,
        topic=topic,
        nsfw=nsfw,
        slowmode_delay=slowmode_delay,
        bitrate=bitrate,
        user_limit=user_limit,
        category_id=category_id,
        category_name=category_name,
        overwrites=overwrites,
    )


class TrackingChannel:
    def __init__(self, name: str, position: int, kind: Any, order: list[str]) -> None:
        self.name = name
        self.position = position
        self.type = kind
        self._order = order

    async def delete(self) -> None:
        self._order.append(self.name)


class TrackingCategory(TrackingChannel):
    pass


async def test_wipe_deletes_children_before_categories(governor: RateGovernor) -> None:
    order: list[str] = []
    category = TrackingCategory("general", 0, discord.ChannelType.category, order)
    text = TrackingChannel("chat", 1, discord.ChannelType.text, order)
    voice = TrackingChannel("lobby", 2, discord.ChannelType.voice, order)
    guild = FakeGuild()
    guild.channels = [category, text, voice]  # type: ignore[assignment]

    deleted = await channels.wipe(guild, governor)  # type: ignore[arg-type]

    assert deleted == 3
    assert order == ["chat", "lobby", "general"]


async def test_wipe_orders_by_position_within_kind(governor: RateGovernor) -> None:
    order: list[str] = []
    first = TrackingChannel("first", 1, discord.ChannelType.text, order)
    second = TrackingChannel("second", 7, discord.ChannelType.text, order)
    cat_a = TrackingCategory("a", 0, discord.ChannelType.category, order)
    cat_b = TrackingCategory("b", 9, discord.ChannelType.category, order)
    guild = FakeGuild()
    guild.channels = [cat_b, second, cat_a, first]  # type: ignore[assignment]

    await channels.wipe(guild, governor)  # type: ignore[arg-type]

    assert order == ["first", "second", "a", "b"]


async def test_wipe_empty_guild(governor: RateGovernor) -> None:
    guild = FakeGuild()
    assert await channels.wipe(guild, governor) == 0  # type: ignore[arg-type]


async def test_create_text_channel_arguments(governor: RateGovernor) -> None:
    guild = FakeGuild()
    source = (
        snap(
            500,
            "general",
            topic="hello",
            nsfw=True,
            slowmode_delay=15,
        ),
    )

    created = await channels.create(guild, source, {}, {}, governor)  # type: ignore[arg-type]

    assert created == 1
    name, kwargs = guild.recorder.calls[0]
    assert name == "create_text_channel"
    assert kwargs["name"] == "general"
    assert kwargs["topic"] == "hello"
    assert kwargs["nsfw"] is True
    assert kwargs["slowmode_delay"] == 15
    assert kwargs["news"] is False
    assert kwargs["category"] is None
    assert kwargs["overwrites"] == {}


async def test_create_news_channel_sets_news_flag(governor: RateGovernor) -> None:
    guild = FakeGuild()

    await channels.create(guild, (snap(1, "announcements", "news"),), {}, {}, governor)  # type: ignore[arg-type]

    name, kwargs = guild.recorder.calls[0]
    assert name == "create_text_channel"
    assert kwargs["news"] is True


async def test_create_voice_channel_arguments(governor: RateGovernor) -> None:
    guild = FakeGuild()
    source = (snap(2, "lobby", "voice", bitrate=64000, user_limit=10),)

    created = await channels.create(guild, source, {}, {}, governor)  # type: ignore[arg-type]

    assert created == 1
    name, kwargs = guild.recorder.calls[0]
    assert name == "create_voice_channel"
    assert kwargs["name"] == "lobby"
    assert kwargs["bitrate"] == 64000
    assert kwargs["user_limit"] == 10
    assert kwargs["category"] is None


async def test_create_skips_unsupported_kind(governor: RateGovernor, log_capture: Any) -> None:
    guild = FakeGuild()
    capture = log_capture("clone.channels")
    source = (snap(3, "forum", "forum"), snap(4, "chat", "text"))

    created = await channels.create(guild, source, {}, {}, governor)  # type: ignore[arg-type]

    assert created == 1
    assert guild.recorder.names() == ["create_text_channel"]
    messages = [record.getMessage() for record in capture.records]
    assert any("unsupported type forum" in message for message in messages)


async def test_create_uses_category_map(governor: RateGovernor) -> None:
    guild = FakeGuild()
    category = FakeCategory(id=900, name="Projects")
    source = (snap(5, "chat", category_id=900, category_name="Projects"),)

    await channels.create(guild, source, {}, {900: category}, governor)  # type: ignore[arg-type]

    _, kwargs = guild.recorder.calls[0]
    assert kwargs["category"] is category


async def test_create_unknown_category_becomes_none(governor: RateGovernor) -> None:
    guild = FakeGuild()
    source = (snap(6, "chat", category_id=1234, category_name="Gone"),)

    await channels.create(guild, source, {}, {}, governor)  # type: ignore[arg-type]

    _, kwargs = guild.recorder.calls[0]
    assert kwargs["category"] is None


async def test_create_remaps_overwrites_through_role_map(governor: RateGovernor) -> None:
    guild = FakeGuild()
    role = FakeRole(id=77, name="mod")
    source = (
        snap(
            7,
            "staff",
            overwrites=(OverwriteSnapshot("role", 42, "mod", allow=0x400, deny=0x0),),
        ),
    )

    await channels.create(guild, source, {42: role}, {}, governor)  # type: ignore[arg-type]

    _, kwargs = guild.recorder.calls[0]
    assert list(kwargs["overwrites"]) == [role]


async def test_create_counts_only_supported(governor: RateGovernor) -> None:
    guild = FakeGuild()
    source = (
        snap(1, "a", "text"),
        snap(2, "b", "voice"),
        snap(3, "c", "stage"),
        snap(4, "d", "news"),
    )

    created = await channels.create(guild, source, {}, {}, governor)  # type: ignore[arg-type]

    assert created == 3
    assert guild.recorder.names() == [
        "create_text_channel",
        "create_voice_channel",
        "create_text_channel",
    ]


@pytest.mark.parametrize("kind", ["text", "news", "voice"])
async def test_every_supported_kind_creates_a_channel(governor: RateGovernor, kind: str) -> None:
    guild = FakeGuild()
    created = await channels.create(guild, (snap(1, "x", kind),), {}, {}, governor)  # type: ignore[arg-type]
    assert created == 1
    assert len(guild.channels) == 1
