<h1 align="center">flipper-agent-bridge</h1>

<p align="center">
  <b>See your AI coding agents on a Flipper Zero. Answer them with its buttons.</b><br>
  📖 <a href="https://nikheal25.github.io/flipper-agent-bridge/"><b>Read the docs</b></a>
</p>

<p align="center">
  <a href="https://github.com/nikheal25/flipper-agent-bridge/actions/workflows/ci.yml"><img src="https://github.com/nikheal25/flipper-agent-bridge/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/python-3.12-blue.svg" alt="Python 3.12">
  <img src="https://img.shields.io/badge/platform-macOS-lightgrey.svg" alt="Platform: macOS">
  <a href="https://nikheal25.github.io/flipper-agent-bridge/"><img src="https://img.shields.io/badge/docs-site-orange.svg" alt="Documentation site"></a>
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#usage">Usage</a> ·
  <a href="#stop-restart-reset">Stop</a> ·
  <a href="#update">Update</a> ·
  <a href="#uninstall">Uninstall</a> ·
  <a href="#troubleshooting">Troubleshooting</a> ·
  <a href="#commands">Commands</a> ·
  <a href="#mcp-tools">MCP tools</a> ·
  <a href="#documentation">Docs</a>
</p>

<div align="center">
<table>
  <tr>
    <td align="center"><img src="docs/images/home-list.png" width="240" alt="The session list on the Flipper: the header Agents 6, then four rows: one Claude row selected, reading Bash, and three Cursor rows, reading Idle, Shell and Shell"></td>
    <td align="center"><img src="docs/images/tab-now.png" width="240" alt="The Feed tab on the Flipper: the tab bar, the tool name Bash, the output tokens 23k, and the last tool calls"></td>
    <td align="center"><img src="docs/images/permission.png" width="240" alt="A permission prompt on the Flipper: Allow Bash? with the command gh run list --branch main --limit 4, the options Allow and Deny, and the hints Back: skip and Pick"></td>
  </tr>
  <tr>
    <td align="center"><b>See every session</b><br>One row for each agent session</td>
    <td align="center"><b>Watch it work</b><br>The tool that runs now</td>
    <td align="center"><b>Approve it</b><br>Allow / Deny, in the terminal and on the Flipper</td>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/question.png" width="240" alt="A question on the Flipper: the title Commit the screen.., the options Commit and push, Commit only and Not yet, and the hints Back: skip and Pick"></td>
    <td align="center"><img src="docs/images/tab-stats.png" width="240" alt="The Stats tab on the Flipper: bars for Context 30%, Plan 5h 47% and Plan week 13%, and the times until the 5 hour and weekly resets"></td>
    <td align="center"><img src="docs/images/tab-queue.png" width="240" alt="The Queue tab on the Flipper: the saved messages Continue (selected), Review your changes, Run the tests, Summarise what you did and Stop here and wait for me"></td>
  </tr>
  <tr>
    <td align="center"><b>Answer it</b><br>A question with its options</td>
    <td align="center"><b>Check the limits</b><br>Context and plan usage</td>
    <td align="center"><b>Reply</b><br>Queue a saved message</td>
  </tr>
</table>
</div>

Every Claude Code, Cursor or pi session gets a row on the Flipper: what it does now, whether it needs you, its last answer. The bridge runs on official firmware and needs one small app on the SD card.

## Install

```sh
git clone https://github.com/nikheal25/flipper-agent-bridge.git
cd flipper-agent-bridge
uv tool install .
flipper-bridge setup
```

**That is all. You are done.** Open a new agent session. The app opens on the Flipper by itself and the row appears.

Want to test it first? This makes the Flipper buzz and show "Hello" for a few seconds, and leaves nothing on the screen:

```sh
flipper-bridge test
```

`setup` connects your agents, starts the daemon and puts the Agent Bridge app on the Flipper. The daemon is the background program that holds the Bluetooth link to the Flipper. The first time, allow Bluetooth when macOS asks, and press <kbd>OK</kbd> on the Flipper when it shows a pairing code.

