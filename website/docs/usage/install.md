---
title: Install
sidebar_label: Install
description: What you need, the four commands that install Flipper Agent Bridge, what setup installs, and how to update or uninstall.
---

# Install

Four commands install Flipper Agent Bridge (the bridge) on your computer and on your Flipper Zero. This page also shows how to check, update and uninstall it. After the install, the [Quickstart](getting-started.md) shows your first agent session on the Flipper.

## Requirements

You need these four things.

| You need | Notes |
|---|---|
| **A Flipper Zero** | Turned on, Bluetooth on, official firmware 1.5.x, a microSD card. Close the Flipper phone app on your phone, because the Flipper accepts only one connection. |
| **A computer with Bluetooth** | Built and tested on macOS. Linux is untested. The bridge does not run on Windows. |
| **[uv](https://docs.astral.sh/uv/) and [git](https://git-scm.com/)** | git downloads the bridge. uv installs Python and the bridge. |
| **An AI agent** | Claude Code, Cursor or pi. For Codex and other agents, see [Supported agents](supported-agents.md). |

## Install the bridge {#install}

Keep the Flipper near your computer. Run these four commands in a terminal. The last command is setup. It connects your agents and puts the Agent Bridge app on the Flipper.

```sh
git clone https://github.com/nikheal25/flipper-agent-bridge.git
cd flipper-agent-bridge
uv tool install .
flipper-bridge setup
```

:::info The first time
When macOS asks, **allow Bluetooth**. When the Flipper shows a pairing code, press **OK** on the Flipper.
:::

Setup can take a minute to connect to the Flipper. At the end, it prints "Setup complete". If a step fails, setup shows **failed** and the reason, and the other steps still run. Correct the problem and run setup again. If the terminal cannot find the flipper-bridge command, see [Messages from the command line](troubleshooting.md#messages-from-the-command-line).

## Check the installation

Run this command. The Flipper buzzes and shows a row with "Hello" for 6 seconds. Then the row goes away.

```sh
flipper-bridge test
```

If the Flipper does not show "Hello", see [Troubleshooting](troubleshooting.md).

## What setup installs

Setup installs every part. You do not need to start anything yourself.

| Where | What setup does |
|---|---|
| **Your agents** | Adds hooks (commands that an agent runs at certain events) to Claude Code and Cursor, a status line to Claude Code and an extension to pi. Your own hooks and status line continue to work. |
| **The Flipper tools** | Adds the bridge's [MCP server](mcp.md) to Claude Code and pi. Its 20 tools let an agent ask you questions, open Flipper apps and use the SD card. This needs a working claude or pi command in your terminal. |
| **The Flipper** | Puts the Agent Bridge app on the SD card, in Apps, Tools. The firmware does not change. |
| **Your computer** | Starts the daemon, a background program that holds the Bluetooth connection. |

Setup skips an agent that is not installed. If you install Claude Code, Cursor or pi later, run setup again. You can run setup again at any time, and it keeps your settings.

Before the bridge changes a settings file of Claude Code, Cursor or pi, it saves the old file next to it. The copy has the same name with .bak at the end.

## Update

Run these commands in the flipper-agent-bridge folder that you cloned. Then start new agent sessions.

```sh
git pull
uv tool install --reinstall .
flipper-bridge setup
```

Sessions that are already open keep the old hooks. The [changelog](https://github.com/nikheal25/flipper-agent-bridge/blob/main/CHANGELOG.md) lists the changes of each version.

## Uninstall

These commands remove the bridge from your computer and the app from the Flipper. Keep the Flipper near your computer.

```sh
flipper-bridge uninstall
uv tool uninstall flipper-agent-bridge
```

Your own hooks and settings in Claude Code, Cursor and pi stay, and a status line that you had before comes back. Agent sessions that are open keep the bridge's hooks until you restart them, but those hooks do nothing.

To change what the first command removes, add one of these options to the end of it before you run it.

| Option | Effect |
|---|---|
| **--purge** | Also deletes your settings, launch templates, infrared setup, NFC tags and logs on the computer, and the app's settings, saved messages and log on the SD card. |
| **--keep-app** | Leaves the app and its data on the Flipper. Use it if the Flipper is not near. |

### What stays after the uninstall

The uninstall does not remove these items.

| What stays | How to remove it |
|---|---|
| **Your settings and logs**, in ~/.config/flipper-agent-bridge and on the SD card | Uninstall with --purge. |
| **The .bak copies** of the settings files of your agents | Delete them by hand. |
| **The Bluetooth pairing** | On macOS, remove the Flipper in System Settings, Bluetooth. On the Flipper, use Settings, Bluetooth, Forget All Paired Devices. This removes the pairing with every device. |
| **The Bluetooth permission of macOS** | Turn it off in System Settings, Privacy & Security, Bluetooth. |
| **A flipper entry that you added to another agent** | Delete it from the configuration file of that agent. |

## Next steps

Read one of these pages next.

<Cards>
  <Card title="Quickstart" href="/docs/quickstart" img="home-list.png">See your first agent session on the Flipper and answer a permission prompt.</Card>
  <Card title="Settings" href="/docs/usage/settings" img="settings.png">Set the light, the buzz and the sound, or turn off the connection.</Card>
  <Card title="Troubleshooting" href="/docs/usage/troubleshooting" icon="plug">Fix a missing row, prompt or connection.</Card>
</Cards>
