"""Input parsing and token discovery.

All validation happens here, before a connection is opened. The reference tool
cast IDs inside ``on_ready``; a typo raised there and left the client connected
forever. Nothing below touches the network.
"""

from __future__ import annotations

import getpass
import os
from dataclasses import dataclass

from uniqloner.errors import ValidationError

TOKEN_ENV = "DISCORD_TOKEN"

# Discord snowflakes are 64-bit integers. Real IDs have been 17-19 digits since
# 2015; 10**16 and 10**20 bracket every value the API can currently mint.
_SNOWFLAKE_MIN = 10**16
_SNOWFLAKE_MAX = 10**20


@dataclass(frozen=True, slots=True)
class CloneConfig:
    """Everything the pipeline needs, fully validated."""

    token: str
    source_id: int
    dest_id: int
    confirmed: bool
    dry_run: bool


def parse_snowflake(raw: str, field: str) -> int:
    """Parse one guild ID or raise with the field name in the message."""
    text = raw.strip()
    if not text:
        raise ValidationError(f"{field} is empty")
    if not text.isdigit():
        raise ValidationError(f"{field} must be a numeric guild ID, got {raw!r}")
    value = int(text)
    if not _SNOWFLAKE_MIN <= value <= _SNOWFLAKE_MAX:
        raise ValidationError(f"{field} is not a plausible Discord snowflake: {raw!r}")
    return value


def load_token(cli_token: str | None) -> str:
    """Resolve the user token: environment, then flag, then a hidden prompt.

    ``getpass`` is the last resort and exists only for interactive use; CI is
    expected to export ``DISCORD_TOKEN``.
    """
    token = cli_token or os.environ.get(TOKEN_ENV) or ""
    token = token.strip()
    if not token:
        token = getpass.getpass("Discord token (input hidden): ").strip()
    if not token:
        raise ValidationError(f"no token supplied; set {TOKEN_ENV} or pass --token")
    return token


def build_config(
    *,
    token: str,
    source: str,
    dest: str,
    confirmed: bool,
    dry_run: bool,
) -> CloneConfig:
    """Validate the pair of IDs and assemble the config."""
    source_id = parse_snowflake(source, "--source")
    dest_id = parse_snowflake(dest, "--dest")
    if source_id == dest_id:
        raise ValidationError("source and destination are the same guild; refusing to wipe it")
    return CloneConfig(
        token=token,
        source_id=source_id,
        dest_id=dest_id,
        confirmed=confirmed,
        dry_run=dry_run,
    )
