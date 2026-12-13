# UniQloner — Remaster Audit

Reference: `SakshL/Discord-Server-Cloner` (`main.py`, `serverclone.py`,
`requierments.txt`, `README.md`). Every item below was checked against the
cloned source on disk. Line numbers refer to the reference files.

Scope rule honoured: the feature set is SakshL's. Nothing was added that the
original did not promise, and `source/` was never modified.

---

## Section A — Junk inventory

| # | Item | Where | Verdict |
|---|------|-------|---------|
| A1 | Dependency file is misspelled `requierments.txt` | repo root | Confirmed. Replaced by `pyproject.toml` with real metadata and pinned ranges. |
| A2 | `asyncio` listed as a dependency | `requierments.txt:3` | Confirmed. It is stdlib; a pip entry is noise. Removed. |
| A3 | No version pins on any dependency | `requierments.txt` | Confirmed. All four entries float. Replaced with bounded ranges. |
| A4 | `discord.py` pinned to upstream, not `discord.py-self` | `requierments.txt:2` | Confirmed. Upstream `discord.py` rejects user tokens; the reference tool cannot work with its own dependency list. Switched to `discord.py-self`. |
| A5 | `psutil` imported, installed, never used | `main.py:4` | Confirmed. Removed. |
| A6 | `time`, `sys` imported, never used | `main.py:5-6` | Confirmed. Removed. |
| A7 | `colorama` imported twice (`import colorama` plus names) and `init()` never called | `main.py:9-10` | Confirmed. Removed entirely; the remaster writes plain lines that every terminal renders. |
| A8 | `Fore`/`Style` used for every print | `main.py`, `serverclone.py` | Confirmed. Colour codes leak into redirected logs and CI. Removed; `logging` carries levels instead. |
| A9 | Two large ASCII banners | `main.py:21-31`, `56-66` | Confirmed. ~1.6 KB of box drawing with the author handle, no operational value. Replaced by one line of version + credit. |
| A10 | `platform` + `os.system("cls"/"clear")` clears the terminal | `main.py:15-20` | Confirmed. Destroys scrollback, non-portable, and on non-Windows the ANSI clear runs after `clear` (double clear). Removed. |
| A11 | `system("title "+mytitle)` | `main.py:2-3` | Confirmed. Windows-only shell call at import time, hardcodes "Lua Cloner - Developed by NotSaksh#6969" while the repo is named `Discord-Server-Cloner`. Removed. |
| A12 | Dead `extrem_map = {}` | `main.py:45` | Confirmed. Never read or written again. Removed. |
| A13 | Redundant aliases `token = token`, `input_guild_id = guild_s`, `output_guild_id = guild` | `main.py:35-37` | Confirmed. Three no-op assignments with comments restating the name. Removed. |
| A14 | `Clone` is a class of `@staticmethod`s with no state | `serverclone.py:19` | Confirmed. No instance is ever constructed. Replaced by plain async functions grouped per concern. |
| A15 | No `if __name__ == "__main__"` guard | `main.py:71` | Confirmed. Importing the module runs `client.run`. Moved into `cli.main`. |
| A16 | No package, no entry point, no py.typed, no tests, no type hints | whole repo | Confirmed. Rebuilt as `src/uniqloner` with an entry point and type checks. |
| A17 | README badges and "Technologies" list a React/Redux/Firebase app that does not exist in the repository | `README.md:1-23` | Confirmed. Copied from an unrelated project. Removed. |
| A18 | README installation instructs `pip install -r requierments.txt` | `README.md:60` | Confirmed. Points at the misspelled file. Rewritten for the package. |
| A19 | Unused `Clone.emojis_delete` | `serverclone.py:170-179` | Confirmed dead — and the destination's emojis are consequently never cleared (see B19). |
| A20 | `print_warning` uses `Fore.RED`, identical to `print_error` | `serverclone.py:11-12` | Confirmed. Warning and failure are visually indistinguishable. Replaced by log levels. |
| A21 | Error text prints `Error While Deleting Category` on a *create* failure | `serverclone.py:83` | Confirmed wrong message. Fixed. |
| A22 | Missing space in `Error While Deleting Emoji{emoji.name}` | `serverclone.py:177` | Confirmed cosmetic defect. Fixed in the rewrite. |
| A23 | `.github/workflows/codeql-analysis.yml` for a two-file script | repo root | Confirmed. Removed in the remaster; no dead CI. |

Nothing in Section A was kept.

---

## Section B — Bug inventory

### Authentication and startup

