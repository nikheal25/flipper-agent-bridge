---
title: MCP server
sidebar_label: MCP server
description: Over HTTP, the daemon runs each tool call directly. Over stdio, each tool call goes through the daemon socket.
---

# MCP server

The daemon runs an MCP server named `flipper`. An AI agent connects over HTTP or stdio. HTTP calls go directly to `BridgeDevice` in the daemon. Stdio calls go through the socket.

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

`Daemon.serve_mcp` runs the streamable HTTP server as a task in the daemon.

| Property | Value |
|---|---|
| URL | `http://127.0.0.1:8420/mcp` |
| Bind | `127.0.0.1`. `FZ_MCP_PORT` changes the port. |
| Auth | None. The server accepts only the loopback address as `Host`, and as `Origin` if the request has one. |
| Mode | `stateless_http=True`, `json_response=True` |
| Port taken | If another program uses the port, the daemon exits with code 3. If the login service is installed, launchd starts the daemon again. |

An HTTP tool calls a method of `BridgeDevice`. The launch, infrared and NFC tools call `Launcher`, `Infrared` and `Tags`. No HTTP tool uses `bridge.sock`.

## Stdio

`python -m bridge.mcp_server` provides the same tools through `DaemonProxy`. Each call goes through `client.request` to the socket. If the daemon does not run, the call starts it. During `flipper_ask`, the daemon monitors the socket. If the agent exits, the daemon removes the question from the Flipper.

## Differences between HTTP and stdio

The two paths have the same 20 tools, but some results are different. In the table, Yes means that the path does what the row says.

| Item | HTTP | Stdio |
|---|---|---|
| Updates session rows, asks questions and uses the link | Yes | Yes |
| Uses the activity feed, subagent lists, saved messages and `fire` (an event that does not wait for a reply) | No | No |
| `flipper_status` returns extras (`mcp_url`, `pid`, `settings`, `inputs`) | No | Yes |
| `flipper_end_session` also deletes the feed, subagent lists and saved messages of the session | No | Yes |
| [Badge rules](../usage/nfc.md#approve-commands-with-a-badge) apply to a `flipper_ask` whose options are exactly Allow and Deny | No | Yes |

Only the hooks and the pi extension add to the feed and the subagent lists, and give saved messages to the agent. They use the [daemon socket](../reference/daemon-socket.md).

`flipper_notify` never sets `sid`, `quiet`, `ev` or `activity`. `BridgeDevice` uses the newest row with the same `agent` and `project`. If there is none, it creates `agent:project`. The screen shows the body that the call sends.

## Behaviors

The table shows what the tools do in special cases.

| Case | Result |
|---|---|
| Link paused | Tools that need the Flipper fail with ``the link is off: run `flipper-bridge connect` ``. `flipper_ask` and `flipper_nfc_wait_tap` return `paused: true` immediately. `flipper_notify` saves the row in the daemon and returns `paused: true`. |
| Another app open (`flipper_open_app`) | `flipper_ask` returns `busy: true` immediately. |
| Question open | The daemon refuses `flipper_press`, `flipper_open_app` and `flipper_close_app`. |
| End of a `flipper_ask` | The question ends when you press a button or a mapped remote key, or after `timeout_s` (default 120). It also ends when the link drops, the app closes or the daemon stops. |

`flipper_screenshot` converts the 128x64 frame into a PNG at 4x size. `flipper_alert` starts the firmware alert and does not change the row. Cursor hooks do not put permission questions on the Flipper. See [Agent hooks](agent-hooks.md#cursor).

To set up an agent, see [MCP](../usage/mcp.md). For the tool arguments, see [MCP tools](../reference/mcp-tools.md).
