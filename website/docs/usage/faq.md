---
title: Frequently asked questions
sidebar_label: FAQ
description: Short answers about agents, cost, the phone app, USB, range, privacy, firmware, Linux and Windows.
---

# Frequently asked questions

Flipper Agent Bridge (the bridge) shows your AI agent sessions on a Flipper Zero over Bluetooth. To install, update or uninstall it, see the [Quickstart](getting-started.md). To fix a problem, see [Troubleshooting](troubleshooting.md).

## Which agents does it work with?

Claude Code, Cursor and pi. Setup, a command that you run during installation, connects them, and their sessions show on the Flipper automatically. Codex and other agents show a row only when they use the bridge's [MCP server](mcp.md), which you add to them. See [Supported agents](supported-agents.md).

## What do I need, and is it free?

You need a Flipper Zero with a microSD card, a macOS computer with Bluetooth, an AI agent, and the tools git and uv, which install the bridge. The bridge is free, under the MIT license. See [Install](install.md#requirements).

## Do I need the Flipper phone app?

No. Close the phone app while you use the bridge, because the Flipper accepts only one Bluetooth connection at a time.

## Do I need to open the app on the Flipper?

No. When an agent sends an update, such as a new prompt or a tool call, the bridge connects and opens the Agent Bridge app. To open it yourself, select **Apps, Tools, Agent Bridge** on the Flipper.

## Does it work over USB?

No. The bridge connects to the Flipper only over Bluetooth. A USB cable can stay connected.

## How many sessions can it show?

Eight. Four fit on the screen at a time, and you scroll to see the others. If a ninth session starts, it replaces the session whose last update is the oldest.

## How far away can the Flipper be?

A few meters indoors. If you walk out of range, your agents continue to work, and you answer their prompts on the computer. When the Flipper is near again, the next update from an agent connects it.

## Does it work after the computer restarts?

Yes. The daemon, the bridge's background program, holds the Bluetooth connection. On macOS, it starts when you log in. On Linux, it starts with the next agent session. It connects to the Flipper when an agent sends an update.

## Does it change the Flipper's firmware?

No. The Flipper keeps its official firmware. On the Flipper, the bridge is a normal app on the SD card.

## What is the bridge made of?

The daemon and the agent hooks are written in Python, in the folder **bridge** of the [repository](https://github.com/nikheal25/flipper-agent-bridge). The pi extension is written in TypeScript, in the same folder. The Flipper app is written in C, in the folder **fap**.

## Does it send my code anywhere?

The bridge itself sends nothing to the internet. It sends session data, such as the start of your prompts, the commands and the answers, only to the Flipper over Bluetooth. It sends the text of a file only when you open the file or its diff on the Flipper. An agent with the Flipper tools (from the bridge's MCP server) can read the Flipper's screen and SD card, and what it reads can go to its AI service. See [Privacy](how-it-works.md#privacy).

## Can I keep permission prompts in the terminal?

Yes. By default, a Claude Code permission prompt shows in the terminal and on the Flipper, and you can answer in either place. To answer only in the terminal, set **permission_wait_s** to **0** in **~/.config/flipper-agent-bridge/config.json** (see [Daemon settings](settings/computer.md)) and run the command below. The Flipper then only gives an alert. Cursor asks only in Cursor. pi has no permission prompts of its own, and a prompt from a pi extension shows only in pi.

```sh
flipper-bridge setup
```

## Can the connection stay on all the time?

Yes. By default, the bridge disconnects after 15 minutes without agent activity and connects again at the next update. To keep the connection on, set **idle_disconnect_s** to **0** in **~/.config/flipper-agent-bridge/config.json** (see [Daemon settings](settings/computer.md)) and run the command below. This uses more of the Flipper's battery.

```sh
flipper-bridge setup
```

## Can I use the Flipper for something else?

Yes. First turn off the connection, because an update from an agent can close the app that you use. On the Flipper, open **Settings, General, Disconnect** in the Agent Bridge app. To turn it on again, run this command on the computer:

```sh
flipper-bridge connect
```

## Can an agent send a radio signal by itself?

Yes, if the agent has the Flipper tools, which come from the bridge's MCP server. Setup adds the server to Claude Code and pi. Cursor, Codex and other agents have the tools only if you added it. The bridge tells the agent to send only when you ask, but it cannot block an agent's button press that sends a signal. See [Safety](drive-flipper-apps.md#safety).

## Does it work with other firmware, Linux or Windows?

The bridge is tested only on macOS with the official Flipper firmware 1.5.x. Other firmware and Linux are not tested. The bridge does not run on Windows.
