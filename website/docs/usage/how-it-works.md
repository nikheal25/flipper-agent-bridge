---
title: How it works
sidebar_label: How it works
description: The parts of Flipper Agent Bridge, how a question reaches you, when the Bluetooth link is up, and what leaves your computer.
---

# How it works

A small background program on your computer, **the daemon**, holds the **one Bluetooth link** to the Flipper. Your agents talk to the daemon. The daemon talks to the **Agent Bridge app** on the Flipper.

## The parts

```mermaid
flowchart LR
  CC[Claude Code] -- hooks --> D
  CU[Cursor] -- hooks --> D
  PI[pi] -- extension --> D
  MC[Any MCP agent] -- MCP --> D
  D[Daemon on your Mac] <-- Bluetooth LE --> F[Agent Bridge app on the Flipper]
```

| Part | What it does |
|---|---|
| **Hooks and the pi extension** | Setup adds hooks to Claude Code and Cursor, and an extension to pi. On every prompt, tool call and end of turn, they send one line to the daemon. They never slow the agent, except while a permission question waits for your answer, up to 10 minutes. |
| **The daemon** | Keeps one row per session and sends each change to the Flipper. It **starts at login** and keeps running. |
| **The app** | Shows the rows, buzzes, and sends your button presses back. It is a normal Flipper app on the SD card. The Flipper keeps its **official firmware**. |
| **MCP** | Any other agent can call the daemon's tools to show a row or ask you a question. See [Other agents](mcp.md). |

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

1. Claude Code wants to run a command and runs its permission hook.
2. The daemon puts the question on the Flipper. The Flipper buzzes.
3. You press **OK** on Allow or Deny. The answer goes back to Claude Code.
4. If you answer in the terminal first, the question **leaves the Flipper**.

<Screen src="/img/permission.png" alt="The question on the Flipper: Allow Bash?, the command, and the options Allow and Deny" caption="A Claude Code permission question." />

## A turn, end to end

```mermaid
sequenceDiagram
  participant A as Claude Code
  participant D as Daemon
  participant F as Flipper
  A->>D: new prompt
  D->>F: row: Working, New task
  A->>D: tool call: Bash
  D->>F: row: Bash, Feed line
  A->>D: turn ends, with the answer
  D->>F: row: Done, the answer
  F->>F: buzz
  D->>A: a queued line, if you sent one
```

When the turn ends, the daemon checks whether you queued a line on the Flipper. If you did, the agent **goes on with that line** instead of stopping.

## When the link is up

| Moment | What happens |
|---|---|
| An agent sends something | The daemon connects, and the app **opens by itself** on the Flipper. |
| 15 minutes without agent activity | The daemon releases Bluetooth to save battery. The next message connects again. |
| The link is lost | The app waits 30 seconds, then closes. |
| You turn the link off | It **stays off, also after a restart**, until you turn it on. |
| The Mac restarts | The daemon starts at login. The next agent message connects. |

You can change these times in [Settings](settings.md#daemon-settings-configjson).

## What leaves your computer

**Only what the screen shows**: the start of each prompt, the tool lines, the answers and the questions. It goes over Bluetooth to the Flipper and **nowhere else**. Nothing is sent to a server.

:::warning
Anything you type into an agent can show on the Flipper's screen, including a secret. Keep the Flipper where only you can see it.
:::

The details are in [Security](../architecture/security.md).
