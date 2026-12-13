"""Role wiping, creation and overwrite remapping.

Two rules the reference tool broke and this module enforces:

* roles are created in ascending source position, because Discord inserts every
  new role below the caller's highest role and each later ``create_role`` lands
  underneath the previous one;
* overwrites resolve through a ``source role ID -> destination Role`` map built
  while creating, never by name.
"""

from __future__ import annotations

import discord

from uniqloner import logging
from uniqloner.errors import PermissionError
from uniqloner.rate import RateGovernor
from uniqloner.snapshot import OverwriteSnapshot, RoleSnapshot

log = logging.get_logger("clone.roles")

RoleMap = dict[int, discord.Role]


async def wipe(guild: discord.Guild, governor: RateGovernor) -> int:
    """Delete every non-default role, highest first.

    Highest first matters: a bot cannot delete a role above its own, but
    deleting from the top clears the hierarchy in one pass and leaves the
    failure pointing at the role that actually blocked it.
    """
    doomed = sorted(
        (role for role in guild.roles if not role.is_default()),
        key=lambda role: role.position,
        reverse=True,
    )
    deleted = 0
    for role in doomed:
        if role.managed:
            # Integration and booster roles cannot be deleted; Discord answers
            # 400. Skipping is the only correct outcome and not an error.
            log.debug("keeping managed role %s", role.name)
            continue
        await governor.run(role.delete, label=f"delete role {role.name!r}")
        deleted += 1
        log.debug("deleted role %s", role.name)
    return deleted


async def create(
    guild: discord.Guild,
    roles: tuple[RoleSnapshot, ...],
    governor: RateGovernor,
) -> RoleMap:
    """Recreate every source role and return the ID translation map."""
    role_map: RoleMap = {}
    for snapshot in roles:
        created = await governor.run(
            guild.create_role,
            name=snapshot.name,
            permissions=discord.Permissions(snapshot.permissions),
            colour=discord.Colour(snapshot.colour),
            hoist=snapshot.hoist,
            mentionable=snapshot.mentionable,
            label=f"create role {snapshot.name!r}",
        )
        role_map[snapshot.id] = created
        log.info("created role %s", created.name)
    return role_map


def permission_overwrites(
    overwrites: tuple[OverwriteSnapshot, ...],
    role_map: RoleMap,
) -> dict[discord.Role, discord.PermissionOverwrite]:
    """Translate snapshot overwrites into objects the destination understands.

    Member overwrites are counted and dropped: members are not cloned, and
    mapping a member's permissions onto a same-named role is the privilege bug
    inherited from the reference tool. Unresolved role IDs are dropped loudly.
    """
    resolved: dict[discord.Role, discord.PermissionOverwrite] = {}
    skipped_members = 0
    unresolved_roles = 0
    for overwrite in overwrites:
        if overwrite.target_kind == "member":
            skipped_members += 1
            continue
        role = role_map.get(overwrite.target_id)
        if role is None:
            unresolved_roles += 1
            log.warning(
                "overwrite for role %r has no destination role; skipping",
                overwrite.target_name,
            )
            continue
        resolved[role] = discord.PermissionOverwrite.from_pair(
            discord.Permissions(overwrite.allow),
            discord.Permissions(overwrite.deny),
        )
    if skipped_members:
        log.info(
            "%d member overwrite(s) skipped: members are not cloned",
            skipped_members,
        )
    if unresolved_roles:
        log.warning("%d role overwrite(s) could not be resolved", unresolved_roles)
    return resolved


__all__ = ["PermissionError", "RoleMap", "create", "permission_overwrites", "wipe"]