**B1. Token is read with `input()` and echoed to the terminal** — `main.py:32`.
Confirmed. The token is visible on screen, in terminal scrollback, and in any
recording. Fixed: `DISCORD_TOKEN`, then `--token`, then `getpass` only when
neither is present.

**B2. `client.run(token, bot=False)` passes a keyword the installed library does
not accept** — `main.py:71`. Confirmed against `discord.py-self` 2.1.0:
`Client.run(self, token, *, reconnect, log_handler, ...)` has no `bot`
parameter, so the call raises `TypeError` instead of running. Fixed: explicit
`login()` / `wait_until_ready()` / `close()`.

**B3. Guild IDs are cast inside `on_ready` with no validation** — `main.py:48-49`.
Confirmed. A typo raises `ValueError` inside the event handler; the client stays
connected and hangs forever because `on_ready` never reaches `close()`.
Fixed: IDs parsed and range-checked before connecting (`ValidationError`).

**B4. `get_guild` results are used without a `None` check** — `main.py:48-50`.
Confirmed. A guild the account is not in yields `None`, then an `AttributeError`
inside `Clone.guild_edit`. Fixed: both guilds resolved and explicitly validated.

**B5. No source/destination identity check** — `main.py:35-36`.
Confirmed. Pointing both IDs at the same guild wipes the source's roles and
channels, then "clones" the empty result. Fixed: `ValidationError` before any
write.

**B6. No confirmation before destructive work** — whole flow.
Confirmed. `roles_delete` and `channels_delete` run on the first event tick.
Fixed: `--yes`, plus an interactive confirmation that defaults to no.

### Clone order

**B7. Guild identity is edited before the destination is wiped** — `main.py:50-52`.
Confirmed: `guild_edit` runs first, then deletes. Required order is wipe roles,
wipe channels, then `guild.edit`. Fixed in `clone/__init__.py`.

**B8. `emoji` wiping is never called** — `main.py:50-55`.
Confirmed: `emojis_delete` exists but no call site. The destination keeps its
emojis, and creation fails once the slot limit is reached. Fixed: emojis are
wiped immediately after channels.

### Roles

**B9. `roles_delete` iterates `guild.roles` and deletes without skipping
`managed` roles** — `serverclone.py:22-25`. Confirmed. Integration and bot roles
cannot be deleted; each one raises `HTTPException`, gets printed, and the wipe
continues with a partially cleared guild. Fixed: `role.managed` skipped.

**B10. `@everyone` is detected by name instead of `role.is_default()`** —
`serverclone.py:24`. Confirmed. Works by accident on Discord's fixed name, but
it is the wrong predicate and breaks if the role object is a partial. Fixed:
`is_default()`.

**B11. Role hierarchy is inverted by `roles[::-1]`** — `serverclone.py:39`.
Confirmed. `Guild.create_role` inserts each new role at the bottom. Creating the
highest source role first, then lower ones, leaves the destination order
reversed. Fixed: iterate source roles in ascending position order.

**B12. One forbidden role aborts nothing but reports success** — `serverclone.py:27-30`.
Confirmed: failures are printed and the run continues; the process still exits
0. Fixed: failures raise a typed error, the CLI exits non-zero.

### Permission overwrites

**B13. Overwrite targets are resolved by name, not identity** —
`serverclone.py:75, 105, 144`. Confirmed. `discord.utils.get(guild_to.roles,
name=key.name)` picks the first role with a matching name. Duplicate names pick
the wrong role; a renamed/deleted role yields `None`.

**B14. A `None` overwrite target is written into the mapping** —
`serverclone.py:76, 106, 145`. Confirmed. `overwrites_to[None] = value` reaches
`create_*` and raises `TypeError` or an HTTP 400. Fixed: resolution uses the
source-role-id → destination-role map built during role creation, and unresolved
targets are skipped with a warning.

**B15. Member overwrites are mapped onto roles by name** — `serverclone.py:74-76`.
Confirmed. A member overwrite's `key` has a `.name`; the loop then grants that
permission set to whichever role shares the name. This is a privilege bug, not
just a crash. Fixed: member targets are never mapped onto roles; they are
counted and skipped (members are not cloned — documented).

**B16. Duplicate role names collapse overwrites** — same lines.
Confirmed. Two source roles named `Staff` produce one destination entry. Fixed
by the id map.

### Categories and channels

**B17. Category lookup leaves a stale `category` from the previous iteration** —
`serverclone.py:94-101` and `133-140`. Confirmed. When no destination category
matches the source channel's category, the `for` loop ends with `category` bound
to the last category in the guild, so the channel is created under the wrong
category. Fixed: lookup by source category id through the category map, no loop
variable leakage.

