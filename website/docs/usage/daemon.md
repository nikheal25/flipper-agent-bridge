---
title: The daemon
sidebar_label: The daemon
description: Status, logs, turning the link off, idle disconnect, and the macOS login service.
---

# The daemon

The daemon is the process that holds the Flipper. Day-to-day commands go through it. How it is built is in [The computer](../architecture/host.md).

After `flipper-bridge setup` on macOS you do not start it: the [login service](#login-service) starts it at every login, also after a restart of the computer, and the next agent message connects to the Flipper.

## Status and log

```sh
# three lines: link, rows, who runs the daemon (--json: everything)
flipper-bridge status
# the end of daemon.log: 40 lines (-n LINES), -f keeps printing
flipper-bridge log
```

`status` prints three lines like this:

```text
link: up (Flipper Xxxxxx, app running)
rows: 2, open questions: 0
daemon: running (login service)
```

`link:` is `up`, `idle (the next message connects)`, `down (<why>)` with the next try and a hint, or `off (disconnected by you)`. When no daemon runs it prints `daemon: not running (login service)` or `(started on demand)`, and how to start it. After an uninstall, or before the first `setup`, it prints `daemon: not running.` and `the bridge is not set up on this computer: run flipper-bridge setup`.

## The daemon commands

```sh
flipper-bridge daemon status
flipper-bridge daemon log
flipper-bridge daemon stop
flipper-bridge daemon start
```

`stop` prints `daemon: stopped` (or `daemon: not running`), and removes the socket and pid files. Under the login service it only restarts the daemon, because the service keeps it alive: to turn the link off, use [`disconnect`](#turn-the-link-off-and-on). `start` first kills leftover `bridge.daemon` processes that have no socket, then starts the daemon and prints the status as one line of JSON.

`log` prints the last 4000 characters of `daemon.log`, or `(no log yet)`. `daemon status` prints everything the daemon reports, as JSON like:

```json
{
  "managed_by": "started on demand",
  "connected": true,
  "flipper": "Flipper Xxxxxx",
  "address": "...",
  "app_running": true,
  "link": "up",
  "up_for_s": 312,
  "down_for_s": null,
  "down_since": null,
  "last_connected": "2026-01-01 10:00:00",
  "attempts": 0,
  "next_try_in_s": null,
  "last_error": null,
  "hint": null,
  "open_questions": 0,
  "sessions": [
    {"sid": "claude:demo", "agent": "claude", "project": "demo", "state": "running", "title": "Answered", "body": "Ship it"}
  ],
  "mcp_url": "http://127.0.0.1:8420/mcp",
  "pid": 12345,
  "settings": {"idle_disconnect_s": 900, "session_ttl_s": 21600, "permission_wait_s": 600, "night_mode": 0, "night_start_h": 22, "night_end_h": 6},
  "inputs": {"tags": 0, "badges": 0, "badge_rules": 0, "ir_events": 0, "ir_keys": 0}
}
```

`managed_by` is `started on demand` or `login service`. That field is added by the CLI. The daemon itself does not send it.

`flipper-bridge status --json` with no daemon prints `{"managed_by": ..., "daemon": "not running"}`. `settings` holds the effective value of every key in `config.json`. `inputs` counts what `tags.json` and `ir.json` map.

`status` does not connect to the Flipper. `ping` does.

`link` is `up`, `idle`, `down` or `paused`. `paused` means you turned the link off ([below](#turn-the-link-off-and-on)). `idle` means the daemon closed the link itself (see [Disconnects](#disconnects)) or did not need it yet.

`down` means the link dropped or no Flipper was found: `down_for_s` says for how long, `attempts` how many connect attempts failed, `last_error` why, and `hint` what to check on the Flipper.

`log` prints the tail of `~/.config/flipper-agent-bridge/daemon.log` (`FZ_HOME` moves that folder).

## Turn the link off and on

```sh
# Bluetooth off, and it stays off until you connect
flipper-bridge disconnect
# on again, and connect now (exit 1 if the Flipper is not found)
flipper-bridge connect
```

`disconnect` closes the Agent Bridge app on the Flipper first, then the link, so the Flipper is free at once. It keeps the link off across a daemon restart and a restart of the computer, until `connect`. `setup` also ends a disconnect. The state is the marker file `paused` in `~/.config/flipper-agent-bridge`.

`connect` tries at once: a retry delay left by earlier failures is dropped. A `disconnect` that lands while a connect is in progress wins. While the link is off the direct commands (`scan`, `ping`, `info`, `ls`, `send`, and the others) work with no `--force`.

While the link is off:

| What | Behaviour |
|---|---|
| Hooks and the pi extension | They still run, but nothing is sent. The rows are remembered and shown when you connect again. |
| A question | It returns at once, so the terminal's own prompt asks. |
| MCP tools | They answer with an error that says `the link is off: run flipper-bridge connect`. `flipper_ir_send` answers `ok: false` with that note, and `flipper_nfc_wait_tap` returns at once with `paused: true`. |
| `ir learn`, `nfc learn` | They fail at once with that text. |
| `flipper-bridge status` | It shows `link: off`. The JSON `link` is `paused`. |

You can do the same on the Flipper: Settings → General → Disconnect, then OK on the confirm screen. The app tells the computer (`op=pause`) and closes. [Settings](settings.md#disconnect).

## Settings

The daemon reads `~/.config/flipper-agent-bridge/config.json` once, at start. `FZ_CONFIG` moves that file. A missing key takes its default.

A value that is not a whole number, or is out of range, is logged and the default is used.

| Key | Default | Range | What it does |
|---|---|---|---|
| `idle_disconnect_s` | 900 (15 min) | 0 to 86400 | Seconds without agent traffic before the daemon drops Bluetooth. `0` keeps the link up. |
| `session_ttl_s` | 21600 (6 h) | 300 to 604800 | A row with no update for this long is removed. |
| `permission_wait_s` | 600 (10 min) | 0 to 600 | The most seconds a Claude Code permission question stays on the Flipper. The terminal prompt shows at the same time, and an answer in either place ends the question. With the default the buttons stay until you answer. `0` means the terminal asks and the row shows Needs you. It is written into the hook command, so run `flipper-bridge setup` again after a change. |
| `night_mode` | 0 | 0 or 1 | `1` turns off sound on the Flipper between `night_start_h` and `night_end_h`. |
| `night_start_h` | 22 | 0 to 23 | The hour night mode starts, on the computer's clock. |
| `night_end_h` | 6 | 0 to 23 | The hour night mode ends. Equal to `night_start_h` means never. |

Restart the daemon after you edit the file: `flipper-bridge daemon stop`. The login service starts it again with the new values. Without the service, the next command does.

More in [Settings](settings.md#on-the-computer).

## Login service

`flipper-bridge setup` installs the service (the step `Daemon login service (restarted)`). On its own:

```sh
# install (or reinstall and restart) the service
flipper-bridge daemon install
# remove the service
flipper-bridge daemon uninstall
```

`install` stops the running daemon, kills stray `bridge.daemon` processes left from on-demand starts, then writes and loads `~/Library/LaunchAgents/com.flipper-agent-bridge.daemon.plist` (label `com.flipper-agent-bridge.daemon`). You should see `installed login service …` and the MCP URL `http://127.0.0.1:8420/mcp`.

The plist runs at login, restarts the daemon whenever it exits (`KeepAlive`), and sends stdout and stderr to `~/.config/flipper-agent-bridge/launchd.log`. That path does not follow `FZ_HOME`. The daemon's own log stays in `daemon.log`.

Once the plist exists, clients never start a daemon themselves. If port 8420 is taken at start, the daemon logs it and exits 3 so launchd restarts it.

Because of `KeepAlive`, `flipper-bridge daemon stop` only restarts the daemon. To turn the link off, use `flipper-bridge disconnect`. To remove the service, use `flipper-bridge daemon uninstall`, which prints `login service removed`, or `flipper-bridge uninstall` to remove everything.

Without the service, the HTTP endpoint exists only while a daemon is running. Agents that connect over HTTP need the service, or a daemon you started some other way.

This installer is macOS-only: without `launchctl`, `install` and `uninstall` stop with an error. On Linux, run `python -m bridge.daemon` under systemd or by hand.

## After a restart of the computer

On macOS nothing to do. The login service starts the daemon at login, the next agent message connects to the Flipper, and the rows come back from `sessions.json` ([below](#rows-after-a-restart)). The only thing a restart does not undo is `disconnect`: the link stays off until `flipper-bridge connect`.

Check it with `flipper-bridge status`.

## Rows after a restart

Every 30 seconds, when a row has changed, and once more when the daemon stops, it writes the rows it holds to `~/.config/flipper-agent-bridge/sessions.json`. Each row keeps its state, title, body, folder, stats keys, and age. The next daemon loads that file, so Files and Diff know the folder at once and the Feed still shows the body it had.

Rows already older than `session_ttl_s` are left out. A missing or damaged file is ignored.

## Disconnects

The daemon drops Bluetooth after `idle_disconnect_s` (default 15 minutes) with no hooks and no MCP calls, and with no question open. That is to save the Flipper's battery. Set `idle_disconnect_s` to `0` to stay connected: the daemon connects as soon as it starts, never drops the link for being idle, and when the link drops it reconnects and starts the app again at once.

A link that drops by itself is logged at once (`link dropped after 16m05s up`). Bluetooth is then tried again: first two scans in a row, then one scan after a delay that grows from 2 to 30 seconds. With `idle_disconnect_s` at `0` the daemon does this itself; otherwise the next hook or MCP call does.

While the Flipper is away, messages are not held up by scans: each fails at once, its row is remembered, and all rows are shown again when the link is back. A question asked while the Flipper is away is not shown: the computer asks instead. The log names the first failed attempt, then attempts 2, 4, 8, 16 and so on, then `link restored after ...`.

The app then shows a full-screen notice:

- Link lost set to a delay: "Computer link lost. Waiting N s, then closing. Back = close now."

  A bar shrinks. Back closes at once. Otherwise the app exits when the delay ends (10 s, 30 s, or 2 min).
- Link lost set to stay open: "Computer link lost. Waiting for it to come back. Back = close."

  There is no bar. The app stays until Back.

Rows are kept, so the replay after reconnect does not flicker the list empty.

The next hook or MCP call reconnects, starts the app, and replays. Expect a few seconds, or up to about 30 seconds if the Flipper is slow to advertise.

Change the two timers in [host settings](settings.md#on-the-computer).

## Remove a row

```sh
flipper-bridge remove --agent claude --project demo
# or by the exact key
flipper-bridge remove --sid claude:1a2b3c4d
```

`--sid` is the exact key from `flipper-bridge daemon status` and overrides `--agent` and `--project`. The command prints `{"removed": "<sid>"}` even if the Flipper is unreachable. The daemon forgets the session, including its feed, its outbox, and its subagent lists.

A row with no update for `session_ttl_s` (default 6 hours) is removed on its own.
