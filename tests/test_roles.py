"""Role wipe, create and overwrite translation."""

from __future__ import annotations

from typing import Any

from conftest import FakeGuild, FakeRole
from uniqloner.clone import roles
from uniqloner.rate import RateGovernor
from uniqloner.snapshot import OverwriteSnapshot, RoleSnapshot


def snap(
    id: int,
    name: str,
    *,
    permissions: int = 0,
    colour: int = 0,
    hoist: bool = False,
    mentionable: bool = False,
) -> RoleSnapshot:
    return RoleSnapshot(
        id=id,
        name=name,
        permissions=permissions,
        colour=colour,
        hoist=hoist,
        mentionable=mentionable,
    )


async def test_wipe_deletes_non_default_roles_highest_first(governor: RateGovernor) -> None:
    default = FakeRole(id=10, name="@everyone", guild_id=10)
    low = FakeRole(id=11, name="low", position=1)
    high = FakeRole(id=12, name="high", position=9)
    guild = FakeGuild(id=10, roles=[default, low, high])

    deleted = await roles.wipe(guild, governor)  # type: ignore[arg-type]

    assert deleted == 2
    assert high.deleted and low.deleted
    assert not default.deleted


async def test_wipe_skips_managed_roles(governor: RateGovernor) -> None:
    default = FakeRole(id=1, name="@everyone")
    bot = FakeRole(id=2, name="bot", position=5, managed=True)
    plain = FakeRole(id=3, name="plain", position=2)
    guild = FakeGuild(id=1, roles=[default, bot, plain])

    deleted = await roles.wipe(guild, governor)  # type: ignore[arg-type]

    assert deleted == 1
    assert not bot.deleted
    assert plain.deleted


async def test_create_returns_id_map(governor: RateGovernor) -> None:
    guild = FakeGuild()
    source = (snap(100, "alpha", permissions=8), snap(200, "beta", colour=0xFF0000))

    mapping = await roles.create(guild, source, governor)  # type: ignore[arg-type]

    assert list(mapping) == [100, 200]
    assert mapping[100].name == "alpha"
    assert mapping[100].permissions.value == 8
    assert mapping[200].colour.value == 0xFF0000
    assert guild.recorder.names() == ["create_role", "create_role"]


async def test_create_preserves_order_and_flags(governor: RateGovernor) -> None:
    guild = FakeGuild()
    source = (
        snap(1, "first", hoist=True, mentionable=True),
        snap(2, "second"),
        snap(3, "third"),
    )

    await roles.create(guild, source, governor)  # type: ignore[arg-type]

    names = [kwargs["name"] for _, kwargs in guild.recorder.calls]
    assert names == ["first", "second", "third"]
    first = guild.recorder.calls[0][1]
    assert first["hoist"] is True
    assert first["mentionable"] is True


async def test_overwrites_remap_by_source_id(governor: RateGovernor) -> None:
    guild = FakeGuild()
    mapping = await roles.create(guild, (snap(100, "mod", permissions=1),), governor)  # type: ignore[arg-type]
    target = mapping[100]

    resolved = roles.permission_overwrites(
        (OverwriteSnapshot("role", 100, "mod", allow=0x400, deny=0x0),),
        mapping,
    )

    assert list(resolved) == [target]
    allow, deny = resolved[target].pair()
    assert allow.value == 0x400
    assert deny.value == 0


async def test_overwrites_skip_members_and_warn_unresolved(
    governor: RateGovernor, log_capture: Any
) -> None:
    guild = FakeGuild()
    mapping = await roles.create(guild, (snap(1, "known"),), governor)  # type: ignore[arg-type]
    capture = log_capture("clone.roles")

    resolved = roles.permission_overwrites(
        (
            OverwriteSnapshot("member", 55, "someone", allow=1, deny=0),
            OverwriteSnapshot("role", 999, "ghost", allow=2, deny=4),
        ),
        mapping,
    )

    assert resolved == {}
    messages = [record.getMessage() for record in capture.records]
    assert any("member overwrite(s) skipped" in message for message in messages)
    assert any("could not be resolved" in message for message in messages)


async def test_overwrites_empty_input(governor: RateGovernor) -> None:
    guild = FakeGuild()
    mapping = await roles.create(guild, (snap(1, "known"),), governor)  # type: ignore[arg-type]
    assert roles.permission_overwrites((), mapping) == {}
