<p align="center">
  <a href="https://nikheal25.github.io/flipper-agent-bridge/"><img src="docs/images/flipper-hero.png" width="620" alt="A Flipper Zero. Its screen shows the home screen: Agents 6, and one row for each session, with its state and tool"></a>
</p>

<h1 align="center">flipper-agent-bridge</h1>

<p align="center">
  <b>Your coding agents, on a Flipper Zero.</b><br>
  See every Claude Code, Cursor and pi session. Answer Claude Code permission prompts with a button.<br>
  Let your agent use the Flipper's radios.
</p>

<p align="center">
  <a href="#install"><b>Install</b></a> ·
  <a href="https://nikheal25.github.io/flipper-agent-bridge/docs/quickstart"><b>Quickstart</b></a> ·
  <a href="https://nikheal25.github.io/flipper-agent-bridge/"><b>Read the docs</b></a>
</p>

<p align="center">
  <a href="https://github.com/nikheal25/flipper-agent-bridge/actions/workflows/ci.yml"><img src="https://github.com/nikheal25/flipper-agent-bridge/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/python-3.12-blue.svg" alt="Python 3.12">
  <img src="https://img.shields.io/badge/platform-macOS-lightgrey.svg" alt="Platform: macOS">
  <a href="https://nikheal25.github.io/flipper-agent-bridge/"><img src="https://img.shields.io/badge/docs-site-orange.svg" alt="Documentation site"></a>
</p>

<p align="center">Works with <b>Claude Code</b> · <b>Cursor</b> · <b>pi</b> · any AI agent</p>

<p align="center">
  <a href="#what-you-can-do">What you can do</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#install">Install</a> ·
  <a href="#usage">Usage</a> ·
  <a href="#update">Update</a> ·
  <a href="#uninstall">Uninstall</a> ·
  <a href="#troubleshooting">Troubleshooting</a> ·
  <a href="#commands">Commands</a> ·
  <a href="#mcp-tools">MCP tools</a> ·
  <a href="#documentation">Docs</a>
</p>

## What you can do

All screen pictures come from a real Flipper. Select a picture to read more.

### [Agent sessions](https://nikheal25.github.io/flipper-agent-bridge/docs/agent-sessions)

See your Claude Code, Cursor and pi sessions on the Flipper. Use the Flipper's buttons to answer Claude Code permission prompts.

