---
title: Install
sidebar_label: Install
description: Install Flipper Agent Bridge and see the first row on the Flipper.
---

# Install

Close the Flipper Mobile App first. The Flipper takes one Bluetooth link.

## 1. Install

```sh
git clone https://github.com/nikheal25/flipper-agent-bridge.git
cd flipper-agent-bridge
uv tool install .
flipper-bridge setup
```

`setup` connects your agents, starts the bridge and copies the app to the Flipper. Allow Bluetooth when macOS asks. Press OK on the Flipper when it shows a pairing code.

If `flipper-bridge` is not found, run `uv tool update-shell` and open a new terminal.

## 2. Test

```sh
flipper-bridge test
```

The Flipper buzzes and shows "Hello".

## 3. Start an agent

Start a new Claude Code, Cursor or pi session. Its row shows on the Flipper. Sessions that were open before `setup` do not show.

**That is all. You are done.**

To update later, run `git pull` and `uv tool install --reinstall .` in the folder, then `flipper-bridge setup`.

## Next

- [Use it](the-screen.md)
- [How it works](how-it-works.md)
- [Help](troubleshooting.md)
