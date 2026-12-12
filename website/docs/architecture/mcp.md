---
title: MCP server
sidebar_label: MCP server
description: The daemon is an MCP server. HTTP calls the device in-process. Stdio proxies over the socket.
---

# MCP server

The daemon is an MCP server named `flipper`. Agents connect to it. Hooks are a second door into the same process, not a replacement for MCP.

`Daemon.serve_mcp` builds the server with `build_server(self.dev, ...)`, passing in-process launch, infrared and NFC helpers too, and runs streamable HTTP:

| Property | Value |
|---|---|
| URL | `http://127.0.0.1:8420/mcp` |
| Bind | `127.0.0.1` only. `FZ_MCP_PORT` changes the port. |
| Auth | none |
| Mode | `stateless_http=True`, `json_response=True` |
| Lifetime | The HTTP server is a task inside `Daemon.run`. It exists only while that process is alive. |
| Bluetooth | Not opened at startup. The first tool that needs the Flipper connects. With `idle_disconnect_s` at `0` the daemon connects at start instead. While the link is paused (`flipper-bridge disconnect`) nothing connects: the tools that need the Flipper fail with `the link is off: run flipper-bridge connect`. |

If the port is already taken, uvicorn returns, `serve_mcp` sets exit code 3, and the daemon stops. launchd then restarts it.

How to point Claude Code, Cursor, or Codex at the URL is in [Using MCP](../usage/mcp.md). The argument list is in [MCP tools](../reference/mcp-tools.md).

## HTTP: the tool runs inside the daemon

```mermaid
sequenceDiagram
  participant Agent
  participant HTTP as MCP HTTP /mcp
  participant Dev as BridgeDevice
  participant BLE as Flipper RPC
  participant App as Flipper app

  Agent->>HTTP: flipper_ask
  HTTP->>Dev: ask()
  Dev->>BLE: App.DataExchange text
  BLE->>App: op=show state=ask
  App-->>BLE: id, index, label
  BLE-->>Dev: unsolicited data
  Dev-->>HTTP: result dict
  HTTP-->>Agent: index and label
```

`flipper_notify`, `flipper_ping`, `flipper_end_session`, `flipper_alert`, `flipper_screenshot`, and `flipper_device_log` take the same road: the tool function calls a `BridgeDevice` method. There is no JSON line on `bridge.sock` for that call.

`flipper_status` on this path returns `BridgeDevice.status`: connected, name, address, `app_running`, open questions, sessions, and the link fields (`link`, `down_for_s`, `last_error`, `hint`, ...). It does not add `mcp_url`, `pid`, `settings`, or `inputs`. Those fields are added only in `Daemon.dispatch` for the socket `status` op.

## Stdio: a proxy in front of the socket

Clients that can only spawn a process run `python -m bridge.mcp_server`. `main` builds the same tools on a `DaemonProxy`, `DaemonLaunch`, `DaemonIr` and `DaemonNfc`; the launch, infrared and NFC tools exist because those helpers are passed in. Every method calls `client.request`, which writes one JSON line to `bridge.sock` and starts the daemon if it is down.

```mermaid
sequenceDiagram
  participant Agent
  participant Proxy as mcp_server stdio
  participant Sock as bridge.sock
  participant Dispatch as Daemon.dispatch
  participant Dev as BridgeDevice

  Agent->>Proxy: flipper_notify
  Proxy->>Sock: op notify
  Sock->>Dispatch: JSON line
  Dispatch->>Dev: notify()
  Dev-->>Dispatch: shown, sid
  Dispatch-->>Proxy: ok result
  Proxy-->>Agent: shown, sid
```

For `flipper_ask`, `Daemon.handle` does not just dispatch. `_dispatch_until_gone` waits on the socket at the same time. If the client process exits, the ask is cancelled and the question leaves the Flipper. HTTP asks have no socket to watch. They end on a button, on `timeout_s`, when the link drops or the app closes, or when the daemon stops.

`flipper_status` over stdio goes through `dispatch`, so the dict includes `mcp_url`, `pid`, `settings`, and `inputs` as well as the device fields.

## What a tool can reach

```mermaid
flowchart LR
  subgraph both [Both MCP paths]
    rows["Session rows"]
    ask["Open question"]
    link["Bluetooth link"]
  end

  subgraph socketOnly [Socket path only]
    feed["Activity feed"]
    subs["Subagent lists"]
    box["Queue outbox"]
    fire["Fire-and-forget"]
  end

  http["HTTP tool"] --> both
  stdio["Stdio tool"] --> both
  hook["Hook or flipper-bridge"] --> both
  hook --> socketOnly
  stdio --> socketOnly
```

The feed, the subagent lists, and the outbox are fields on `Daemon`, not on `BridgeDevice`. `flipper_notify` never sets `activity`, `quiet`, or `sid`. The body you pass is the body on the screen. The row is chosen by `BridgeDevice._sid_for`: the newest remembered row with the same `agent` and `project`, or else `agent:project`.

Hooks are the clients that set `sid`, `quiet`, `ev`, and `activity`. That is why a Claude Code session can show the last four tool calls, and an MCP notify shows the title and body you sent.

## Tools and the method they call

```mermaid
flowchart LR
  status["flipper_status"] --> st["status"]
  ping["flipper_ping"] --> pg["ping"]
  notify["flipper_notify"] --> nf["notify"]
  ask["flipper_ask"] --> ak["ask"]
  endSess["flipper_end_session"] --> rm["remove"]
  alert["flipper_alert"] --> al["alert"]
  shot["flipper_screenshot"] --> sc["screenshot"]
  log["flipper_device_log"] --> dl["device_log"]
```

The other tools (`flipper_open_app`, `flipper_press`, `flipper_close_app`, `flipper_ls`, `flipper_read_file`, `flipper_write_file`, `flipper_launch_*`, `flipper_ir_*`, `flipper_nfc_wait_tap`, `flipper_tags`) follow the same split: device methods on HTTP, socket ops (`app_open`, `press`, `app_close`, `storage_*`, `launch_*`, `ir_*`, `nfc_*`) on stdio.

On HTTP those names are `BridgeDevice` methods. On stdio they are `DaemonProxy` methods, which send the socket ops `status`, `ping`, `notify`, `ask`, `remove`, `alert`, `screen`, and `device_log`.

`flipper_screenshot` turns the raw 128×64 frame into a PNG at 4× (`decode_frame` and `frame_png` in `cli.py`). `flipper_alert` calls the firmware audiovisual alert and does not change the session row. `flipper_device_log` reads `/ext/apps_data/agent_bridge/log.txt` over the same link, and the rotated `log.1.txt` when `max_kb` reaches past the start of `log.txt`.

`flipper_notify` is never quiet. It may open the session screen (the Open alerts setting decides; by default only from the home list). The device applies the Update alert for `state` `running`, which is off by default. `done`, `failed`, and `idle` map to Done, Failed, and Needs you.

## Cursor and this server

The Cursor hooks put no permission question on the Flipper, for this server or any other. Cursor asks on the computer. Each MCP call shows on the row and in the Feed. See [Cursor](../usage/cursor.md).
