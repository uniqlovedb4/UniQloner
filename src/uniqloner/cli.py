"""Command line entry point.

The reference tool read the token with a visible ``input()``, called
``client.run(token, bot=False)`` (``bot`` is not a parameter), and cast guild IDs
inside ``on_ready`` where a bad value left the process connected forever. Here
every input is validated before login, and the client is driven explicitly with
``login`` / ``wait_until_ready`` / ``close``.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Sequence

import discord

from uniqloner import logging
from uniqloner.clone import describe, run
from uniqloner.config import TOKEN_ENV, CloneConfig, build_config, load_token
from uniqloner.errors import PermissionError, UniQlonerError, ValidationError
from uniqloner.rate import RateGovernor
from uniqloner.snapshot import GuildSnapshot, take

VERSION = "1.0.0"
BANNER = f"UniQloner {VERSION} - remaster by UniQ - reference: SakshL"

log = logging.get_logger("cli")


def build_parser() -> argparse.ArgumentParser:
    """Construct the full command tree."""
    parser = argparse.ArgumentParser(
        prog="uniqloner",
        description="Clone a Discord guild's structure into another guild.",
    )
    parser.add_argument("--version", action="version", version=BANNER)
    parser.add_argument("--verbose", action="store_true", help="show debug logging")
    subparsers = parser.add_subparsers(dest="command", required=True)

    clone = subparsers.add_parser("clone", help="wipe the destination and rebuild it")
    _common(clone)
    clone.add_argument("--yes", action="store_true", help="skip the confirmation prompt")
    clone.add_argument(
        "--dry-run",
        action="store_true",
        help="print what would be cloned and exit without changing anything",
    )

    validate = subparsers.add_parser(
        "validate",
        help="check the token and both guilds without changing anything",
    )
    _common(validate)
    return parser


def _common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--source", required=True, help="guild ID to copy from")
    parser.add_argument("--dest", required=True, help="guild ID to overwrite")
    parser.add_argument(
        "--token",
        default=None,
        help=f"user token; falls back to ${TOKEN_ENV}, then a hidden prompt",
    )


# --- command execution -------------------------------------------------------


def _emit(line: str) -> None:
    """One line to stdout; kept out of ``print`` so lint rules stay strict."""
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


async def _fetch(client: discord.Client, guild_id: int, label: str) -> discord.Guild:
    """Fetch one guild, translating a miss into a typed validation error."""
    guild = await client.fetch_guild(guild_id)
    if guild is None:
        raise ValidationError(f"{label} guild {guild_id} is not visible to this account")
    return guild


async def _run_command(args: argparse.Namespace, config: CloneConfig) -> int:
    """Log in once and dispatch the subcommand."""
    client = discord.Client()
    try:
        try:
            await client.login(config.token)
        except discord.LoginFailure as exc:
            raise ValidationError("Discord rejected the token") from exc
        await client.wait_until_ready()

        source = await _fetch(client, config.source_id, "source")
        dest = await _fetch(client, config.dest_id, "destination")

        if args.command == "validate":
            _emit("token: ok")
            _emit(f"source: {source.name} ({source.id})")
            _emit(f"destination: {dest.name} ({dest.id})")
            _emit("validation passed; nothing was changed")
            return 0

        snapshot: GuildSnapshot = await take(source)

        if config.dry_run:
            for line in describe(snapshot):
                _emit(line)
            _emit("dry run: nothing was changed")
            return 0

        if not config.confirmed:
            prompt = f"Wipe and rebuild {dest.name!r} from {source.name!r}? [y/N] "
            answer = await asyncio.to_thread(input, prompt)
            if answer.strip().lower() not in {"y", "yes"}:
                _emit("aborted")
                return 1

        await run(snapshot, dest, RateGovernor())
        _emit(f"cloned {source.name} into {dest.name}")
        return 0
    finally:
        await client.close()


def main(argv: Sequence[str] | None = None) -> int:
    """Parse arguments, run the command and return a process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    logging.configure(verbose=bool(args.verbose))
    _emit(BANNER)
    try:
        token = load_token(args.token)
        config = build_config(
            token=token,
            source=args.source,
            dest=args.dest,
            confirmed=bool(getattr(args, "yes", False)),
            dry_run=bool(getattr(args, "dry_run", False)),
        )
        return asyncio.run(_run_command(args, config))
    except ValidationError as exc:
        log.error("%s", exc)
        return 2
    except PermissionError as exc:
        log.error("%s", exc)
        return 3
    except UniQlonerError as exc:
        log.error("%s", exc)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
