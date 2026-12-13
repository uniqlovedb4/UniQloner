"""Emoji stage: wipe before create, bytes passed straight through."""

from __future__ import annotations

from typing import Any

from conftest import FakeEmoji, FakeGuild
from uniqloner.clone import emojis
from uniqloner.rate import RateGovernor
from uniqloner.snapshot import EmojiSnapshot


async def test_wipe_deletes_every_emoji(governor: RateGovernor) -> None:
    guild = FakeGuild(emojis=[FakeEmoji(name="a"), FakeEmoji(name="b")])

    deleted = await emojis.wipe(guild, governor)  # type: ignore[arg-type]

    assert deleted == 2
    assert all(emoji.deleted for emoji in guild.emojis)


async def test_wipe_empty_guild(governor: RateGovernor) -> None:
    guild = FakeGuild()
    assert await emojis.wipe(guild, governor) == 0  # type: ignore[arg-type]


async def test_create_wipes_then_creates(governor: RateGovernor) -> None:
    existing = FakeEmoji(name="stale")
    guild = FakeGuild(emojis=[existing])
    source = (
        EmojiSnapshot(name="party", image=b"\x89PNG-party"),
        EmojiSnapshot(name="wave", image=b"\x89PNG-wave"),
    )

    created = await emojis.create(guild, source, governor)  # type: ignore[arg-type]

    assert created == 2
    assert existing.deleted is True
    assert guild.recorder.names() == ["create_custom_emoji", "create_custom_emoji"]
    first, second = guild.recorder.calls
    assert first[1]["name"] == "party"
    assert first[1]["image"] == b"\x89PNG-party"
    assert second[1]["name"] == "wave"


async def test_create_empty_returns_zero(governor: RateGovernor) -> None:
    guild = FakeGuild()
    assert await emojis.create(guild, (), governor) == 0  # type: ignore[arg-type]
    assert guild.recorder.calls == []


async def test_create_logs_each_emoji(governor: RateGovernor, log_capture: Any) -> None:
    capture = log_capture("clone.emojis")
    guild = FakeGuild()

    await emojis.create(guild, (EmojiSnapshot(name="spark", image=b"x"),), governor)  # type: ignore[arg-type]

    messages = [record.getMessage() for record in capture.records]
    assert "created emoji spark" in messages
