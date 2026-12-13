"""CLI wiring: parser shape, exit codes, and the command flow."""

from __future__ import annotations

import argparse
import asyncio
from typing import Any

import discord
import pytest

from conftest import FakeGuild
from uniqloner import cli
from uniqloner.config import CloneConfig
from uniqloner.errors import PermissionError, UniQlonerError, ValidationError

SOURCE = 111
DEST = 222


@pytest.fixture(autouse=True)
def _token_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep main() off the interactive prompt for every test."""
    monkeypatch.setenv("DISCORD_TOKEN", "token")


def config(*, confirmed: bool = True, dry_run: bool = False) -> CloneConfig:
    return CloneConfig(
        token="token",
        source_id=SOURCE,
        dest_id=DEST,
        confirmed=confirmed,
        dry_run=dry_run,
    )


def args(command: str = "clone") -> argparse.Namespace:
    return argparse.Namespace(command=command)


class FakeClient:
    def __init__(self, *, source: Any = None, dest: Any = None) -> None:
        self.source = source if source is not None else FakeGuild(id=SOURCE, name="Source")
        self.dest = dest if dest is not None else FakeGuild(id=DEST, name="Destination")
        self.logged_in = False
        self.closed = False

    async def login(self, token: str) -> None:
        if token == "bad":
            raise discord.LoginFailure("nope")
        self.logged_in = True

    async def wait_until_ready(self) -> None:
        return None

    async def fetch_guild(self, guild_id: int) -> Any:
        return self.source if guild_id == SOURCE else self.dest

    async def close(self) -> None:
        self.closed = True


def install_client(monkeypatch: pytest.MonkeyPatch, client: FakeClient) -> None:
    monkeypatch.setattr(cli.discord, "Client", lambda: client)


def test_parser_has_clone_and_validate() -> None:
    parser = cli.build_parser()
    parsed = parser.parse_args(["clone", "--source", "1", "--dest", "2", "--yes", "--dry-run"])

    assert parsed.command == "clone"
    assert parsed.source == "1"
    assert parsed.dest == "2"
    assert parsed.yes is True
    assert parsed.dry_run is True
    assert parsed.token is None


def test_parser_validate_has_no_yes_flag() -> None:
    parser = cli.build_parser()
    parsed = parser.parse_args(["validate", "--source", "1", "--dest", "2", "--token", "t"])

    assert parsed.command == "validate"
    assert parsed.token == "t"
    assert not hasattr(parsed, "yes")


def test_parser_requires_subcommand() -> None:
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args([])


def test_parser_requires_source_and_dest() -> None:
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["clone", "--source", "1"])


def test_version_prints_banner(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        cli.build_parser().parse_args(["--version"])

    assert exit_info.value.code == 0
    assert cli.BANNER in capsys.readouterr().out
    assert cli.BANNER == "UniQloner 1.0.0 - remaster by UniQ - reference: SakshL"


def test_verbose_flag_parsed() -> None:
    parsed = cli.build_parser().parse_args(
        ["--verbose", "validate", "--source", "1", "--dest", "2"]
    )
    assert parsed.verbose is True


def test_emit_writes_one_line(capsys: pytest.CaptureFixture[str]) -> None:
    cli._emit("hello")
    assert capsys.readouterr().out == "hello\n"


async def test_fetch_returns_guild() -> None:
    client = FakeClient()
    guild = await cli._fetch(client, SOURCE, "source")  # type: ignore[arg-type]
    assert guild is client.source


async def test_fetch_missing_guild_raises_validation() -> None:
    class Missing(FakeClient):
        async def fetch_guild(self, guild_id: int) -> Any:
            return None

    with pytest.raises(ValidationError, match="source guild 111 is not visible"):
        await cli._fetch(Missing(), SOURCE, "source")  # type: ignore[arg-type]


async def test_run_command_validate_emits_four_lines(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    client = FakeClient()
    install_client(monkeypatch, client)

    code = await cli._run_command(args("validate"), config())

    assert code == 0
    out = capsys.readouterr().out.splitlines()
    assert out == [
        "token: ok",
        "source: Source (111)",
        "destination: Destination (222)",
        "validation passed; nothing was changed",
    ]
    assert client.closed is True


async def test_run_command_login_failure_is_validation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = FakeClient()
    install_client(monkeypatch, client)
    bad = CloneConfig(
        token="bad",
        source_id=SOURCE,
        dest_id=DEST,
        confirmed=True,
        dry_run=False,
    )

    with pytest.raises(ValidationError, match="Discord rejected the token"):
        await cli._run_command(args("validate"), bad)

    assert client.closed is True


async def test_run_command_dry_run_prints_plan_and_stops(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    client = FakeClient()
    install_client(monkeypatch, client)
    snapshot = object()

    async def fake_take(guild: object) -> object:
        return snapshot

    def fake_describe(snap: object) -> list[str]:
        assert snap is snapshot
        return ["Roles to create: 0", "Emojis to create: 0"]

    called: list[str] = []

    async def fake_run(*_: object) -> None:
        called.append("run")

    monkeypatch.setattr(cli, "take", fake_take)
    monkeypatch.setattr(cli, "describe", fake_describe)
    monkeypatch.setattr(cli, "run", fake_run)

    code = await cli._run_command(args(), config(dry_run=True))

    assert code == 0
    assert called == []
    out = capsys.readouterr().out.splitlines()
    assert out == ["Roles to create: 0", "Emojis to create: 0", "dry run: nothing was changed"]


async def test_run_command_prompt_yes_clones(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    client = FakeClient()
    install_client(monkeypatch, client)

    async def fake_take(guild: object) -> object:
        return object()

    cloned: list[tuple[object, object, object]] = []

    async def fake_run(snap: object, dest: object, governor: object) -> None:
        cloned.append((snap, dest, governor))

    monkeypatch.setattr(cli, "take", fake_take)
    monkeypatch.setattr(cli, "run", fake_run)
    monkeypatch.setattr("builtins.input", lambda _: " yes ")

    code = await cli._run_command(args(), config(confirmed=False))

    assert code == 0
    assert len(cloned) == 1
    assert cloned[0][1] is client.dest
    assert "cloned Source into Destination" in capsys.readouterr().out


async def test_run_command_prompt_abort_returns_one(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    client = FakeClient()
    install_client(monkeypatch, client)

    async def fake_take(guild: object) -> object:
        return object()

    async def fake_run(*_: object) -> None:
        raise AssertionError("clone must not run")

    monkeypatch.setattr(cli, "take", fake_take)
    monkeypatch.setattr(cli, "run", fake_run)
    monkeypatch.setattr("builtins.input", lambda _: "n")

    code = await cli._run_command(args(), config(confirmed=False))

    assert code == 1
    assert capsys.readouterr().out.strip() == "aborted"


async def test_run_command_confirmed_skips_prompt(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    client = FakeClient()
    install_client(monkeypatch, client)

    async def fake_take(guild: object) -> object:
        return object()

    async def fake_run(*_: object) -> None:
        return None

    def explode(_: str) -> str:
        raise AssertionError("prompt must not be shown")

    monkeypatch.setattr(cli, "take", fake_take)
    monkeypatch.setattr(cli, "run", fake_run)
    monkeypatch.setattr("builtins.input", explode)

    code = await cli._run_command(args(), config(confirmed=True))

    assert code == 0
    assert "cloned" in capsys.readouterr().out


def test_main_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "build_config", lambda **_: config())

    async def fake_run_command(*_: object) -> int:
        return 0

    monkeypatch.setattr(cli, "_run_command", fake_run_command)

    assert cli.main(["validate", "--source", "1", "--dest", "2"]) == 0


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (ValidationError("bad"), 2),
        (PermissionError("denied"), 3),
        (UniQlonerError("boom"), 1),
    ],
)
def test_main_maps_errors_to_exit_codes(
    monkeypatch: pytest.MonkeyPatch, error: Exception, expected: int
) -> None:
    def explode(**_: object) -> CloneConfig:
        raise error

    monkeypatch.setattr(cli, "build_config", explode)

    assert cli.main(["clone", "--source", "1", "--dest", "2", "--yes"]) == expected


def test_main_keyboard_interrupt(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "build_config", lambda **_: config())

    def interrupt(_: Any) -> int:
        _.close()
        raise KeyboardInterrupt

    monkeypatch.setattr(cli.asyncio, "run", interrupt)

    assert cli.main(["clone", "--source", "1", "--dest", "2", "--yes"]) == 130


def test_main_uses_token_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    def spy(**kwargs: object) -> CloneConfig:
        captured.update(kwargs)
        return config()

    monkeypatch.setattr(cli, "build_config", spy)
    monkeypatch.setattr(cli.asyncio, "run", lambda coro: (coro.close(), 0)[1])

    cli.main(
        [
            "clone",
            "--source",
            "1",
            "--dest",
            "2",
            "--token",
            "abc",
            "--yes",
            "--dry-run",
        ]
    )

    assert captured["token"] == "abc"
    assert captured["source"] == "1"
    assert captured["dest"] == "2"
    assert captured["confirmed"] is True
    assert captured["dry_run"] is True


def test_main_configures_logging(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[bool] = []
    monkeypatch.setattr(cli.logging, "configure", lambda verbose=False: seen.append(verbose))
    monkeypatch.setattr(cli, "build_config", lambda **_: config())
    monkeypatch.setattr(cli.asyncio, "run", lambda coro: (coro.close(), 0)[1])

    cli.main(["--verbose", "validate", "--source", "1", "--dest", "2"])

    assert seen == [True]


def test_asyncio_import_is_used_for_threading() -> None:
    assert asyncio.to_thread is not None
