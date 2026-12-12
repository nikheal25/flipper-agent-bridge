---
title: Install
sidebar_label: Install
description: Install Flipper Agent Bridge, see the first row on the Flipper, and update or remove it later.
---

# Install

Four commands install the bridge and connect your agents.

:::note Before you start
Close the Flipper Mobile App on your phone. The Flipper accepts one Bluetooth link at a time.
:::

## Install the bridge

```sh
git clone https://github.com/nikheal25/flipper-agent-bridge.git
cd flipper-agent-bridge
uv tool install .
flipper-bridge setup
```

When macOS asks for Bluetooth access, allow it. When the Flipper shows a pairing code, press OK on the Flipper.

If the shell cannot find flipper-bridge, run this and open a new terminal:

```sh
uv tool update-shell
```

### What setup does

Setup prints one line per step. A failed step does not stop the others, and the last lines say what to do by hand, if anything.

| Step | What it does |
|---|---|
| Claude Code hooks | Claude Code sessions show on the Flipper and can ask you there. |
| Claude Code status line | The Stats tab gets plan usage and cost. A status line you already had keeps showing. |
| Cursor hooks | Cursor conversations show on the Flipper. Skipped when Cursor is not installed. |
| pi extension | pi sessions show on the Flipper. Skipped when pi is not installed. |
| Login service | The bridge starts at login and keeps running. |
| App on the Flipper | Copies Agent Bridge to Apps, Tools on the Flipper. |
| MCP server | Claude Code can call the Flipper tools. |

Your own entries in the agents' settings files stay. Before each change, the old file is saved with the extension .bak.

## Test it

```sh
flipper-bridge test
```

The Flipper buzzes and shows "Hello" for a few seconds.

## Start an agent

Start a new Claude Code, Cursor or pi session. Its row shows on the Flipper.

:::tip
Sessions that were open before setup do not show. Start them again.
:::

**That is all. You are done.**

## Update

Run these in the folder you cloned:

```sh
git pull
uv tool install --reinstall .
flipper-bridge setup
```

Setup restarts the bridge and updates the app on the Flipper. Start new agent sessions afterwards. What changed is in the [changelog](https://github.com/nikheal25/flipper-agent-bridge/blob/main/CHANGELOG.md).

## Uninstall

Keep the Flipper near, so the app on it can be removed too.

```sh
# remove everything setup installed, also the app on the Flipper
flipper-bridge uninstall
# remove the command itself
uv tool uninstall flipper-agent-bridge
```

Other options:

```sh
# also delete your settings and logs, on the computer and the SD card
flipper-bridge uninstall --purge
# leave the app on the Flipper (no Flipper near)
flipper-bridge uninstall --keep-app
```

## Next

- [Use it](the-screen.md): the screens and buttons.
- [Settings](settings.md): change how it alerts you.
- [Help](troubleshooting.md): when something does not work.
