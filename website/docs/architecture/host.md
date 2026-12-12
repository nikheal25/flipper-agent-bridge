---
title: The computer
sidebar_label: The computer
description: The daemon, the socket, MCP, and the files under ~/.config.
---

# The computer

The computer side is a Python 3.12 package. `uv tool install` puts `flipper-bridge` on your PATH, with the built Flipper app inside the package. In a clone, `uv sync` creates `.venv` and `./flipper-bridge` runs `python -m bridge.cli` inside it. The long-lived process is the daemon: MCP HTTP, the Unix socket, and the Bluetooth link.

```mermaid
sequenceDiagram
  participant Caller as Hook, flipper-bridge, or stdio MCP
  participant Client as client.py
  participant Run as Daemon.run
  participant Lock as daemon.lock
  participant Sock as bridge.sock
  participant HTTP as serve_mcp

  Caller->>Client: request
  alt Login service plist is present
    Client->>Sock: wait up to 20s
  else Socket is missing
    Client->>Run: spawn python -m bridge.daemon
  end
  Run->>Lock: exclusive flock
  Run->>Sock: listen, mode 0600
  Run->>HTTP: 127.0.0.1:8420/mcp
  Note over Run,HTTP: Bluetooth stays down until a call needs the Flipper, unless idle_disconnect_s is 0
```

A second daemon blocks on `daemon.lock` until the first exits, then takes the socket and the port. If port 8420 is taken, `serve_mcp` stops the process with exit code 3. Under launchd that exit is a restart.

## Processes

| Process | When it exists | What it does |
|---|---|---|
| `flipper-bridge …` | One command | Talks to the daemon, or opens its own Bluetooth link for direct commands. |
| `python -m bridge.daemon` | One instance | Owns the socket, the MCP port, the session list, and the Flipper link. |
| `python -P -m bridge.cli hook` | One per Claude Code hook event | Reads hook JSON on stdin, calls the daemon, exits 0. |
| `python -P -m bridge.cli statusline` | One per Claude Code status line refresh | Reads the status JSON on stdin, sends a `stats` op, prints the line. |
| `python -P -m bridge.hooks_cursor` | One per Cursor hook event | Same idea, Cursor's event names and JSON answers. |
| `python -m bridge.mcp_server` | One per stdio MCP client | Proxies tool calls to the daemon over the socket. |

`-P` keeps the working directory off Python's import path, so a project with its own `bridge` folder cannot shadow the package. From a clone the command also carries `PYTHONPATH=<clone>`. The login service runs `<python> -P -m bridge.daemon` when installed with `uv tool`, and without `-P` from a clone.

HTTP MCP clients do not spawn a bridge process. They POST to the daemon. The pi extension (`bridge/pi/flipper-bridge.ts`) runs inside pi's own process and writes to the socket directly.

## How the daemon starts

`bridge/client.py` starts a daemon when the socket is missing, unless a login service already owns it or the bridge is not set up. The bridge is not set up while `~/.config/flipper-agent-bridge/uninstalled` exists or the folder does not: no client starts a daemon, the daemon refuses to start, and the call fails with `the bridge is not set up on this computer: run flipper-bridge setup`. `flipper-bridge setup`, `daemon install` and `connect` end that state; `daemon start` does not.

- **On demand.** The first `flipper-bridge notify`, `flipper-bridge ask`, `flipper-bridge daemon start`, hook, status line, or stdio MCP call starts it. In a clone, the pi extension runs `daemon start` once when it finds no socket. The daemon stays up until `flipper-bridge daemon stop`, or until it exits. `flipper-bridge launch`, `flipper-bridge ir`, and `flipper-bridge nfc` never start it.
- **Login service.** `flipper-bridge daemon install` (and `setup`) writes `~/Library/LaunchAgents/com.flipper-agent-bridge.daemon.plist`. launchd starts it at login, so after a restart of the computer the daemon is back, and the next agent message connects to the Flipper. After the plist exists, clients wait up to 20 seconds for that daemon. They do not start a second one.
- **Stopping it.** launchd restarts the daemon if it exits (`KeepAlive`), so `flipper-bridge daemon stop` only restarts it. Use `flipper-bridge disconnect` to turn the link off, and `flipper-bridge daemon uninstall` to remove the service.

