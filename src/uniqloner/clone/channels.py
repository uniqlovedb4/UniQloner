"""Channel wiping and creation.

One loop replaces the duplicated text/voice blocks from the reference tool.
Category assignment happens at creation time, so a channel never exists at the
guild root even briefly and its position stays stable.

Supported source types are text, news and voice. Anything else (forum, stage,
thread) is skipped with a warning rather than being force-created as text.
"""

from __future__ import annotations

import discord

from uniqloner import logging
from uniqloner.clone.categories import CategoryMap
from uniqloner.clone.roles import RoleMap, permission_overwrites
from uniqloner.rate import RateGovernor
from uniqloner.snapshot import ChannelSnapshot

log = logging.get_logger("clone.channels")

TEXT_KINDS = {"text": False, "news": True}
VOICE_KIND = "voice"


async def wipe(guild: discord.Guild, governor: RateGovernor) -> int:
    """Delete every channel, categories included.

    Children are deleted before their category so no orphan is left even if a
    delete fails part-way through the list.
    """
    ordered = sorted(
        guild.channels,
        key=lambda channel: (
            getattr(channel, "type", None) == discord.ChannelType.category,
            channel.position,
        ),
    )
    deleted = 0
    for channel in ordered:
        await governor.run(channel.delete, label=f"delete channel {channel.name!r}")
        deleted += 1
        log.debug("deleted channel %s", channel.name)
    return deleted


async def create(
    guild: discord.Guild,
    channels: tuple[ChannelSnapshot, ...],
    role_map: RoleMap,
    category_map: CategoryMap,
    governor: RateGovernor,
) -> int:
    """Recreate text, news and voice channels; return how many were made."""
    created_count = 0
    for snapshot in channels:
        overwrites = permission_overwrites(snapshot.overwrites, role_map)
        category = category_map.get(snapshot.category_id) if snapshot.category_id else None

        if snapshot.kind in TEXT_KINDS:
            await governor.run(
                guild.create_text_channel,
                name=snapshot.name,
                category=category,
                news=TEXT_KINDS[snapshot.kind],
                topic=snapshot.topic,
                nsfw=snapshot.nsfw,
                slowmode_delay=snapshot.slowmode_delay,
                overwrites=overwrites,
                label=f"create text channel {snapshot.name!r}",
            )
        elif snapshot.kind == VOICE_KIND:
            await governor.run(
                guild.create_voice_channel,
                name=snapshot.name,
                category=category,
                bitrate=snapshot.bitrate,
                user_limit=snapshot.user_limit,
                overwrites=overwrites,
                label=f"create voice channel {snapshot.name!r}",
            )
        else:
            log.warning("channel %r has unsupported type %s; skipped", snapshot.name, snapshot.kind)
            continue

        created_count += 1
        log.info("created channel %s", snapshot.name)
    return created_count


__all__ = ["create", "wipe"]
