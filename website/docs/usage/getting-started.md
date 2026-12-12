---
title: Getting started
sidebar_label: Getting started
description: Install with uv, run setup, and see the first row on the Flipper.
---

# Getting started

At the end of this page the Flipper shows a row that says Done. The steps are: install the command, run `flipper-bridge setup`, and send one message. Each step says what you should see.

## Requirements

| Need | Why | Check |
|---|---|---|
| macOS with Bluetooth | The login service (launchd) and CoreBluetooth through Bleak. macOS is tested. Linux and Windows are untested, and without macOS there is no login service. | The Bluetooth icon in the menu bar. |
| [uv](https://docs.astral.sh/uv/) | Installs the command and Python 3.13 (uv fetches it itself). | `uv --version` |
| Flipper Zero, stock (official) firmware 1.5.x | The app is built against the official SDK. Other firmware is untested. | Settings → About on the Flipper. |
| Bluetooth on, phone app disconnected | A Flipper accepts one Bluetooth connection at a time. | Settings → Bluetooth → ON on the Flipper. Quit the Flipper mobile app. |
| microSD card | The app goes to `/ext/apps/Tools/agent_bridge.fap`. | The SD icon on the Flipper desktop. |

You need no ufbt: the built Flipper app ships inside the repository. qFlipper over USB can stay connected, because USB and Bluetooth sessions run side by side.

## 1. Install

```sh
git clone https://github.com/nikheal25/flipper-agent-bridge.git
cd flipper-agent-bridge
uv tool install .
```

uv installs the package in its own environment and puts `flipper-bridge` on your PATH. After this step you can delete the cloned folder, but keep it for updates. If `flipper-bridge` is not found, run `uv tool update-shell` and open a new terminal.

## 2. Run setup

```sh
flipper-bridge setup
```

One command installs everything, in this order. Each step prints a line that starts with `==`, then its result.

| Step | What it does |
|---|---|
| Claude Code hooks | Writes the hooks into `~/.claude/settings.json`. |
| Claude Code status line | Sets the status line, and wraps one you already had. |
| Cursor hooks | Installed when a `~/.cursor` folder exists. Otherwise skipped. |
| pi extension | Installed when pi is on the machine. Otherwise skipped. |
| Daemon login service (restarted) | The daemon as a macOS login service, restarted so it runs the new code. Without launchd the step is `Daemon restart`. |
| App on the Flipper | Connects (up to a minute, 3 tries), then copies the app. It prints `already this build` when the Flipper has it. |
| MCP server | Registers the flipper MCP server with Claude Code, when the `claude` command exists. |

A failing step does not stop the next one. At the end you see `== done`, or `== done with failures: ...` and exit code 1. Fix what the step says and run `flipper-bridge setup` again: it is safe to repeat.

The first Bluetooth use makes macOS ask for permission. Allow it. If the Flipper asks you to confirm pairing, confirm it on both sides.

The app is now under Apps → Tools → Agent Bridge. You do not open it by hand: the daemon starts it. When the app step fails with `The Flipper is not advertising`, see [Troubleshooting](troubleshooting.md).

To skip the MCP registration:

```sh
flipper-bridge setup --no-mcp
```

To install only some parts, use the single installers: `flipper-bridge hooks install`, `flipper-bridge statusline install`, `flipper-bridge daemon install`. The Cursor installer is on [Cursor](cursor.md). The pi installer is on [pi](pi.md).

## 3. Send the first message

```sh
flipper-bridge notify "Hello" "First message from the computer" --state done --agent claude --project demo
```

The daemon connects, starts the app, and sends one message. The first message of a daemon run takes a few seconds, because the daemon connects first. The command prints:

```json
{"shown": true, "sid": "claude:demo"}
```

On the Flipper you see a green blink, you feel a short buzz, and you hear the success tones. When the home list is on the screen, the Flipper opens the session `claude:demo` with the title "Hello". Only a question turns the backlight on by itself, so press any button if the screen is dark.

After about 6 seconds the home list shows one row, `demo`, in the Done state.

Take the demo row off when you are finished:

```sh
flipper-bridge remove --agent claude --project demo
```

It prints `{"removed": "claude:demo"}`.

## 4. Check it

Open a new Claude Code, Cursor or pi session and send it a prompt. A new row for that session appears on the Flipper, and it shows the tools the agent runs.

```sh
# three lines: link, rows, who runs the daemon
flipper-bridge status
```

You should see `link: up (...)` and the number of rows. [The daemon](daemon.md) explains each line.

## After a restart of the computer

Nothing to do. `setup` installed a login service, so the daemon starts at login. With the default settings it does not connect to the Flipper at once: the next agent message connects and the row appears.

The one thing a restart does not undo is `flipper-bridge disconnect`: the link stays off until `flipper-bridge connect`.

## Update

Run these in the folder you cloned. If you deleted it, clone the repository again.

```sh
# in the cloned folder
git pull
uv tool install --reinstall .
flipper-bridge setup
```

`setup` refreshes the hooks, restarts the daemon on the new code, and copies the new app to the Flipper if it changed.

## Uninstall

```sh
flipper-bridge uninstall
uv tool uninstall flipper-agent-bridge
```

`uninstall` is the reverse of `setup`: it removes the hooks, the status line, the pi extension, the MCP entries and the login service, stops the daemon, and deletes the app from the Flipper. Settings and logs stay. Add `--purge` to delete them too, or `--keep-app` to leave the app on the Flipper. [Command line](cli.md#what-uninstall-does).

After the settings steps the bridge writes an `uninstalled` marker, the daemon deletes the app from the Flipper, and then the login service and the daemon go. From then on nothing starts a daemon, so agent sessions that are still open keep their hooks but the hooks do nothing until you restart them. If no Flipper is near, the app step fails after 3 tries: run `flipper-bridge uninstall --keep-app`. To use the bridge again, run `flipper-bridge setup`. `flipper-bridge daemon install` and `flipper-bridge connect` also end this state; `flipper-bridge daemon start` does not.

## Look at the Bluetooth link by hand

These commands connect directly. They are optional, and they stop with `the bridge daemon holds the Bluetooth link` while the daemon runs with the link on (after `setup`). Run them before `setup`, or run `flipper-bridge disconnect` first: they then work with no `--force`. Turn the link back on with `flipper-bridge connect`.

```sh
# list the Flippers in range: about 8 seconds
flipper-bridge scan
# connect and ping three times; saves the address
flipper-bridge ping
# firmware, protobuf version, hardware model (--json for every field)
flipper-bridge info
```

`scan` prints `scanning 8s...`, then one line for each Flipper in range, for example `Flipper Xxxxxx  <address>  rssi=-55`. When it finds none, it prints `flipper-bridge: no Flipper seen.` with what to check, and exits with code 5.

`ping` prints `connected to Flipper Xxxxxx (<address>), mtu=...` and three lines `ping 1: NN ms` to `ping 3: NN ms`. It saves the address to `~/.config/flipper-agent-bridge/config.json`, so later connections skip the scan. `info` prints the protobuf version, then lines such as `firmware_version: ...` and `hardware_model: ...`.

## For contributors: a clone

In a clone, the launcher script `./flipper-bridge` takes the same commands, and `uv run pytest` runs the tests. To rebuild the Flipper app you also need [ufbt](https://github.com/flipperdevices/flipperzero-ufbt):

```sh
# in the cloned folder
uv sync
# build the app: needs ufbt
uv tool install ufbt
cd fap
ufbt update
ufbt
cd ..
# copy the build to the Flipper
./flipper-bridge install
```

`make setup` runs `./flipper-bridge setup` from the clone. ufbt compiles the C files, makes the icons, and writes `fap/dist/agent_bridge.fap`. In a clone, `install` and `setup` use that build when it exists. Otherwise they use the app shipped in the package, `bridge/assets/agent_bridge.fap`.

Next: [the screen](the-screen.md). For the login service, and what a daemon restart keeps, see [the daemon](daemon.md). If a step fails, see [Troubleshooting](troubleshooting.md).
