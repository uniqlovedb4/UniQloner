"""Category creation: order, overwrites, and the returned ID map."""

from __future__ import annotations

from typing import Any

from conftest import FakeGuild, FakeRole
from uniqloner.clone import categories
from uniqloner.rate import RateGovernor
from uniqloner.snapshot import CategorySnapshot, OverwriteSnapshot


def cat(
    id: int,
    name: str,
    *,
    overwrites: tuple[OverwriteSnapshot, ...] = (),
) -> CategorySnapshot:
    return CategorySnapshot(id=id, name=name, overwrites=overwrites)


async def test_create_returns_id_map_in_source_order(governor: RateGovernor) -> None:
    guild = FakeGuild()
    source = (cat(10, "First"), cat(20, "Second"), cat(30, "Third"))

    mapping = await categories.create(guild, source, {}, governor)  # type: ignore[arg-type]

    assert list(mapping) == [10, 20, 30]
    assert [category.name for category in mapping.values()] == ["First", "Second", "Third"]
    names = [kwargs["name"] for _, kwargs in guild.recorder.calls]
    assert names == ["First", "Second", "Third"]


async def test_create_attaches_overwrites_at_creation(governor: RateGovernor) -> None:
    guild = FakeGuild()
    role = FakeRole(id=88, name="helper")
    source = (
        cat(
            1,
            "Support",
            overwrites=(OverwriteSnapshot("role", 55, "helper", allow=0x400, deny=0x0),),
        ),
    )

    mapping = await categories.create(guild, source, {55: role}, governor)  # type: ignore[arg-type]

    _, kwargs = guild.recorder.calls[0]
    assert list(kwargs["overwrites"]) == [role]
    assert list(mapping[1].overwrites) == [role]


async def test_create_empty_returns_empty_map(governor: RateGovernor) -> None:
    guild = FakeGuild()
    mapping = await categories.create(guild, (), {}, governor)  # type: ignore[arg-type]
    assert mapping == {}
    assert guild.recorder.calls == []


async def test_create_keeps_category_objects_distinct(governor: RateGovernor) -> None:
    guild = FakeGuild()
    mapping = await categories.create(guild, (cat(1, "A"), cat(2, "A")), {}, governor)  # type: ignore[arg-type]

    assert mapping[1] is not mapping[2]
    assert mapping[1].name == mapping[2].name == "A"
    assert len(guild.categories) == 2


async def test_create_skips_no_categories_silently(
    governor: RateGovernor, log_capture: Any
) -> None:
    guild = FakeGuild()
    capture = log_capture("clone.categories")
    await categories.create(guild, (cat(4, "Only"),), {}, governor)  # type: ignore[arg-type]

    messages = [record.getMessage() for record in capture.records]
    assert messages == ["created category Only"]
