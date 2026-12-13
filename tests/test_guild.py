"""Guild identity and settings: asset omission and channel lookup."""

from __future__ import annotations

import discord

from conftest import FakeCategory, FakeChannel, FakeGuild
from uniqloner.clone import guild as guild_stage
from uniqloner.rate import RateGovernor
from uniqloner.snapshot import GuildSnapshot


def snapshot(
    *,
    name: str = "Source",
    icon: bytes | None = None,
    banner: bytes | None = None,
    verification_level: int = int(discord.VerificationLevel.high.value),
    explicit_content_filter: int = int(discord.ContentFilter.all_members.value),
    default_notifications: int = int(discord.NotificationLevel.only_mentions.value),
    afk_timeout: int = 600,
    afk_channel_name: str | None = None,
    system_channel_name: str | None = None,
) -> GuildSnapshot:
    return GuildSnapshot(
        guild_id=42,
        name=name,
        icon=icon,
        banner=banner,
        verification_level=verification_level,
        explicit_content_filter=explicit_content_filter,
        default_notifications=default_notifications,
        afk_timeout=afk_timeout,
        afk_channel_name=afk_channel_name,
        system_channel_name=system_channel_name,
        roles=(),
        categories=(),
        channels=(),
        emojis=(),
    )


async def test_apply_identity_sets_name_only(governor: RateGovernor) -> None:
    guild = FakeGuild(name="Destination")

    await guild_stage.apply_identity(guild, snapshot(name="Renamed"), governor)  # type: ignore[arg-type]

    name, kwargs = guild.recorder.calls[0]
    assert name == "edit"
    assert kwargs == {"name": "Renamed"}
    assert guild.name == "Renamed"


async def test_apply_identity_includes_assets_when_present(governor: RateGovernor) -> None:
    guild = FakeGuild()

    await guild_stage.apply_identity(
        guild,
        snapshot(icon=b"icon-bytes", banner=b"banner-bytes"),
        governor,
    )  # type: ignore[arg-type]

    _, kwargs = guild.recorder.calls[0]
    assert kwargs["icon"] == b"icon-bytes"
    assert kwargs["banner"] == b"banner-bytes"


async def test_apply_identity_omits_absent_assets(governor: RateGovernor) -> None:
    guild = FakeGuild()

    await guild_stage.apply_identity(guild, snapshot(), governor)  # type: ignore[arg-type]

    _, kwargs = guild.recorder.calls[0]
    assert "icon" not in kwargs
    assert "banner" not in kwargs


async def test_apply_settings_maps_levels_and_limits(governor: RateGovernor) -> None:
    guild = FakeGuild()

    await guild_stage.apply_settings(guild, snapshot(), governor)  # type: ignore[arg-type]

    name, kwargs = guild.recorder.calls[0]
    assert name == "edit"
    assert kwargs["verification_level"] is discord.VerificationLevel.high
    assert kwargs["explicit_content_filter"] is discord.ContentFilter.all_members
    assert kwargs["default_notifications"] is discord.NotificationLevel.only_mentions
    assert kwargs["afk_timeout"] == 600
    assert kwargs["afk_channel"] is None
    assert kwargs["system_channel"] is None


async def test_apply_settings_resolves_channels_by_name(governor: RateGovernor) -> None:
    afk = FakeChannel(id=7, name="AFK", kind=discord.ChannelType.voice)
    system = FakeChannel(id=8, name="general", kind=discord.ChannelType.text)
    guild = FakeGuild(channels=[afk, system])

    await guild_stage.apply_settings(
        guild,
        snapshot(afk_channel_name="AFK", system_channel_name="general"),
        governor,
    )  # type: ignore[arg-type]

    _, kwargs = guild.recorder.calls[0]
    assert kwargs["afk_channel"] is afk
    assert kwargs["system_channel"] is system


async def test_apply_settings_ignores_category_with_matching_name(
    governor: RateGovernor,
) -> None:
    category = FakeCategory(id=9, name="general")
    guild = FakeGuild(channels=[category])  # type: ignore[list-item]

    await guild_stage.apply_settings(
        guild,
        snapshot(system_channel_name="general"),
        governor,
    )  # type: ignore[arg-type]

    _, kwargs = guild.recorder.calls[0]
    assert kwargs["system_channel"] is None


async def test_apply_settings_unknown_name_stays_none(governor: RateGovernor) -> None:
    guild = FakeGuild(channels=[FakeChannel(id=1, name="other")])

    await guild_stage.apply_settings(
        guild,
        snapshot(afk_channel_name="missing", system_channel_name=None),
        governor,
    )  # type: ignore[arg-type]

    _, kwargs = guild.recorder.calls[0]
    assert kwargs["afk_channel"] is None
    assert kwargs["system_channel"] is None
