---
title: The computer
sidebar_label: The computer
description: The daemon, its files under ~/.config, settings, and the Bluetooth lifetime.
---

# The computer

The computer side is a Python 3.12 package. `uv tool install` puts `flipper-bridge` on the PATH with the built app inside the package. The daemon is the long-lived process: MCP HTTP, the Unix socket and the Bluetooth link.

```mermaid
flowchart TB
  start["Request that needs the Flipper"] --> link{"Link paused?"}
  link -->|yes| off["Fail or return at once"]
  link -->|no| up{"Link up?"}
  up -->|no| conn["Connect, start app, replay rows"]
  up -->|yes| push["Push"]
  conn --> push
  push --> idle["idle_watch every 30 s"]
  idle -->|"idle longer than idle_disconnect_s"| drop["Drop the link"]
  idle -->|"row older than session_ttl_s"| rm["Remove the row"]
  drop --> start
```

## Processes

| Process | Lifetime | Job |
|---|---|---|
| `python -m bridge.daemon` | One instance | Socket, MCP port, session list, Flipper link |
| `flipper-bridge ...` | One command | Talks to the daemon, or opens its own link for direct commands |
| `python -P -m bridge.cli hook` | Per Claude Code hook event | Reads hook JSON, calls the daemon |
| `python -P -m bridge.cli statusline` | Per status line refresh | Sends a `stats` op |
| `python -P -m bridge.hooks_cursor` | Per Cursor hook event | Same, for Cursor |
| `python -m bridge.mcp_server` | Per stdio MCP client | Proxies to the daemon |

`-P` keeps the working directory off the import path, so a project with its own `bridge` folder cannot shadow the package. HTTP MCP clients and the pi extension (`bridge/pi/flipper-bridge.ts`) connect without a bridge process.

## Starting the daemon

| Way | Behaviour |
|---|---|
| On demand | The first client call with no socket starts it. `launch`, `ir` and `nfc` commands never start it. |
| Login service | `daemon install` writes `~/Library/LaunchAgents/com.flipper-agent-bridge.daemon.plist`. Clients then wait up to 20 s for launchd. `KeepAlive` restarts the daemon, so `daemon stop` only restarts it. |
| One instance | An exclusive lock on `daemon.lock`. Port 8420 taken: exit code 3. |
| Not set up | While `uninstalled` exists or the folder does not, no client starts a daemon: `the bridge is not set up on this computer: run flipper-bridge setup`. |

## Memory

| Item | Limit | Survives a restart |
|---|---|---|
| Session rows | 8 | Yes, in `sessions.json` |
| Activity feed | 4 lines, 16 sessions | No |
| Running and finished subagents | 99 and 3 per session, 16 sessions | No |
| Outbox | 8 per session, 16 sessions | No |

## Settings

`config.json` holds the Flipper address and these keys. The daemon reads them at start. A missing, non-integer or out-of-range value uses the default. `bridge/config.py` holds the table.

| Key | Default | Range | Effect |
|---|---|---|---|
| `idle_disconnect_s` | 900 | 0-86400 | Seconds without traffic before the link drops. `0` keeps it up. |
| `session_ttl_s` | 21600 | 300-604800 | Seconds a row stays without an update |
| `permission_wait_s` | 600 | 0-600 | Longest a permission question stays on the Flipper. Read by `hooks install`. |
| `night_mode` | 0 | 0-1 | `1` sends `night=1` between the two hours |
| `night_start_h` | 22 | 0-23 | Night mode start, computer clock |
| `night_end_h` | 6 | 0-23 | Night mode end. Equal to start: never. |

## Files

The files are in `~/.config/flipper-agent-bridge/`. `FZ_HOME` moves all except `config.json` and `launchd.log`. `FZ_CONFIG` moves `config.json`. The folder is `0700`. `config.json`, `sessions.json` and `daemon.log` are `0600`.

| File | Role |
|---|---|
| `config.json` | Flipper address, name and the settings |
| `sessions.json` | The rows, saved every 30 s when changed and at shutdown |
| `bridge.sock` | Unix socket, `0600` |
| `daemon.pid`, `daemon.lock` | Pid and the one-instance lock |
| `paused` | Marker. The link stays off while it exists. `disconnect` writes it. `connect` and `setup` delete it. |
| `uninstalled` | Marker. No daemon starts while it exists. `uninstall` writes it. `setup`, `daemon install` and `connect` delete it. |
| `daemon.log`, `launchd.log` | Daemon log and login service output |
| `launch.json`, `runs/` | Launch templates and run logs |
| `ir.json`, `tags.json` | Infrared mappings, NFC tags and badge rules |
| `cursor-replies/` | The last Cursor answer per conversation, until its `stop` hook reads it |

## Bluetooth lifetime

| Event | Behaviour |
|---|---|
| First request | Connects, starts the app on the first message, replays the rows |
| Connect | One attempt at a time. After a failure the Flipper counts as away: pushes fail at once and wait 2, 4, 8, 16, then 30 s between scans. |
| Idle | After `idle_disconnect_s` with no request and no open question, the link drops. The next call reconnects, in a few seconds up to about 30. |
| `idle_disconnect_s` is `0` | Connects at start. `link_watch` restores the link and the app. |
| Pause | `disconnect` (the `pause` op) or Disconnect on the Flipper (`op=pause`) closes the app and the link and writes `paused`. Rows are kept. Nothing connects until `connect` (the `resume` op). |
| Row expiry | Every 30 s, rows older than `session_ttl_s` are removed. This catches a session whose end hook never ran. |

## CLI commands

| Kind | Commands | Link |
|---|---|---|
| Daemon | `notify`, `ask`, `remove`, `daemon status\|start\|stop`, `hook`, `statusline`, `settings`, `messages`, `connect` | Shared. Starts the daemon. |
| Daemon, must be running | `status`, `disconnect`, `launch run\|runs`, `ir send\|learn\|remotes\|reload`, `nfc learn` | Shared. `install` and `device-log` use a running daemon. |
| Setup | `hooks`, `statusline install\|uninstall\|show`, `pi`, `daemon install\|uninstall`, `setup`, `uninstall`, edits of `launch`, `ir`, `nfc` | None |
| Direct | `scan`, `ping`, `info`, `alert`, `send`, `press`, `screen`, `ls`, `read`, `write`, `start`, `exit` | Own link. Refused while the daemon holds it, unless `--force`. |

Server details: [MCP server](mcp.md).
