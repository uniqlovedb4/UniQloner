"""Config parsing: snowflakes, token resolution, and the same-guild refusal."""

from __future__ import annotations

import pytest

from uniqloner.config import (
    TOKEN_ENV,
    CloneConfig,
    build_config,
    load_token,
    parse_snowflake,
)
from uniqloner.errors import ValidationError

SOURCE = "123456789012345678"
DEST = "987654321098765432"


@pytest.mark.parametrize(
    "raw",
    [
        SOURCE,
        f"  {SOURCE}  ",
        "10000000000000000",
        "99999999999999999999",
    ],
)
def test_parse_snowflake_accepts_realistic_ids(raw: str) -> None:
    assert parse_snowflake(raw, "--source") == int(raw.strip())


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("", "is empty"),
        ("   ", "is empty"),
        ("abc", "must be a numeric guild ID"),
        ("12.5", "must be a numeric guild ID"),
        ("-123", "must be a numeric guild ID"),
        ("123", "not a plausible Discord snowflake"),
        ("100000000000000000001", "not a plausible Discord snowflake"),
    ],
)
def test_parse_snowflake_rejects_bad_input(raw: str, expected: str) -> None:
    with pytest.raises(ValidationError, match=expected):
        parse_snowflake(raw, "--dest")


def test_parse_snowflake_names_the_field() -> None:
    with pytest.raises(ValidationError, match="--dest"):
        parse_snowflake("abc", "--dest")


def test_load_token_prefers_cli_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(TOKEN_ENV, "from-env")
    assert load_token(" from-flag ") == "from-flag"


def test_load_token_falls_back_to_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(TOKEN_ENV, " from-env ")
    assert load_token(None) == "from-env"


def test_load_token_falls_back_to_prompt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(TOKEN_ENV, raising=False)
    monkeypatch.setattr("uniqloner.config.getpass.getpass", lambda _: " typed ")
    assert load_token(None) == "typed"


def test_load_token_rejects_empty_prompt(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(TOKEN_ENV, raising=False)
    monkeypatch.setattr("uniqloner.config.getpass.getpass", lambda _: "   ")
    with pytest.raises(ValidationError, match=TOKEN_ENV):
        load_token(None)


def test_load_token_blank_env_still_prompts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(TOKEN_ENV, "   ")
    monkeypatch.setattr("uniqloner.config.getpass.getpass", lambda _: "picked")
    assert load_token(None) == "picked"


def test_build_config_returns_validated_dataclass() -> None:
    config = build_config(
        token="t",
        source=SOURCE,
        dest=DEST,
        confirmed=True,
        dry_run=False,
    )

    assert isinstance(config, CloneConfig)
    assert config.token == "t"
    assert config.source_id == int(SOURCE)
    assert config.dest_id == int(DEST)
    assert config.confirmed is True
    assert config.dry_run is False


def test_build_config_refuses_same_guild() -> None:
    with pytest.raises(ValidationError, match="same guild"):
        build_config(
            token="t",
            source=SOURCE,
            dest=SOURCE,
            confirmed=True,
            dry_run=False,
        )


def test_build_config_propagates_dest_error() -> None:
    with pytest.raises(ValidationError, match="--dest"):
        build_config(
            token="t",
            source=SOURCE,
            dest="nope",
            confirmed=False,
            dry_run=True,
        )


def test_build_config_flags_are_keyword_only() -> None:
    with pytest.raises(TypeError):
        build_config("t", SOURCE, DEST, True, False)  # type: ignore[misc]
