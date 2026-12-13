---
title: Install
sidebar_label: Install
description: Install Flipper Agent Bridge, see the first row on the Flipper, and update or remove it later.
---

# Install

Four commands install the bridge and connect your agents.

:::note Before you start
- You need **git** and **[uv](https://docs.astral.sh/uv/)**. You do not need to install Python: uv fetches it.
- On the Flipper, turn **Bluetooth on** (Settings, Bluetooth) and keep it within a metre.
- **Close the Flipper Mobile App** on your phone. The Flipper accepts one Bluetooth link at a time.
:::

## Install the bridge

Download the code:

```sh
git clone https://github.com/nikheal25/flipper-agent-bridge.git
```

Go into its folder:

```sh
cd flipper-agent-bridge
```

Install the command:

```sh
uv tool install .
```

Connect your agents and put the app on the Flipper:

```sh
flipper-bridge setup
```

When macOS asks for Bluetooth access, allow it. When the Flipper shows a pairing code, press OK on the Flipper.

If the shell cannot find the command, run this and open a new terminal:

```sh
uv tool update-shell
```

### What setup does

Setup prints one line per step. Copying the app to the Flipper can take **up to a minute**, and it retries by itself.

A failed step does not stop the others. If a step ends with a cross, fix what it says and run setup again. **It is safe to repeat.**

| Step | What it does |
|---|---|
| Claude Code hooks | Claude Code sessions show on the Flipper and can ask you there. |
| Claude Code status line | The Stats tab gets plan usage and cost. A status line you already had keeps showing. |
| Cursor hooks | Cursor conversations show on the Flipper. Skipped when Cursor is not installed. |
| pi extension | pi sessions show on the Flipper, and pi can call the Flipper tools. Skipped when pi is not installed. |
| Login service | The daemon starts at login and keeps running. |
| App on the Flipper | Copies Agent Bridge to Apps, Tools on the Flipper. |
| MCP server | Claude Code can call the Flipper tools. Skipped when the claude command is not found. |

Your own entries in the agents' settings files stay. Before each change, the old file is saved with the extension .bak.

## Test it

```sh
flipper-bridge test
```

The Flipper buzzes and shows "Hello" for a few seconds. Nothing on the Flipper? See [Help](troubleshooting.md#first-checks).

## Start an agent

Start a new Claude Code, Cursor or pi session. Its row shows on the Flipper.

:::tip
Sessions that were open before setup do not show. Start them again.
:::

**That is all. You are done.**

## Update

Run these in the folder you cloned. If you deleted it, clone again and follow [Install the bridge](#install-the-bridge).

Get the new code:

```sh
git pull
```

Install it:

```sh
uv tool install --reinstall .
```

Run setup again:

```sh
flipper-bridge setup
```

Setup restarts the daemon and updates the app on the Flipper. Start new agent sessions afterwards. What changed is in the [changelog](https://github.com/nikheal25/flipper-agent-bridge/blob/main/CHANGELOG.md).

## Uninstall

Keep the Flipper near, so the app on it can be removed too.

Remove everything setup installed, also the app on the Flipper:

```sh
flipper-bridge uninstall
```

Remove the command itself:

```sh
uv tool uninstall flipper-agent-bridge
```

Without the purge option below, your templates, IR mappings, tags and config.json stay in ~/.config/flipper-agent-bridge, so a new install picks them up. Agent sessions that are open keep their old hooks until you restart them; those hooks do nothing.

Other options:

Also delete your settings and logs, on the computer and the SD card:

```sh
flipper-bridge uninstall --purge
```

Leave the app on the Flipper (no Flipper near):

```sh
flipper-bridge uninstall --keep-app
```

## Next

- [Use it](the-screen.md): the screens and buttons.
- [Settings](settings.md): change how it alerts you.
- [Help](troubleshooting.md): when something does not work.
