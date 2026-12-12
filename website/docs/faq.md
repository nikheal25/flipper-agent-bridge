---
title: FAQ
description: Short answers about Bluetooth, USB, several agents, privacy, and the delays.
---

# FAQ

**Which agents and systems does it support?**

Claude Code and Cursor through hooks, pi through an extension, and any MCP client. It is tested on macOS. Linux and Windows are untested. The Flipper runs official firmware 1.5.x.

**Why does it refuse to connect while the phone app is open?**

A Flipper accepts one Bluetooth central. The mobile app, another computer, or a second copy of this bridge all count. Disconnect the phone app and retry. Direct `flipper-bridge` commands also refuse while the daemon runs with the link on. Run `flipper-bridge disconnect` first, or pass `--force`.

**Does it work over USB?**

Bluetooth only. `bridge/rpc.py` uses Bleak and the Flipper's BLE serial service. qFlipper can stay connected over USB. The Flipper runs USB and Bluetooth RPC sessions in parallel.

**Can several agents use it at once?**

Yes. The daemon holds the single radio and serves any number of MCP clients, the hooks and the pi extension. Each session is a row, up to 8. Hooks and the pi extension key rows by session id, so two Claude Code sessions in one folder are two rows. MCP tools send no session id: they join the newest row with the same `agent` and `project`, or open `agent:project`. Pass both on every call. The question screen is shared: one question is shown at a time.

**What does the bridge send to the device?**

Whatever a hook or a tool puts in a title or body. For Claude Code that is the first 120 characters of each prompt, a short tool line, the answer cut to 600 characters, and the permission name and input. It goes over Bluetooth to the screen. The daemon keeps the rows in memory and in `sessions.json`, so a restarted daemon shows them again; a row goes after `session_ttl_s` without an update. `daemon.log` holds each question's title and the start of a request that fails. Nothing leaves the machine except over Bluetooth. Add a `matcher` on `PreToolUse`, or remove `UserPromptSubmit`, if that is too much. [Security](architecture/security.md).

**How far can the Flipper be?**

Bluetooth LE range, a few metres indoors. When the link drops, the Flipper shows Disconnected and closes after the Link lost delay (30 seconds by default). The daemon reconnects and replays on the next message.

**Other firmware (Momentum, Unleashed)?**

Untested. The app is built for official firmware 1.5.x and uses only stock RPC. Reports are welcome.

**Why Python?**

The device app has to be C. ufbt builds a native `.fap`, and the Flipper's JavaScript runtime has no Bluetooth module. On the computer, Bleak is the mature cross-platform BLE library, the official protobuf schema has a Python toolchain, and the MCP SDK is available in Python. One language covers the daemon, the CLI, MCP, and the hooks. A TypeScript MCP client can still use the HTTP endpoint.

**Linux or Windows?**

Untested. Bleak supports both. On Linux, `scan`, `ping`, and the daemon may work as they are. `flipper-bridge daemon install` is macOS launchd only: run `python -m bridge.daemon` under systemd or by hand. Without `launchctl`, `flipper-bridge setup` restarts the daemon instead of installing the service. The `terminal` mode of a launch template needs macOS. On Windows the daemon does not start as it is: it uses `fcntl` and a Unix socket, which Windows Python does not have. The `chflags` workaround in [Troubleshooting](usage/troubleshooting.md) is macOS-only.

**The Flipper froze.**

Hold Back and Left for about 5 seconds. Then print the daemon log and the app's own log from the Flipper:

```sh
# The daemon log
flipper-bridge log

# The app's log, read from the Flipper
flipper-bridge device-log
```

Open an issue with the last lines of both.

**Where do the token numbers come from?**

The Claude Code hooks read the session transcript under `~/.claude/`. Context tokens are the last assistant message's input plus cache read plus cache creation, rounded (`719k`). Turn output is the current turn's output tokens, and only when the whole turn fits in the last 1 MB of the transcript, which is what the hook reads on each event. The bar is that context size against 200k, or against 1M when the model id holds `1m` or the count is above 200k. The answer text comes from the last 256 KB. The turn count is read over the whole file at the end of a turn, for a transcript up to 64 MB. The numbers are Claude Code's own figures. pi sends its own numbers. An MCP client sets `meta`, `ctx_pct`, and `model` on `flipper_notify` instead. No usage data means "No stats yet".

**Why is there no plan usage?**

Plan bars, reset rows, and Cost come from the status line, not the hooks. Install the status line:

```sh
flipper-bridge statusline install
```

Then start a new session. Claude Code reports plan usage for Pro, Max, and Ultra, after the first API response. The daemon must be running, and the session must already have a row. Plan numbers are for the whole account. Cost is this session and starts over on `/clear`.

**Can I answer a permission in the terminal while the Flipper shows it?**

