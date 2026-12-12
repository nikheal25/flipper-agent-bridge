---
title: MCP server
sidebar_label: MCP server
description: HTTP tools call the device in-process. Stdio tools proxy over the socket.
---

# MCP server

The daemon is an MCP server named `flipper`. HTTP clients call the device directly, and stdio clients go through the socket.

```mermaid
sequenceDiagram
  participant A as Agent
  participant H as HTTP /mcp
  participant P as stdio proxy
  participant S as bridge.sock
  participant D as BridgeDevice

  A->>H: flipper_ask
  H->>D: ask()
  D-->>A: index, label
  A->>P: flipper_notify
  P->>S: op notify
  S->>D: notify()
  D-->>A: shown, sid
```

## HTTP

`Daemon.serve_mcp` runs streamable HTTP as a task in the daemon.

| Property | Value |
|---|---|
| URL | `http://127.0.0.1:8420/mcp` |
| Bind | `127.0.0.1`. `FZ_MCP_PORT` changes the port. |
| Auth | None. Only the `Host` and `Origin` of the loopback address are accepted. |
| Mode | `stateless_http=True`, `json_response=True` |
| Port taken | The daemon exits with code 3. launchd restarts it. |

An HTTP tool calls a `BridgeDevice` method. No line goes over `bridge.sock`.

## Stdio

`python -m bridge.mcp_server` builds the same tools on `DaemonProxy`. Each call goes through `client.request` to the socket and starts the daemon when it is down. For `flipper_ask`, the daemon watches the socket: if the client exits, the question leaves the Flipper.

## What each path reaches

| Item | HTTP | Stdio |
|---|---|---|
| Session rows, open question, link | Yes | Yes |
| Activity feed, subagent lists, outbox, `fire` | No | Socket ops only |
| `flipper_status` extras (`mcp_url`, `pid`, `settings`, `inputs`) | No | Yes |

`flipper_notify` never sets `sid`, `quiet` or `activity`. `BridgeDevice` picks the newest row with the same `agent` and `project`, or creates `agent:project`. The body you pass is the body on the screen.

## Behaviours

| Case | Result |
|---|---|
| Link paused | Tools that need the Flipper fail with ``the link is off: run `flipper-bridge connect` ``. `flipper_ask` returns `paused: true` at once. |
| Another app open (`flipper_open_app`) | `flipper_ask` returns `busy: true` at once. |
| Question open | `flipper_press`, `flipper_open_app`, `flipper_close_app` are refused. |
| HTTP ask | Ends on a button, `timeout_s`, a link drop, an app close, or daemon stop. |

`flipper_screenshot` turns the 128x64 frame into a PNG at 4x. `flipper_alert` calls the firmware alert and leaves the row alone. Cursor hooks put no permission question on the Flipper: [Agent hooks](agent-hooks.md#cursor).

Client setup: [MCP](../usage/mcp.md). Arguments: [MCP tools](../reference/mcp-tools.md).
