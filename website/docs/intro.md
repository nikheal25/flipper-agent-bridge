---
title: Introduction
sidebar_label: Introduction
description: Flipper Agent Bridge shows your AI coding agents on a Flipper Zero, and you answer them with its buttons.
---

# Flipper Agent Bridge

See your AI coding agents on a Flipper Zero. Answer them with its buttons.

You start Claude Code, Cursor or pi as usual. Each session becomes **a row on the Flipper**. The Flipper **buzzes when an agent finishes, fails or needs you**, so you can step away from the screen.

<Screen src="/img/home-list.png" alt="Home list on the Flipper: Agents 6, one Claude row and three Cursor rows, each with a state badge, the project and the tool it runs" caption="The home list: one row per session." />

## Features

### Watch every session

Every agent session is **one row**: its state (**Idle**, **Working**, **Needs you**, **Done**, **Failed**), the project, and the tool it runs now. Open a row to see the last tool calls, the final answer, context and plan usage, and running subagents. **Up to eight sessions** show at once.

[The home list and the tabs →](usage/the-screen.md#the-home-list)

### Allow or deny on the Flipper

When Claude Code asks to run a tool, the question shows **on the Flipper and in the terminal at the same time**. Press **OK** on Allow or Deny, or answer in the terminal. **The first answer wins**, and the other one closes.

<Screen src="/img/permission.png" alt="The question on the Flipper: Allow Bash? with the command, and the options Allow and Deny" caption="A Claude Code permission question." />

[Answer a question →](usage/the-screen.md#answer-a-question)

### Send the agent a saved line

The **Queue** tab holds up to eight lines you wrote, such as "Run the tests" or "Commit it". Pick one, and the agent gets it when its turn ends.

[Send the agent a line →](usage/the-screen.md#send-the-agent-a-line)

### Read the session's files and changes

The **Files** tab browses the session folder. The **Diff** tab lists what git sees as changed and shows each file's diff. Both are **read-only**: the bridge never edits, stages or commits.

[Files and Diff →](usage/the-screen.md#files-and-diff)

### Start a session from the Flipper

Save an agent, a folder and a prompt as a **template**, such as "Morning review". Start it from the Flipper, the command line, a schedule, an NFC tag or a TV remote.

[Launch and schedule →](usage/launch-and-schedule.md)

### Alerts your way

Pick a **profile** (Loud, Normal, Quiet, Silent), or set each event to nothing, light, buzz, light and buzz, or all (light, buzz and sound). **Silence** stops all sound and buzzing for a meeting. An unanswered question reminds you again.

[Settings →](usage/settings.md)

### Any agent

Setup connects **Claude Code, Cursor and pi**. Any other agent that speaks MCP can show a row, ask you a question or buzz the Flipper.

[Other agents (MCP) →](usage/mcp.md)

## What you need

| What | Notes |
|---|---|
| **A Flipper Zero** | Official firmware 1.5.x, with a microSD card. |
| **A Mac with Bluetooth** | macOS is tested. Linux and Windows are untested. |
| **[uv](https://docs.astral.sh/uv/)** | It installs Python and the bridge. |
| **An agent** | Claude Code, Cursor, pi, or any MCP agent. |

## Next

1. [Install it](usage/getting-started.md): four commands.
2. [Use it](usage/the-screen.md): the screens and buttons.
3. [How it works](usage/how-it-works.md): the parts and the link.
