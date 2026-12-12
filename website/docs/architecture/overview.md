---
title: Architecture overview
sidebar_label: Overview
description: The daemon is an MCP server and the owner of the Bluetooth link.
---

# Architecture overview

An agent on the computer never talks to the Flipper itself. It talks to the bridge daemon. The daemon holds the Bluetooth link, and the app on the Flipper draws a row for each session. The diagrams below are that path, starting from the MCP server.

The agents are Claude Code and Cursor (through hooks), pi (through an extension), and any MCP client. The bridge is tested on macOS. Linux and Windows are untested. The Flipper runs official firmware 1.5.x.

The bridge runs as an MCP server. The same process also accepts the hooks, the pi extension and the `flipper-bridge` command. That process is the only one that opens Bluetooth.

```mermaid
flowchart LR
  subgraph callers [Who calls in]
    httpClient["MCP client over HTTP"]
    stdioClient["MCP client over stdio"]
    hooks["Claude Code and Cursor hooks"]
    pi["pi extension"]
    cmd["flipper-bridge command"]
  end

  subgraph daemon [One daemon process]
    mcp["MCP server /mcp"]
    sock["Unix socket"]
    gate["dispatch"]
    device["BridgeDevice"]
  end

  app["Flipper app"]

  httpClient --> mcp --> device
  stdioClient --> sock
  hooks --> sock
  pi --> sock
  cmd --> sock
  sock --> gate --> device
  device --> app
```

HTTP tools call `BridgeDevice` inside the daemon, and the launch, infrared and NFC parts that live there. They do not pass through the socket. Hooks, the pi extension, `flipper-bridge`, and the stdio MCP proxy do. Both paths share one session list and one radio. The split is the whole of [MCP](mcp.md).

## What each box does

| Box | Code | Job |
|---|---|---|
| MCP server | `build_server` in `bridge/mcp_server.py`, started by `Daemon.serve_mcp` | Twenty tools (launch, infrared and NFC included). Streamable HTTP on `127.0.0.1:8420/mcp` (`FZ_MCP_PORT` changes the port). No authentication. Stateless JSON. |
| Unix socket | `Daemon.handle` | `bridge.sock` in the config folder. One JSON object per line. Mode `0600`. |
| dispatch | `Daemon.dispatch` | Activity feed, subagent lists, outbox, and fire-and-forget. Then it calls `BridgeDevice`. It also hands the launch, infrared and NFC operations to `bridge/launch.py`, `bridge/ir.py` and `bridge/tags.py`. |
| BridgeDevice | `bridge/device.py` | Session rows, questions, replay, and the Bluetooth link. |
| Flipper app | `fap/agent_bridge.c` | Draws the screen and reads the buttons, the NFC reader and the infrared receiver. Stock firmware. |

`BridgeDevice` is shared. The feed, the outbox, and the subagent lists live on the `Daemon` object, so only the socket path updates them.

The daemon also runs the launch schedule, once a minute. It saves the rows to `sessions.json` in the config folder, so a restarted daemon shows them again.

## Two ways into the same device

```mermaid
flowchart TB
  subgraph httpPath [HTTP MCP]
    H1["Agent calls flipper_notify or flipper_ask"] --> H2["MCPServer tool"]
    H2 --> H3["BridgeDevice method"]
  end

  subgraph sockPath [Socket]
    S1["Hook, pi extension, flipper-bridge, or stdio proxy"] --> S2["bridge.sock"]
    S2 --> S3["Daemon.dispatch"]
    S3 --> S4["BridgeDevice method"]
  end

  H3 --> radio["One Bluetooth link"]
  S4 --> radio
  radio --> fap["Agent Bridge app"]
```

A tool call does not open a second radio. If the link is down, `BridgeDevice.push` connects and starts the app, then sends the text. When the Flipper is away, the push fails at once and the row is shown again on the next connect.

When the owner turns the link off (`flipper-bridge disconnect`, or Disconnect on the Flipper), the daemon is paused: it closes the app and Bluetooth and nothing reconnects until `flipper-bridge connect`. Rows are still remembered, and a question goes straight back to its asker.

## Where the code sits

```mermaid
flowchart TB
  subgraph computer [Computer, Python and TypeScript]
    cli["cli.py hooks and flipper-bridge"]
    cursor["hooks_cursor.py"]
    piext["pi/flipper-bridge.ts"]
    mcppy["mcp_server.py"]
    client["client.py"]
    daemon["daemon.py"]
    inputs["launch.py ir.py tags.py"]
    devicepy["device.py"]
    rpc["rpc.py Bleak"]
    cli --> client
    cursor --> client
    mcppy --> client
    mcppy --> devicepy
    client --> daemon
    piext --> daemon
    daemon --> inputs
    daemon --> devicepy
    devicepy --> rpc
  end

  subgraph flipper [Flipper, C]
    ui["agent_bridge.c screens and RPC"]
    parse["bridge_msg.c parser"]
    ui --> parse
  end

  rpc --> ui
```

`mcp_server.py` has both arrows on purpose. Inside the daemon it calls `BridgeDevice`. As `python -m bridge.mcp_server` it is `DaemonProxy`, and every tool goes through `client.py` to the socket.

The pi extension runs inside pi's own process (Node), so it opens the socket itself and does not use `client.py`.

Most of the code is the same on every system. Two parts are macOS-only: `flipper-bridge daemon install` (a launchd login service) and the `terminal` mode of a launch template (it drives the Terminal app). Without `launchctl`, `flipper-bridge setup` restarts the daemon instead of installing the service. The daemon uses `fcntl` and a Unix socket, which Windows Python does not have.

The Flipper stays on stock firmware. `rpc.py` uses the Flipper's BLE serial service and the protobuf schema from [flipperzero-protobuf](https://github.com/flipperdevices/flipperzero-protobuf). There is no second radio protocol.

## Read next

| Page | Diagrams |
|---|---|
| [MCP](mcp.md) | HTTP call, stdio call, and which memory each path can see. |
| [The computer](host.md) | How the daemon starts, and what it drops when idle. |
| [The Flipper app](device.md) | Screens, and the path of one byte over BLE. |
| [Sessions](sessions.md) | A question, a queued message, and a replay. |
| [Security](security.md) | Who can push a row, and who can answer. |