A single instance holds an exclusive lock on `daemon.lock`. A second daemon waits on the lock, then takes the socket and the port. If port 8420 is already taken, the daemon logs that and exits with code 3. Under launchd, that exit is a restart.

## What the daemon keeps in memory

| Memory | Limit | Lost when the daemon exits |
|---|---|---|
| Session rows | 8 | No. They are saved to `sessions.json` and loaded at the next start. |
| Activity feed | last 4 lines, 16 sessions | Yes. The body on the row is saved with the row. |
| Running subagents | 99 per session, 16 sessions | Yes |
| Finished subagents | last 3 per session, 16 sessions | Yes |
| Queue outbox | newest 8 messages per session, 16 sessions | Yes. `SessionEnd` and `flipper-bridge remove` drop that session's outbox. |
| Open question | one wait at a time per asker | The wait ends on a button, a timeout, the asker disconnecting, or the link dropping. |

Host settings and the Flipper's Bluetooth address are durable computer state. They live in `config.json`, not in the daemon's memory.

## Settings

`config.json` holds the Flipper's address and these keys. The daemon reads them once, at start. A missing key takes its default. A value that is not a whole number, or is out of range, is logged and the default is used. One table in `bridge/config.py` holds them all.

| Key | Default | Range | What it does |
|---|---|---|---|
| `idle_disconnect_s` | 900 | 0 to 86400 | Seconds without agent traffic before the daemon drops Bluetooth. `0` keeps the link up. |
| `session_ttl_s` | 21600 | 300 to 604800 | Seconds a row stays without an update. |
| `permission_wait_s` | 0 | 0 to 600 | Seconds a Claude Code permission question also stays on the Flipper as Allow / Deny. `0` means it is only shown. Read by `flipper-bridge hooks install`, not by the daemon. |
| `night_mode` | 0 | 0 to 1 | `1` sends `night=1` to the app between the two hours below, so it plays no sound. |
| `night_start_h` | 22 | 0 to 23 | Hour night mode starts, on the computer's clock. |
| `night_end_h` | 6 | 0 to 23 | Hour night mode ends. Equal to `night_start_h` means never. |

## Files

All of these are under `~/.config/flipper-agent-bridge/`. `FZ_HOME` moves every file below except `config.json` and `launchd.log`. `FZ_CONFIG` overrides the config file path. `launchd.log` is always in `~/.config/flipper-agent-bridge/`.

