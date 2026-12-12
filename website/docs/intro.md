---
title: Introduction
sidebar_label: Introduction
description: What Flipper Agent Bridge is, what you need, and how this documentation is organised.
---

# Introduction

Flipper Agent Bridge shows your AI coding agent sessions on a Flipper Zero. You answer their questions with the Flipper buttons.

The coding agent stays on your computer. A daemon on the computer holds one Bluetooth LE link to the Flipper. Each agent session is one row on the 128×64 screen. You see the tool the agent runs, you see each permission request, and you queue a line for the agent to take when its turn ends.

![Home list: one row per agent session](/img/home-list.png)

![Question: the options on the screen, answered with the Flipper buttons](/img/question.png)

The detail tabs of a session are Feed, Stats, Subs, Queue, Files, Diff and Info. The home list also opens Launch and Settings. [The screen](usage/the-screen.md) shows each one.

## What you need

| Need | Notes |
|---|---|
| A Flipper Zero on official firmware 1.5.x | Other firmware is untested. You need a microSD card in it. |
| A computer with Bluetooth | macOS is tested. Linux and Windows are untested. The login service (`flipper-bridge daemon install`) and the Terminal launch mode work on macOS only. |
| [uv](https://docs.astral.sh/uv/) | It installs Python 3.12 and the `flipper-bridge` command. You need no ufbt: the Flipper app is inside the package. |
| An agent | Claude Code, Cursor, pi, or any MCP client. |

## What you can do with it

1. See every open coding session on the Flipper, with a state badge and the agent's mark.
2. Watch the last four tool calls on a session's Feed tab while the agent works.
3. See a permission request on the device, while Claude Code asks in the terminal as usual. Optional: turn on `permission_wait_s` to also answer it on the Flipper. The terminal prompt can still answer the same request.
4. Queue a short saved line ("Run the tests", "Stop here") for the agent to take at the end of a turn.
5. Read the session folder and its git diff on the device. Both tabs are read-only.
6. Start a saved agent session from the Flipper's Launch screen, from the command line, or on a schedule.
7. Optional: light an infrared lamp by agent state, answer with a TV remote, or start a session with an NFC tag.
8. Call the same features from any MCP client. The daemon is an MCP server at `http://127.0.0.1:8420/mcp`.

## The short path

[Getting started](usage/getting-started.md) has every step and what each one prints. These are the commands, in order.

```sh
# Install the command
git clone https://github.com/nikheal25/flipper-agent-bridge.git
cd flipper-agent-bridge
uv tool install .

# Install everything
flipper-bridge setup

# Test it
flipper-bridge test
```

The last command makes the Flipper buzz and show "Hello" for a few seconds, then takes the row off again.

After the install you can delete the cloned folder. To update, run `git pull`, `uv tool install --reinstall .` and `flipper-bridge setup` in the cloned folder. To remove everything, run `flipper-bridge uninstall` and then `uv tool uninstall flipper-agent-bridge`.

`flipper-bridge setup` installs the Claude Code hooks and status line, the Cursor hooks (when a `~/.cursor` folder exists), the pi extension (when pi is installed), the daemon as a login service, the app on the Flipper, and the MCP registration with Claude Code. You can run it again at any time.

The machine-readable index of this site is [llms.txt](pathname:///llms.txt).

## How this site is organised

| Section | Read it for |
|---|---|
| [Usage](usage/getting-started.md) | Install, the screen, questions and the Queue tab, settings, the daemon, MCP, Claude Code, Cursor, [pi](usage/pi.md), [launch and schedule](usage/launch-and-schedule.md), [infrared](usage/infrared.md), and [NFC](usage/nfc.md). |
| [Reference](reference/mcp-tools.md) | The MCP tools, the daemon socket, the text protocol, alerts, and the device log. |
| [Architecture](architecture/overview.md) | The MCP server, the daemon, the Flipper app, sessions, and the security model. |
| [FAQ](faq.md) | Short answers. |

The repository keeps the same material as plain Markdown in its `docs/` folder. This site is the published form of the documentation for version 1.0.0.

## Limits

- A Codex hook adapter. Codex can use the MCP tools today.
- A question queue on the device. One question is on the screen at a time.
- Linux and Windows testing.
- Voice or free-text messages from the Flipper. The Queue tab sends saved lines only.
