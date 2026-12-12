---
title: Command line
sidebar_label: Command line
description: Every flipper-bridge subcommand, and which ones go through the daemon.
---

# Command line

`uv tool install` puts `flipper-bridge` on your PATH, so you run it from any folder. `flipper-bridge --help` lists the commands in groups, and so do `flipper-bridge help` and the bare `flipper-bridge`. `flipper-bridge <command> --help` shows the flags of one command.

In a clone of the repository (contributors only), the launcher script `./flipper-bridge` takes the same commands.

Two flags go before the subcommand:

| Flag | What it does |
|---|---|
| `-a ADDRESS`, `--address ADDRESS` | The Bluetooth address or UUID of the Flipper, for direct commands. It is saved after the first connect. |
| `--force` | Connect directly even while the daemon runs and the link is on. Not needed after `disconnect`. |

## Set up, update, remove

These commands write files on the computer. `setup` and `uninstall` also talk to the daemon and the Flipper.

| Command | What it does |
|---|---|
| `setup [--no-mcp]` | Install or update everything: the Claude Code hooks and status line, the Cursor hooks (when `~/.cursor` exists), the pi extension (when pi is installed), the daemon login service (restarted), the app on the Flipper (3 tries), and the MCP server in Claude Code. A failing step does not stop the next. `--no-mcp` skips the MCP server for Claude Code and pi. It also ends a `disconnect`. [Getting started](getting-started.md). |
| `uninstall [--purge] [--keep-app]` | The reverse of `setup`: the Claude Code hooks and status line (a status line it wrapped is restored), the Cursor hooks, the pi extension and pi's MCP entry, the MCP server in Claude Code, the login service and the daemon, and the app on the Flipper. Settings and logs stay unless `--purge`. `--keep-app` leaves the app on the Flipper. [Details below](#what-uninstall-does). |
| `hooks install\|uninstall\|show [--permission-wait N]` | The Claude Code hooks in `~/.claude/settings.json`. `N` is 0 to 600 seconds; the default is `permission_wait_s` from `config.json`. [Claude Code](claude-code.md). |
| `statusline install\|uninstall\|show` | The Claude Code status line in `~/.claude/settings.json`. [Status line](claude-code.md#status-line). |
| `pi install\|uninstall\|show [--no-mcp]` | The pi extension in pi's `settings.json`, and on `install` the MCP server in pi's `mcp.json`. [pi](pi.md). |
| `daemon status\|start\|stop\|log\|install\|uninstall` | Look at, start, or stop the daemon, or install or remove the login service. Under the login service `stop` only restarts it. [The daemon](daemon.md). |

### What uninstall does

A settings file with no entry of the bridge's is not rewritten and gets no `.bak`. A `flipper` MCP entry whose URL is not the bridge's is left alone, in Claude Code and in pi.

After the settings steps it writes the `uninstalled` marker in the bridge's folder. Then the daemon deletes the app from the Flipper over its own link (it is the process macOS lets use Bluetooth; with no daemon, the terminal does it over a direct link, 40 seconds per try).

The daemon step comes last: close the link, remove the login service, stop the daemon, kill strays, and check that none is left. The step fails if one is. While the marker exists, or the folder does not, no client starts a daemon and the daemon refuses to start, so the hooks of agent sessions that are still open do nothing. `setup`, `daemon install` and `connect` end that state; `daemon start` does not.

With no Flipper near, the app step fails after 3 tries and the output names `flipper-bridge uninstall --keep-app`. `--purge` also deletes the `.bak` and `.tmp` copies, and removes the folder with the marker when nothing else is in it. `--purge --keep-app` keeps the app's data on the SD card.

Agent sessions that are open keep their hooks until you restart them. The last line tells you to run `uv tool uninstall flipper-agent-bridge`, or from a clone `delete the clone to finish: <folder>`.

## Look at the link and turn it off

| Command | What it does |
|---|---|
| `status [--json]` | Three lines: `link:` (`up`, `idle`, `down`, or `off`), `rows:` (with the open questions), and who runs the daemon. `--json` prints everything the daemon reports. With no daemon it prints `daemon: not running (...)`, or after an uninstall the "not set up" text; with `--json` it prints `{"managed_by": ..., "daemon": "not running"}`. |
| `log [-n LINES] [-f]` | The end of `daemon.log`: 40 lines by default; `-n 0` prints nothing. `-f` keeps printing new lines. |
| `disconnect` | Close the Agent Bridge app on the Flipper, then turn the Bluetooth link off and keep it off, also after a daemon restart or a restart of the computer, until `connect`. The Flipper is free at once. |
| `connect` | Turn the link on again and connect now (starts the daemon if needed, and ends the uninstalled state). A retry delay left by earlier failures is dropped, and a `disconnect` that lands during the connect wins. Prints the status. Exit 1 when the Flipper is not found. |

[The daemon](daemon.md#turn-the-link-off-and-on).

## Through the daemon

These use the shared link. They start the daemon when it is not running, unless the login service owns it.

| Command | What it does |
|---|---|
| `notify TITLE [BODY] [--state idle\|running\|done\|failed] [--agent claude] [--project NAME]` | Show a message. The default state is `running`. Prints `{"shown": true, "sid": "..."}`. |
| `ask TITLE [--opts "Yes\|No"] [--body TEXT] [--agent claude] [--project NAME] [--timeout 120]` | Ask a question with up to 4 options and wait for a button, Back, or the timeout. Prints the answer as JSON. Exit 0 when a button was pressed, exit 3 otherwise. |
| `remove [--agent claude] [--project NAME] [--sid KEY]` | Take one row off the Flipper. `--sid` is the exact row key and overrides `--agent` and `--project`. |
| `test` | Check the whole path: show "Hello" on the Flipper for 6 seconds, then take the row off again. Exits 3 and says why when nothing showed. |
| `hook [EVENT] [--agent claude] [--timeout 240]` | The Claude Code hook entry point. It reads the hook JSON on stdin. `--timeout` is the wait for a permission question; `flipper-bridge hooks install` writes `permission_wait_s` there. |
| `statusline [--agent claude] [--wrap CMD]` | With no action, this is the command Claude Code runs. It reads the status JSON on stdin. `--wrap` runs another status line command and prints its output. |
| `settings [set key=value …]` | Print the app's settings file, or change lines and restart the app. |
| `messages [set "text" …]` | Print the Queue tab's messages, or replace them (up to 8, 60 characters each) and restart the app. |

`install` and `device-log` use the daemon when it is already running. Otherwise they open their own link.

## Launch templates

[Launch and schedule](launch-and-schedule.md). The editing commands write `launch.json` themselves and need no daemon. `run` and `runs` go through the daemon and do not start one: when it is not running they say so.

| Command | What it does |
|---|---|
| `launch list` | The templates, their schedule and next run, and any problems in the file. |
| `launch show NAME` | One template as JSON. |
| `launch add NAME --cwd DIR --prompt TEXT [--description TEXT] [--agent claude] [--mode headless\|terminal] [--schedule "CRON"] [--arg X] [--max-running N] [--replace]` | Add a template. `--description` is up to 40 characters and shows on the Flipper. `--arg` can be given more than once. `--max-running` defaults to 1. A bad name, folder, or schedule is refused with the reason. |
| `launch remove NAME` | Delete a template. |
| `launch run NAME` | Start a template now. Prints the daemon's answer as JSON. Exit 1 when it did not start. |
| `launch runs` | The runs the daemon started: time, template, pid, state, who asked, log file. |
| `launch enable NAME`, `launch disable NAME` | Let one template start, or keep it from starting. |
| `launch on`, `launch off` | Turn every start on or off. |

## Infrared

[Infrared](infrared.md). `list`, `off`, and `remove` only read or write `ir.json`. `send`, `learn`, `remotes`, and `reload` go through the daemon and do not start one.

`on` checks the signal through the daemon when it runs; without a daemon it writes the mapping unchecked.

| Command | What it does |
|---|---|
| `ir list` | What `ir.json` maps: events, the allow list, remote keys, and any problems in the file. |
| `ir on EVENT Remote:Button` | Send that signal when the event happens. `EVENT` is `question`, `done`, `failed`, `needs_you`, `working`, or `idle`. |
| `ir off EVENT` | Remove a mapping. |
| `ir send SIGNAL [--repeat N]` | Send a mapped signal now: an event name or `Remote:Button`. `N` is 1 to 3. Exit 1 with the reason when it was not sent, for example `the link is off: run flipper-bridge connect`. |
| `ir learn NAME [--action approve\|deny\|option:N\|launch:TEMPLATE] [--timeout 30]` | Store the next remote key the Flipper sees. A key named `approve`, `deny`, or `option:N` needs no `--action`. The wait is 1 to 120 seconds. While the link is off it fails at once with `the link is off: run flipper-bridge connect`. |
| `ir remove NAME` | Forget a learned key. |
| `ir remotes` | The remotes saved on the Flipper and their buttons. |
| `ir reload` | Read the remotes from the Flipper again when next needed. |

## NFC

[NFC](nfc.md). `list`, `remove`, and `rules` only read or write `tags.json`. `learn` goes through the daemon and does not start one. While the link is off, `learn` fails at once with `the link is off: run flipper-bridge connect`.

| Command | What it does |
|---|---|
| `nfc list` | The tags (names and actions, no UIDs), the badge rules, and any problems in the file. |
| `nfc learn NAME --launch TEMPLATE [--timeout 30]` | Store the next tag tapped; it starts that template. Prints the UID. |
| `nfc learn NAME --badge [--timeout 30]` | Store the next tag tapped as a badge. |
| `nfc remove NAME` | Forget a tag. |
| `nfc rules list`, `nfc rules add PATTERN`, `nfc rules remove PATTERN` | The badge rules: text is a case-insensitive substring, `re:` starts a regular expression. |

## Their own Bluetooth link

These refuse only while the daemon runs and the link is on: "the bridge daemon holds the Bluetooth link. Use `flipper-bridge notify` / `flipper-bridge ask`, or run `flipper-bridge disconnect` first." After `flipper-bridge disconnect` they work with no `--force`. `--force` skips the check.

| Command | What it does |
|---|---|
| `scan` | List Flippers advertising nearby. About 8 seconds. Exit 5 if none. |
| `ping [-n 3]` | Connect and ping `-n` times (default 3). Saves the address. |
| `info [--json]` | Firmware, protobuf version, hardware model. `--json` prints every key. |
| `alert` | The firmware's own audiovisual alert. It bypasses the app's settings. |
| `send TITLE [BODY] [--state …] [--agent NAME] [--opts "A\|B"] [--id ID] [--timeout 120] [--hold S] [--shot FILE] [--press KEYS]` | Show a message on a private link, without the daemon's session list. `--opts` makes it a question. `--hold` keeps the link open that many seconds. `--shot` saves a PNG of the screen. `--press` injects keys, for example `down,ok`. |
| `press KEY [--long]` | Inject `up`, `down`, `left`, `right`, `ok`, or `back`. `--long` holds the key. |
| `screen [-o file.png]` | Grab the 128×64 screen. ASCII on stdout, or a PNG with `-o`. |
| `ls [PATH]`, `read PATH [-o FILE]`, `write LOCAL REMOTE` | SD card, over stock storage RPC. `ls` lists `/ext` by default. |
| `start NAME [ARGS]`, `exit` | Start an app by id or path, or ask the running app to exit. |
| `install` | Upload the app: `bridge/assets/agent_bridge.fap` from the package (in a clone, a build in `fap/dist/agent_bridge.fap` wins). Through the daemon if the daemon is up; it then skips an upload of the same build. |
| `device-log [--all]` | Print the last 8 KB of the app log. `--all` prints `log.1.txt` and `log.txt` whole. |

`send` can drive a question without touching the buttons. It is a direct command, so the daemon must let go of the radio: run `disconnect` first, no `--force` needed.

```sh
# the daemon holds the radio: let go of it (turn it back on with `flipper-bridge connect`)
flipper-bridge disconnect
# ask, press down twice and OK, save a screenshot
flipper-bridge send "Test" "body" --state ask --opts "A|B|C|D" --press down,down,ok --shot /tmp/ask.png --timeout 10
```

Expect the answer to print and a PNG at `/tmp/ask.png`.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Done. |
| 1 | Any other error, or `connect` did not find the Flipper. |
| 2 | A bad argument (for example `settings set` without `key=value`), or a login service command without `launchctl`. |
| 3 | Timed out, or a question got no button. |
| 4 | Another app is open on the Flipper. |
| 5 | No Flipper found, the link dropped, or the daemon holds the link. |
| 6 | The Flipper refused the request, or the app is not installed. |
| 130 | Interrupted with Ctrl-C. |

## Cursor hooks

Cursor is not a `flipper-bridge` subcommand. `setup` installs the hooks and `uninstall` removes them. To manage only the Cursor hooks, run this from a clone:

```sh
uv run python -m bridge.hooks_cursor install
```

[Cursor](cursor.md).

## Environment

| Variable | Effect |
|---|---|
| `FZ_HOME` | Directory for the socket, pid, lock, `daemon.log`, `sessions.json`, the `paused` marker, the `uninstalled` marker, `launch.json`, `ir.json`, and `tags.json`. Default `~/.config/flipper-agent-bridge`. |
| `FZ_CONFIG` | Path of `config.json`. Default `~/.config/flipper-agent-bridge/config.json`. `FZ_HOME` does not move it. |
| `FZ_MCP_PORT` | MCP port. Default 8420. Set it in the daemon's environment. |
| `PI_CODING_AGENT_DIR` | pi's config folder for `flipper-bridge pi`. Default `~/.pi/agent`. |
| `FZ_PI_POLL_MS` | How often the pi extension checks the Queue outbox, in milliseconds. Default 2000. |
| `PYTHONPATH` | Clones only: the clone's root. Already written into the hook commands by `flipper-bridge hooks install`; needed on a stdio MCP command that runs a clone's interpreter. |
