"""The clone pipeline.

Fixed order, each stage depending only on the one above it:

1. wipe roles
2. wipe channels (categories go with them)
3. edit guild identity
4. create roles, recording the ID map
5. create categories with overwrites resolved through that map
6. create channels attached to their categories
7. apply guild settings and create emojis

A dry run stops before stage 1 and prints what would change instead; the
snapshot is taken either way so the plan is generated from real data.
"""

from __future__ import annotations

import discord

from uniqloner import logging
from uniqloner.clone import categories, channels, emojis, guild, roles
from uniqloner.rate import RateGovernor
from uniqloner.snapshot import GuildSnapshot

log = logging.get_logger("clone")

__all__ = ["describe", "run"]


def describe(snapshot: GuildSnapshot) -> tuple[str, ...]:
    """Render the planned work as printable lines, without touching anything."""
    supported = sum(1 for channel in snapshot.channels if channel.kind in channels.TEXT_KINDS)
    voice = sum(1 for channel in snapshot.channels if channel.kind == channels.VOICE_KIND)
    skipped = len(snapshot.channels) - supported - voice
    lines = [
        f"Source guild: {snapshot.name} ({snapshot.guild_id})",
        f"Roles to create: {len(snapshot.roles)}",
        f"Categories to create: {len(snapshot.categories)}",
        f"Text channels to create: {supported}",
        f"Voice channels to create: {voice}",
        f"Emojis to create: {len(snapshot.emojis)}",
        f"Name to apply: {snapshot.name}",
        f"Icon: {'yes' if snapshot.icon else 'none'}",
        f"Banner: {'yes' if snapshot.banner else 'none'}",
    ]
    if skipped:
        lines.append(f"Unsupported channels to skip: {skipped}")
    lines.append("Destination roles, channels and emojis would be deleted first.")
    return tuple(lines)


async def run(
    snapshot: GuildSnapshot,
    dest: discord.Guild,
    governor: RateGovernor,
) -> None:
    """Apply a snapshot to the destination guild."""
    log.info("wiping destination roles")
    await roles.wipe(dest, governor)

    log.info("wiping destination channels")
    await channels.wipe(dest, governor)

    await guild.apply_identity(dest, snapshot, governor)

    role_map = await roles.create(dest, snapshot.roles, governor)
    category_map = await categories.create(dest, snapshot.categories, role_map, governor)
    await channels.create(dest, snapshot.channels, role_map, category_map, governor)

    await guild.apply_settings(dest, snapshot, governor)
    await emojis.create(dest, snapshot.emojis, governor)
    log.info("clone complete")
