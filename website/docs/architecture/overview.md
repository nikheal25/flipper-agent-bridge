---
title: Architecture overview
sidebar_label: Overview
description: One daemon owns the Bluetooth link. Everything else talks to it.
---

# Architecture overview

One daemon holds the only Bluetooth link to the Flipper. Agents, hooks and the CLI talk to the daemon, and the Flipper app draws a row per session.

```mermaid
flowchart LR
  subgraph callers [Callers]
    http["MCP client, HTTP"]
    stdio["MCP client, stdio"]
    hooks["Claude Code and Cursor hooks"]
    pi["pi extension"]
    cmd["flipper-bridge"]
  end

  subgraph daemon [Daemon]
    mcp["MCP server"]
    sock["Unix socket"]
    dev["BridgeDevice"]
  end

  http --> mcp --> dev
  stdio --> sock
  hooks --> sock
  pi --> sock
  cmd --> sock
  sock --> dev
  dev -->|"BLE RPC"| app["Flipper app"]
```

## Parts

| Part | Code | Job |
|---|---|---|
| MCP server | `bridge/mcp_server.py` | 20 tools over HTTP on `127.0.0.1:8420/mcp`. Calls `BridgeDevice` in the same process. |
| Unix socket | `Daemon.handle` in `bridge/daemon.py` | JSON lines on `bridge.sock`. Used by hooks, the pi extension, the CLI and the stdio proxy. |
| Dispatch | `Daemon.dispatch` | Activity feed, subagent lists, outbox, fire-and-forget. Hands launch, infrared and NFC ops to `launch.py`, `ir.py`, `tags.py`. |
| `BridgeDevice` | `bridge/device.py` | Session rows, questions, replay, the Bluetooth link. |
| Flipper app | `fap/agent_bridge.c` | Draws screens. Reads buttons, the NFC reader and the infrared receiver. Runs on stock firmware. |

## Decisions

| Decision | Reason |
|---|---|
| One process owns Bluetooth | The Flipper takes one link. Every caller shares it and one session list. |
| The daemon connects on demand | The first call that needs the Flipper connects. It drops the link after `idle_disconnect_s` and replays the rows on reconnect. |
| The Flipper stays on stock firmware | `rpc.py` uses the stock BLE serial service and RPC. The app is a normal `.fap`. |
| Questions answer on the Flipper only | A press from the computer is refused while a question is open. |
| `pause` turns the link off | A `paused` file keeps it off across restarts. Rows are kept. A question returns to its asker at once. |

Two parts are macOS-only: the launchd login service (`flipper-bridge daemon install`) and the `terminal` launch mode. The daemon needs `fcntl` and a Unix socket, so it does not run on Windows.

## Read next

| Page | Covers |
|---|---|
| [MCP server](mcp.md) | HTTP in-process path, stdio proxy path |
| [The computer](host.md) | Daemon start, memory, settings, files, link lifetime |
| [The Flipper app](device.md) | Screens, RPC, files on the SD card |
| [Sessions](sessions.md) | Row keys, replay, questions, queue |
| [Security](security.md) | Who can push, who can answer |
