# FAQ

**Why does it refuse to connect while the phone app is open?**
A Flipper Zero accepts one Bluetooth central at a time. The Flipper mobile app, another computer, or a second copy of this bridge all count. Disconnect the phone app and retry.

The bridge enforces the same rule on the computer side: direct `flipper-bridge` commands (`scan`, `ping`, `ls`, `send`, ...) refuse while the daemon runs and the link is on. Run `flipper-bridge disconnect` first; after that they work without `--force`, which skips the check.

**Does it work over USB?**
No, Bluetooth only today. The transport in `bridge/rpc.py` is Bleak over the Flipper's BLE serial service. qFlipper can stay connected over USB at the same time; the Flipper runs USB and Bluetooth RPC sessions in parallel.

**Can several agents use it at once?**
Yes. The daemon holds the single Bluetooth link and serves any number of MCP clients plus the hooks.

Each session gets its own row on the Flipper (up to 8). The hooks key rows by the agent's session id, so two Claude Code sessions in one folder are two rows; the MCP tools, which send no session id, go to the newest row with the same `agent` and `project`, else to a row named `agent:project`.

Pass `agent` and `project` on every call so your session is not merged into another one. The only shared thing is the question screen: one question is shown at a time.

**Which agents does it support?**
Claude Code, Cursor and pi have hooks, so their sessions show up by themselves. Any other agent that speaks MCP (Codex, Gemini CLI, ...) can use the MCP tools only: it can notify, ask and drive the Flipper, but it gets no automatic rows.

**What does the bridge send to the device, and where does it go?**
Whatever the hooks or tools put in a title or body:

- The first 120 characters of each prompt (`UserPromptSubmit`).
- Tool arguments such as a shell command or a file name (`PreToolUse`, `PermissionRequest`).
- The agent's answer, cut to 600 characters (`Stop`).

It travels over the Bluetooth link to the Flipper screen and is kept in the daemon's memory and in `sessions.json` as the session list (`flipper-bridge status --json`). `daemon.log` holds the title of each question and the start of a request that fails, not the prompt or the tool arguments, and nothing leaves your machine except over that Bluetooth link. If that is too much, add a `matcher` to the `PreToolUse` hook, or remove the `UserPromptSubmit` entry; see [hooks.md](hooks.md).

**How far can the Flipper be from the Mac?**
Bluetooth LE range, a few metres indoors. When the link drops the Flipper shows a Disconnected notice and the app closes after the Link lost delay (30 seconds by default). The daemon reconnects and replays the session list on the next message, so you can walk away and come back.

**Does it work with Momentum, Unleashed or other firmware?**
Untested. The app is built against the official SDK and uses only stock RPC, so it may work, but nothing here has been run on other firmware. Reports welcome.

