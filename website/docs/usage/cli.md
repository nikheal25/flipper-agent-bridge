---
title: Command line
sidebar_label: Command line
description: Every flipper-bridge command, its options and its exit codes.
---

# Command line

`flipper-bridge`, `flipper-bridge help` and `flipper-bridge --help` list the commands in groups. `flipper-bridge <command> --help` shows the flags of one command.

Put these flags before the command:

| Flag | Effect |
|---|---|
| `-a`, `--address ADDRESS` | Bluetooth address or UUID of the Flipper, for direct commands. The bridge saves it after the first connection. |
| `--force` | Open a direct link even if the daemon runs. After `disconnect`, only `install` and `device-log` still need it. |
| `--version` | Print the version. |
| `-h`, `--help` | Print the help. It also works after a command. |

## Set up and remove

These commands install, update and remove the parts of the bridge.

| Command | Effect |
|---|---|
| `setup [--no-mcp]` | Install or update every part of the bridge (see the [Quickstart](getting-started.md)). |
| `uninstall [--purge] [--keep-app]` | Remove what `setup` installed, but keep settings and logs (`--purge` deletes them). `--keep-app` leaves the app on the Flipper. See [below](#what-uninstall-does). |
| `hooks install\|uninstall\|show [--permission-wait N]` | Install, remove or show the Claude Code hooks (see [Agent hooks](../architecture/agent-hooks.md#claude-code)). |
| `statusline install\|uninstall\|show` | Claude Code status line. `show` prints the current entry. See [Status line](../architecture/agent-hooks.md#status-line). |
| `pi install\|uninstall\|show [--no-mcp]` | The pi extension. `--no-mcp` does not register the MCP server with pi. See [Agent hooks](../architecture/agent-hooks.md#pi). |
| `daemon status\|start\|stop\|log\|install\|uninstall` | Show, start or stop the daemon, read its log, or add and remove the login service. See [The daemon](daemon.md). |

The `setup` command installs or updates these parts:

- The Claude Code hooks and status line.
- The Cursor hooks, when `~/.cursor` exists.
- The pi extension, when pi is installed.
- The daemon login service.
- The app on the Flipper.
- The MCP server in Claude Code and pi.

`--no-mcp` skips the MCP server. If one step fails, `setup` still runs the other steps, but the exit code is 1. `setup` also ends a `disconnect`.

In the `hooks` row, `show` prints the entries that `install` writes. `N` is the number of seconds that a permission question stays on the Flipper, from 0 to 600. The default is `permission_wait_s` in `config.json`, or 600.

### What uninstall does

`uninstall` removes the hooks, the status line, the Cursor hooks, the pi extension and the MCP entries. It also removes the login service, the daemon and the app on the Flipper. If the bridge wrapped your old status line, `uninstall` restores it. It does not rewrite a settings file that has no bridge entry. It does not change a `flipper` MCP entry with another URL.

Then it writes an `uninstalled` marker file in the bridge folder. While this file exists, no command, hook or MCP server starts a daemon, and the hooks of open sessions do nothing. The commands `setup`, `daemon install` and `connect` remove the file.

:::tip
If no Flipper is near, the app step fails after 3 attempts. In that case, run the command again with `--keep-app`.
:::

`--purge` also deletes the bridge's own files, their `.bak` and `.tmp` copies, and `config.json`. It deletes the bridge folder only if nothing else is in it. It also deletes the app's settings, messages and log on the SD card, unless you add `--keep-app`.

Open agent sessions keep their hooks until you restart them. As the last step, run `uv tool uninstall flipper-agent-bridge`.

## Bluetooth link

These commands check and control the Bluetooth link.

| Command | Effect |
|---|---|
| `status [--json]` | Show `link:` (`up`, `idle`, `down`, `off`), `rows:`, and how the daemon was started. `--json` prints all the data. |
| `log [-n LINES] [-f]` | Print the end of `daemon.log` (default 40 lines). `-f` follows new lines. Long forms: `--lines`, `--follow`. |
| `disconnect` | Close the app and turn the Bluetooth link off. The link stays off until you run `connect`. |
| `connect` | Turn the link on and connect at once, and start the daemon if necessary. Exit code 1 if it does not find the Flipper. |
| `reset` | Remove every row, also the saved rows, then stop the daemon. The login service, or else the next command, starts it again. |

See [The daemon](daemon.md#turn-the-link-off-and-on).

## Commands that use the daemon

These commands use the daemon's Bluetooth link. If the daemon is not running, they start it. If the login service manages the daemon, they wait for the service to start it.

| Command | Effect |
|---|---|
| `notify TITLE [BODY] [--state idle\|running\|done\|failed] [--agent claude] [--project NAME]` | Show a message. Default state `running`. |
| `ask TITLE [--opts "Yes\|No"] [--body TEXT] [--agent claude] [--project NAME] [--timeout 120]` | Ask a question with up to 4 options and print the answer as JSON. The defaults are `Yes\|No` and 120 seconds. Exit code 0 if you press an option, 3 if not. |
| `remove [--agent claude] [--project NAME] [--sid KEY]` | Remove one row. `--sid` has priority over `--agent` and `--project`. |
| `test` | Show "Hello" for 6 seconds, then remove it. Exit code 3 if the Flipper did not show it. |
| `hook [EVENT] [--agent claude] [--timeout 240]` | Claude Code hooks call this command. It reads JSON on stdin and always exits with 0. `--timeout` is for permission questions only. With `0`, no permission question goes to the Flipper. |
| `statusline [--agent claude] [--wrap CMD]` | The status line command. With `--wrap`, it also runs another command and prints its output. |
| `settings [set key=value ...]` | Print the app's settings file. With `set`, change lines in it and restart the app. The app ignores an unknown key or value. |
| `messages [set "text" ...]` | Print the saved messages, or replace all of them (up to 8, 60 characters each) and restart the app. |

`install` and `device-log` use the daemon if it is running. If not, they open their own link.

## Launch, infrared, NFC

Commands that only edit or print `launch.json`, `ir.json` or `tags.json` do not need the daemon. If the daemon is running, `ir on` also uses it to check the signal. The commands `launch run`, `launch runs`, `ir send`, `ir learn`, `ir remotes`, `ir reload` and `nfc learn` use the daemon. They do not start it.

| Command | Effect |
|---|---|
| `launch list`, `launch show NAME` | List the templates, or show one as JSON. |
| `launch add NAME --cwd DIR --prompt TEXT [--description TEXT] [--agent A] [--mode headless\|terminal] [--schedule "CRON"] [--arg X] [--max-running N] [--replace]` | Add a template. |
| `launch remove NAME`, `launch run NAME`, `launch runs` | Delete a template, start it now, or list the runs. `launch run` exits with 1 if the template does not start. |
| `launch enable NAME`, `launch disable NAME`, `launch on`, `launch off` | Allow or block one template, or all starts. |
| `ir list`, `ir on EVENT Remote:Button`, `ir off EVENT` | Show, set, or remove an event mapping. `EVENT` is `question`, `done`, `failed`, `needs_you`, `working` or `idle`. |
| `ir send SIGNAL [--repeat N]`, `ir remotes`, `ir reload` | Send a mapped signal (`N` is 1 to 3, default 1), list the remotes, or read them from the Flipper again. |
| `ir learn NAME [--action approve\|deny\|option:N\|launch:TEMPLATE] [--timeout 30]`, `ir remove NAME` | Save or delete a remote key. You can omit `--action` only if `NAME` is `approve`, `deny` or `option:N`. The timeout is 1 to 120 seconds. |
| `nfc list`, `nfc remove NAME` | Show the tags, or delete one. |
| `nfc learn NAME --launch TEMPLATE\|--badge [--timeout 30]` | Save the next tag that you tap, and print its UID. The timeout is 1 to 120 seconds. |
| `nfc rules list\|add PATTERN\|remove PATTERN` | List, add or remove badge rules. A pattern is plain text (upper and lower case are the same) or `re:REGEX`. |

For `launch add`, `NAME` has up to 24 characters. The defaults are `claude`, `headless`, no schedule and 1 run at a time. `N` is 1 to 8.

See [Launch and schedule agents](launch-and-schedule.md), [Infrared status light and TV remote](infrared.md) and [NFC tags and badge](nfc.md).

## Direct commands

These commands open their own Bluetooth link. The exceptions are `install` and `device-log`, which use the daemon if it is running.

:::warning
Except for `install` and `device-log`, these commands **do not run while the daemon holds the link**. First run `flipper-bridge disconnect`, or add `--force`.
:::

| Command | Effect |
|---|---|
| `scan` | List Flippers nearby (about 8 seconds). It does not find a Flipper that is already connected. Exit code 5 if it finds none. |
| `ping [-n 3]` | Connect and ping. It saves the address. |
| `info [--json]` | Print the firmware, protobuf version and hardware. |
| `alert` | Play the firmware's own alert. It does not use the app's settings. |
| `send TITLE [BODY] [--state S] [--agent NAME] [--opts "A\|B"] [--id ID] [--timeout 120] [--hold S] [--shot FILE] [--press KEYS]` | Show a message without the daemon's session list. |
| `press KEY [--long]` | Press `up`, `down`, `left`, `right`, `ok`, or `back`. |
| `screen [-o file.png]` | Capture the 128x64 screen as ASCII, or as a PNG. |
| `ls [PATH]`, `read PATH [-o FILE]`, `write LOCAL REMOTE` | List, read and write files on the SD card. The default path for `ls` is `/ext`. `write` creates the parent folder. |
| `start NAME [ARGS]`, `exit` | Start an app, or ask the running app to exit. |
| `install` | Upload the app. A running daemon does not upload the same build again. |
| `device-log [--all]` | Print the last 8 KB of the app log, or all of it. |

These flags of `send` need an explanation:

- `--state` is `idle`, `running` (default), `ask`, `done` or `failed`.
- `--opts` makes the message a question.
- `--hold` keeps the link open for that number of seconds.
- `--shot` saves a screenshot.
- `--press` sends button presses, such as `down,ok`.

```sh
# drive a question without the buttons, and save a screenshot
flipper-bridge disconnect
flipper-bridge send "Test" "body" --state ask --opts "A|B|C|D" --press down,down,ok --shot /tmp/ask.png --timeout 10
```

## Exit codes

The exit code tells you the result of a command.

| Code | Meaning |
|---|---|
| 0 | Success. |
| 1 | Any other error. Examples: `connect` found no Flipper, a `setup` or `uninstall` step failed, or a launch, infrared or NFC command failed. |
| 2 | Incorrect argument, or a login service command on a computer without `launchctl`. |
| 3 | Time ran out, or you did not answer a question with an option. |
| 4 | Another app is open on the Flipper. |
| 5 | No Flipper found, the link dropped, the daemon holds the link, or the command cannot reach the daemon. |
| 6 | The Flipper refused the request, or the app is not installed. |
| 130 | Ctrl-C. |

## Cursor hooks

There is no `flipper-bridge` subcommand for Cursor. `setup` installs the Cursor hooks and `uninstall` removes them. To install only the Cursor hooks, run this command from a clone of the repository:

```sh
uv run python -m bridge.hooks_cursor install
```

## Environment

You can set these environment variables.

| Variable | Effect |
|---|---|
| `FZ_HOME` | Folder for the socket, logs, `sessions.json`, markers, `launch.json`, `ir.json`, `tags.json`. Default `~/.config/flipper-agent-bridge`. |
| `FZ_CONFIG` | Path of `config.json`. `FZ_HOME` does not move it. |
| `FZ_MCP_PORT` | MCP port (default 8420). Set it in the daemon's environment. The login service does not pass `FZ_MCP_PORT` or `FZ_CONFIG` to the daemon. |
| `NO_COLOR` | Any value turns off color and animation in the output. |
| `PI_CODING_AGENT_DIR` | pi's config folder. Default `~/.pi/agent`. |
| `FZ_PI_POLL_MS` | How often the pi extension asks the daemon for a saved message, in milliseconds. Default 2000. |
