---
title: How it works
sidebar_label: How it works
description: The parts of Flipper Agent Bridge, how a question reaches you, when the Bluetooth link is up, and what leaves your computer.
---

# How it works

Three pieces work together: your **agents**, a small background program on your Mac called **the daemon**, and the **Agent Bridge app** on the Flipper. You install all three with one setup command, and none of them needs your attention afterwards.

## The parts

The diagram reads from left to right. Each agent reports what it does to the daemon. The daemon is the only program that talks to the Flipper, over **one Bluetooth link**. So several agents and many sessions **share one Flipper**.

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
| **Hooks and the pi extension** | Setup adds hooks to Claude Code and Cursor, and an extension to pi. They report each prompt, tool call and end of turn to the daemon, and **never slow the agent**. Only a permission question waits, for your answer. |
| **The daemon** | Keeps one row per session and sends each change to the Flipper. It **starts at login** and keeps running. |
| **The app** | Shows the rows, buzzes, and sends your button presses back. It is a normal Flipper app on the SD card. The Flipper keeps its **official firmware**. |
| **MCP** | **Optional.** Any other agent can call the daemon's tools to show a row or ask you a question. See [Other agents](mcp.md). |

Claude Code, Cursor and pi already have a way to tell outside programs what they do: hooks and extensions. The bridge uses them, so **your agents need no change and no plugin**. The agent runs exactly as before; the bridge only listens and, when you allow it, answers.

## A question, end to end

This is what happens when Claude Code wants to run a command that needs your permission. Read the diagram from top to bottom: each arrow is one message, in the order it is sent.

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

**The terminal is never blocked.** The question shows in both places, and the first answer wins. If the Flipper is away or the link is off, everything works in the terminal as it did before.

<Screen src="/img/permission.png" alt="The question on the Flipper: Allow Bash?, the command, and the options Allow and Deny" caption="A Claude Code permission question." />

## A turn, end to end

A turn is one prompt and everything the agent does until it stops. During the turn, the row on the Flipper follows the agent step by step: Working when the prompt arrives, the name of each tool as it runs, Done or Failed at the end.

```mermaid
sequenceDiagram
  participant A as Claude Code
  participant D as Daemon
  participant F as Flipper
  A->>D: new prompt
  D->>F: row: Working, your prompt
  A->>D: tool call: Bash
  D->>F: row: Bash, the command
  A->>D: turn ends, with the answer
  D->>F: row: Done, the answer
  F->>F: buzz
  D->>A: a queued line, if you sent one
```

<Screen src="/img/home-list.png" alt="The session list on the Flipper, one row per agent session" caption="The rows follow each turn as it runs." />

When the turn ends, the daemon checks whether you sent a line from the Flipper's Queue. If you did, the agent **goes on with that line** instead of stopping. If not, nothing happens.

## When the link is up

Bluetooth costs battery on the Flipper, so the daemon keeps the link up only while agents are busy. You never connect by hand: the first message after a quiet stretch connects again.

| Moment | What happens |
|---|---|
| An agent sends something | The daemon connects, and the app **opens by itself** on the Flipper. |
| 15 minutes without agent activity | Bluetooth **turns off to save battery**. The next message connects again. |
| The link drops, for example when you walk away | The app waits 30 seconds, then closes. It opens again with the next message. |
| You turn the link off | It **stays off, also after a restart**, until you turn it on. |
| The Mac restarts | The daemon starts at login. The next agent message connects. |

The defaults suit most people. To change the times, see [Settings](settings.md#daemon-settings-configjson).

## What leaves your computer

**Only what the screen shows**: the start of each prompt, the tool lines, the answers and the questions. It goes over Bluetooth to the Flipper and **nowhere else**: no server, no cloud.

:::warning
Anything you type into an agent can show on the Flipper's screen, including a secret. Keep the Flipper where only you can see it.
:::

The details are in [Security](../architecture/security.md).
