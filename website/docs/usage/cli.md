---
title: Command line
sidebar_label: Command line
description: Every flipper-bridge subcommand, and which ones go through the daemon.
---

# Command line

`flipper-bridge --help` lists the commands in groups. `flipper-bridge <command> --help` shows one command's flags.

Two flags go before the subcommand:

| Flag | Effect |
|---|---|
| `-a`, `--address ADDRESS` | Bluetooth address or UUID of the Flipper, for direct commands. Saved after the first connect. |
| `--force` | Connect directly while the daemon holds the link. Not needed after `disconnect`. |

## Set up and remove

| Command | Effect |
|---|---|
| `setup [--no-mcp]` | Install or update everything: Claude Code hooks and status line, Cursor hooks (when `~/.cursor` exists), the pi extension (when pi is installed), the daemon login service, the app on the Flipper, and the MCP server in Claude Code and pi. A failing step does not stop the next. Also ends a `disconnect`. See [Getting started](getting-started.md). |
| `uninstall [--purge] [--keep-app]` | Reverse `setup`. Settings and logs stay unless `--purge`. `--keep-app` leaves the app on the Flipper. See [below](#what-uninstall-does). |
| `hooks install\|uninstall\|show [--permission-wait N]` | Claude Code hooks. `N` is 0 to 600 seconds. See [Agent hooks](../architecture/agent-hooks.md#claude-code). |
| `statusline install\|uninstall\|show` | Claude Code status line. See [Status line](../architecture/agent-hooks.md#status-line). |
| `pi install\|uninstall\|show [--no-mcp]` | The pi extension. See [Agent hooks](../architecture/agent-hooks.md#pi). |
| `daemon status\|start\|stop\|log\|install\|uninstall` | See [The daemon](daemon.md). |

### What uninstall does

It removes the hooks, the status line (a wrapped one is restored), the Cursor hooks, the pi extension, the MCP entries, the login service, the daemon, and the app on the Flipper. A settings file with no entry of the bridge's is not rewritten. A `flipper` MCP entry with another URL is left alone.

It then writes an `uninstalled` marker in the bridge's folder. While it exists, no client starts a daemon and the hooks of open sessions do nothing. `setup`, `daemon install` and `connect` remove it.

With no Flipper near, the app step fails after 3 tries; rerun with `--keep-app`. `--purge` also deletes `.bak` and `.tmp` copies and the folder. Open agent sessions keep their hooks until restarted. Finish with `uv tool uninstall flipper-agent-bridge`.

## The link

| Command | Effect |
|---|---|
| `status [--json]` | `link:` (`up`, `idle`, `down`, `off`), `rows:`, and who runs the daemon. `--json` prints everything. |
| `log [-n LINES] [-f]` | The end of `daemon.log` (40 lines). `-f` follows. |
| `disconnect` | Close the app, turn Bluetooth off and keep it off until `connect`. |
| `connect` | Turn the link on and connect now. Exit 1 when the Flipper is not found. |
| `reset` | Remove every row, also the saved ones, then restart the daemon. |

See [The daemon](daemon.md#turn-the-link-off-and-on).

## Through the daemon

These use the shared link and start the daemon when it is not running, unless the login service owns it.

| Command | Effect |
|---|---|
| `notify TITLE [BODY] [--state idle\|running\|done\|failed] [--agent claude] [--project NAME]` | Show a message. Default state `running`. |
| `ask TITLE [--opts "Yes\|No"] [--body TEXT] [--agent claude] [--project NAME] [--timeout 120]` | Ask with up to 4 options and print the answer as JSON. Exit 0 on a button, 3 otherwise. |
| `remove [--agent claude] [--project NAME] [--sid KEY]` | Take one row off. `--sid` overrides the others. |
| `test` | Show "Hello" for 6 seconds, then remove it. Exit 3 when nothing showed. |
| `hook [EVENT] [--agent claude] [--timeout 240]` | The Claude Code hook entry. Reads JSON on stdin. |
| `statusline [--agent claude] [--wrap CMD]` | The status line command. `--wrap` runs and prints another command. |
| `settings [set key=value ...]` | Print the app's settings file, or change lines and restart the app. |
| `messages [set "text" ...]` | Print the Queue messages, or replace them (up to 8, 60 characters) and restart the app. |

`install` and `device-log` use the daemon when it runs, otherwise their own link.

## Launch, infrared, NFC

Commands that only edit or print `launch.json`, `ir.json` or `tags.json` need no daemon (`ir on` checks the signal through the daemon when it runs). `launch run`, `launch runs`, `ir send`, `ir learn`, `ir remotes`, `ir reload` and `nfc learn` go through the daemon and do not start one.

| Command | Effect |
|---|---|
| `launch list`, `launch show NAME` | The templates, or one as JSON. |
| `launch add NAME --cwd DIR --prompt TEXT [--description TEXT] [--agent A] [--mode headless\|terminal] [--schedule "CRON"] [--arg X] [--max-running N] [--replace]` | Add a template. |
| `launch remove NAME`, `launch run NAME`, `launch runs` | Delete, start now, list runs. |
| `launch enable NAME`, `launch disable NAME`, `launch on`, `launch off` | Allow or block one template, or every start. |
| `ir list`, `ir on EVENT Remote:Button`, `ir off EVENT` | Show, set, or remove an event mapping. |
| `ir send SIGNAL [--repeat N]`, `ir remotes`, `ir reload` | Send a mapped signal (N is 1 to 3), list remotes, re-read remotes. |
| `ir learn NAME [--action approve\|deny\|option:N\|launch:TEMPLATE] [--timeout 30]`, `ir remove NAME` | Store or forget a remote key. |
| `nfc list`, `nfc remove NAME` | Show tags, or forget one. |
| `nfc learn NAME --launch TEMPLATE\|--badge [--timeout 30]` | Store the next tap. |
| `nfc rules list\|add PATTERN\|remove PATTERN` | Badge rules. |

See [Launch and schedule](launch-and-schedule.md), [Infrared](infrared.md), [NFC](nfc.md).

## Direct commands

These open their own Bluetooth link. They refuse while the daemon holds the link: run `flipper-bridge disconnect` first (no `--force` needed), or add `--force`.

| Command | Effect |
|---|---|
| `scan` | List Flippers nearby (about 8 seconds). Exit 5 if none. |
| `ping [-n 3]` | Connect and ping. Saves the address. |
| `info [--json]` | Firmware, protobuf version, hardware. |
| `alert` | The firmware's own alert. Ignores the app's settings. |
| `send TITLE [BODY] [--state S] [--agent NAME] [--opts "A\|B"] [--id ID] [--timeout 120] [--hold S] [--shot FILE] [--press KEYS]` | Show a message without the daemon's session list. `--opts` makes it a question. `--press` injects keys, such as `down,ok`. |
| `press KEY [--long]` | `up`, `down`, `left`, `right`, `ok`, or `back`. |
| `screen [-o file.png]` | Grab the 128x64 screen as ASCII, or a PNG. |
| `ls [PATH]`, `read PATH [-o FILE]`, `write LOCAL REMOTE` | SD card access. `ls` defaults to `/ext`. |
| `start NAME [ARGS]`, `exit` | Start an app, or ask the running app to exit. |
| `install` | Upload the app. Skips an upload of the same build when the daemon is up. |
| `device-log [--all]` | The last 8 KB of the app log, or all of it. |

```sh
# drive a question without the buttons, and save a screenshot
flipper-bridge disconnect
flipper-bridge send "Test" "body" --state ask --opts "A|B|C|D" --press down,down,ok --shot /tmp/ask.png --timeout 10
```

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Done. |
| 1 | Another error, or `connect` found no Flipper. |
| 2 | Bad argument, or no `launchctl` for a login service command. |
| 3 | Timed out, or a question got no button. |
| 4 | Another app is open on the Flipper. |
| 5 | No Flipper found, the link dropped, or the daemon holds the link. |
| 6 | The Flipper refused the request, or the app is not installed. |
| 130 | Ctrl-C. |

## Cursor hooks

Cursor has no subcommand. `setup` and `uninstall` manage its hooks. To manage only those, run from a clone:

```sh
uv run python -m bridge.hooks_cursor install
```

## Environment

| Variable | Effect |
|---|---|
| `FZ_HOME` | Folder for the socket, logs, `sessions.json`, markers, `launch.json`, `ir.json`, `tags.json`. Default `~/.config/flipper-agent-bridge`. |
| `FZ_CONFIG` | Path of `config.json`. `FZ_HOME` does not move it. |
| `FZ_MCP_PORT` | MCP port. Default 8420. Set it in the daemon's environment. |
| `PI_CODING_AGENT_DIR` | pi's config folder. Default `~/.pi/agent`. |
| `FZ_PI_POLL_MS` | How often the pi extension checks the Queue outbox. Default 2000. |
