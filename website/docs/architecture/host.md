---
title: The computer side
sidebar_label: The computer side
description: The daemon, its files under ~/.config, its settings, and when the Bluetooth link connects and disconnects.
---

# The computer side

The computer side is a Python 3.12 package. `uv tool install` adds `flipper-bridge` to the PATH. The package includes the built Flipper app. The daemon is the only process that runs all the time. It runs the MCP server and the Unix socket, and it holds the Bluetooth link.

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

The daemon runs all the time. Each other process runs for a short time or belongs to one agent.

| Process | Lifetime | Job |
|---|---|---|
| `python -m bridge.daemon` | One instance | Socket, MCP port, session list, Flipper link |
| `flipper-bridge ...` | One command | Sends a request to the daemon. A direct command opens its own link. |
| `python -P -m bridge.cli hook` | One for each Claude Code hook event | Reads hook JSON, calls the daemon |
| `python -P -m bridge.cli statusline` | One for each status line refresh | Sends a `stats` op |
| `python -P -m bridge.hooks_cursor` | One for each Cursor hook event | Reads hook JSON from Cursor, calls the daemon |
| `python -m bridge.mcp_server` | One for each AI agent on stdio | Sends each call to the daemon |

:::note
`-P` keeps the working directory off the import path, so a `bridge` folder in your project cannot replace the package.
:::

AI agents that use HTTP do not need a separate bridge process. The pi extension (`bridge/pi/flipper-bridge.ts`) does not need one either.

## Starting the daemon

A client call or the login service starts the daemon.

| Way | Behavior |
|---|---|
| On demand | If there is no socket, the first client call starts the daemon. `launch`, `ir` and `nfc` commands never start it. |
| Login service | `daemon install` writes `~/Library/LaunchAgents/com.flipper-agent-bridge.daemon.plist`. |
| One instance | A lock on `daemon.lock` allows only one daemon. A second daemon waits until the first one exits. If another program uses port 8420, the daemon exits with code 3. |
| Not set up | If the `uninstalled` file exists, or the folder does not exist, no client starts a daemon. The client reports: `the bridge is not set up on this computer: run flipper-bridge setup`. |

With the login service installed:

- Clients wait up to 20 s for launchd to start the daemon.
- With `KeepAlive`, launchd starts the daemon again after it stops. Therefore, `daemon stop` only restarts the daemon.

## Memory

The daemon limits the data that it keeps.

| Item | Limit | Survives a restart |
|---|---|---|
| Session rows | 8 | Yes, in `sessions.json` |
| Activity feed | 4 lines, 16 sessions | No |
| Running and finished subagents | 99 and 3 per session, 16 sessions | No |
| Saved messages that wait for an agent | 8 per session, 16 sessions | No |
| Session folders, for the Files and Diff tabs | 16 sessions | Yes, in `sessions.json` |

## Settings

`config.json` holds the Flipper address and these keys. The daemon reads them when it starts. If a value is missing, not an integer or out of range, the daemon uses the default. `bridge/config.py` defines the keys.

| Key | Default | Range | Effect |
|---|---|---|---|
| `idle_disconnect_s` | 900 | 0-86400 | The link drops after this many seconds without traffic. With `0`, the link stays connected. |
| `session_ttl_s` | 21600 | 300-604800 | The daemon removes a row after this many seconds without an update. |
| `permission_wait_s` | 600 | 0-600 | Maximum time that a permission question stays on the Flipper. `hooks install` reads it. |
| `night_mode` | 0 | 0-1 | With `1`, the daemon sends `night=1` between the start hour and the end hour. |
| `night_start_h` | 22 | 0-23 | The hour when night mode starts, on the computer clock |
| `night_end_h` | 6 | 0-23 | The hour when night mode ends. If it equals the start hour, night mode never starts. |

## Files

The files are in `~/.config/flipper-agent-bridge/`. `FZ_HOME` changes the location of all files except `config.json`. `FZ_CONFIG` changes the location of `config.json`. The folder has mode `0700`. `config.json`, `sessions.json` and `daemon.log` have mode `0600`.

