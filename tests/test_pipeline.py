"""Pipeline order and dry-run plan text."""

from __future__ import annotations

import pytest

from conftest import FakeGuild
from uniqloner import clone
from uniqloner.clone import categories, channels, emojis, roles
from uniqloner.clone import guild as guild_stage
from uniqloner.rate import RateGovernor
from uniqloner.snapshot import (
    CategorySnapshot,
    ChannelSnapshot,
    EmojiSnapshot,
    GuildSnapshot,
    RoleSnapshot,
)


def channel(id: int, name: str, kind: str = "text") -> ChannelSnapshot:
    return ChannelSnapshot(
        id=id,
        name=name,
        kind=kind,
        topic=None,
        nsfw=False,
        slowmode_delay=0,
        bitrate=None,
        user_limit=None,
        category_id=None,
        category_name=None,
    )


def snapshot(
    *,
    channels_in: tuple[ChannelSnapshot, ...] = (),
    icon: bytes | None = None,
    banner: bytes | None = None,
) -> GuildSnapshot:
    return GuildSnapshot(
        guild_id=42,
        name="Source",
        icon=icon,
        banner=banner,
        verification_level=1,
        explicit_content_filter=0,
        default_notifications=0,
        afk_timeout=300,
        afk_channel_name=None,
        system_channel_name=None,
        roles=(
            RoleSnapshot(id=1, name="mod", permissions=0, colour=0, hoist=False, mentionable=False),
        ),
        categories=(CategorySnapshot(id=2, name="Cat", overwrites=()),),
        channels=channels_in,
        emojis=(EmojiSnapshot(name="spark", image=b"x"),),
    )


def test_describe_counts_supported_and_skipped() -> None:
    lines = clone.describe(
        snapshot(
            channels_in=(
                channel(1, "chat", "text"),
                channel(2, "news", "news"),
                channel(3, "lobby", "voice"),
                channel(4, "forum", "forum"),
            )
        )
    )

    assert lines[0] == "Source guild: Source (42)"
    assert "Roles to create: 1" in lines
    assert "Categories to create: 1" in lines
    assert "Text channels to create: 2" in lines
    assert "Voice channels to create: 1" in lines
    assert "Emojis to create: 1" in lines
    assert "Name to apply: Source" in lines
    assert "Icon: none" in lines
    assert "Banner: none" in lines
    assert "Unsupported channels to skip: 1" in lines
    assert lines[-1].startswith("Destination roles, channels and emojis")


def test_describe_reports_assets_and_omits_skip_line() -> None:
    lines = clone.describe(snapshot(icon=b"i", banner=b"b", channels_in=(channel(1, "chat"),)))

    assert "Icon: yes" in lines
    assert "Banner: yes" in lines
    assert not any("Unsupported" in line for line in lines)


def test_describe_empty_guild() -> None:
    lines = clone.describe(
        GuildSnapshot(
            guild_id=1,
            name="Empty",
            icon=None,
            banner=None,
            verification_level=0,
            explicit_content_filter=0,
            default_notifications=0,
            afk_timeout=60,
            afk_channel_name=None,
            system_channel_name=None,
            roles=(),
            categories=(),
            channels=(),
            emojis=(),
        )
    )

    assert "Roles to create: 0" in lines
    assert "Text channels to create: 0" in lines


async def test_run_calls_stages_in_fixed_order(
    governor: RateGovernor, monkeypatch: pytest.MonkeyPatch
) -> None:
    order: list[str] = []
    dest = FakeGuild()

    async def wipe_roles(guild: object, rate: RateGovernor) -> int:
        order.append("wipe roles")
        return 0

    async def wipe_channels(guild: object, rate: RateGovernor) -> int:
        order.append("wipe channels")
        return 0

    async def apply_identity(guild: object, snap: object, rate: RateGovernor) -> None:
        order.append("identity")

    async def create_roles(guild: object, snaps: object, rate: RateGovernor) -> dict[int, object]:
        order.append("create roles")
        return {1: object()}

    async def create_categories(
        guild: object, snaps: object, role_map: object, rate: RateGovernor
    ) -> dict[int, object]:
        order.append("create categories")
        return {2: object()}

    async def create_channels(
        guild: object,
        snaps: object,
        role_map: object,
        category_map: object,
        rate: RateGovernor,
    ) -> int:
        order.append("create channels")
        return 0

    async def apply_settings(guild: object, snap: object, rate: RateGovernor) -> None:
        order.append("settings")

    async def create_emojis(guild: object, snaps: object, rate: RateGovernor) -> int:
        order.append("create emojis")
        return 0

    monkeypatch.setattr(roles, "wipe", wipe_roles)
    monkeypatch.setattr(channels, "wipe", wipe_channels)
    monkeypatch.setattr(guild_stage, "apply_identity", apply_identity)
    monkeypatch.setattr(roles, "create", create_roles)
    monkeypatch.setattr(categories, "create", create_categories)
    monkeypatch.setattr(channels, "create", create_channels)
    monkeypatch.setattr(guild_stage, "apply_settings", apply_settings)
    monkeypatch.setattr(emojis, "create", create_emojis)

    await clone.run(snapshot(), dest, governor)  # type: ignore[arg-type]

    assert order == [
        "wipe roles",
        "wipe channels",
        "identity",
        "create roles",
        "create categories",
        "create channels",
        "settings",
        "create emojis",
    ]


async def test_run_threads_role_map_into_category_and_channel_stages(
    governor: RateGovernor, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: dict[str, object] = {}
    sentinel_role = object()
    sentinel_category = object()

    async def wipe(guild: object, rate: RateGovernor) -> int:
        return 0

    async def apply_identity(guild: object, snap: object, rate: RateGovernor) -> None:
        return None

    async def apply_settings(guild: object, snap: object, rate: RateGovernor) -> None:
        return None

    async def create_roles(guild: object, snaps: object, rate: RateGovernor) -> object:
        return {1: sentinel_role}

    async def create_categories(
        guild: object, snaps: object, role_map: object, rate: RateGovernor
    ) -> object:
        seen["category_role_map"] = role_map
        return {2: sentinel_category}

    async def create_channels(
        guild: object,
        snaps: object,
        role_map: object,
        category_map: object,
        rate: RateGovernor,
    ) -> int:
        seen["channel_role_map"] = role_map
        seen["category_map"] = category_map
        return 0

    async def create_emojis(guild: object, snaps: object, rate: RateGovernor) -> int:
        return 0

    monkeypatch.setattr(roles, "wipe", wipe)
    monkeypatch.setattr(channels, "wipe", wipe)
    monkeypatch.setattr(guild_stage, "apply_identity", apply_identity)
    monkeypatch.setattr(roles, "create", create_roles)
    monkeypatch.setattr(categories, "create", create_categories)
    monkeypatch.setattr(channels, "create", create_channels)
    monkeypatch.setattr(guild_stage, "apply_settings", apply_settings)
    monkeypatch.setattr(emojis, "create", create_emojis)

    await clone.run(snapshot(), FakeGuild(), governor)  # type: ignore[arg-type]

    assert seen["category_role_map"] == {1: sentinel_role}
    assert seen["channel_role_map"] == {1: sentinel_role}
    assert seen["category_map"] == {2: sentinel_category}


def test_stage_modules_are_exported() -> None:
    assert clone.__all__ == ["describe", "run"]