<table>
  <tr>
    <td width="33%" valign="top"><a href="https://nikheal25.github.io/flipper-agent-bridge/docs/usage/the-screen#home-screen"><img src="docs/images/home-list.png" width="256" alt="Home screen on the Flipper: Agents 6, one Claude row and three Cursor rows"><br><b>Home screen</b></a><br>Each agent session has one row. The row shows the state, the project and the current tool.</td>
    <td width="33%" valign="top"><a href="https://nikheal25.github.io/flipper-agent-bridge/docs/usage/questions#permission-prompts"><img src="docs/images/permission.png" width="256" alt="Permission prompt on the Flipper: Allow Bash? with the command, and Allow or Deny"><br><b>Permission prompts</b></a><br>A Claude Code permission prompt appears on the Flipper and in the terminal. The first answer wins.</td>
    <td width="33%" valign="top"><a href="https://nikheal25.github.io/flipper-agent-bridge/docs/usage/the-screen#agent-tool-calls"><img src="docs/images/tab-now.png" width="256" alt="Feed tab: the tool Bash, 23k output tokens and the last tool calls"><br><b>Agent tool calls</b></a><br>The Feed tab shows the tool calls while the agent works, and then the final answer.</td>
  </tr>
  <tr>
    <td width="33%" valign="top"><a href="https://nikheal25.github.io/flipper-agent-bridge/docs/usage/the-screen#context-and-plan-usage"><img src="docs/images/tab-stats.png" width="256" alt="Stats tab: Context 30%, Plan 5h 47%, Plan week 13% and the reset times"><br><b>Context and plan usage</b></a><br>The Stats tab shows how full the context window is, the cost, and how much of your Claude plan limits you used.</td>
    <td width="33%" valign="top"><a href="https://nikheal25.github.io/flipper-agent-bridge/docs/usage/the-screen#subagents"><img src="docs/images/tab-subs.png" width="256" alt="Subs tab: Subs(3), 3 running, three general-purpose subagents, and the heading Finished"><br><b>Subagents</b></a><br>The Subs tab lists the subagents that the agent started, and shows how many still run.</td>
    <td width="33%" valign="top"><a href="https://nikheal25.github.io/flipper-agent-bridge/docs/usage/saved-messages"><img src="docs/images/tab-queue.png" width="256" alt="Queue tab: Continue, Review your changes, Run the tests and more"><br><b>Send a saved message</b></a><br>Send a saved message, such as "Run the tests", to the agent from the Queue tab.</td>
  </tr>
  <tr>
    <td width="33%" valign="top"><a href="https://nikheal25.github.io/flipper-agent-bridge/docs/usage/files-and-diff#project-files"><img src="docs/images/tab-files.png" width="256" alt="Files tab: the folders bridge, docs, fap, tests and website"><br><b>Project files</b></a><br>The Files tab shows the folder of the session. You can open the folders in it and read the start of each file.</td>
    <td width="33%" valign="top"><a href="https://nikheal25.github.io/flipper-agent-bridge/docs/usage/files-and-diff#git-changes"><img src="docs/images/diff-file.png" width="256" alt="Diff tab: two added lines inverted, and removed lines that start with a minus"><br><b>Git changes</b></a><br>The Diff tab lists the files that git reports as changed, and shows the diff of each file.</td>
    <td width="33%" valign="top"><a href="https://nikheal25.github.io/flipper-agent-bridge/docs/usage/the-screen#session-details"><img src="docs/images/tab-info.png" width="256" alt="Info tab on the Flipper with the Keep switch and the details of the session"><br><b>Session details</b></a><br>The Info tab shows the agent, the model and the folder of the session.</td>
  </tr>
  <tr>
    <td width="33%" valign="top"><a href="https://nikheal25.github.io/flipper-agent-bridge/docs/usage/settings"><img src="docs/images/settings-alerts.png" width="256" alt="Alerts on the Flipper: Question, Done, Failed and Needs you, each set to all"><br><b>Settings</b></a><br>Set the light, buzz and sound for each event. You can also turn off the connection.</td>
  </tr>
</table>

### [Flipper tools for agents](https://nikheal25.github.io/flipper-agent-bridge/docs/flipper-tools)

Your agent can ask you a question on the Flipper, open the Flipper's apps, and read and write files on the SD card.

<table>
  <tr>
    <td width="33%" valign="top"><a href="https://nikheal25.github.io/flipper-agent-bridge/docs/usage/ask-a-question"><img src="docs/images/question.png" width="256" alt="A question on the Flipper: Commit the screen.., with Commit and push, Commit only and Not yet"><br><b>Let an agent ask you a question</b></a><br>The agent shows a question with up to four options on the Flipper. The agent receives the option that you select.</td>
    <td width="33%" valign="top"><a href="https://nikheal25.github.io/flipper-agent-bridge/docs/usage/drive-flipper-apps"><img src="docs/images/app-subghz.png" width="256" alt="The Sub-GHz app, opened by an agent: Read, Read RAW, Saved, Add Manually"><br><b>Let an agent control Flipper apps</b></a><br>The agent opens an app such as Sub-GHz or Infrared, presses buttons and reads the screen.</td>
    <td width="33%" valign="top"><a href="https://nikheal25.github.io/flipper-agent-bridge/docs/usage/sense#scan-for-radio-signals"><img src="docs/images/app-subghz-read.png" width="256" alt="The Sub-GHz app in Read: Scanning, 433.92 AM, 00/50"><br><b>Scan for radio signals</b></a><br>Claude Code listens with the Flipper for one to two minutes and reports the frequencies that had a signal.</td>
  </tr>
  <tr>
    <td width="33%" valign="top"><a href="https://nikheal25.github.io/flipper-agent-bridge/docs/usage/sense#find-a-radio-remotes-frequency"><img src="docs/images/app-subghz-analyzer.png" width="256" alt="The Frequency Analyzer on the Flipper, waiting for a signal: 000.000 MHz"><br><b>Find a radio remote's frequency</b></a><br>Hold a radio remote close to the Flipper and press a button on the remote. Claude Code reads the frequency.</td>
    <td width="33%" valign="top"><a href="https://nikheal25.github.io/flipper-agent-bridge/docs/usage/sense#identify-an-infrared-remote"><img src="docs/images/app-infrared-learn.png" width="256" alt="The Infrared app: Point the remote at IR port and push the button"><br><b>Identify an infrared remote</b></a><br>Point a remote at the Flipper and press one button. Claude Code reads the protocol and the command.</td>
    <td width="33%" valign="top"><a href="https://nikheal25.github.io/flipper-agent-bridge/docs/usage/sense#identify-a-card-or-fob"><img src="docs/images/app-rfid-read.png" width="256" alt="The 125 kHz RFID app reading: Reading 1/2, ASK, PSK, Don't move card"><br><b>Identify a card or fob</b></a><br>Hold a card against the back of the Flipper. Claude Code tells you what kind of card it is.</td>
  </tr>