**B18. `position=` at creation is discarded by the following
`edit(category=...)`** — `serverclone.py:108-121`, `147-160`. Confirmed. Moving a
channel into a category resets its position. Fixed: `category=` is passed at
creation and creation follows snapshot order.

**B19. Any exception during channel creation triggers a silent retry that
drops every optional field** — `serverclone.py:115-119`, `154-158`. Confirmed.
The fallback runs on `except:` (catch-all) and re-issues the request without
topic/NSFW/slowmode (or bitrate/user limit). A permission error is retried as a
second failing request and the real cause is never reported. Fixed: no blind
retry; typed failure with the channel name.

**B20. Bare `except:` at four call sites** — `serverclone.py:115, 127, 154, 166,
209`. Confirmed. Swallows `KeyboardInterrupt`, `SystemExit`, and programming
errors, then prints a generic line. Fixed: specific exception handling only.

**B21. A channel without a category depends on `AttributeError` for control
flow** — `serverclone.py:96-101`. Confirmed. `channel_text.category.name` is
expected to raise when `category` is `None`, which is why the handler sits
inside the destination loop. Fixed: `channel.category_id` is `None` by
definition.

**B22. Text and voice loops duplicate the same 30 lines** —
`serverclone.py:88-167`. Confirmed. Two copies of category lookup, overwrite
mapping, and error handling. Consolidated into one ordered pass.

**B23. Announcement channels are created as normal text channels** —
`serverclone.py:108`. Confirmed: `text_channels` includes news channels and the
`news` flag is never passed. Fixed: `news=` follows the source channel type.

### Guild identity and settings

**B24. A guild without an icon crashes the edit** — `serverclone.py:199-203`.
Confirmed. `guild_from.icon_url` is `None` when no icon is set; `.read()`
raises `AttributeError`, which is not a `DiscordException`, so it escapes the
handler and aborts the clone. Fixed: the asset is checked for `None` first.

**B25. Deprecated asset readers** — `serverclone.py:186, 200`.
Confirmed: `emoji.url.read()` and `icon_url.read()` are the legacy path.
Replaced with `Asset.read()` for guild assets and a checked aiohttp fetch for
emoji URLs.

**B26. The README promises "Server Banner / Avatar" and "Server Settings"; the
code clones neither the banner nor any setting** — `README.md:53-55` vs
`serverclone.py:196-212`. Confirmed. Only `name` and `icon` are sent. Fixed:
banner, verification level, explicit content filter, default notifications, AFK
channel and timeout, system channel and its flags are cloned. Settings that
reference channels are applied after the channels exist.

**B27. The outer `except discord.Forbidden` mislabels every failure as an icon
error** — `serverclone.py:211-212`. Confirmed. A failed name change reports
"Error While Changing Guild Icon". Fixed by removing the misleading wrapper.

### Rate limiting and lifecycle

**B28. No rate governor and no retry policy** — whole repo. Confirmed. All
mutating calls rely on the library's internal limiter; a 429 surfaces as an
unhandled `HTTPException` mid-wipe. Fixed: every mutating call goes through
`RateGovernor`, which reads `retry_after`, retries at most three times with
jitter, then raises.

**B29. Fixed `asyncio.sleep(5)` before shutdown** — `main.py:67`.
Confirmed arbitrary. Removed; the client closes when the work finishes.

**B30. Exceptions inside `on_ready` leave the process connected forever** —
`main.py:43-68`. Confirmed: there is no `try/finally` around the pipeline.
Fixed: `login` / work / `close` in one `try/finally`, plus a readiness timeout.

**B31. Exit status is always 0** — `main.py:71`. Confirmed. Fixed: `main`
returns 0 on success, 1 on handled failure, 2 on usage error.

### Structure

**B32. No dry run, no pre-flight validation** — whole repo. Confirmed.
Added as the two required commands; `validate` performs no writes.

**B33. No summary of what happened** — whole repo. Confirmed. Every action is a
print with no count at the end. Fixed: one closing summary line.

---

## Deliberate non-features

Messages and members are not cloned. Both the reference README and the
reference code agree; cloning messages would require scraping, which is out of
scope. Member overwrites therefore cannot be mapped and are skipped with a
warning.

## Verification

- `ruff check .` and `ruff format --check .` clean.
- `mypy --strict src/` clean.
- `pytest -x -q` green.
- Coverage ≥ 80 % on `src/uniqloner` (`__main__.py` excluded).
- Every command (`clone`, `validate`) and the top-level parser return 0 for
  `--help`.
