---
title: Architecture overview
sidebar_label: Overview
description: One daemon holds the Bluetooth link. Hooks, commands and AI agents reach the Flipper through the daemon.
---

# Architecture overview

One daemon holds the only Bluetooth link to the Flipper. The MCP server for HTTP runs inside the daemon. Hooks, the pi extension, the CLI and the stdio MCP server connect to the daemon through a Unix socket. The Flipper app shows one row for each session.

```mermaid
flowchart LR
  subgraph callers [Callers]
    http["AI agent, HTTP"]
    stdio["AI agent, stdio"]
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

The table shows each part, its code and its job.

| Part | Code | Job |
|---|---|---|
| MCP server | `bridge/mcp_server.py` | Gives AI agents 20 tools over HTTP on `127.0.0.1:8420/mcp`. It runs in the daemon process and calls the daemon's objects directly. |
| Unix socket | `Daemon.handle` in `bridge/daemon.py` | Carries JSON lines on `bridge.sock`. Hooks, the pi extension, the CLI and the stdio proxy use it. |
| Dispatch | `Daemon.dispatch` | Runs each request from the socket. Keeps the activity feed, the subagent lists and the saved messages that wait for an agent. Sends launch, infrared and NFC operations to `launch.py`, `ir.py` and `tags.py`. |
| `BridgeDevice` | `bridge/device.py` | Manages the session rows, the questions, the replay and the Bluetooth link. |
| Flipper app | `fap/agent_bridge.c` | Draws the screens. Reads the buttons, the NFC reader and the infrared receiver. Runs on stock firmware. |

## Launch, infrared and NFC

The daemon has one class for each of these features. Each class has its own JSON file and reads the file again after a change. A bad entry in a file does not stop the daemon. The daemon skips the entry and logs the reason.

### Launch and schedule

`Launcher` in `bridge/launch.py` starts agent sessions from the templates in `launch.json`. The command line, the Flipper, an AI agent, a tag, a remote key or the schedule can start a template. The caller sends only the name of the template. The daemon then starts the agent command in the folder of the template.

A `headless` run writes its output to a file in `runs/`. When the run ends, the daemon shows the result as a row. A `terminal` run opens a Terminal window.

`bridge/cron.py` reads the schedule. A schedule has five cron fields in local time. The daemon checks the schedules at the start of each minute. It does not start runs that it missed while the computer was asleep. See [Launch and schedule agents](../usage/launch-and-schedule.md).

### Infrared

`Infrared` in `bridge/ir.py` uses the mappings in `ir.json`. It works in two directions:

- **Status light.** When the state of a row changes, the daemon looks for a signal that `ir.json` maps to this event. It reads the signal from the remote file in `/ext/infrared` on the SD card and sends `op=ir` to the app. The app transmits the signal. The daemon sends at most one signal each second.
- **TV remote.** The app sends each key that it receives as `op=irkey`. The daemon finds the key in `ir.json` and does the action: it answers the open question, dismisses it or starts a launch template.

See [Infrared status light and TV remote](../usage/infrared.md).

### NFC

`Tags` in `bridge/tags.py` uses the tags and badge rules in `tags.json`. The app reads the UID of a tag and sends it as `op=tag`. The daemon finds the tag and starts its launch template, or accepts it as the badge for the open question. The app does not know what a tag means. See [NFC tags and badge](../usage/nfc.md).

`bridge/inputs.py` has the code that infrared and NFC share: the file checks, the actions, and the wait for the next tag or key.

## Decisions

The table gives the main design decisions and the reason for each one.

| Decision | Reason |
|---|---|
| One process owns Bluetooth | The Flipper accepts only one link. All callers share that link and one session list. |
| The daemon connects on demand | The first call that needs the Flipper makes the connection. |
| The Flipper stays on stock firmware | `rpc.py` uses the stock BLE serial service and RPC. The app is a normal `.fap`. |
| A program cannot answer a Flipper question | The daemon refuses a button press from the computer while a question is open. |
| `pause` turns the link off | A `paused` file keeps the link off after a restart. The daemon keeps the rows. While the link is off, a question returns to the asker immediately. |

After the first connection, the setting `idle_disconnect_s` controls the link:

- The daemon drops the link after `idle_disconnect_s` seconds without traffic.
- When the daemon connects again, it sends the rows again.
- With `0`, the daemon keeps the link up.

:::info Platform limits
Two parts are **macOS-only**: the launchd login service (`flipper-bridge daemon install`) and the `terminal` launch mode. The daemon needs `fcntl` and a Unix socket, so it **does not run on Windows**.
:::

## Read next

These pages describe each part in detail.

| Page | Covers |
|---|---|
| [How an agent turn runs](../usage/how-a-turn-runs.md) | What happens from the hook to the Flipper screen |
| [Agent hooks](agent-hooks.md) | The events that each agent sends |
| [MCP server](mcp.md) | The HTTP path and the stdio path |
| [The computer side](host.md) | Daemon start, memory, settings, files, link lifetime |
| [The Flipper app](device.md) | Screens, RPC, files on the SD card |
| [Sessions](sessions.md) | Row keys, replay, questions, saved messages |
| [Security](security.md) | What other programs can do, and who can answer a question |
