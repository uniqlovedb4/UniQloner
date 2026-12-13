"""Category wiping and creation.

Categories are created in snapshot order with their overwrites already attached.
The reference tool created the channel first and moved it afterwards, which
resets its position and occasionally left it at the guild root.
"""

from __future__ import annotations

import discord

from uniqloner import logging
from uniqloner.clone.roles import RoleMap, permission_overwrites
from uniqloner.rate import RateGovernor
from uniqloner.snapshot import CategorySnapshot

log = logging.get_logger("clone.categories")

CategoryMap = dict[int, discord.CategoryChannel]


async def create(
    guild: discord.Guild,
    categories: tuple[CategorySnapshot, ...],
    role_map: RoleMap,
    governor: RateGovernor,
) -> CategoryMap:
    """Recreate categories in order and return source-to-destination IDs."""
    category_map: CategoryMap = {}
    for snapshot in categories:
        overwrites = permission_overwrites(snapshot.overwrites, role_map)
        created = await governor.run(
            guild.create_category,
            name=snapshot.name,
            overwrites=overwrites,
            label=f"create category {snapshot.name!r}",
        )
        category_map[snapshot.id] = created
        log.info("created category %s", created.name)
    return category_map


__all__ = ["CategoryMap", "create"]