**Why Python and not TypeScript?**
The device side has to be C (ufbt builds native `.fap` files; the Flipper's JavaScript runtime has no Bluetooth module). On the computer side the mature cross-platform BLE library is Bleak (Python), the official protobuf schema has a Python toolchain, and the MCP SDK is available in Python.

One language for the daemon, the CLI, the MCP server and the hooks kept the project small. A TypeScript MCP client can connect to the HTTP endpoint without caring what the daemon is written in.

**Can I run it on Linux or Windows?**
Both are untested; macOS is the only system the project is tested on.

- Linux: Bleak supports BlueZ, so `flipper-bridge scan`, `flipper-bridge ping` and the daemon may work as they are.
- The login service (`flipper-bridge daemon install`) is macOS-only (launchd). On Linux run `python -m bridge.daemon` under systemd or by hand instead; `flipper-bridge setup` does a plain stop and start of the daemon when there is no `launchctl`.
- The hooks only need a path to the Python interpreter, so they should work. The `chflags` workaround in running.md is macOS-only and not needed elsewhere.
- Windows: expect the daemon not to start. It uses a Unix socket and `fcntl`, which native Windows Python does not have.

**The Flipper froze. Now what?**
Hold Back + Left for about 5 seconds to reboot. Then `flipper-bridge log` and open an issue with the last lines; the app is written to never crash, so this is a bug.

**Where do the token numbers come from?**
The Stats tab of a session's detail (one stat per line: the context bar with its percentage, then the model, the turn count, `Context tokens` (for example `719k`) and `Turn output` (for example `5.7k`)) is filled by the Claude Code hooks. They read the session's transcript file, the JSONL that Claude Code writes under `~/.claude/`.

- `Context tokens` is the context size of the last assistant message (input tokens plus cache reads and cache writes), rounded to thousands.
- `Turn output` is the current turn's output tokens, shown only when the whole turn is inside the transcript tail the hook reads (a very long turn shows none until the next turn).
- The bar is that context size against the model's window (200k, or 1M for a `[1m]` model).
- Only the last 1 MB of the transcript is read, on each hook event; the turn count is read over the whole file (up to 64 MB) at the end of a turn.

The numbers are Claude Code's own usage figures, not a bill, and nothing is sent anywhere but the Flipper. An MCP client that wants its own stats on the device passes `meta` (up to 32 ASCII characters), `ctx_pct` and `model` to `flipper_notify`. If the transcript has no usage data the tab says "No stats yet".

**Why is there no plan usage on the Stats tab?**
Plan usage (the `Plan 5h` and `Plan week` bars, the `5h resets in` and `Week resets in` rows) and `Cost` come from Claude Code's status line, not from the hooks. Run `flipper-bridge statusline install` and start a new Claude Code session (`flipper-bridge setup` does it too). Claude Code only reports plan usage for Pro, Max and Ultra subscribers, and only after the first API response of a session, so an API-key user never sees it and a fresh session needs one answer first.

The daemon must be running, and the session must already have a row (a hook makes it). The plan numbers are for the whole account, the cost is Claude Code's estimate for this session and starts over on `/clear`. `flipper-bridge statusline uninstall` brings back your previous status line.

**Can I answer a permission in the terminal while the Flipper shows it?**
Yes. Claude Code shows its own prompt in the terminal while the question is on the Flipper, and either place can answer. Answer in the terminal and Claude Code stops the hook; the daemon notices, takes the question off the Flipper and puts the row back as it was.

Messages that arrive for that row meanwhile (the terminal's "Needs you", a tool call) are held and shown only if the question ends without an answer from the device. A question nobody answers leaves the screen after `permission_wait_s` (10 minutes by default) with no "No answer" row, and the terminal prompt stays.

**Can the permission prompt be on the computer instead of the Flipper?**
Yes. Set `permission_wait_s` to `0` in `~/.config/flipper-agent-bridge/config.json` and run `flipper-bridge setup` again (the value is read when the hooks are installed). Then Claude Code asks on the computer, and the Flipper only shows the question as a Needs you row update (yellow blink, buzz and sound by default).

With a number of seconds (default 600, up to 600) the question is on the Flipper for at most that long, with Claude Code's own prompt showing in the terminal at the same time; an answer in either place ends it. By default the buttons stay on the Flipper until you answer, for at most 10 minutes.

Cursor always asks on the computer; its hooks put no permission question on the Flipper.

**The row still says Working after Claude hit its usage limit.**
Run `flipper-bridge setup` again. It installs the `StopFailure` hook, and then a rate-limited or failed turn turns the row Failed with the error name Claude Code gives (`rate_limit`, `overloaded`, ...). Without the hook nothing tells the bridge the turn ended, so the row stays as it was.

**Can I talk back to the agent from the Flipper?**
Yes, with canned messages. A session's detail has a Queue tab that lists the messages in `/ext/apps_data/agent_bridge/messages.txt` (up to 8 of 60 characters; defaults such as "Continue" and "Run the tests and fix what fails"). Select one, OK, and confirm "Queue for <project>?".

Change the list with `flipper-bridge messages set "Continue" "Run the tests"`.

The message is queued, and the agent takes it when a turn ends, because hooks cannot wake an idle session. A working agent takes it at once at the end of its current turn: Claude Code's `Stop` hook blocks the stop with the message as the next instruction, Cursor's `stop` hook returns it as the follow-up prompt. A message queued for an idle session waits until you type something in that chat and that turn ends; the bridge does not type into terminals, and free text is not built (the Queue tab sends saved lines only).

**Can I turn the buzzing off?**
On the device: open Settings from the last row of the home list (or press Left). The quickest ways are the first two rows:

- **Profile** picks Loud, Normal, Quiet or Silent in one step.
- **Silence** stops all sound and buzzing until you turn it off (the LED still works, and the home list says `silent`).

For finer control, set a level per event in the Alerts group (off, light, buzz, light+buzz or all), or switch the masters Sound, Vibration, LED or Wake screen off in the General group. The Question reminder group is described below.

The settings are saved on the SD card at `/ext/apps_data/agent_bridge/settings.txt`; from the computer, `flipper-bridge settings` shows them and `flipper-bridge settings set key=value` changes them. The Flipper's own notification settings still apply on top, and what each event does is in [protocol.md](protocol.md#what-buzzes-when).

**How do I stop the LED blinking on every tool call?**
It does not blink by default: the Tool call level is off. If you turned it on, set Settings > Alerts > Tool call to off, or run `flipper-bridge settings set ev_tool=off`. The other events keep their own levels, so a question or Done still signals.

**The LED keeps blinking, why?**
A question is waiting. While a question is open the LED blinks in hardware in the reminder colour (yellow by default) and the device buzzes again every 2 minutes, at most 3 times. It blinks for 5 minutes by default (`remind_light` in Settings). It stops sooner when you answer or dismiss the question, when the link drops, when the session is removed or when the app exits.

Settings > Question reminder changes how often it buzzes (`remind_every`), how many times (`remind_max`), how long the LED keeps blinking (`remind_light`: off, 1, 2 or 5 minutes, or until answered) and its colour (`remind_led`). The LED master toggle off silences the blink too. From the computer: `flipper-bridge settings set remind_light=off`.

**Why is there no token count on a Cursor session?**
The token count comes from the Claude Code transcript. Cursor writes no transcript the hooks can read, and it exposes no token counts, cost or plan usage to hooks at all, so those Stats rows stay empty for a Cursor session. What does show: Model (Cursor's model name) and, after a compaction, Context (Cursor's `context_usage_percent`).

**Why did a Cursor session show up twice?**
Cursor runs the Claude Code hooks in `~/.claude/settings.json` as well as its own. The Claude hook recognises Cursor's calls (the payload carries `cursor_version`, or `CURSOR_VERSION` is set) and exits at once, so a Cursor conversation has one `cursor:...` row. If you see a second `claude:...` row named after Cursor's folder, your hooks point at old code: run `flipper-bridge setup`.

Remove the stale row with `flipper-bridge remove --sid <key>` (keys in `flipper-bridge status --json`), or wait: it goes away by itself after `session_ttl_s`.

**Why no sound for tool calls?**
Tool calls default to the level off. Set Tool call to all (Settings > Alerts, or `flipper-bridge settings set ev_tool=all`) and each one also vibrates and plays a short tick. The Sound master must be on, and the Flipper's own silent mode still applies.

**The app showed something odd. How do I see what it received?**
The app keeps a log on the SD card at `/ext/apps_data/agent_bridge/log.txt`: every message (op, session, state, lengths, the tab keys as parsed), what it made the device do, questions opened and answered, link drops and why it exited. `flipper-bridge device-log` prints the end of it (`--all` for the rotated file too), and an agent can call the MCP tool `flipper_device_log`. The format is in [running.md](running.md#pull-the-device-log).

**Why did the Flipper disconnect, or the app close?** (The Flipper disconnects after a while.)
By design. The daemon drops the Bluetooth link after 15 minutes without agent traffic (hooks or MCP calls) to save the Flipper's battery. The app then shows "Computer link lost" and closes after the Link lost delay (10 s, 30 s, 2 min, or never if set to stay open).

The next hook or MCP call reconnects, which takes a few seconds, or up to about 40 seconds if the Flipper is slow to advertise again; the daemon starts the app again and replays the rows it remembers.

To keep the link longer, set `idle_disconnect_s` in `~/.config/flipper-agent-bridge/config.json` (0 to 86400), for example `{"idle_disconnect_s": 3600}` for one hour, or `0` to stay connected. A daemon restart (`flipper-bridge daemon stop`) or `flipper-bridge setup` applies it. If the link drops sooner than that, `flipper-bridge log` and `flipper-bridge device-log` say why.

**Can the Flipper stay connected all the time?**
Yes: set `idle_disconnect_s` to `0` in `~/.config/flipper-agent-bridge/config.json` and restart the daemon (`flipper-bridge daemon stop`; the login service starts it again, or run `flipper-bridge setup`). The daemon then connects as soon as it starts and never drops the link for being idle. When the link is lost (the Flipper was away, rebooted, or the app was closed) it reconnects and starts the app again within about 30 seconds, trying until the Flipper is back.

The cost is the Flipper's battery: a standing Bluetooth link drains it faster than the default 15 minutes of idle time.

**How do I turn the Bluetooth link off, and on again?**
Run `flipper-bridge disconnect`: it closes the app on the Flipper, then the link, and the link stays off, also across a daemon restart and a restart of the computer. `flipper-bridge connect` turns it on and connects now (it exits 1 if the Flipper is not found), and `flipper-bridge setup` also ends a disconnect. On the Flipper it is Settings > General > Disconnect (the last row), then OK on the "Disconnect?" screen; the app closes itself.

While it is off, hooks still run but send nothing (the rows are shown again when you connect), a question returns at once so the terminal's own prompt asks, and MCP tools answer with `the link is off: run flipper-bridge connect`. `ir send`, `ir learn`, `nfc learn` and `flipper_nfc_wait_tap` give the same note at once instead of waiting. `flipper-bridge status` shows `link: off`. Details: [running.md](running.md#turn-the-link-off-and-on).

**Does it work again after I restart the computer?**
Yes, by itself on macOS. `flipper-bridge setup` installed a login service (`com.flipper-agent-bridge.daemon`), so the daemon starts at login. It does not connect at once: the next agent message connects to the Flipper (only `idle_disconnect_s` set to `0` keeps the link always on).

If you ran `flipper-bridge disconnect` before the restart, the link stays off until `flipper-bridge connect`. Because the service restarts the daemon, `flipper-bridge daemon stop` only restarts it: to turn the link off use `disconnect`, to remove the service use `flipper-bridge daemon uninstall`.

**How do I change how long it waits?**
Two places. On the Flipper, Settings > General > Link lost sets how long the app stays open after the link drops. On the computer, `~/.config/flipper-agent-bridge/config.json` takes:

| Key | What it sets | Default | Range |
|---|---|---|---|
| `idle_disconnect_s` | How long without agent traffic before the daemon drops the link; 0 = always connected. | 900 | 0 to 86400 |
| `session_ttl_s` | How long a row with no update stays on the Flipper. | 21600 | 300 to 604800 |
| `permission_wait_s` | How long a permission question stays on the Flipper (Claude Code's terminal prompt is showing meanwhile); 0 means the computer asks and the Flipper only shows Needs you. Rerun `flipper-bridge setup` after changing it. | 600 | 0 to 600 |

Restart the daemon after editing (`flipper-bridge daemon stop`); `flipper-bridge status --json` shows the values in effect. Details: [running.md](running.md#host-settings).

**How do I keep it quiet at night?**
Two ways. On the Flipper, Settings > General > Night mode stops all sound until you turn it off; the light and the buzz still work, so a question can still reach you. On the computer, `"night_mode": 1` in `~/.config/flipper-agent-bridge/config.json` does the same only between two hours (`night_start_h`, default 22, and `night_end_h`, default 6, by the computer's clock); restart the daemon to apply it.

For no buzz either, use Silence on the first Settings page. Details: [running.md](running.md#host-settings).

**How do I update to a new version?**
Pull, install again and run setup, in the folder you cloned (clone it again if you deleted it). Then open new agent sessions. See [running.md](running.md#14-update-to-a-new-version).

```sh
# in the cloned folder
git pull
uv tool install --reinstall .
flipper-bridge setup
```

**How do I remove everything?**
Two commands. The first removes the hooks, the status line, the extensions, the MCP entries, the login service and the app on the Flipper; the second removes the command itself. Add `--purge` to also delete the settings and logs, `--keep-app` to leave the app on the Flipper, and see [running.md](running.md#15-uninstall). Agent sessions that are open keep their hooks until you restart them, but they do nothing: after an uninstall no client starts the daemon, until `flipper-bridge setup`, `daemon install` or `connect` turns the bridge on again (`daemon start` does not).

```sh
flipper-bridge uninstall
uv tool uninstall flipper-agent-bridge
```

**Can an agent use the Flipper's own apps (Sub-GHz, NFC, Infrared)?**
Yes, through MCP: `flipper_open_app` starts the app and returns a screenshot, `flipper_press` presses buttons, `flipper_close_app` brings the agent list back, and `flipper_ls`, `flipper_read_file` and `flipper_write_file` reach the SD card. Ask in any chat, for example "what is this card?". While an app is open the Flipper is "in use" for 1 to 30 minutes: row updates wait, a question from a hook is not shown (the terminal asks instead) and the daemon leaves the screen alone.

It cannot sense with a camera, microphone, Wi-Fi or GPS, and Bluetooth scanning is not available because the radio is busy with the computer link. It transmits (sends a signal, emulates a card) only when you asked for exactly that. Details: [running.md](running.md#let-the-agent-drive-the-flipper).

**There is an old "demo" row on the Flipper. How do I remove it?**
`flipper-bridge remove --agent claude --project demo` (or `--sid` with the exact key from `flipper-bridge status --json`). A row with no update for `session_ttl_s` (6 hours by default) goes away by itself.

**Where is the daemon's state?**
`~/.config/flipper-agent-bridge/`: `config.json` (saved Flipper address and the host settings), `bridge.sock`, `daemon.pid`, `daemon.lock`, `daemon.log`, `launchd.log`, `sessions.json`, `paused` (only while the link is off), `uninstalled` (the marker an uninstall leaves), and when you use them `launch.json` with the `runs/` logs, `ir.json` and `tags.json`. To force a new scan, remove the `address` and `name` keys from `config.json` (do not delete the file: it also holds your settings).
