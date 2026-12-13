# UniQloner

Clone a Discord guild's structure into another guild: roles, categories, channels,
channel permissions, emojis, name, icon, banner and server settings.

Remastered from [`SakshL/Discord-Server-Cloner`](https://github.com/SakshL/Discord-Server-Cloner)
by **UniQ**.

## Credits

- **Remaster by UniQ** — rewritten structure, bug fixes, tests, and a working CLI.
- **Original project:** `SakshL/Discord-Server-Cloner` by SakshL (NotSaksh).
- Built on [`discord.py-self`](https://github.com/dolfies/discord.py-self).

## Features

- **Channels** — text, announcement and voice channels, created inside their
  original categories with topics, slowmode, NSFW flags, bitrate and user limit
  intact.
- **Channel permissions** — role overwrites are remapped from source roles to the
  destination roles created in the same run; member overwrites are skipped
  because members are not cloned.
- **Roles** — name, colour, hoist, mentionable and permissions, created in the
  original hierarchy order.
- **Server name** — copied to the destination.
- **Server icon/banner** — both copied, and a missing icon or banner on the source
  is simply skipped instead of crashing the run.
- **Emojis** — copied from the source guild, with the destination's existing
  emojis cleared first so the slot limit does not silently truncate the set.
- **Server settings** — verification level, explicit content filter, default
  notification level, AFK timeout, AFK channel and system channel.

**Deliberately out of scope:** messages are not cloned, members are not scraped or
copied, and nothing is forwarded or mirrored. This tool copies guild structure
only.

## Install

Requires Python 3.11 or newer.

```bash
git clone https://github.com/<your-username>/UniQloner.git
cd UniQloner
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate
pip install -e .
```

The token is read from `DISCORD_TOKEN`, or from `--token`, or from a hidden prompt
when neither is set. A user token is required: this is a self-bot tool and a bot
token cannot read the guilds it needs to copy.

```bash
export DISCORD_TOKEN="..."          # PowerShell: $env:DISCORD_TOKEN = "..."
uniqloner validate --source 123 --dest 456
uniqloner clone --source 123 --dest 456 --dry-run
uniqloner clone --source 123 --dest 456
```

`python -m uniqloner` works the same way as the `uniqloner` entry point.

- `validate` logs in, checks that both guilds are visible, prints their names and
  exits without changing anything.
- `clone --dry-run` takes the source snapshot and prints the plan: role, category,
  channel and emoji counts, name, icon and banner status. Nothing is written.
- `clone` wipes the destination's roles, channels and emojis, then rebuilds them.
  It asks for confirmation unless `--yes` is passed.

Exit codes: `0` success, `1` runtime or clone failure, `2` invalid input or a
rejected token, `3` missing permissions, `130` interrupted.

## Safety

**This is destructive.** `clone` deletes every role, category, channel and emoji in
the destination guild before creating the source structure in their place.
Messages posted in the destination are destroyed with the channels that held them,
and the deletion cannot be undone.

Before running a real clone:

1. Run `uniqloner validate --source <id> --dest <id>` and confirm both guild names
   are the ones you expect.
2. Run `uniqloner clone --source <id> --dest <id> --dry-run` and read the plan.
3. Make sure the destination guild is the one you actually mean to wipe. The tool
   cannot tell a test server from a production community.

The account running the clone must have **Administrator** in the destination, and
its highest role must sit above every role it needs to delete. Discord refuses to
delete roles above the caller, and those roles are skipped with a warning rather
than silently ignored.

Discord rate limits are handled by a governor with retry and jitter. If a request
still fails after three attempts, the run stops and reports the failing operation
instead of continuing with a half-built guild.

## License

MIT — see [LICENSE](LICENSE).

Copyright (c) 2026 UniQ.

Based on `SakshL/Discord-Server-Cloner` by SakshL (NotSaksh), also MIT licensed.
