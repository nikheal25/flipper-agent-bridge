---
title: How it works
sidebar_label: How it works
description: The parts of Flipper Agent Bridge, how a question reaches you, and when the Bluetooth link is up.
---

# How it works

A small background program on your computer, the daemon, holds the one Bluetooth link to the Flipper. Your agents talk to the daemon. The daemon talks to the Agent Bridge app on the Flipper.

```mermaid
flowchart LR
  CC[Claude Code] -- hooks --> D
  CU[Cursor] -- hooks --> D
  PI[pi] -- extension --> D
  MC[Any MCP agent] -- MCP --> D
  D[Daemon on your Mac] <-- Bluetooth LE --> F[Agent Bridge app on the Flipper]
```

- **Hooks** are what `setup` adds to each agent. On every prompt, tool call and end of turn, the agent runs a hook, and the hook sends one line to the daemon.
- **The daemon** keeps one row per session and sends each change to the Flipper. It starts at login.
- **The app** shows the rows, buzzes, and sends your button presses back.

## A question, end to end

```mermaid
sequenceDiagram
  participant A as Claude Code
  participant D as Daemon
  participant F as Flipper
  actor You
  A->>D: Allow Bash: git push?
  D->>F: question with Allow and Deny
  F->>You: buzz
  You->>F: OK on Allow
  F->>D: Allow
  D->>A: allow
  Note over A: The terminal asks at the same time. The first answer wins.
```

![The question on the Flipper: Allow Bash?, the command, and the options Allow and Deny](/img/permission.png)

## When the link is up

| Moment | What happens |
|---|---|
| An agent sends something | The daemon connects and the app opens on the Flipper. |
| 15 minutes without agent activity | The daemon lets the Bluetooth link go. The next message connects again. |
| The link is lost | The app waits 30 seconds, then closes. |
| `flipper-bridge disconnect` | The link stays off, also after a restart, until `flipper-bridge connect`. |

The times are [settings](settings.md) you can change.

## What leaves your computer

Only what the screen shows: the start of each prompt, the tool lines, the answers and the questions. It goes over Bluetooth to the Flipper and nowhere else. Details: [Security](../architecture/security.md).
