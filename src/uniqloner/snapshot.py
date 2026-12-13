"""Read-only capture of everything the cloner reproduces.

The reference tool mixed reading and writing in one loop, so a failed read left
the destination half-wiped. Splitting the two means a snapshot failure aborts
before anything on the destination is touched.

Nothing here mutates the source guild. ``take`` only calls getters and the
``Asset.read`` helpers that download bytes already referenced by the guild.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import discord


@dataclass(frozen=True, slots=True)
class OverwriteSnapshot:
    """One permission overwrite, keyed by what it targets.

    Members are captured too. The reference code silently dropped every member
    overwrite because it only looked at roles; resolving them later is the
    destination's job and may legitimately fail.
    """

    target_kind: str  # "role" | "member"
    target_id: int
    target_name: str
    allow: int
    deny: int


@dataclass(frozen=True, slots=True)
class RoleSnapshot:
    """A role minus the bits that are always destination-specific.

    The source ID is kept so overwrites can be remapped by identity instead of
    by name, which is what the reference tool did and got wrong.
    """

    id: int
    name: str
    permissions: int
    colour: int
    hoist: bool
    mentionable: bool


@dataclass(frozen=True, slots=True)
class CategorySnapshot:
    """A category and its overwrites."""

    id: int
    name: str
    overwrites: tuple[OverwriteSnapshot, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class ChannelSnapshot:
    """A channel of any type, with the settings that survive a copy."""

    id: int
    name: str
    kind: str
    topic: str | None
    nsfw: bool
    slowmode_delay: int
    bitrate: int | None
    user_limit: int | None
    category_id: int | None
    category_name: str | None
    overwrites: tuple[OverwriteSnapshot, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class EmojiSnapshot:
    """Emoji name plus the raw image bytes, so the copy needs no CDN URL."""

    name: str
    image: bytes


@dataclass(frozen=True, slots=True)
class GuildSnapshot:
    """Complete description of a guild at one moment."""

    guild_id: int
    name: str
    icon: bytes | None
    banner: bytes | None
    verification_level: int
    explicit_content_filter: int
    default_notifications: int
    afk_timeout: int
    afk_channel_name: str | None
    system_channel_name: str | None
    roles: tuple[RoleSnapshot, ...]
    categories: tuple[CategorySnapshot, ...]
    channels: tuple[ChannelSnapshot, ...]
    emojis: tuple[EmojiSnapshot, ...]


async def _read_asset(asset: Any) -> bytes | None:
    """Download an optional asset, tolerating a guild that has none."""
    if asset is None:
        return None
    data: bytes = await asset.read()
    return data


def _overwrites(
    mapping: dict[discord.Role | discord.Member | discord.Object, discord.PermissionOverwrite],
) -> tuple[OverwriteSnapshot, ...]:
    """Flatten a channel's overwrite mapping into immutable records."""
    collected: list[OverwriteSnapshot] = []
    for target, overwrite in mapping.items():
        allow, deny = overwrite.pair()
        if isinstance(target, discord.Role):
            kind, target_id, name = "role", target.id, target.name
        elif isinstance(target, discord.Member):
            kind, target_id, name = "member", target.id, target.name
        else:
            # A bare Object carries an ID we cannot name and cannot apply to a
            # different guild with confidence; skipping it is deliberate.
            continue
        collected.append(
            OverwriteSnapshot(
                target_kind=kind,
                target_id=target_id,
                target_name=name,
                allow=allow.value,
                deny=deny.value,
            )
        )
    return tuple(collected)


async def take(guild: discord.Guild) -> GuildSnapshot:
    """Capture one guild without touching it."""
    roles = tuple(
        RoleSnapshot(
            id=role.id,
            name=role.name,
            permissions=role.permissions.value,
            colour=role.colour.value,
            hoist=role.hoist,
            mentionable=role.mentionable,
        )
        for role in guild.roles
        if not role.is_default()
    )

    categories = tuple(
        CategorySnapshot(
            id=category.id,
            name=category.name,
            overwrites=_overwrites(category.overwrites),
        )
        for category in guild.categories
    )

    channels = tuple(
        ChannelSnapshot(
            id=channel.id,
            name=channel.name,
            kind=str(channel.type),
            topic=getattr(channel, "topic", None),
            nsfw=bool(getattr(channel, "nsfw", False)),
            slowmode_delay=int(getattr(channel, "slowmode_delay", 0) or 0),
            bitrate=getattr(channel, "bitrate", None),
            user_limit=getattr(channel, "user_limit", None),
            category_id=channel.category_id,
            category_name=channel.category.name if channel.category else None,
            overwrites=_overwrites(channel.overwrites),
        )
        for channel in guild.channels
        if not isinstance(channel, discord.CategoryChannel)
    )

    emojis: list[EmojiSnapshot] = []
    for emoji in guild.emojis:
        emojis.append(EmojiSnapshot(name=emoji.name, image=await emoji.read()))

    icon = await _read_asset(guild.icon)
    banner = await _read_asset(guild.banner)

    return GuildSnapshot(
        guild_id=guild.id,
        name=guild.name,
        icon=icon,
        banner=banner,
        verification_level=int(guild.verification_level.value),
        explicit_content_filter=int(guild.explicit_content_filter.value),
        default_notifications=int(guild.default_notifications.value),
        afk_timeout=guild.afk_timeout,
        afk_channel_name=guild.afk_channel.name if guild.afk_channel else None,
        system_channel_name=guild.system_channel.name if guild.system_channel else None,
        roles=roles,
        categories=categories,
        channels=channels,
        emojis=tuple(emojis),
    )
