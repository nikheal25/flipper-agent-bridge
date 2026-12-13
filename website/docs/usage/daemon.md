---
title: The daemon
sidebar_label: The daemon
description: Status, logs, turning the link off, idle disconnect, and the macOS login service.
---

# The daemon

The daemon holds the Bluetooth link to the Flipper. On macOS, `flipper-bridge setup` installs a [login service](#login-service) that starts it at every login. How it is built: [The computer](../architecture/host.md).

## Check it

```sh
# three lines: link, rows, who runs the daemon (--json: everything)
flipper-bridge status
# the end of daemon.log: 40 lines (-n LINES), -f follows
flipper-bridge log
```

```text
link: up (Flipper Xxxxxx, app running)
rows: 2, open questions: 0
daemon: running (login service)
```

`link:` is `up`, `idle (the next message connects)`, `down (<why>)`, or `off (disconnected by you)`. `status` does not connect to the Flipper; `ping` does.

`flipper-bridge daemon status` prints everything the daemon reports as JSON. The fields that matter:

| Field | Meaning |
|---|---|
| `link` | `up`, `idle`, `down`, or `paused` (you turned the link off). |
| `down_for_s`, `attempts`, `last_error`, `hint` | Why the link is down and what to check. |
| `sessions` | The rows the daemon holds. |
| `mcp_url` | `http://127.0.0.1:8420/mcp` |
| `settings` | The effective [host settings](settings.md#daemon-settings-configjson). |
| `inputs` | How many tags, badge rules and IR events and keys are mapped. |
| `managed_by` | `started on demand` or `login service`. Added by the CLI. |

## Start and stop

```sh
flipper-bridge daemon start
flipper-bridge daemon stop
flipper-bridge daemon log
```

`start` kills leftover `bridge.daemon` processes with no socket, starts the daemon and prints its status. `stop` removes the socket and pid files. Under the login service, `stop` only restarts the daemon. To turn the link off, use `disconnect`.

## Turn the link off and on

```sh
# Bluetooth off, and it stays off until you connect
flipper-bridge disconnect
# on again, and connect now (exit 1 if the Flipper is not found)
flipper-bridge connect
```

`disconnect` closes the app on the Flipper, then the link. It survives a daemon restart and a computer restart (the `paused` marker file). `setup` also ends it. While the link is off, direct commands such as `scan`, `ping` and `send` work without `--force`.

| What | While the link is off |
|---|---|
| Hooks and the pi extension | They run, send nothing, and remember the rows. Rows show when you connect. |
| A question | Returns at once, so the terminal asks. |
| MCP tools | Error: `the link is off: run flipper-bridge connect`. `flipper_ir_send` answers `ok: false`; `flipper_nfc_wait_tap` returns `paused: true`. |
| `ir learn`, `nfc learn` | Fail at once with that text. |
| `status` | `link: off` (JSON: `paused`). |

You can also do it on the Flipper: Settings, General, Disconnect. See [Settings](settings.md#on-the-flipper).

## Host settings

The daemon reads `config.json` once at start: `idle_disconnect_s`, `session_ttl_s`, `permission_wait_s`, and the night mode keys. See [Settings](settings.md#daemon-settings-configjson).

## Login service

```sh
# install (or reinstall and restart) the service
flipper-bridge daemon install
# remove the service
flipper-bridge daemon uninstall
```

`install` stops the running daemon, then writes and loads `~/Library/LaunchAgents/com.flipper-agent-bridge.daemon.plist`. The plist runs the daemon at login, restarts it whenever it exits (`KeepAlive`), and logs stdout and stderr to `~/.config/flipper-agent-bridge/launchd.log`. The daemon's own log is `daemon.log`.

With the plist present, clients never start a daemon themselves. Without it, the HTTP endpoint exists only while a daemon runs. If port 8420 is taken, the daemon logs it and exits 3.

The installer is macOS-only. On Linux, run `python -m bridge.daemon` under systemd or by hand.

After a computer restart nothing needs doing: the service starts the daemon, the next agent message connects, and the rows return from `sessions.json`. Only `disconnect` survives.

## Rows after a restart

Every 30 seconds, when a row changed, and when the daemon stops, it writes its rows to `sessions.json`. Each keeps its state, title, body, folder, stats and age. Rows older than `session_ttl_s` are left out. A missing or damaged file is ignored.

## Disconnects

After `idle_disconnect_s` (default 15 minutes) with no hooks, no MCP calls and no open question, the daemon drops Bluetooth. The next hook or MCP call reconnects, starts the app and replays the rows, in a few seconds, up to about 30 if the Flipper is slow to advertise.

With `idle_disconnect_s` at `0` the daemon connects at start and never drops the link for being idle.

When the link drops by itself, the daemon logs it (`link dropped after 16m05s up`) and retries: two scans in a row, then one scan after a delay that grows from 2 to 30 seconds. While the Flipper is away, messages fail at once and their rows are kept. A question is not shown: the computer asks instead.

The app shows a full-screen notice, set by Link lost:

| Link lost | Notice |
|---|---|
| `10s`, `30s`, `2m` | `Computer link lost. Waiting N s, then closing. Back = close now.` A bar shrinks, then the app exits. |
| `stay` | `Computer link lost. Waiting for it to come back. Back = close.` |

## Remove a row

```sh
flipper-bridge remove --agent claude --project demo
# or by the exact key from `daemon status`
flipper-bridge remove --sid claude:1a2b3c4d
```

It prints `{"removed": "<sid>"}` even if the Flipper is unreachable, and the daemon forgets the session's feed, outbox and subagent lists. Rows with no update for `session_ttl_s` go on their own. To remove every row, use `flipper-bridge reset`.