Yes for Claude Code. By default the Flipper only shows the prompt and the terminal answers it. With `permission_wait_s` above 0, either place answers, and the terminal answer kills the hook. The daemon takes the question off the Flipper and restores the row. Messages that arrived meanwhile are held, and shown only if the question ends without a button. [Claude Code](usage/claude-code.md).

**Can I talk back to the agent?**

With canned messages, yes. Queue tab, up to 8 lines of 60 characters. Claude Code and Cursor take the line when a turn ends. An idle Claude Code or Cursor session waits until you type something and that turn ends. pi takes the line within about 2 seconds: it starts a turn in an idle session and steers a running one. This replaces the list:

```sh
flipper-bridge messages set "Continue" "Run the tests"
```

Free text and voice are not implemented. [Questions and the queue](usage/questions-and-queue.md).

**Can I turn the buzzing off?**

Settings → an event level, the Sound and Vibration masters, or the Silence switch (no sound and no buzz for any event). Five of the eleven events are off by default: Update, Tool call, New task, Subagent done and Session open. The Flipper's own notification settings still apply. [Settings](usage/settings.md).

From the computer, turn one event off, or turn on Silence:

```sh
# One event off
flipper-bridge settings set ev_subagent=off

# Silence on
flipper-bridge settings set silent=on
```

**The LED keeps blinking.**

A question is waiting. The reminder blinks in hardware (yellow, for 5 minutes by default) and buzzes again every 2 minutes, at most 3 times, until you answer, dismiss, or the link drops. This turns the blinking off:

```sh
flipper-bridge settings set remind_light=off
```

**Why no token count on Cursor?**

The count comes from the Claude Code transcript. Cursor does not write one the hooks can read. pi sends its own count, so pi rows have one.

**Why no sound on tool calls?**

Tool calls default to off. Set Tool call to all, and keep the Sound master on.

**Why did it disconnect?**

The daemon drops the link after 15 minutes without agent traffic. The app closes after the Link lost delay unless that setting is stay open. The next hook or MCP call reconnects and replays. `idle_disconnect_s` (0 to 86400) and the Link lost row change the two waits. [Settings](usage/settings.md).

**How do I turn the Bluetooth link off?**

Run `flipper-bridge disconnect`, or choose Settings > General > Disconnect on the Flipper and confirm. From the computer, the Agent Bridge app on the Flipper closes first, so the Flipper is free at once. The link stays off, also across a daemon restart and a restart of the computer, until you run `flipper-bridge connect`. While it is off the hooks still run and nothing is sent, a question goes to the terminal's own prompt, and the MCP tools answer `the link is off: run flipper-bridge connect`.

```sh
# Link off
flipper-bridge disconnect

# Link on, and connect now (exits 1 if the Flipper is not found)
flipper-bridge connect
```

`flipper-bridge daemon stop` is not the way: under the login service launchd starts the daemon again.

**Does it work after I restart the computer?**

Yes, on macOS. `flipper-bridge setup` installed a login service, so the daemon starts at login and the next agent message connects to the Flipper, unless you turned the link off with `flipper-bridge disconnect`.

**Can the Flipper stay connected?**

Set `idle_disconnect_s` to `0` in `config.json`. Then run setup again. It restarts the daemon:

```sh
flipper-bridge setup
```

It connects at start, does not drop the link for being idle, and brings the link and the app back within about 30 seconds when either is down. A standing link uses more battery than the 15-minute default.

**Can I answer the permission prompt on the Flipper?**

Yes, if you turn it on. By default (`permission_wait_s` is `0`) Claude Code asks on the computer, and the Flipper only shows the question as a Needs you row (yellow blink, buzz, and sound by default). To also ask on the Flipper, set `"permission_wait_s": 30` in `config.json`. Then install the hooks again:

```sh
flipper-bridge setup
```

With a number of seconds (1 to 600) the question is on the Flipper for that long, with Claude Code's own prompt showing in the terminal at the same time. An answer in either place ends it. Cursor and pi always ask on the computer.

**There is an old demo row.**

Remove it by agent and folder name:

```sh
flipper-bridge remove --agent claude --project demo
```

Or use `--sid` with the row key that `flipper-bridge daemon status` shows. A silent row disappears after `session_ttl_s` (6 hours).

**Where is the daemon's state?**

`~/.config/flipper-agent-bridge/`: `config.json`, `bridge.sock`, `daemon.pid`, `daemon.lock`, `daemon.log`, `paused` (present while the link is turned off), `uninstalled` (present after `flipper-bridge uninstall`, until `setup`), `sessions.json` (the rows, kept over a restart), `launchd.log` (macOS login service), and `cursor-replies/` (Cursor's last answers while a turn ends). Your own tables are there too: `launch.json`, `ir.json`, `tags.json`, and `runs/` (launch run logs). `FZ_HOME` moves the folder, and `FZ_CONFIG` moves `config.json`. Delete `config.json` to force a new scan.
