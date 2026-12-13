"""Emoji wiping and creation.

The reference tool never deleted destination emojis, so a second run hit the
50-emoji cap and silently dropped the rest. Bytes are captured during the
snapshot, which keeps creation independent of the source CDN being reachable.
"""

from __future__ import annotations

import discord

from uniqloner import logging
from uniqloner.rate import RateGovernor
from uniqloner.snapshot import EmojiSnapshot

log = logging.get_logger("clone.emojis")


async def wipe(guild: discord.Guild, governor: RateGovernor) -> int:
    """Delete every emoji in the guild."""
    deleted = 0
    for emoji in list(guild.emojis):
        await governor.run(emoji.delete, label=f"delete emoji {emoji.name!r}")
        deleted += 1
        log.debug("deleted emoji %s", emoji.name)
    return deleted


async def create(
    guild: discord.Guild,
    emojis: tuple[EmojiSnapshot, ...],
    governor: RateGovernor,
) -> int:
    """Clear destination emojis, then recreate the source set from bytes.

    The wipe belongs to this stage rather than the destructive sweep because
    emoji slots are only needed once; doing it here cannot lose emoji data that
    a failed role wipe would otherwise have orphaned.
    """
    await wipe(guild, governor)
    created = 0
    for snapshot in emojis:
        await governor.run(
            guild.create_custom_emoji,
            name=snapshot.name,
            image=snapshot.image,
            label=f"create emoji {snapshot.name!r}",
        )
        created += 1
        log.info("created emoji %s", snapshot.name)
    return created


__all__ = ["create", "wipe"]
