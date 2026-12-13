---
title: Install
sidebar_label: Install
description: Install Flipper Agent Bridge in four commands.
---

# Install

You need a **Flipper Zero with Bluetooth on**, a **Mac**, **[uv](https://docs.astral.sh/uv/)**, and **Claude Code, Cursor or pi**.

```sh
git clone https://github.com/nikheal25/flipper-agent-bridge.git
cd flipper-agent-bridge
uv tool install .
flipper-bridge setup
```

The first time, **allow Bluetooth** when macOS asks, and press **OK** on the Flipper when it shows a pairing code.

**That is all. You are done.** Start a new agent session as usual. The app opens on the Flipper by itself, and the session's row appears. **There is nothing to configure.**

<Screen src="/img/home-list.png" alt="The home list with four agent sessions" caption="What you see after starting a few sessions." />

## Test it

**Optional.** To check the link first, run this. The Flipper buzzes and shows "Hello" for a few seconds:

```sh
flipper-bridge test
```

Nothing on the Flipper? See [Help](troubleshooting.md).

## What setup installs

Setup connected your agents, put the Agent Bridge app on the Flipper, and started the **daemon**: a small background program that holds the Bluetooth link. It starts again at every login. You never run it yourself.

It skips agents you do not have, leaves your own agent settings alone, and is **safe to run again** at any time.

:::tip
A session that was already open before setup does not show. Close it and start a new one.
:::

## Update

In the folder you cloned. Setup runs again, so the app on the Flipper is updated too:

```sh
git pull
uv tool install --reinstall .
flipper-bridge setup
```

## Uninstall

Keep the Flipper near, so the app on it is removed too:

```sh
flipper-bridge uninstall
uv tool uninstall flipper-agent-bridge
```

Your settings stay, so a new install picks them up. To delete them too, run this instead of the first command:

```sh
flipper-bridge uninstall --purge
```

## Next

- [Use it](the-screen.md): what the Flipper shows, and how to answer.
- [How it works](how-it-works.md): the parts, and what happens when an agent asks.