| File | Role |
|---|---|
| `config.json` | Flipper address, name and the settings |
| `sessions.json` | The rows. The daemon saves them every 30 s while there are rows, and at shutdown. |
| `bridge.sock` | Unix socket, `0600` |
| `daemon.pid`, `daemon.lock` | Pid and the one-instance lock |
| `paused` | A marker file. The link stays off while it exists. |
| `uninstalled` | A marker file. No daemon starts while it exists. |
| `daemon.log`, `launchd.log` | Daemon log and login service output |
| `launch.json`, `runs/` | Launch templates and run logs |
| `ir.json`, `tags.json` | Infrared mappings, NFC tags and badge rules |
| `cursor-replies/` | The last Cursor answer per conversation, until its `stop` hook reads it |

These commands write and delete the two marker files:

| File | Written by | Deleted by |
|---|---|---|
| `paused` | `disconnect` | `connect`, `setup` |
| `uninstalled` | `uninstall` | `setup`, `daemon install`, `connect` |

## Bluetooth lifetime

The daemon connects, disconnects and reconnects the link when these events occur.

| Event | Behavior |
|---|---|
| First request | The daemon connects, starts the app on the first message and sends the saved rows again |
| Connect | The daemon makes one connection attempt at a time. |
| Idle | If there is no request and no open question for `idle_disconnect_s`, the link drops. The next call connects again. The new connection takes from a few seconds to about 30 seconds. |
| `idle_disconnect_s` is `0` | The daemon connects when it starts. `link_watch` restores the link and the app, and scans again without a new message. |
| Pause | `disconnect` (the `pause` op) or Disconnect on the Flipper (`op=pause`) turns the link off. |
| Row expiry | Every 30 s, `idle_watch` in the daemon removes rows older than `session_ttl_s`. This removes sessions whose end hook never ran. |

A connection attempt has these rules:

- The first attempt scans two times.
- After a failure, the daemon marks the Flipper as away and waits 4, 8, 16, then 30 s before the next scan.
- During the wait, new messages fail immediately, but the daemon keeps their rows.
- After the wait, the next message starts a new scan.

A pause has these effects:

- The daemon closes the app and the link, and writes `paused`.
- The daemon keeps the rows.
- The daemon does not connect again until you run `connect` (the `resume` op).

## CLI commands

CLI commands differ in how they use the Bluetooth link.

| Kind | Commands | Link |
|---|---|---|
| Daemon | `notify`, `ask`, `remove`, `test`, `daemon start`, `hook`, `statusline`, `settings`, `messages`, `connect` | Uses the daemon link. Starts the daemon if it does not run. |
| Daemon, must be running | `launch run\|runs`, `ir send\|learn\|remotes\|reload`, `nfc learn` | Uses the daemon link. Stops with an error if no daemon runs. |
| Daemon, optional | `status`, `daemon status\|stop`, `disconnect`, `reset`, `log` | Never starts the daemon. |
| Daemon or direct | `install`, `device-log` | Uses the daemon link if a daemon runs. If not, the command opens its own link. |
| Setup | `setup`, `uninstall`, `daemon install\|uninstall` | `setup` starts the daemon and installs the app through it. `uninstall` deletes the app through the daemon, or over its own link if no daemon runs. `daemon install` starts the daemon. |
| Files only | `hooks`, `statusline install\|uninstall\|show`, `pi`, edits of `launch`, `ir`, `nfc` | Changes files on the computer. Only `ir on` uses the daemon, if one runs, to check the signal. |
| Direct | `scan`, `ping`, `info`, `alert`, `send`, `press`, `screen`, `ls`, `read`, `write`, `start`, `exit` | Opens its own link. If a daemon runs and the link is not paused, the command stops unless you add `--force`. |

The commands of the kind "Daemon, optional" behave as follows:

- Without a daemon, `status` reports that no daemon runs.
- Without a daemon, `disconnect` writes `paused`.
- Without a daemon, `reset` deletes the saved rows. If a daemon runs, `reset` also stops it.
- `log` only reads `daemon.log`.

For details of the MCP server, see [MCP server](mcp.md).