| File | Role |
|---|---|
| `config.json` | Saved Flipper address and name, plus the [settings](#settings). |
| `sessions.json` | The rows, written every 30 seconds when one changed and again on shutdown, and loaded at the next start. |
| `bridge.sock` | Unix socket, mode `0600`. JSON lines in, JSON lines out. The folder is mode `0700`; `config.json`, `sessions.json` and `daemon.log` are `0600`. |
| `daemon.pid` | Pid of the running daemon. |
| `daemon.lock` | Exclusive lock. One daemon. |
| `paused` | Empty marker file. While it exists the link stays off, also across a daemon restart and a restart of the computer. `flipper-bridge disconnect` writes it, `flipper-bridge connect` (and `setup`) deletes it. |
| `uninstalled` | Empty marker file. While it exists, or the folder does not, no client starts a daemon and the daemon refuses to start. `flipper-bridge uninstall` writes it first; `setup`, `daemon install` and `connect` delete it. `uninstall --purge` removes it with the folder, and keeps it when the folder stays for files that are not the bridge's. |
| `daemon.log` | Daemon log. `flipper-bridge log` and `flipper-bridge daemon log` print the tail. |
| `launchd.log` | stdout and stderr of the login service. |
| `launch.json`, `runs/` | Launch templates, and the log of each run. |
| `ir.json` | Infrared mappings and learned remote keys. |
| `tags.json` | NFC tags and badge rules. |
| `cursor-replies/` | The last Cursor answer per conversation, until its `stop` hook reads it. |

## Bluetooth lifetime

```mermaid
flowchart TB
  idle["idle_watch every 30s"] --> ttl{"Row older than session_ttl_s?"}
  ttl -->|yes, link up| drop["remove on the Flipper"]
  ttl -->|yes, link down| forget["forget in memory"]
  ttl -->|no| mode{"idle_disconnect_s is 0?"}
  mode -->|yes| keep["link_watch keeps the link: nothing to do here"]
  mode -->|no| quiet{"Connected, no open question, idle longer than idle_disconnect_s?"}
  quiet -->|yes| disc["disconnect Bluetooth"]
  quiet -->|no| idle
  keep --> idle
  disc --> next["Next hook or MCP call"]
  next --> again["connect, start app, replay rows"]
  pause["pause: flipper-bridge disconnect, or Disconnect on the Flipper"] --> off["link paused: nothing connects"]
  off -->|"flipper-bridge connect"| again
```

The daemon connects on the first request that needs the Flipper, and starts the app on the first message it sends to the app (`notify`, `ask`, `remove`, and the other row updates). With `idle_disconnect_s` set to `0` it connects at start instead, and a second loop, `link_watch`, brings the link and the app back: at once when the link drops, then after a delay that grows from 2 to 30 seconds while the Flipper is away.

There is one connect attempt at a time (`BridgeDevice.connect`); callers that arrive during a scan wait for it. After a failed attempt the Flipper counts as away: until the retry delay is over every push fails at once with `NotFound`, and the rows are replayed when the link is back.

After `idle_disconnect_s` seconds with no requests and no open question (default 900, 15 minutes; `0` means never for idle) it drops the link. The Flipper shows Disconnected and then closes, unless Link lost is set to stay open. The next hook or MCP call reconnects. That takes a few seconds, or up to about 30 seconds if the Flipper is slow to advertise. The daemon starts the app again and replays the rows it still remembers. Those rows are also on disk in `sessions.json`, so a daemon restart still knows each session's folder and the body that was on the Feed.

**Pause.** `flipper-bridge disconnect` (the `pause` op), or Disconnect in the Flipper's Settings (`op=pause`), closes the link and writes the `paused` file. From the computer the app on the Flipper is closed first, so the Flipper is free at once; with Disconnect on the Flipper the app closes itself. The daemon reads the marker again after it has the lock, so a disconnect made while a second daemon waited is kept. While paused, `link_watch` and the idle logic connect nothing, a hook's rows are remembered and shown on reconnect, a question returns at once so the terminal's own prompt asks, and `status` shows `link: "paused"`. `flipper-bridge connect` (the `resume` op) deletes the file, connects now (a retry delay left by earlier failures is dropped), starts the app and replays the rows. A disconnect that lands while a connect is in progress wins.

Every 30 seconds the daemon removes sessions with no update for `session_ttl_s` (default 6 hours). That catches a session whose end hook never ran.

## Two kinds of CLI command

**Daemon commands** go through the socket and keep the shared link: `notify`, `ask`, `remove`, `daemon status|start|stop`, `hook`, `statusline` (with no action), `settings`, `messages`, `connect`. They start the daemon when it is not running. `status` and `disconnect` talk to a running daemon; `disconnect` writes the `paused` file by itself when there is none, and `log` reads `daemon.log`. `launch run|runs`, `ir send|learn|remotes|reload`, and `nfc learn` also go through the socket, but refuse when the daemon is not running. While the link is off, `ir send` answers `ok: false`, and `ir learn` and `nfc learn` fail at once, with `the link is off: run flipper-bridge connect`. `install` and `device-log` use the daemon when it is already running.

**Setup commands** write files on the computer and do not use the link: `hooks`, `statusline install|uninstall|show`, `pi`, `daemon install|uninstall` (which also load or unload the login service), and the editing commands of `launch`, `ir`, and `nfc`. `setup` runs every install and update step, including the login service and the app upload. `uninstall` reverses all of it.

**Direct commands** open their own link: `scan`, `ping`, `info`, `alert`, `send`, `press`, `screen`, `ls`, `read`, `write`, `start`, `exit`. They refuse only while the daemon runs and the link is on, unless you pass `--force`. After `flipper-bridge disconnect` they work with no `--force`.

## MCP inside the daemon

The daemon serves streamable HTTP MCP at `http://127.0.0.1:8420/mcp`. The bind is loopback only. There is no authentication. `FZ_MCP_PORT` changes the port. Tools call `BridgeDevice` in-process, so an HTTP client does not take the Unix socket.

`python -m bridge.mcp_server` serves the same tools over stdio and forwards every call through the socket, starting the daemon if needed.

With `idle_disconnect_s` set to `0`, the daemon connects at start, so Bluetooth is up before the first MCP call.

Details of each tool are in [MCP tools](../reference/mcp-tools.md). Client setup is in [MCP](../usage/mcp.md).