</table>

- **[Let an agent show its status](https://nikheal25.github.io/flipper-agent-bridge/docs/usage/agent-status).** Codex and other AI agents can show their own row. The Flipper buzzes when the agent finishes.
- **[SD card files](https://nikheal25.github.io/flipper-agent-bridge/docs/usage/drive-flipper-apps#sd-card-files).** The agent lists, reads and writes files on the SD card, such as saved remotes.
- **[Monitor radio signals](https://nikheal25.github.io/flipper-agent-bridge/docs/usage/sense#monitor-radio-signals).** Claude Code listens with the Flipper for five minutes and lists the signals that it hears.
- **[MCP server](https://nikheal25.github.io/flipper-agent-bridge/docs/usage/mcp).** Setup adds the server to Claude Code and pi. For Cursor, Codex or any other AI agent, you add one server address.

For the scan and identify tasks, start Claude Code in the cloned folder, because that folder holds the flipper-sense skill. Only the two radio scans are tested on a real Flipper. See [Identify signals and cards](https://nikheal25.github.io/flipper-agent-bridge/docs/usage/sense).

### [Launch, infrared and NFC](https://nikheal25.github.io/flipper-agent-bridge/docs/launch-infrared-nfc)

These three features are optional. Set up each feature before you use it.

<table>
  <tr>
    <td width="33%" valign="top"><a href="https://nikheal25.github.io/flipper-agent-bridge/docs/usage/infrared"><img src="docs/images/settings-ir.png" width="256" alt="Settings, General on the Flipper with the IR remote row selected"><br><b>Infrared status light and TV remote</b></a><br>A lamp with an infrared remote shows the state of your agents. You can also answer questions with a TV remote.</td>
    <td width="33%" valign="top"><a href="https://nikheal25.github.io/flipper-agent-bridge/docs/usage/nfc"><img src="docs/images/settings-nfc.png" width="256" alt="Settings, General on the Flipper with the NFC row selected: Read tags, home and Launch"><br><b>NFC tags and badge</b></a><br>Tap a tag to start a launch template. You can also make the Flipper ask for your badge, an NFC tag, before it approves a risky command.</td>
  </tr>
</table>

- **[Launch and schedule agents](https://nikheal25.github.io/flipper-agent-bridge/docs/usage/launch-and-schedule).** Start a launch template (a saved agent, folder and prompt) from the Flipper, from the command line, or on a schedule.

## How it works

The bridge has three parts: the hooks or the extension in your agents, the daemon on your computer and the app on the Flipper. The bridge sends your session data to the Flipper over Bluetooth. It sends nothing to the internet.

<p align="center">
  <a href="https://nikheal25.github.io/flipper-agent-bridge/docs/usage/how-it-works"><img src="docs/images/how-it-works.png" width="760" alt="A computer and a Flipper Zero on one board, joined by one Bluetooth link. The computer's screen shows the agents claude, cursor, pi and codex, and the daemon. The Flipper's screen shows one row for each session"></a>
</p>

1. **Your agent sends updates.** Setup adds hooks to Claude Code and Cursor, and an extension to pi. They report each prompt, tool call and end of turn to the daemon.
2. **The daemon updates the Flipper.** The daemon is a small background program on your computer. It keeps one row for each session and sends each change to the Flipper over Bluetooth.
3. **You answer.** The Flipper buzzes and shows a permission prompt or a question. The daemon sends your answer to the agent. You can also answer a permission prompt in the terminal.

One daemon owns the link. Hooks, the command line and AI agents all talk to it on this computer. The bridge never types into your agent's terminal. See [How it works, in detail](https://nikheal25.github.io/flipper-agent-bridge/docs/usage/how-it-works).

| Part | Where | What it is |
|---|---|---|
| Daemon | `bridge/` | Python. It holds the link, keeps the rows, and serves the socket and the MCP endpoint. |
| Adapters | `bridge/` | The Claude Code hooks and status line, the Cursor hooks, the pi extension. |
| App | `fap/` | C, for official firmware. It draws the screens and sends your button presses back. |

> [!NOTE]
> The MCP endpoint listens on 127.0.0.1 only, and only your user can open the daemon's socket. See [SECURITY.md](SECURITY.md).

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

`setup` connects your agents, starts the daemon and puts the Agent Bridge app on the Flipper's SD card. The firmware does not change. The first time, allow Bluetooth when macOS asks, and press <kbd>OK</kbd> on the Flipper when it shows a pairing code.

You need:

- A Flipper Zero with a microSD card, official firmware 1.5.x and Bluetooth on. Close the Flipper phone app, because the Flipper accepts only one connection.
- A computer with Bluetooth. The bridge is built and tested on macOS. Linux is untested. The bridge does not run on Windows.
- [uv](https://docs.astral.sh/uv/) and git.
- Claude Code, Cursor or pi. For Codex and other AI agents, see [Supported agents](#supported-agents).

Next, the [Quickstart](https://nikheal25.github.io/flipper-agent-bridge/docs/quickstart) shows your first session and your first answer on the Flipper. The [Install](https://nikheal25.github.io/flipper-agent-bridge/docs/usage/install) page lists what setup installs.

> [!TIP]
> `flipper-bridge setup` is safe to run again at any time. A step that fails says `failed`, and the other steps still run. Before each edit of a settings file, it saves the old file as `.bak`.

## Highlights

- 📟 **One dashboard for all your agents.** One row per session with a live state badge. Open a row for the tool feed, stats (context, cost, plan usage), subagents, files, git diff and your saved messages.
- ✅ **Approve in both places.** A Claude Code permission prompt shows Allow / Deny in the terminal and on the Flipper at the same time. Answer in either one. The bridge never hides or delays the terminal prompt.
- 🔌 **20 MCP tools.** Any AI agent that supports MCP can notify, ask, take a screenshot, press buttons, browse the SD card, or drive the Flipper's own apps (Sub-GHz, RFID, Infrared, iButton, GPIO).
- 🚀 **Hardware extras.** Start an agent from a Flipper button or on a cron schedule, show the agent state on an infrared lamp, or tap an NFC tag to start a task or approve a risky command.
- 🔔 **Alerts your way.** 11 events, each set to off, light, buzz, light and buzz, or all. 4 profiles, a Silence switch and a night mode.
- 🔒 **Local only.** The bridge sends your session data to the Flipper over Bluetooth, and nothing to the internet. An agent that has the Flipper tools can read the Flipper's screen and SD card, and what it reads can go to its AI service.

## Usage

There is nothing to start. An agent session sends a message to the Flipper each time something happens in it. The first message opens the app (Apps > Tools > Agent Bridge) and adds a row.

### On the Flipper

1. **See.** Each agent session has a row with a badge: idle, working, needs you, done or failed. The session list holds up to 8 rows. A ninth session replaces the row with the oldest update.
2. **Watch.** Press <kbd>OK</kbd> on a row. The Feed tab shows the tool that runs now and the last 4 tool calls, then the agent's answer.
3. **Answer.** When a question arrives, the Flipper buzzes and shows it. Move with <kbd>Up</kbd> / <kbd>Down</kbd>, pick with <kbd>OK</kbd>, skip with <kbd>Back</kbd>.
4. **Reply.** On the Queue tab, queue one of your saved messages for the agent.

A Claude Code permission prompt shows in both places at the same time: Allow / Deny in the terminal, and Allow / Deny on the Flipper. An answer in either place ends it. When a subagent needs permission, or Claude Code asks a question with choices or shows a plan, the Flipper only gives an alert. Answer in Claude Code.

#### Buttons

| Button | In the session list | In a session |
|---|---|---|
| <kbd>Up</kbd> / <kbd>Down</kbd> | Select a row | Scroll, or select a line |
| <kbd>OK</kbd> | Open the waiting question, or the session | Open a waiting question, or pick the selected line |
| <kbd>Left</kbd> / <kbd>Right</kbd> | Open Settings / Launch | Go to the previous / next tab |
| <kbd>Back</kbd> | Close the app | Go back to the session list (in Files and Diff: up one level first) |

Hold <kbd>Back</kbd> on any screen to close the app at once. Launch starts a new agent session from a template. See [docs/launch.md](docs/launch.md).

#### Tabs

| Tab | Shows |
|---|---|
| **Feed** | The tool that runs now, the last 4 tool calls, then the agent's answer. |
| **Stats** | Context, plan usage, cost and model, as far as the agent reports them. |
| **Subs** | The subagents that run now, and the results of the last three that finished. |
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
| Make the Flipper quiet and keep it quiet | `flipper-bridge disconnect`. It stays off, even after a restart. Your agents ask on the computer. |
| Turn it back on | `flipper-bridge connect`. The rows come back. |
| Remove every row, or clear dead rows | `flipper-bridge reset`. It clears the Flipper and the saved rows, then restarts the daemon. The link stays as it is. |
| Remove one row | `flipper-bridge remove --sid KEY`. The key is in `flipper-bridge status --json`. Or name the row: `flipper-bridge remove --agent claude --project my-app`. |
| Restart the daemon | `flipper-bridge daemon stop`. On macOS, the login service starts it again at once. |
| Stop the daemon until the next agent message or command | `flipper-bridge daemon uninstall` (macOS only). Back with `flipper-bridge daemon install`. |
| Stop it for good | `flipper-bridge uninstall` |

On the Flipper, **Settings > General > Disconnect** does the same as `flipper-bridge disconnect`. Only the computer can turn the link on again: run `flipper-bridge connect`.

<p>
  <img src="docs/images/settings-disconnect.png" width="256" alt="The General settings page on the Flipper, row 12 of 12: the Disconnect row is selected, with the help line Turn the computer link off">
  <img src="docs/images/disconnect-confirm.png" width="256" alt="The confirm screen on the Flipper: Disconnect? Link stays off. Reconnect: flipper-bridge connect, with the hints Cancel and OK">
</p>

### What happens by itself

| When | What happens |
|---|---|
| You restart the computer | On macOS, the daemon starts at login. On Linux, it starts with the next agent session. The next agent message connects to the Flipper and the rows come back. |
| The Flipper is off or out of range | The daemon keeps the rows. The next agent message reconnects and shows them. |
| No agent message for 15 minutes | The daemon drops the link to save battery, and the app closes 30 seconds later. The next message brings both back. |
| The link is off | It stays off, even after a restart, until you run `flipper-bridge connect` or `flipper-bridge setup`. |

## Supported agents

`flipper-bridge setup` connects Claude Code and Cursor with hooks (commands that an agent runs on its own events, for example when a tool starts), and pi with an extension.

| Agent | Connected by | Guide |
|---|---|---|
| Claude Code | Hooks, the status line (for the Stats tab) and the MCP server | [docs/hooks.md](docs/hooks.md) |
| Cursor | Hooks, when `~/.cursor` exists. For the Flipper tools, you add the MCP server. | [docs/cursor.md](docs/cursor.md) |
| pi | An extension and the MCP server, when pi is installed | [docs/pi.md](docs/pi.md) |
| Codex, Gemini CLI and any other AI agent | The MCP server only: you add its URL yourself. A row shows only when the agent sends its status or a question. | [MCP tools](#mcp-tools) |

Only Claude Code, Cursor and pi are tested. They differ in these ways:

| Behaviour | Claude Code | Cursor | pi |
|---|---|---|---|
| Flipper tools (MCP server) | Setup adds them | You add the server | Setup adds them |
| Permission prompt | In the terminal and on the Flipper, at the same time | Only in Cursor | None of its own |
| Buzz when the agent waits for you on the computer | Yes | No | Yes |
| A queued message arrives | At the end of a turn | At the end of a turn | Within 2 seconds |
| Feed tab shows a tool call | When it starts | After it finishes | When it starts |
| Subs tab | Yes | Yes | No |
| Stats tab | Model, context, cost, plan usage | Model, and context after a compaction | Model, context, cost |

See [Supported agents](https://nikheal25.github.io/flipper-agent-bridge/docs/usage/supported-agents).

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
| The Flipper's pairing with the computer | Remove it in System Settings > Bluetooth. On the Flipper, use Settings > Bluetooth > Forget All Paired Devices. |
| The Bluetooth permission that macOS gave | Turn it off in System Settings > Privacy & Security > Bluetooth. |
| A `flipper` MCP entry that you added to another agent by hand | Delete it from that agent's config file. |

</details>

## Troubleshooting

| Problem | What to do |
|---|---|
| `flipper-bridge: command not found` | Run `uv tool update-shell`, then open a new terminal. |
| Setup prints `failed` on a step | Read the line under that step and fix it. Then run `flipper-bridge setup` again. |
| The Flipper is not found | Turn Bluetooth on (Settings > Bluetooth on the Flipper), close the Flipper phone app, stay in range. If it is still not found, restart the Flipper. |
| Pairing fails | Forget the old pairing on the Flipper and in the macOS Bluetooth settings. Then run `flipper-bridge setup` again. |
| macOS never asked for Bluetooth | In System Settings > Privacy & Security > Bluetooth, turn on your terminal app. |
| No row for a session | Open a new agent session. Sessions that were open before `setup` have no hooks. |
| A question shows in the terminal, not on the Flipper | The link is off, the Flipper is out of range, or an agent has opened another app on the Flipper. Check `flipper-bridge status`. It is also normal for a subagent's request, a question with choices and a plan: the Flipper only gives an alert. |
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
| `flipper-bridge notify TITLE [BODY] [--state idle\|running\|done\|failed] [--agent NAME] [--project NAME]` | Show a message on a row. |
| `flipper-bridge ask TITLE [--opts "Yes\|No"] [--body TEXT] [--timeout SECONDS] [--agent NAME] [--project NAME]` | Ask a question and print the answer as JSON. |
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
| `flipper-bridge hooks install\|uninstall\|show [--permission-wait N]` | Manage the Claude Code hooks. |
| `flipper-bridge statusline install\|uninstall\|show` | Manage the Claude Code status line. |
| `flipper-bridge pi install\|uninstall\|show [--no-mcp]` | Manage the pi extension. |
| `flipper-bridge install` | Upload the app to the Flipper. |

</details>

<details>
<summary>Launch, infrared and NFC (off until you set them up)</summary>

| Command | Does | Guide |
|---|---|---|
| `flipper-bridge launch list\|show\|add\|remove\|run\|runs\|enable\|disable\|on\|off` | Manage the launch templates and their schedule. | [docs/launch.md](docs/launch.md) |
| `flipper-bridge ir list\|on\|off\|send\|learn\|remove\|remotes\|reload` | Manage the infrared status light and the TV remote. | [docs/hardware.md](docs/hardware.md) |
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

The endpoint is `http://127.0.0.1:8420/mcp` (MCP over HTTP, this computer only). `flipper-bridge setup` registers it with Claude Code and pi. In any other AI agent, add the URL yourself, for example in `~/.cursor/mcp.json`:

```json
{"mcpServers": {"flipper": {"url": "http://127.0.0.1:8420/mcp"}}}
```

For Codex, add this to `~/.codex/config.toml`:

```toml
[mcp_servers.flipper]
url = "http://127.0.0.1:8420/mcp"
tool_timeout_sec = 180
```

An AI agent that cannot use an HTTP server runs the command `flipper-bridge-mcp` (MCP over stdio) instead. See [MCP server](https://nikheal25.github.io/flipper-agent-bridge/docs/usage/mcp).

| Tool | Does |
|---|---|
| `flipper_notify` | Update the session row. With the default alerts, the states done, failed and idle buzz. The state running does not. |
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
| `~/.config/flipper-agent-bridge/config.json` | The computer side, see the keys below | Edit the file, then run `flipper-bridge setup` |

<p>
  <img src="docs/images/settings.png" width="256" alt="The Settings screen on the Flipper, row 1 of 7: Profile Normal, Silence off, General all on and Alerts Normal">
</p>

The keys of `config.json`:

| Key | Default | Meaning |
|---|---|---|
| `idle_disconnect_s` | 900 | Seconds without an agent message before the daemon drops the link. With 0, it never drops the link. |
| `session_ttl_s` | 21600 | Seconds a row stays without an update. |
| `permission_wait_s` | 600 | How many seconds a Claude Code permission prompt stays on the Flipper as Allow / Deny. The terminal prompt shows at the same time, and an answer in either place ends it. With 0, the Flipper does not ask: it plays the Needs you alert and only the terminal asks. After you change it, run `flipper-bridge setup`. |
| `night_mode` | 0 | 1 turns the sound off between the two hours below. |
| `night_start_h`, `night_end_h` | 22, 6 | The night hours, by the computer clock. |

## Documentation

The documentation site has these pages, and a search:

| Read | For |
|---|---|
| [Quickstart](https://nikheal25.github.io/flipper-agent-bridge/docs/quickstart) | Install, see your first session on the Flipper, and answer a permission prompt. |
| [Install](https://nikheal25.github.io/flipper-agent-bridge/docs/usage/install) | The requirements, what setup installs, and how to update or uninstall. |
| [How it works](https://nikheal25.github.io/flipper-agent-bridge/docs/usage/how-it-works) | The three parts, how a question reaches the Flipper, and privacy. |
| [Supported agents](https://nikheal25.github.io/flipper-agent-bridge/docs/usage/supported-agents) | Where Claude Code, Cursor, pi and other AI agents differ. |
| [Agent sessions](https://nikheal25.github.io/flipper-agent-bridge/docs/agent-sessions) | The home screen, the session tabs, permission prompts, saved messages, files and git changes. |
| [Flipper tools for agents](https://nikheal25.github.io/flipper-agent-bridge/docs/flipper-tools) | The MCP server, questions from an agent, agent status, Flipper apps, signals and cards. |
| [Launch, infrared and NFC](https://nikheal25.github.io/flipper-agent-bridge/docs/launch-infrared-nfc) | Launch templates and schedules, the infrared status light, the TV remote, NFC tags and the badge. |
| [Settings](https://nikheal25.github.io/flipper-agent-bridge/docs/usage/settings) | Alerts, profiles, Silence, the question reminder and `config.json`. |
| [Troubleshooting](https://nikheal25.github.io/flipper-agent-bridge/docs/usage/troubleshooting) | Common problems, and how to report a bug. |
| [FAQ](https://nikheal25.github.io/flipper-agent-bridge/docs/usage/faq) | Short answers about cost, the phone app, USB, range, privacy, firmware, Linux and Windows. |
| [For developers](https://nikheal25.github.io/flipper-agent-bridge/docs/developers) | The architecture and the reference pages. |

These guides are in the repository:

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