| You need | Notes |
|---|---|
| A Mac with Bluetooth | Linux and Windows are untested. |
| [uv](https://docs.astral.sh/uv/) | It installs the command, and Python 3.12 for you. |
| Claude Code, Cursor or pi | At least one, already installed. |
| A Flipper Zero | Official firmware 1.5.x, an SD card, Bluetooth on, in range. |
| The Flipper Mobile App closed | The Flipper accepts one Bluetooth link at a time. |

> [!TIP]
> `flipper-bridge setup` is safe to run again at any time. A step that fails says `failed`, and the other steps still run. Before each edit of a settings file, it saves the old file as `.bak`.

## Highlights

- 📟 **One dashboard for all your agents.** One row per session with a live state badge. Open a row for the tool feed, stats (context, cost, plan usage), subagents, files, git diff and your saved replies.
- ✅ **Approve in both places.** A Claude Code permission prompt shows Allow / Deny in the terminal and on the Flipper at the same time. Answer in either one. The bridge never hides or delays the terminal prompt.
- 🔌 **20 MCP tools.** Any MCP client can notify, ask, take a screenshot, press buttons, browse the SD card, or drive the Flipper's own apps (Sub-GHz, RFID, Infrared, iButton, GPIO).
- 🚀 **Hardware extras.** Start an agent from a Flipper button or on a cron schedule, show the agent state on an infrared lamp, or tap an NFC tag to start or approve a task.
- 🔔 **Alerts your way.** 11 events, each set to off, light, buzz, light and buzz, or all. 4 profiles, a Silence switch and a night mode.
- 🔒 **Local only.** The bridge talks to your agents and to your Flipper, and to nothing else.

## Usage

There is nothing to start. An agent session sends a message to the Flipper each time something happens in it. The first message opens the app (Apps > Tools > Agent Bridge) and adds a row.

### On the Flipper

1. **See.** Each agent session has a row with a badge: idle, working, needs you, done or failed. The session list holds up to 8 rows.
2. **Watch.** Press <kbd>OK</kbd> on a row. The Feed tab shows the tool that runs now and the last 4 tool calls, then the agent's answer.
3. **Answer.** When a question arrives, the Flipper buzzes and shows it. Move with <kbd>Up</kbd> / <kbd>Down</kbd>, pick with <kbd>OK</kbd>, skip with <kbd>Back</kbd>.
4. **Reply.** On the Queue tab, queue one of your saved messages for the agent.

A Claude Code permission prompt shows in both places at the same time: Allow / Deny in the terminal, and Allow / Deny on the Flipper. An answer in either place ends it. A background subagent has no terminal prompt in Claude Code, so its request shows on the Flipper only.

#### Buttons

| Button | In the session list | In a session |
|---|---|---|
| <kbd>Up</kbd> / <kbd>Down</kbd> | Select a row | Scroll, or select a line |
| <kbd>OK</kbd> | Open the row | Open a waiting question, or pick the selected line |
| <kbd>Left</kbd> / <kbd>Right</kbd> | Open Settings / Launch | Go to the previous / next tab |
| <kbd>Back</kbd> | Close the app | Go back to the session list (in Files and Diff: up one level first) |

Hold <kbd>Back</kbd> on any screen to close the app at once. Launch starts a new agent session from a template. See [docs/launch.md](docs/launch.md).

#### Tabs

| Tab | Shows |
|---|---|
| **Feed** | The tool that runs now, the last 4 tool calls, then the agent's answer. |
| **Stats** | Context, plan usage, cost and model, as far as the agent reports them. |
| **Subs** | The subagents that are running, and the result of each finished one. |
| **Queue** | Your saved messages. Press <kbd>OK</kbd> on one, then <kbd>OK</kbd> again, to queue it for the agent. |
| **Files**, **Diff** | The session folder and its git changes, read-only. |
| **Info** | The agent, the session, the model, the folder and a switch that keeps the screen on. |

<p>
  <img src="docs/images/tab-files.png" width="256" alt="The Files tab on the Flipper: the folders bridge/, docs/, fap/, tests/ and website/">
  <img src="docs/images/tab-info.png" width="256" alt="The Info tab on the Flipper: the Keep screen on switch, the agent claude, the session, the model and the folder">
</p>

### On the computer

```sh
flipper-bridge status                               # show the daemon, the link and the rows
flipper-bridge log -f                               # follow the daemon log
flipper-bridge notify "Build done" --state done     # show a message on a row
flipper-bridge ask "Deploy?" --opts "Yes|No"        # ask on the Flipper, print the answer as JSON
flipper-bridge messages set "Continue" "Run tests"  # set the Queue tab's messages, up to 8
```

### Stop, restart, reset

| You want to | Run |
|---|---|
| Make the Flipper quiet and keep it quiet | `flipper-bridge disconnect`. It stays off, even after a restart. Your agents ask in the terminal. |
| Turn it back on | `flipper-bridge connect`. The rows come back. |
| Remove every row, or clear dead rows | `flipper-bridge reset`. It clears the Flipper and the saved rows, then restarts the daemon. The link stays as it is. |
| Remove one row | `flipper-bridge remove --sid KEY`. The key is in `flipper-bridge status`. |
| Restart the daemon | `flipper-bridge daemon stop`. It restarts, it does not stop: the login service starts it again. |
| Stop the daemon until the next agent message or command | `flipper-bridge daemon uninstall`. Back with `flipper-bridge daemon install`. |
| Stop it for good | `flipper-bridge uninstall` |

On the Flipper, **Settings > General > Disconnect** does the same as `flipper-bridge disconnect`. Only the computer can turn the link on again: run `flipper-bridge connect`.

<p>
  <img src="docs/images/settings-disconnect.png" width="256" alt="The General settings page on the Flipper, row 12 of 12: the Disconnect row is selected, with the help line Turn the computer link off">
  <img src="docs/images/disconnect-confirm.png" width="256" alt="The confirm screen on the Flipper: Disconnect? Link stays off. Reconnect: flipper-bridge connect, with the hints Cancel and OK">
</p>

### What happens by itself

| When | What happens |
|---|---|
| You restart the computer | The daemon starts at login. The next agent message connects to the Flipper and the rows come back. |
| The Flipper is off or out of range | The daemon keeps the rows. The next agent message reconnects and shows them. |
| No agent message for 15 minutes | The daemon drops the link to save battery, and the app closes 30 seconds later. The next message brings both back. |
| The link is off | It stays off, even after a restart, until you run `flipper-bridge connect` or `flipper-bridge setup`. |

## Supported agents

`flipper-bridge setup` connects Claude Code, Cursor and pi. It uses hooks: commands that an agent runs on its own events, for example when a tool starts.

| Agent | Connected by | Guide |
|---|---|---|
| Claude Code | Hooks, the status line (for the Stats tab) and the MCP server | [docs/hooks.md](docs/hooks.md) |
| Cursor | Hooks, when `~/.cursor` exists | [docs/cursor.md](docs/cursor.md) |
| pi | An extension and the MCP server, when pi is installed | [docs/pi.md](docs/pi.md) |
| Codex, Gemini CLI and any other MCP client | The MCP server only: you add its URL yourself | [MCP tools](#mcp-tools) |

Only Claude Code, Cursor and pi are tested. They differ in three ways:

| Behaviour | Claude Code | Cursor | pi |
|---|---|---|---|
| Permission prompt | In the terminal and on the Flipper, at the same time | On the computer | None of its own |
| A queued message arrives | At the end of a turn | At the end of a turn | Within 2 seconds |
| Stats tab | Plan usage, cost, context | Model, and context only after a compaction | Cost, context |

## Update

```sh
cd flipper-agent-bridge
git pull
uv tool install --reinstall .
flipper-bridge setup
flipper-bridge --version
```

`setup` restarts the daemon and updates the app on the Flipper. Open new agent sessions afterwards, because open ones keep the old hooks. The changes of each version are in [CHANGELOG.md](CHANGELOG.md).

## Uninstall

```sh
flipper-bridge uninstall                # remove everything setup installed, also the app on the Flipper
flipper-bridge uninstall --purge        # the same, and delete your settings and logs, also on the SD card
flipper-bridge uninstall --keep-app     # leave the app on the Flipper
uv tool uninstall flipper-agent-bridge  # last: remove the command itself
```

Keep the Flipper on and near, so that `uninstall` can remove the app. With no Flipper near, use `--keep-app`.

Your other Claude Code, Cursor and pi entries stay. Before each edit of a settings file, the bridge saves the old file as `.bak`. A status line you had before comes back.

> [!NOTE]
> Agent sessions that are open keep their hooks until you restart them. After the uninstall those hooks do nothing, and they cannot start the daemon again.

<details>
<summary>What is left behind, and how to remove it</summary>

| Left behind | How to remove it |
|---|---|
| `~/.config/flipper-agent-bridge/` (settings, logs) and the app's data on the SD card | Run the uninstall with `--purge`. |
| The `.bak` copy next to each settings file that was edited | Delete it by hand. |
| The Flipper's pairing with the Mac | Remove it in System Settings > Bluetooth. On the Flipper, use Settings > Bluetooth > Forget All Paired Devices. |
| The Bluetooth permission that macOS gave | Turn it off in System Settings > Privacy & Security > Bluetooth. |
| A `flipper` MCP entry that you added to another client by hand | Delete it from that client's config file. |

</details>

## Troubleshooting

| Problem | What to do |
|---|---|
| `flipper-bridge: command not found` | Run `uv tool update-shell`, then open a new terminal. |
| Setup prints `failed` on a step | Read the line under that step and fix it. Then run `flipper-bridge setup` again. |
| The Flipper is not found | Turn Bluetooth on (Settings > Bluetooth on the Flipper), close the Flipper Mobile App, stay in range. If it is still not found, restart the Flipper. |
| Pairing fails | Forget the old pairing on the Flipper and in the macOS Bluetooth settings. Then run `flipper-bridge setup` again. |
| macOS never asked for Bluetooth | In System Settings > Privacy & Security > Bluetooth, turn on your terminal app. |
| No row for a session | Open a new agent session. Sessions that were open before `setup` have no hooks. |
| A question shows in the terminal, not on the Flipper | The link is off, the Flipper is out of range, or an agent has opened another app on the Flipper. Check `flipper-bridge status`. |
| `link: off` in the status | The link was turned off, on the computer or on the Flipper. Run `flipper-bridge connect`. |

<details>
<summary>Less common problems</summary>

| Problem | What to do |
|---|---|
| No row for Cursor | Cursor was not installed when you ran `setup`. Install it, then run `flipper-bridge setup` again. |
| Cursor asks for permission on the computer | Normal. Only Claude Code sends its permission prompts to the Flipper. |
| The Flipper shows its desktop, not the app | Normal after 15 minutes without an agent message, or after the link drops. The next agent message opens the app again. |
| `the bridge daemon holds the Bluetooth link` | You ran a direct command while the link is on. Use `flipper-bridge notify` or `flipper-bridge ask`, or run `flipper-bridge disconnect` first. |
| `the bridge is not set up on this computer` | The bridge was uninstalled, or never set up. Run `flipper-bridge setup`. |
| The Flipper's NFC app does not start | It may not start while the link is on. Run `flipper-bridge disconnect` first. |

</details>

For anything else, run `flipper-bridge log` and `flipper-bridge device-log`, then read [docs/running.md](docs/running.md#troubleshooting).

## Commands

| Command | Does |
|---|---|
| `flipper-bridge setup [--no-mcp]` | Install or update everything. Safe to repeat. |
| `flipper-bridge uninstall [--purge] [--keep-app]` | Remove everything that `setup` installed. |
| `flipper-bridge disconnect`, `flipper-bridge connect` | Turn the link off and on. |
| `flipper-bridge reset` | Remove every row and restart the daemon. |
| `flipper-bridge status [--json]` | Show the daemon, the link and the rows. |
| `flipper-bridge log [-n LINES] [-f]` | Show the end of the daemon log. |
| `flipper-bridge notify TITLE [BODY] [--state idle\|running\|done\|failed]` | Show a message on a row. |
| `flipper-bridge ask TITLE [--opts "Yes\|No"] [--body TEXT]` | Ask a question and print the answer as JSON. |
| `flipper-bridge remove [--agent NAME] [--project NAME] [--sid KEY]` | Remove a row from the Flipper. |
| `flipper-bridge test` | Show "Hello" on the Flipper, then remove the row again. |
| `flipper-bridge settings [set key=value ...]` | Print the app's settings, or change them. |
| `flipper-bridge messages [set "text" ...]` | Print the Queue tab's messages, or replace them. |
| `flipper-bridge device-log [--all]` | Print the app's log from the SD card. |
| `flipper-bridge --version` | Print the installed version. |
| `flipper-bridge --help` | List every command, in groups. The bare `flipper-bridge` prints the same. |

<details>
<summary>Single parts of the setup</summary>

| Command | Does |
|---|---|
| `flipper-bridge daemon status\|start\|stop\|log\|install\|uninstall` | Manage the daemon and its login service. |
| `flipper-bridge hooks install\|uninstall\|show` | Manage the Claude Code hooks. |
| `flipper-bridge statusline install\|uninstall\|show` | Manage the Claude Code status line. |
| `flipper-bridge pi install\|uninstall\|show` | Manage the pi extension. |
| `flipper-bridge install` | Upload the app to the Flipper. |

</details>

<details>
<summary>Launch, infrared and NFC (off until you set them up)</summary>

| Command | Does | Guide |
|---|---|---|
| `flipper-bridge launch list\|show\|add\|remove\|run\|runs\|enable\|disable\|on\|off` | Manage the launch templates and their schedule. | [docs/launch.md](docs/launch.md) |
| `flipper-bridge ir list\|on\|off\|send\|learn\|remove\|remotes\|reload` | Manage the infrared lamp and the clicker. | [docs/hardware.md](docs/hardware.md) |
| `flipper-bridge nfc list\|learn\|remove\|rules` | Manage the NFC tags, also the tag that approves commands. | [docs/hardware.md](docs/hardware.md) |

</details>

<details>
<summary>Direct to the Flipper, for debugging</summary>

Run `flipper-bridge disconnect` first and `flipper-bridge connect` when you are done.

| Command | Does |
|---|---|
| `flipper-bridge scan`, `ping`, `info` | Find the Flipper, measure the link, print the firmware details. |
| `flipper-bridge ls`, `read`, `write` | List, read and write files on the SD card. |
| `flipper-bridge start`, `exit` | Start an app, close it. |
| `flipper-bridge press`, `screen` | Press a button, capture the screen. |
| `flipper-bridge send`, `alert` | Show a message without the daemon, buzz the Flipper. |

</details>

For every flag, run `flipper-bridge COMMAND --help` or read [docs/running.md](docs/running.md).

## MCP tools

The endpoint is `http://127.0.0.1:8420/mcp` (MCP over HTTP, this computer only). `flipper-bridge setup` registers it with Claude Code and pi. In any other client, add the URL yourself, for example in `~/.cursor/mcp.json`:

```json
{"mcpServers": {"flipper": {"url": "http://127.0.0.1:8420/mcp"}}}
```

A client that cannot use an HTTP server runs the command `flipper-bridge-mcp` (MCP over stdio) instead.

| Tool | Does |
|---|---|
| `flipper_notify` | Update the session row. With the default alerts, a done or failed state buzzes. |
| `flipper_ask` | Show a question with 1 to 4 options and return the button pressed. |
| `flipper_status`, `flipper_ping`, `flipper_end_session`, `flipper_alert` | Report the link state, measure the latency, remove a row, buzz. |
| `flipper_open_app`, `flipper_press`, `flipper_screenshot`, `flipper_close_app` | Drive the Flipper's own apps. |
| `flipper_ls`, `flipper_read_file`, `flipper_write_file`, `flipper_device_log` | Read and write the SD card, read the app's log. |
| `flipper_launch_list`, `flipper_launch_run` | List and start launch templates. |
| `flipper_ir_send`, `flipper_ir_remotes`, `flipper_nfc_wait_tap`, `flipper_tags` | Use infrared and NFC. |

Pass `agent` and `project` to `flipper_notify`, `flipper_ask` and `flipper_end_session`, so the session gets its own row. For arguments and return values, see [docs/running.md](docs/running.md#the-mcp-tools).

## Configuration

| Where | What | Change it with |
|---|---|---|
| On the Flipper | Alerts, profiles, Silence, night mode, list order, what happens when the link is lost | The app's Settings screen, or `flipper-bridge settings set key=value` (profiles: on the Flipper only) |
| On the Flipper | The Queue tab's messages (up to 8) | `flipper-bridge messages set "Continue" "Run the tests"` |
| `~/.config/flipper-agent-bridge/config.json` | The computer side, see the keys below | Edit the file, then run `flipper-bridge daemon stop` |

<p>
  <img src="docs/images/settings.png" width="256" alt="The Settings screen on the Flipper, page 1 of 7: Profile Normal, Silence off, General all on and Alerts Normal">
</p>

The keys of `config.json`:

| Key | Default | Meaning |
|---|---|---|
| `idle_disconnect_s` | 900 | Seconds without an agent message before the daemon drops the link. With 0, it never drops the link. |
| `session_ttl_s` | 21600 | Seconds a row stays without an update. |
| `permission_wait_s` | 600 | The most seconds a Claude Code permission prompt stays on the Flipper as Allow / Deny. The terminal prompt shows at the same time, and an answer in either place ends it. With 0, the Flipper does not ask: it plays the Needs you alert and only the terminal asks. After you change it, run `flipper-bridge setup`. |
| `night_mode` | 0 | 1 turns the sound off between the two hours below. |
| `night_start_h`, `night_end_h` | 22, 6 | The night hours, by the computer clock. |

## How it works

```mermaid
flowchart LR
    CC["Claude Code hooks and status line"] --> D
    CU["Cursor hooks"] --> D
    PI["pi extension"] --> D
    CLI["flipper-bridge notify and ask"] --> D
    MCP["Any MCP client"] -->|"HTTP 127.0.0.1:8420/mcp"| D
    D["Daemon on your computer"] <-->|"Bluetooth LE"| F["Flipper Zero with the Agent Bridge app"]
```

One daemon owns the link. Hooks, the command line and MCP clients all talk to it on this computer. The bridge never types into your agent's terminal.

| Part | Where | What it is |
|---|---|---|
| Daemon | `bridge/` | Python. It holds the link, keeps the rows, and serves the socket and the MCP endpoint. |
| Adapters | `bridge/` | The Claude Code hooks and status line, the Cursor hooks, the pi extension. |
| App | `fap/` | C, for official firmware. It draws the screens and sends your button presses back. |

> [!NOTE]
> The MCP endpoint listens on 127.0.0.1 only, and only your user can open the daemon's socket. See [SECURITY.md](SECURITY.md).

## Documentation

| Read | For |
|---|---|
| [docs/running.md](docs/running.md) | Every command, what you should see, troubleshooting. |
| [docs/hooks.md](docs/hooks.md) | The Claude Code hooks and the status line. |
| [docs/cursor.md](docs/cursor.md) | The Cursor adapter. |
| [docs/pi.md](docs/pi.md) | The pi extension. |
| [docs/launch.md](docs/launch.md) | Launch templates and the scheduler. |
| [docs/hardware.md](docs/hardware.md) | Infrared and NFC. |
| [docs/protocol.md](docs/protocol.md) | The Flipper text protocol and the daemon socket. |
| [docs/faq.md](docs/faq.md) | Short answers. |
| [The documentation site](https://nikheal25.github.io/flipper-agent-bridge/) | The same guides with search, and the architecture pages. |
| [llms.txt](website/static/llms.txt) | An index of the site for agents. |

## Contributing

```sh
git clone https://github.com/nikheal25/flipper-agent-bridge.git
cd flipper-agent-bridge
make test                  # run the Python and C tests; needs uv and a C compiler, no Bluetooth
./flipper-bridge setup     # run the bridge from this clone and point the hooks at it
```

In a clone, `./flipper-bridge` runs the same command from the source. How to build the app, the checks before a pull request and the release steps are in [CONTRIBUTING.md](CONTRIBUTING.md).

See also [SECURITY.md](SECURITY.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## License

MIT. See [LICENSE](LICENSE). The generated protobuf modules in `bridge/proto/` come from [flipperzero-protobuf](https://github.com/flipperdevices/flipperzero-protobuf) (BSD-3-Clause).
