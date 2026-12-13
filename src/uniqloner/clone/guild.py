"""Guild-level identity: name, icon, banner and the settings that only take
effect once channels exist.

The reference tool set the server name and nothing else, and its icon path
crashed on guilds without one. Settings bound to channels (AFK, system) cannot
be applied while the wipe is running, so they are applied in a second edit after
channel creation.
"""

from __future__ import annotations

import discord

from uniqloner import logging
from uniqloner.rate import RateGovernor
from uniqloner.snapshot import GuildSnapshot

log = logging.get_logger("clone.guild")


async def apply_identity(
    guild: discord.Guild,
    snapshot: GuildSnapshot,
    governor: RateGovernor,
) -> None:
    """Set name, icon and banner. ``None`` assets are simply omitted."""
    kwargs: dict[str, object] = {"name": snapshot.name}
    if snapshot.icon is not None:
        kwargs["icon"] = snapshot.icon
    if snapshot.banner is not None:
        kwargs["banner"] = snapshot.banner
    await governor.run(guild.edit, label="edit guild identity", **kwargs)
    log.info("renamed guild to %s", snapshot.name)


async def apply_settings(
    guild: discord.Guild,
    snapshot: GuildSnapshot,
    governor: RateGovernor,
) -> None:
    """Apply settings that need destination channel objects to exist."""
    afk = _channel_named(guild, snapshot.afk_channel_name)
    system = _channel_named(guild, snapshot.system_channel_name)
    await governor.run(
        guild.edit,
        verification_level=discord.VerificationLevel(snapshot.verification_level),
        explicit_content_filter=discord.ContentFilter(snapshot.explicit_content_filter),
        default_notifications=discord.NotificationLevel(snapshot.default_notifications),
        afk_timeout=snapshot.afk_timeout,
        afk_channel=afk,
        system_channel=system,
        label="edit guild settings",
    )
    log.info("applied guild settings")


def _channel_named(guild: discord.Guild, name: str | None) -> discord.abc.GuildChannel | None:
    """Find one destination channel by name; ``None`` means leave the field alone."""
    if name is None:
        return None
    allowed = (discord.ChannelType.text, discord.ChannelType.voice)
    for channel in guild.channels:
        if channel.name == name and channel.type in allowed:
            return channel
    return None


__all__ = ["apply_identity", "apply_settings"]
