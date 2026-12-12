# Running flipper-agent-bridge

One page, start to finish. Every step has the command to type and what you should see. Questions that are not steps are in [faq.md](faq.md); every other document is listed in [index.md](index.md).

You install the bridge from a clone with `uv tool install .`. After the install you can delete the clone: uv copies the code and the Flipper app. Contributors work in the clone (see [CONTRIBUTING.md](../CONTRIBUTING.md)); there the same commands are `./flipper-bridge ...`.

## 1. Prerequisites

| Need | Why | Check |
|---|---|---|
| A Mac with Bluetooth | The daemon uses CoreBluetooth through Bleak. macOS is the only tested system; Linux and Windows are untested (see [faq.md](faq.md)). | Bluetooth icon in the menu bar. |
| Bluetooth permission for your terminal app | macOS asks once, the first time a program in that app uses Bluetooth. Without it no Flipper is found. | System Settings > Privacy & Security > Bluetooth: your terminal app (Terminal, iTerm, VS Code...) is on. |
| [uv](https://docs.astral.sh/uv/) | Installs the command and its own Python environment. | `uv --version` |
| Python 3.12 | Installed by uv on its own; the package requires exactly Python 3.12. | nothing to do |
| Flipper Zero, official firmware 1.5.x | The app is built against the official SDK (API 88.x). Other firmwares are untested. | Settings > About on the Flipper. |
| Bluetooth ON on the Flipper, phone app closed | A Flipper accepts one Bluetooth central at a time. | Settings > Bluetooth > ON. Quit or disconnect the Flipper mobile app. |
| microSD card in the Flipper | The app lives at `/ext/apps/Tools/agent_bridge.fap`. | SD icon on the Flipper desktop. |
| An agent (optional) | Claude Code, Cursor, pi or any MCP client. You can test the Flipper without one (steps 6 and 7). | `claude --version`, for example. |

qFlipper over USB can stay connected. USB and Bluetooth RPC sessions run in parallel. You need no ufbt: the built Flipper app ships inside the Python package.

## 2. Install the Python side

Install the command. It lands on your PATH, in its own environment:

```sh
git clone https://github.com/nikheal25/flipper-agent-bridge.git
cd flipper-agent-bridge
uv tool install .
```

You can delete the clone now. If the shell says `flipper-bridge: command not found`, see Troubleshooting. Check the install:

```sh
flipper-bridge --help
```

You should see the `flipper-bridge` usage text with the subcommand list (`scan`, `ping`, ..., `hook`).

## 3. Find and ping the Flipper

```sh
# find it, then talk to it
flipper-bridge scan
flipper-bridge ping
```

`scan` prints `scanning 8s...` and then one line per Flipper in range, for example `Flipper Xxxxxx  <address>  rssi=-55`. If nothing is found it exits 5 with `no Flipper seen`. The first Bluetooth access makes macOS ask for permission for your terminal app: allow it (if the dialog never came and connecting fails, see Troubleshooting).

`ping` prints `connected to Flipper Xxxxxx (<address>), mtu=...` followed by three `ping N: NN ms` lines (`-n 5` pings five times). The address is saved to `~/.config/flipper-agent-bridge/config.json`, so later connects skip the scan. If the Flipper or macOS asks to pair, accept on both sides; on `connect failed` or `no Flipper found`, see Troubleshooting at the end of this page.

With two Flippers in range, pass the address `scan` printed once: `flipper-bridge --address <address> ping`. It is saved, and later commands use it.

Optional:

```sh
flipper-bridge info
```

Prints the protobuf version, the firmware version and branch, the build date and the hardware model. `--json` prints every key the Flipper reports.

### Shortcut: `flipper-bridge setup` (install and update)
<a id="shortcut-fz-setup-install-and-update"></a>

Once `flipper-bridge ping` works, one command does steps 5, 9, 10 and 11 below for you, and installs the status line, the Cursor hooks and the pi extension:

```sh
flipper-bridge setup
```

Add `--no-mcp` to skip registering the MCP server with Claude Code and pi. It runs these steps in order, prints a numbered header with a progress bar (`[███░░░░] 3/7`) and the result for each, and a failing step never stops the next:

1. Claude Code hooks (`flipper-bridge hooks install`).
2. Claude Code status line (`flipper-bridge statusline install`).
3. Cursor hooks, only when a `~/.cursor` folder exists; otherwise it prints a note that it was skipped.
4. The pi extension (`flipper-bridge pi install`), only when pi is on the machine (a `~/.pi/agent` folder or a `pi` command). It also registers the MCP server with pi (`pi mcp add`), unless `--no-mcp` is given ([pi.md](pi.md)).
5. The daemon as a login service (`flipper-bridge daemon install`), which restarts it so it runs the new code. On a system without `launchctl` it does a plain `flipper-bridge daemon stop` and `flipper-bridge daemon start`.
6. The app on the Flipper (`flipper-bridge install`, through the daemon). The daemon has just restarted, so this step first waits for the Bluetooth link (up to a minute; the Flipper may show its launcher for a moment while the app is closed and started again). When the Flipper already holds this exact build (the device's md5 matches) nothing is written and the step prints `already this build`; a real upload is tried up to 3 times, 8 seconds apart, because a Bluetooth upload can drop.
7. The MCP server registration with Claude Code (`claude mcp add --transport http --scope user flipper http://127.0.0.1:8420/mcp`). Skipped when it is already registered, with `--no-mcp`, or when the `claude` command is not installed.

Setup also ends a `flipper-bridge disconnect` (see [Turn the link off and on](#turn-the-link-off-and-on)). The end lists every step under "What happened" as done, skipped or failed. If any step failed, it prints `Setup is done with failures: <steps>` and exits 1; fix what the step says and run it again, it is safe to repeat.

On success it prints `Setup complete. You are done.`, then how the bridge works, the test command, what to check when something is wrong (`flipper-bridge status`, `flipper-bridge log`), and the documentation links. Each command stands alone on its line, so you can copy it. Open new Claude Code, Cursor and pi sessions to pick the hooks up. Colours and the spinner show only in a terminal, and not when `NO_COLOR` is set.

`flipper-bridge setup` is also how you update: see [Update to a new version](#14-update-to-a-new-version). The sections below are the same steps one at a time, for when you want only some of them or a step failed.

### What setup leaves on your computer

| What | Where |
|---|---|
| Claude Code hooks and status line | `~/.claude/settings.json` (backup `settings.json.bak`) |
| Cursor hooks | `~/.cursor/hooks.json` |
| pi extension and its MCP entry | under `~/.pi/agent` |
| MCP server entry in Claude Code | `claude mcp` user scope, name `flipper` |
| Login service (macOS) | `~/Library/LaunchAgents/com.flipper-agent-bridge.daemon.plist` |
| Settings, logs, saved address | `~/.config/flipper-agent-bridge/` |
| The app on the Flipper | `/ext/apps/Tools/agent_bridge.fap`, data in `/ext/apps_data/agent_bridge/` |

## 4. Get the Flipper app build

The app ships inside the package (`bridge/assets/agent_bridge.fap`), and the daemon uploads it. You need nothing to do for a normal install: go to step 5.

Build it yourself only in a clone, when you changed the C code or icons, or when the shipped build does not match your firmware. In a clone the daemon uploads `fap/dist/agent_bridge.fap` when it exists:

```sh
# once: install ufbt and download its SDK
uv tool install ufbt
cd fap
ufbt update

# build (writes fap/dist/agent_bridge.fap), then go back to the repo root
ufbt
cd ..
```

You should see `ufbt --version` print a version, the SDK download finish, and ufbt compile `agent_bridge.c`, `bridge_msg.c`, `bridge_log.c`, `bridge_settings.c`, `bridge_canned.c` and `bridge_hw.c`, generate `agent_bridge_icons.h` from `fap/images/*.png`, and end with the path of the `.fap`. The repo's CI (`.github/workflows/ci.yml`, job "Flipper app (ufbt)") does the same build on GitHub Actions, alongside the Python and C tests, under one required check named `all-green`.

## 5. Install the app on the Flipper

```sh
flipper-bridge install
```

You should see a progress counter `sent/total` and then `installed NNNNN bytes -> /ext/apps/Tools/agent_bridge.fap`. On the Flipper the app now appears under Apps > Tools > Agent Bridge. You never need to open it by hand; the daemon starts it.

If it fails with `no Flipper seen` or a timeout, go back to step 3 until `flipper-bridge ping` works (Flipper Bluetooth on, phone app closed, Flipper awake), then repeat. If it fails with `No such file`, you are in a clone without a build: run step 4.

If the daemon is already running (step 6 onwards), `flipper-bridge install` goes through the daemon instead and prints `{"installed": ..., "bytes": ..., "md5": ...}`, or `{"installed": ..., "bytes": ..., "unchanged": true}` when the Flipper already has this exact build (nothing is written then).

## 6. First message

The quick check is `flipper-bridge test`. It shows "Hello" on the Flipper for 6 seconds, takes the row off again and prints `ok: the Flipper showed "Hello". The test row is gone.`. When nothing showed, it says why and exits with code 3.

To send a row of your own, which stays on the Flipper until you remove it:

```sh
flipper-bridge notify "Hello" "First message from the computer" --state done --agent claude --project demo
```

If it prints an error or hangs, run `flipper-bridge status` and `flipper-bridge log`, then see Troubleshooting at the end of this page. The command starts the background daemon if it is not running, connects, starts the app on the Flipper, and pushes one message. You should see:

```
{"shown": true, "sid": "claude:demo"}
```

On the Flipper you get a green LED blink, one short buzz and the success tones, then the detail screen for `claude:demo`. It has the tab bar (`Feed | Stats | Subs | Queue | Files | Diff | Info`; as many tabs as fit) with a check badge at the right, then the bold title "Hello" and the body text across the full width.

Only a question turns the backlight on; if the screen was dark, press any button to see it. After about 6 seconds it returns to the home list, which now has one row reading `demo  Done`.

Each row carries the state badge, the agent's 10 px mark, the project name in bold (the agent name when there is no project) and, on the right, the tool title while the session works, else its state word. The selected row's name rolls sideways when it does not fit: it holds for 2 seconds, moves one character every half second, holds at the end, and starts again. With more sessions it looks like this:

<img src="images/home-list.png" width="256" alt="Home list: header Agents 6 with the Bluetooth icon, then four rows, each with a state badge, the agent's mark and the project name in bold: flipper-agent-.. (Claude, spinner) reading Bash, web-shop (Claude, spinner, selected) reading Grep, api (Cursor, check) reading Done and notebooks (Gemini, ring) reading Idle">

The order of the rows follows the device's **List order** setting (see Settings below). *Newest first* is the default: the session updated last is on top, an update moves its session to the top, and the selection follows the session, not the row. *Active first* puts sessions that need you (ask) first, then working, idle, failed and done, newest first within a state.

`--state failed` gives the same screen with a cross badge in the header, a red blink, a long buzz and the error tones.

A session's detail screen has no header: a labelled tab bar across the top is the only chrome. The open tab is filled, a short underline marks tabs that have content, and the state badge sits at the right end. The tab bar is a window of as many tabs as fit, with a 2 px mark at its left or right edge when tabs are hidden that way.

| Tab | What it shows |
|---|---|
| **Feed** | The session title in bold and the last message's body. While an agent works with the Claude Code hooks it reads like a terminal: the title is the tool's name exactly as the agent sent it (`Bash`, `Read`, `Edit`, `Grep`, `WebFetch`, `Agent`, an MCP tool's own name). Right-aligned on the title line, in the small font after a down-arrow glyph, are the turn's output tokens (`↓5.7k`; a turn longer than the 1 MB transcript tail the hook reads shows no count until the next turn). The body lists the last four tool calls, oldest first and the newest last, each as `> <detail>`. The window stays on the newest line while the session works; Up/Down scroll back, and scrolling to the bottom pins it again. When the turn ends the body is the answer (the Done message), shown from the top. |
| **Stats** | One stat per line, a bar for every percentage, each row only when known: `Context` (bar and percentage), `Plan 5h` (bar and percentage, with the status line installed, step 11), `5h resets in` (for example `2h13m`), `Plan week`, `Week resets in` (for example `3d4h`), `Cost`, `Model`, `Turns`, `Context tokens` (the context size Claude Code shows as "N tokens", for example `719k`) and `Turn output` (the current turn's output tokens, Claude Code's "↓ N tokens", for example `5.7k`). Up/Down scroll it when it is longer than the screen; an empty tab says "No stats yet". |
| **Subs** | The running subagents by name, then the finished subagents' last text. An empty tab says "none". |
| **Queue** | Your canned messages; one queues for the agent (see "Queue a message for the agent" below). |
| **Files**, **Diff** | The file browser and the version-control changes (see "The Files and Diff tabs" below). |
| **Info** | Starts with the action `Keep screen on` (see below), then the `Agent` name, the `Session` row key (for example `claude:1a2b3c4d`), the `Model` when known, then a folder glyph with `Folder` and the agent's working directory broken over up to four lines. It reads `Folder unknown` when no hook sent it; Claude Code hooks send it on `SessionStart` and `UserPromptSubmit`, the Cursor adapter on `beforeSubmitPrompt`. |

A value the computer never sent is left out. Left/Right switch tabs, Up/Down scroll, Back returns to the list.

**Keep screen on.** The Info tab starts with one selectable row, `Keep screen on` (off/on, OK toggles). On, that session stays on screen with the backlight lit and no automatic return to the list, until Back leaves the session (which turns it off); use it to keep an eye on a long-running or looping session.

**The Files and Diff tabs.** Neither has a button: arriving on the tab asks the computer for the page and shows it straight away. `Loading...` shows while the computer answers; after 8 seconds it reads `No answer from the computer (OK: retry)` and OK asks again.

When the agent has not sent a folder the tab says so. Both are read-only, and the daemon must be running.

**Files** lists the session's working directory (the `cwd` the hooks sent), up to 16 entries per page: folders first (ending with `/`), then files, hidden entries (`.git`, `.venv`, ...) last. Below the root the path is on the first line, with a folder icon.

- Up/Down move.
- OK enters a folder or opens a file (its first 600 characters, scrolling with Up/Down).
- Back goes up one folder, or from a file back to its folder. At the root Back leaves the session as on any tab.
- Left/Right always change tabs.
- Paths stay inside the session folder: anything that leaves it, a missing folder or an unreadable file gives an empty page.

**Diff** lists the folder's version-control changes under two bold headings, `Staged` and `Changes`, like the VS Code source-control view. Each file is a status letter then its name: `M` modified, `A` added, `D` deleted, `R` renamed, `?` untracked, `U` unmerged (a merge conflict; the letters `git status` prints). Names are relative to the session folder, and only changes inside it are listed.

- Up/Down skip the headings.
- OK on a file shows that file's diff on that side (under `Staged`: `git diff --cached`; under `Changes`: `git diff`; an untracked file shows `(new file)` and its first lines), scrolled with Up/Down. Back returns to the list, and Back on the list leaves the session.
- The diff is drawn line by line, cut to the width: added lines inverted (white on black), removed lines plain with their `-`, context lines plain, and a hunk mark `@@ 12` (the line in the new file) with a rule above it. The daemon drops the file header lines and the indentation after the `+` / `-` marker so the code itself fits.
- A folder that is not a repository shows `(not a repository)`, a clean tree `(clean: nothing changed)`, and a file with nothing on that side `(no diff)`.
- The bridge never stages, commits or changes anything. The daemon runs git in the session folder with an 8 second timeout, so git must be installed on the computer.

<img src="images/tab-now.png" width="256" alt="Feed tab: the tab bar with Feed filled and a spinner badge at the right, the bold title Grep with the turn's output tokens 5.7k after a down arrow on the right, then the last four tool calls, oldest first and the newest last, each starting with a greater-than sign">

| Button on a session's detail | What it does |
|---|---|
| Left / Right | Previous / next tab. It wraps around, and holding the button does not repeat. |
| Up / Down | Scroll the tab by hand. On Feed the window follows the newest line until you scroll back; scrolling to the bottom pins it again. |
| OK | Open the question, if this session has one waiting. On the Queue tab: open the confirmation for the selected message. |
| Back | Go back to the home list. |

Back on the home list closes the app. Hold Back on any screen to close it. For about 2 seconds after Back returns to the list, a new message does not open its screen (a question still does), so a second Back can close the app.

A new message that opens the screen always starts on Feed. A quiet update leaves the open tab where it is.

### Queue a message for the agent

A message reaches a Claude Code session only through its `Stop` hook, that is, when a turn ends. So a working agent takes the message at once, at the end of its current turn, and an idle agent takes it when you next type something and that turn ends. Hooks cannot wake an idle session, and the bridge does not type into terminals; that is why the tab says Queue.

After OK on the confirmation the Flipper shows a short notice that closes with any key or after 4 seconds:

| Notice | Text | When |
|---|---|---|
| **Queued** | "The agent takes it when its current turn ends." | The agent is working. |
| **Queued** | "The agent is idle: it takes it when its next turn ends." | The agent is idle. |
| **Not queued** | "No computer link. Reconnect and try again." | The computer link is down. |
| **Not queued** | "The session has ended." | The session went away while the confirmation was open. |

The session's Feed shows `< message (queued)` (a working agent), `< message (queued for its next turn)` (an idle one) or `< message (sending)` (a pi session) until the agent takes it, then `> message`.

The **Queue** tab (the fourth on a session's detail, `Feed | Stats | Subs | Queue | Files | Diff | Info`) lists your canned messages, one per line, with the selected one inverted. Up/Down select.

OK opens a confirmation, "Queue for <project>?", with the message in full and the hints Cancel (Back) and Queue (OK). After Queue the screen returns to the session's Feed tab, where the feed shows `< <message>`.

The messages live on the Flipper's SD card in `/ext/apps_data/agent_bridge/messages.txt`: one message per line, up to 8 messages of 60 printable ASCII characters each; blank lines and lines starting with `#` are skipped. When the file is missing or empty the app writes these defaults there, so you can edit them:

```
Continue
Review your changes with a subagent
Run the tests and fix what fails
Summarise what you did so far
Stop here and wait for me
```

The app reads the file once, when it starts. From the computer:

```sh
# print the file
flipper-bridge messages

# replace it with your own messages, up to 8 of 60 characters each
flipper-bridge messages set "Continue" "Run the tests"
```

`flipper-bridge messages set` writes the file through the daemon and stops the app; the next message starts it again, and it reads the new file. The daemon op behind it is `device_file` ([protocol.md](protocol.md)).

How the message reaches the agent: the device sends it to the computer, and the daemon keeps it in an outbox for that session (the newest 8, oldest first). It uses only the agents' own hook mechanisms, so a message is delivered when a turn ends:

- Claude Code: the session's next `Stop` hook takes the oldest message and answers `{"decision": "block", "reason": "<message>"}`, Claude Code's own way of making the agent continue with that text as its next instruction. The Feed then shows a quiet update titled "Message" with `> <message>` instead of "Done" ([hooks.md](hooks.md#messages-from-the-queue-tab)).
- Cursor: the `stop` hook returns `{"followup_message": "<message>"}`, Cursor's own follow-up prompt ([cursor.md](cursor.md)).
- pi: the extension checks the outbox every 2 seconds and hands the message to pi as a user message. It starts a turn in an idle session and steers a running one ([pi.md](pi.md)).

A message queued for an idle Claude Code or Cursor session waits until its next turn ends. The daemon op `outbox` shows what waits ([protocol.md](protocol.md)).

Ending the session (`SessionEnd`, `flipper-bridge remove`) drops its outbox, and a message for a row the daemon does not know is ignored with a log line. 
The device log records the Queue tab with these lines: `messages load ok n=5` (or `messages load defaults reason=no-file ...` when the file was missing or empty), `messages defaults written=1`, and `send sid=<row> text=<first 24 characters> sent=1` when you confirm a message.

### Settings

Open **Settings** from the last row of the home list, which reads "Settings" in bold with a gear icon: move down to it with Up/Down and press OK. Left on the home list is a shortcut to the same screen.

The row above it is **Launch** (a play mark; Right is its shortcut): it lists the launch templates that live on the computer, and OK on one, then OK on "Start \<name\>?", starts it. On an empty list both rows sit at the bottom, under the notice.

The first Settings page has seven rows:

| Row | What it is |
|---|---|
| **Profile** | Loud, Normal, Quiet, Silent or Custom; Left/Right or OK pick one. It sets the four masters and all 11 event levels in one step. The profile is not stored: the app compares the values with the presets and shows Custom when none matches. |
| **Silence** | One switch, OK or Left/Right flips it: no sound and no buzz for any event, the LED and the screen unchanged. The home list shows `silent` in its header; it is `silent` in `settings.txt` and not part of a profile. |
| **General** | Sound, Vibration, LED, Wake screen, List order, Link lost, Open alerts, Alert banner, NFC, IR remote, Night mode, then the **Disconnect** row (see [Turn the link off and on](#turn-the-link-off-and-on)). |
| **Alerts** | The 11 per-event levels. |
| **Question reminder** | 4 rows. |
| **About** | The app version, the link state and for how long, sessions out of 8, the readers `NFC on/off  IR rx/off` (`err` when one could not start), and what to check when there is no link. |
| **Reset to defaults** | Asks first; your Queue messages are kept. |

Each group row has a short summary at the right (`all on`, `Normal`, `2m x3`).

How the pages behave:

- Four rows are visible at a time, the selected row inverted, with the position (`2/7`) in the header and a scrollbar when the page is longer.
- Under the rows one help line describes the selected row, and the band at the bottom shows its keys: `<> change   Back=save` on Profile, `OK=on/off   Back=save` on Silence, `OK=open   Back=save` on a group or About, `<> change   Back=up` inside General and Question reminder, `<> change  OK=test  Back=up` inside Alerts.
- Up/Down move. Inside General and Question reminder, Left/Right change the value (it cycles) and OK steps it forward.
- Inside Alerts, Left/Right change the level and OK plays that event exactly as it is set, so you can feel what "light + buzz" means; the help line then says what played (`green, buzz, sound`, or `nothing: it is off`).
- Back goes up one page, and Back on the first page saves and returns to the home list.

While Settings or Launch is open, only a new question takes over the screen; other messages still update their rows and signal as usual.

Settings works without the computer: open Agent Bridge from Apps > Tools and open Settings. An app opened by hand closes 8 seconds after the last key press without a link, but it stays open while Settings is on screen. Without a link the home screen reads "The computer connects by itself. If not: Bluetooth on? Phone's Flipper app closed?". The computer connects on the next agent message.

The **General** group, in order:

| Row | Default | What it does |
|---|---|---|
| Sound | on | Master. When off, no event makes a sound. |
| Vibration | on | Master. When off, the motor never runs. |
| LED | on | Master. When off, the LED stays dark. |
| Wake screen | on | Master. When off, a question changes the screen but leaves the backlight alone until you press a button. |
| List order | Newest first | *Newest first* or *Active first*: how the home list is sorted (see step 6). |
| Link lost | close 30 s | What the app does when the computer link drops: *close 10 s*, *close 30 s*, *close 2 min* or *stay open*. See "Disconnects" in step 8. |
| Open alerts | from home | Whether a loud message (done, failed, needs you, update) opens its session's screen by itself: *from home* (the default) only while the home list is on screen, so reading another session's answer is not interrupted; *always* for every loud message; *never* to update only the row. A question always takes the screen. Key `open_on`. |
| Alert banner | buzz+sound | Whether an event that lights, buzzes or sounds also puts a banner across the top of the screen (see "Alert banner" below): *off* never, *buzz+sound* for events that vibrate or sound (the ones you felt), *all* also for LED-only events (tool calls, every second while an agent works). Key `banner`. |
| NFC | off | The NFC reader for tags and badges ([hardware.md](hardware.md)). Off: the chip is never powered. Key `nfc`. |
| IR remote | off | The infrared receiver, so a TV remote can answer questions ([hardware.md](hardware.md)). Off: it never starts. Key `ir_remote`. |
| Night mode | off | No sound for any event until you turn it off; light and buzz still work. Key `night`. See also `night_mode` in Host settings below, which does the same only between two hours. |
| Disconnect | (action) | Turns the computer link off and keeps it off until `flipper-bridge connect`. OK opens a confirm screen: see [Turn the link off and on](#turn-the-link-off-and-on). |

The **Alerts** group, one row per event (the defaults are the Normal profile):

| Row | Default | What it does |
|---|---|---|
| Question | all | An agent asks and waits. |
| Done | all | A turn ended. |
| Failed | all | A turn failed. |
| Needs you | all | A prompt or note needs you. |
| Update | off | An agent's own `flipper_notify` while it is running. |
| Tool call | off | The `PreToolUse` hook. At most one signal a second. |
| New task | off | A new prompt was sent. |
| Subagent start | all | A subagent started. |
| Subagent done | off | A subagent finished. |
| Session open | off | An agent session opened. |
| Link lost | light | The computer link dropped. |

The four profiles set the four masters and these 11 levels:

| Profile | Masters | Levels |
|---|---|---|
| Loud | all on | `all` for every event, `light+buzz` for Tool call |
| Normal | all on | the defaults above |
| Quiet | Sound off | Question `all`; Done, Failed, Needs you `light+buzz`; Subagent start and Link lost `light`; the rest `off` |
| Silent | only LED on | Question, Done, Failed, Needs you and Link lost `light`; the rest `off` |

**Alert banner.** Whenever an event lights, buzzes or sounds (per the Alerts levels), an inverted band appears across the top of whatever screen is showing for 3 seconds.

It shows the session's agent mark, the event's name in bold (Question, Done, Failed, Needs you, Update, Tool call, New task, Subagent start, Subagent done, Session open or Link lost), the session's project, and "OK>" at the right. OK jumps to that session (its question screen if it has one, else its Feed tab); Back closes the banner; any other key closes it and acts as usual. There is no banner for the session that is already on screen, and the device log records `banner open slot=N` when OK jumps to a session.

The **Question reminder** group makes a question that waits hard to miss. While a question is on the screen the LED blinks in hardware (no CPU and no Bluetooth traffic) in the reminder colour, and the device buzzes again every so often: the question's own vibration pattern, with no sound and no backlight.

| Row | Key | Default | Choices |
|---|---|---|---|
| Buzz again | `remind_every` | every 2 min | `off`, `1m`, `2m`, `5m` (screen: off, every 1 min, every 2 min, every 5 min) |
| Buzz at most | `remind_max` | 3 | `1`, `2`, `3`, `5` |
| Keep blinking | `remind_light` | 5 min | `off`, `1m`, `2m`, `5m`, `always` (screen: off, 1 min, 2 min, 5 min, until answered) |
| Blink colour | `remind_led` | yellow | `none`, `magenta`, `green`, `red`, `yellow`, `blue`, `cyan`, `white`; `none` is read as yellow, so the reminder is never invisible |

The blink stops when the question is answered or dismissed, when the link drops, when the session is removed and when the app exits. The LED master toggle turns the reminder blink off too. The device log records `remind blink start led=yellow`, `remind blink stop` and `remind buzz n=1 of 3`.

Each event row takes one level: *off* (nothing), *light* (the LED only), *buzz* (vibration only), *light+buzz*, or *all* (LED, vibration and sound, and for a question also the backlight). Which colour, blink, buzz and sound each event uses is in [What buzzes when](protocol.md#what-buzzes-when). A master toggle can only switch an effect off for every event.

Quiet updates (the replay after a restart, stats refreshes) never signal and have no row, and the Flipper's own Settings > Notifications (volume, vibration, LED brightness) and its silent mode still apply on top.

The app keeps the settings on the SD card at `/ext/apps_data/agent_bridge/settings.txt`. It reads the file once at start and writes it only when Back leaves Settings with something changed, or when the app closes with unsaved changes. It writes `settings.tmp` first and renames it over `settings.txt`, so an interrupted write never leaves half a file. You can also edit the file by hand:

```
# Agent Bridge settings
sound=on
vibro=on
led=on
wake=on
sort=newest
link_lost=30s
open_on=home
banner=buzz
nfc=off
ir_remote=off
night=off
silent=off
ev_question=all
ev_done=all
ev_failed=all
ev_attention=all
ev_update=off
ev_tool=off
ev_task=off
ev_subagent=all
ev_subagent_done=off
ev_session=off
ev_link_lost=light
remind_every=2m
remind_max=3
remind_light=5m
remind_led=yellow
```

| Key | Values |
|---|---|
| `sort` | `newest` or `active` |
| `link_lost` | `10s`, `30s`, `2m` or `stay` |
| `open_on` | `always`, `home` or `never` |
| `banner` | `off`, `buzz` or `all` |
| every `ev_` key | `off`, `light`, `buzz`, `light+buzz` or `all` |
| the `remind_` keys | the choices in the table above |
| `sound`, `vibro`, `led`, `wake`, `nfc`, `ir_remote`, `night`, `silent` | `on`/`off`, and also `1`/`0`, `true`/`false` or `yes`/`no` |

Values are case-insensitive. Lines starting with `#` or `;` are comments.

Unknown keys and lines the app cannot read are skipped, and that setting keeps its default, so an old `quiet_buzz` line is simply ignored. A missing or unreadable file means all defaults, and the device log records each load and save (see "Pull the device log").

#### Change settings from the computer

```sh
# print the app's settings.txt
flipper-bridge settings

# change some lines, for example
flipper-bridge settings set ev_tool=off remind_every=5m
```

`flipper-bridge settings` reads the file from the Flipper through the daemon. `flipper-bridge settings set key=value [key=value ...]` rewrites those lines (cut to 1024 bytes, what the app reads) and stops the app; the next message starts it again, and it reads the new file.

The app checks every line: an unknown key or value is ignored. An agent such as Claude can run this when you ask it to "disable the light for subagents". The daemon op behind it is `device_settings` ([protocol.md](protocol.md)).

## 7. Ask a question

```sh
flipper-bridge ask "Deploy to prod?" --opts "Ship it|Hold|Rollback" --body "main is green" --agent claude --project demo
```

The Flipper turns the backlight on, blinks magenta, double-buzzes and shows the question screen. It has the agent's mark, the question as a bold title and a bell badge on the first row, the body on up to two lines, and the options as full-width rounded rows with the selected one filled.

At the bottom, when there is room, are the hints `Back: skip` and `Pick` (OK). The home header shows a bell while the question waits; move with Up/Down (Left/Right scroll a long body), press OK.

<img src="images/question.png" width="256" alt="Question screen: the Claude mark, the bold title Deploy to prod? and a bell badge on the first row, the body main is green, 112 tests pass, the option rows Ship it (selected), Hold and Rollback, and the Skip and Pick button hints">

You should see, for example:

```
{"id": "req_1a2b3c", "index": 0, "label": "Ship it", "elapsed_ms": 2140, "timed_out": false}
```

Exit code 0 on a pick. On the Flipper the session's Feed tab then reads "Answered" with the chosen option as the body, for about 6 seconds.

Press Back instead and you get `"index": -1, "label": null` and exit code 3. No button for 120 seconds (`--timeout`) gives `"timed_out": true` and exit code 3; the question leaves the screen and the row goes back to what it showed before.

While the link is off (see [Turn the link off and on](#turn-the-link-off-and-on)) a question is not shown: it returns at once with `"index": -1`, `"timed_out": true` and `"paused": true`, so the terminal's own prompt asks.

The `notify` and `ask` examples leave a `demo` row on the Flipper. Take it off with:

```sh
flipper-bridge remove --agent claude --project demo
```

`flipper-bridge remove [--agent claude] [--project NAME] [--sid KEY]` removes one session's row. `--sid` is the exact row key (for example `claude:1a2b3c4d`, as shown by `flipper-bridge status --json`) and overrides `--agent` and `--project`.

It prints `{"removed": "<sid>"}`. A row with no update for 6 hours is removed on its own (see Host settings below).

## 8. Check the daemon

```sh
# three lines: the link, the rows, who runs the daemon
flipper-bridge status

# everything the daemon reports, as JSON
flipper-bridge status --json

# the end of the daemon's log (-n LINES, default 40, and 0 prints no line; -f follows)
flipper-bridge log
```

`status` prints three lines, for example:

```
link: up (Flipper Xxxxxx, app running)
rows: 1, open questions: 0
daemon: running (login service)
```

The first line is one of:

| Line | Meaning |
|---|---|
| `link: up (<name>, app running)` | Connected, and the app is running (or `app not running`). |
| `link: idle (the next message connects)` | The daemon closed the link itself (see Disconnects) or did not need it yet. |
| `link: down (<why>), next try in Ns` | The link dropped or no Flipper was found; a second line says what to check. |
| `link: off (disconnected by you). Turn it on: flipper-bridge connect` | You turned the link off (see [Turn the link off and on](#turn-the-link-off-and-on)). |

When no daemon is running the command prints `daemon: not running (started on demand). Start it: flipper-bridge connect`, or `(login service)` in place of `started on demand` after step 9. After an uninstall it prints `daemon: not running.` followed by "the bridge is not set up on this computer: run `flipper-bridge setup`". With no daemon, `status --json` prints only `{"managed_by": "...", "daemon": "not running"}`; with a daemon it prints JSON like:

```json
{
  "managed_by": "started on demand",
  "connected": true,
  "flipper": "Flipper Xxxxxx",
  "address": "...",
  "app_running": true,
  "link": "up",
  "up_for_s": 312,
  "down_for_s": null,
  "down_since": null,
  "last_connected": "2026-01-01 10:00:00",
  "attempts": 0,
  "next_try_in_s": null,
  "last_error": null,
  "hint": null,
  "open_questions": 0,
  "sessions": [{"sid": "claude:demo", "agent": "claude", "project": "demo", "state": "running", "title": "Answered", "body": "Ship it"}],
  "mcp_url": "http://127.0.0.1:8420/mcp",
  "pid": 12345,
  "settings": {"idle_disconnect_s": 900, "session_ttl_s": 21600, "permission_wait_s": 0, "night_mode": 0, "night_start_h": 22, "night_end_h": 6},
  "inputs": {"tags": 0, "badges": 0, "badge_rules": 0, "ir_events": 0, "ir_keys": 0}
}
```

`managed_by` is `started on demand` until step 9, then `login service`. `settings` holds the host settings in effect (see Host settings below). `inputs` counts the NFC tags, badges, badge rules, infrared events and remote keys you mapped ([hardware.md](hardware.md)).

`link` is `up`, `idle`, `down` or `paused` (the link is off on purpose); `down` adds `down_for_s` (for how long), `attempts` (how many connects failed), `last_error` (why) and `hint` (what to check on the Flipper).

The `daemon` subcommands still exist next to the short forms:

```sh
# the same JSON as status --json; the last 4000 characters of ~/.config/flipper-agent-bridge/daemon.log
flipper-bridge daemon status
flipper-bridge daemon log

# start it when it is not running (it first ends stray daemon processes that have no socket), or stop it
flipper-bridge daemon start
flipper-bridge daemon stop
```

`daemon start` prints the status. With the login service (step 9) `daemon stop` only restarts the daemon, because launchd keeps it alive: to turn the link off use `flipper-bridge disconnect`, to remove the service use `flipper-bridge daemon uninstall`.

Only one daemon runs at a time: it takes a lock on `~/.config/flipper-agent-bridge/daemon.lock`, and a second copy waits for the lock instead of fighting over the socket and the MCP port.

### Turn the link off and on

```sh
# Bluetooth link off, and it stays off, also across a daemon restart and a restart of the computer
flipper-bridge disconnect

# on again, and connect now (exits 1 if the Flipper is not found)
flipper-bridge connect
```

`flipper-bridge disconnect` closes the Agent Bridge app on the Flipper first, then the link, so the Flipper is free at once. `flipper-bridge connect` tries at once: a retry delay left by earlier failures is dropped. A disconnect that lands while a connect is in progress wins.

The same switch is on the Flipper: **Settings > General > Disconnect** (the last row). A confirm screen asks "Disconnect?" with "Link stays off. Reconnect: flipper-bridge connect" and Cancel and OK; OK sends `op=pause` to the computer and the app closes itself.

<p>
<img src="images/settings-disconnect.png" width="256" alt="General settings page 12 of 12: NFC, IR remote and Night mode all off, then the Disconnect row selected, with the help line Turn the computer link off and the keys OK=open Back=up">
<img src="images/disconnect-confirm.png" width="256" alt="Confirm screen: the title Disconnect?, the text Link stays off. Reconnect: flipper-bridge connect, and the hints Cancel (Back) and OK">
</p>

While the link is off:

- Hooks still run but send nothing. The rows are remembered and shown again when you connect.
- A question returns at once, so the terminal's own prompt asks.
- MCP tools answer with an error that says `the link is off: run flipper-bridge connect`.
- `flipper-bridge ir send` and `flipper_ir_send` answer `ok: false` with that note; `flipper-bridge ir learn` and `flipper-bridge nfc learn` fail at once with it.
- `flipper_nfc_wait_tap` returns at once `{"tag": null, "timed_out": true, "paused": true, "note": "the link is off: ..."}`.
- `flipper-bridge status` shows `link: off`, and `flipper_status` shows `link: "paused"`.
- The direct commands (`scan`, `ping`, `ls`, `send`, ...) work without `--force`, because the daemon has let go of the link.

The state is the file `paused` in `~/.config/flipper-agent-bridge/`. `flipper-bridge connect` removes it, and so does `flipper-bridge setup`. The daemon socket ops are `pause` and `resume` ([protocol.md](protocol.md)).

### The rows survive a daemon restart

The daemon writes the rows it holds (state, title, body, folder, stats keys, and how old each is) to `~/.config/flipper-agent-bridge/sessions.json` every 30 seconds when something changed, and once more when it stops. The next daemon (after `flipper-bridge setup`, an update, a restart of the computer) loads them, so the Files and Diff tabs know each session's folder at once and the Feed keeps its lines. Rows already past `session_ttl_s` are not loaded, and a missing or damaged file is ignored.

### Disconnects

By design the daemon drops the Bluetooth link after `idle_disconnect_s` seconds (default 900, 15 minutes) without agent traffic, meaning hooks or MCP calls. That saves the Flipper's battery.

`idle_disconnect_s` set to `0` means always connected: the daemon connects at start, never drops the link for being idle, and reconnects (and starts the app) as soon as the link drops, trying until the Flipper is back. With any other value the next hook or MCP call reconnects: a few seconds, or up to about 40 seconds if the Flipper is slow to advertise again.

A link that drops by itself is logged at once (`link dropped after 16m05s up`). Bluetooth is then tried again: first two scans in a row, then one scan after a delay that grows from 2 to 30 seconds. With `idle_disconnect_s` at `0` the daemon does this itself; otherwise the next hook or MCP call does.

While the Flipper is away:

- Messages are not held up by scans: each fails at once, its row is remembered, and all rows are shown again when the link is back.
- A question is not shown: the computer asks instead.
- The log names the first failed attempt, then attempts 2, 4, 8, 16 and so on, then `link restored after ...`.

When the link drops, the app shows a full-screen "Disconnected" notice: "Computer link lost. Waiting N s, then closing. Back = close now." with a shrinking bar. With Link lost set to *stay open* it reads "Computer link lost. Waiting for it to come back. Back = close." and has no bar.

The app closes after the Link lost delay (10 s, 30 s or 2 min; Back closes it at once), and the daemon starts it again on the next message and replays the rows it remembers.

### Host settings

The host reads optional settings from `~/.config/flipper-agent-bridge/config.json`, the same file that holds the Flipper's saved address (path override `FZ_CONFIG`). Add the keys next to the address:

```json
{"address": "...", "idle_disconnect_s": 1800, "session_ttl_s": 43200}
```

| Key | Default | Range | What it does |
|---|---|---|---|
| `idle_disconnect_s` | 900 (15 min) | 0 to 86400 | Seconds without agent traffic before the daemon drops the Bluetooth link; it reconnects on the next message. For a longer link, for example one hour, set `3600`. `0` keeps the link up: the daemon connects at start and reconnects within about 30 seconds whenever the link is down. Restart the daemon (or run `flipper-bridge setup`) to apply it. |
| `session_ttl_s` | 21600 (6 h) | 300 to 604800 | A row with no update for this long is removed. This catches sessions whose `SessionEnd` never came, such as a killed terminal or a demo row. The row is removed over the link when it is up, from the daemon's memory otherwise. |
| `permission_wait_s` | 0 | 0 to 600 | Where a Claude Code permission question is asked. 0 (the default): the computer asks, and the Flipper only shows the question as a Needs you row update (yellow blink, buzz and sound by default). N seconds (1 to 600, opt-in, for example `30`): the question also shows on the Flipper as Allow / Deny for that long. Claude Code shows its terminal prompt at the same time, and an answer in either place ends the question. `flipper-bridge hooks install --permission-wait N` overrides it. The value is baked into the hook commands, so run `flipper-bridge setup` again after changing it. Cursor always asks on the computer. |
| `night_mode` | 0 (off) | 0 or 1 | `1` turns night mode on: between `night_start_h` and `night_end_h` the Flipper plays no sound. The light and the buzz still work, so a question can still wake you. The computer's clock decides. Restart the daemon to apply it. |
| `night_start_h` | 22 (10 pm) | 0 to 23 | The hour night mode starts. |
| `night_end_h` | 6 (6 am) | 0 to 23 | The hour night mode ends. The window may cross midnight. Equal to `night_start_h` means never. |

The same mute is a switch on the Flipper: Settings > General > Night mode. It silences all sound until you turn it off; the `night_mode` key above only does it between the two hours.

To silence the Flipper from 10 pm to 6 am, add `"night_mode": 1` to the file (the window is already 22 to 6) and restart the daemon. The daemon sends `night=1` or `night=0` with the next message after the window changes; the app mutes only its sound while it is 1. A fresh app start begins with night off until the daemon says otherwise.

Every key is an integer. A value of the wrong type or outside its range is logged and the default is used; a missing key takes its default.

Restart the daemon after editing the file with `flipper-bridge daemon stop` (the login service restarts it, otherwise the next command or `flipper-bridge daemon start` does). `flipper-bridge status --json` prints the effective values under `settings`, and the daemon log prints a `settings ...` line at start.

## 9. Run the daemon as a login service (macOS)

`flipper-bridge setup` installs this for you (step 5 of the shortcut). By hand:

```sh
flipper-bridge daemon install
```

The command first stops the running daemon and kills any stray `bridge.daemon` processes left from on-demand starts, then writes and loads the plist. You should see `installed login service com.flipper-agent-bridge.daemon.plist; MCP endpoint http://127.0.0.1:8420/mcp` followed by a status line.

The plist is `~/Library/LaunchAgents/com.flipper-agent-bridge.daemon.plist`: it runs at login, restarts the daemon if it exits (`KeepAlive`), and sends its stdout/stderr to `~/.config/flipper-agent-bridge/launchd.log`. The daemon's own log stays in `daemon.log`. Installed with `uv tool`, the service runs `<python> -P -m bridge.daemon`; from a clone it has no `-P`.

Once the plist exists, clients never start a daemon themselves; launchd owns it. If the MCP port 8420 is already taken when the daemon starts, it logs the problem and exits with code 3 so launchd restarts it; `flipper-bridge status --json` shows `managed_by: "login service"`.

Without the service, the first `flipper-bridge notify`, `flipper-bridge ask`, hook or stdio MCP call starts the daemon on demand. The HTTP MCP endpoint only exists while the daemon runs, so agents that connect over HTTP need the service, or a daemon started some other way first.

### After a restart of the computer

On macOS nothing to do: the login service starts the daemon at login, and the next agent message connects to the Flipper and starts its app (with `idle_disconnect_s` at `0` the daemon connects at once). Rows come back from `sessions.json`.

If you ran `flipper-bridge disconnect`, the link stays off after the restart until `flipper-bridge connect`. Without the service (not macOS, or you removed it) the first hook, `notify` or `ask` starts the daemon.

### Stop or remove the daemon

| Goal | Command |
|---|---|
| Turn the link off, even across restarts | `flipper-bridge disconnect` (back: `flipper-bridge connect`) |
| Restart the daemon (it runs new code or new host settings) | `flipper-bridge daemon stop`; the login service starts it again |
| Remove the login service | `flipper-bridge daemon uninstall` |
| Remove everything | `flipper-bridge uninstall` ([step 15](#15-uninstall)) |

`flipper-bridge daemon stop` on its own cannot keep the daemon off while the service exists, because of `KeepAlive`. After `daemon uninstall`, `daemon stop` stops it for good until the next command starts it on demand.

## 10. Connect your agent over MCP

The daemon serves MCP over streamable HTTP at `http://127.0.0.1:8420/mcp` (port from `FZ_MCP_PORT`). Any number of clients can connect at once.

Tools: `flipper_status`, `flipper_ping`, `flipper_notify`, `flipper_ask`, `flipper_end_session`, `flipper_alert`, `flipper_screenshot`, `flipper_device_log`, `flipper_ir_remotes`, `flipper_ir_send`, `flipper_launch_list`, `flipper_launch_run`, `flipper_tags`, `flipper_nfc_wait_tap`, and the tools that drive the Flipper's own apps: `flipper_open_app`, `flipper_press`, `flipper_close_app`, `flipper_ls`, `flipper_read_file`, `flipper_write_file` (see [Let the agent drive the Flipper](#let-the-agent-drive-the-flipper)). While the link is off, the tools answer with an error that says `the link is off: run flipper-bridge connect`.

`flipper-bridge setup` registers the server with Claude Code (and pi). Other clients by hand:

**Claude Code**

```sh
claude mcp add --transport http --scope user flipper http://127.0.0.1:8420/mcp
```

Restart Claude Code, then ask it to call `flipper_ping`. You should get `{"ms": ...}` and the Flipper's link icon turns on.

**Cursor**: add to `~/.cursor/mcp.json`:

```json
{"mcpServers": {"flipper": {"url": "http://127.0.0.1:8420/mcp"}}}
```

**Codex** (or Gemini CLI, or any agent that speaks MCP; these get the MCP tools only, no hooks): add to `~/.codex/config.toml`:

```toml
[mcp_servers.flipper]
url = "http://127.0.0.1:8420/mcp"
```

The exact table name and key for HTTP servers differ between Codex versions. Check the Codex MCP documentation for yours.

**Any other HTTP MCP client**: point it at `http://127.0.0.1:8420/mcp`, transport "streamable HTTP", no authentication (the endpoint only listens on loopback).

**Stdio fallback** for clients that can only spawn a command. The package installs the command `flipper-bridge-mcp`, which proxies every tool call to the daemon over the Unix socket, starting the daemon if needed:

```sh
claude mcp add --scope user flipper -- flipper-bridge-mcp
```

For a JSON-configured client:

```json
{"mcpServers": {"flipper": {"command": "flipper-bridge-mcp"}}}
```

In a clone, run the module from the clone's venv instead, with a `PYTHONPATH` prefix: MCP clients spawn the command from their own working directory, and macOS can hide the venv's `.pth` files so Python 3.12 does not find `bridge` on its own.

```sh
claude mcp add --scope user --env PYTHONPATH=/path/to/flipper-agent-bridge flipper -- /path/to/flipper-agent-bridge/.venv/bin/python3 -m bridge.mcp_server
```

```json
{"mcpServers": {"flipper": {"command": "/path/to/flipper-agent-bridge/.venv/bin/python3", "args": ["-m", "bridge.mcp_server"], "env": {"PYTHONPATH": "/path/to/flipper-agent-bridge"}}}}
```

Tell your agent to pass `agent` (its name) and `project` (the folder name of the working directory) on every call. The MCP tools send no session id, so that pair picks the row: the newest row with the same agent and project (the one the Claude Code hooks made for that session, if any), else a row of its own named `agent:project`.

### The MCP tools

Every tool, its arguments with their defaults, and what it returns. A tool with `agent` and `project` uses them to pick the row, as above; without them the row is `agent:`.

| Tool | Arguments | Returns |
|---|---|---|
| `flipper_status` | none | The link and the sessions: `link` (`up`, `idle`, `down` or `paused`), `connected`, `app_running`, `sessions`, and when the link is down `down_for_s`, `attempts`, `last_error` and `hint`. The same as `flipper-bridge status --json`. |
| `flipper_ping` | none | `{"ms": N}`, the round trip to the Flipper. Connects if needed. |
| `flipper_notify` | `title`, `body=""`, `state="running"` (`idle`, `running`, `done` or `failed`), `agent="agent"`, `project=""`, `meta=""` (up to 32 characters, shown as Context tokens on the Stats tab), `ctx_pct` (0 to 100, the Stats context bar), `model=""` (up to 12 characters) | `{"shown": true, "sid": ...}`; `{"shown": false, "sid": ..., "paused": true}` while the link is off. Updates the row and signals as the device's settings say. At the end of a turn, send `state="done"` with your answer as the body (up to 600 characters). |
| `flipper_ask` | `title`, `options` (1 to 4 labels of up to 24 characters), `body=""`, `agent="agent"`, `project=""`, `timeout_s=120` | `{id, index, label, elapsed_ms, timed_out}`. `index` is the option picked, from 0; `-1` means Back or no answer. `busy: true` when another Flipper app is open, so nothing was shown. While the link is off: `{"index": -1, "label": null, "timed_out": true, "paused": true}` at once. `timed_out` with `paused` or `busy` means the question was not shown: ask in the conversation instead. |
| `flipper_end_session` | `agent="agent"`, `project=""` | `{"removed": sid}`. Takes the row off the Flipper. |
| `flipper_alert` | none | `{"alerted": true}`. The firmware's own LED, buzz and beep. It does not go through the app, so the app's settings do not apply. |
| `flipper_screenshot` | `wait_s=0` (0 to 30) | The screen as a PNG. |
| `flipper_open_app` | `name`, `args=""`, `minutes=5` (1 to 30) | The screen of the app it opened. See the next section. |
| `flipper_press` | `key` (`up`, `down`, `left`, `right`, `ok`, `back`), `long=False`, `count=1` (1 to 20), `wait_s=0.6` (0 to 30) | The screen after the press. |
| `flipper_close_app` | none | `{"closed": true}`. |
| `flipper_ls` | `path="/ext"` | A list of `{name, size, dir}`. Only paths under `/ext`. |
| `flipper_read_file` | `path`, `max_kb=64` (1 to 512) | The file as text, or `base64:` and the bytes in base64 when it is not text. |
| `flipper_write_file` | `path`, `text` | `{written, bytes, md5}`. The folder must exist. Paths must be under `/ext`. Writes under `/ext/apps`, `/ext/apps_data/agent_bridge` and `/ext/update` are refused, so a client cannot replace the app, its settings or a firmware update. |
| `flipper_device_log` | `max_kb=8` (1 to 32) | The end of the app's own log (see [Pull the device log](#pull-the-device-log)). |
| `flipper_launch_list` | none | `{enabled, templates, problems}`: your launch templates ([launch.md](launch.md)). |
| `flipper_launch_run` | `name` | `{name, ok, note}`, plus `pid` and `log` when it started. |
| `flipper_ir_send` | `signal` (an event mapped in `ir.json`, or a `Remote:Button` it names) | `{ok, signal, note}`. A signal you did not map is never sent ([hardware.md](hardware.md)). While the link is off: `ok: false` with the note `the link is off: run flipper-bridge connect`. |
| `flipper_ir_remotes` | none | The remotes saved on the Flipper and their buttons. Sends nothing. |
| `flipper_nfc_wait_tap` | `timeout_s=30` (1 to 120) | `{tag, action, kind, timed_out}`. `tag` is the name of a known tag or `unknown`, never a UID. The tag's own action does not run. While the link is off it returns at once `{"tag": null, "timed_out": true, "paused": true, "note": "the link is off: ..."}`. |
| `flipper_tags` | none | `{tags, badge_rules, problems}`: your tags by name and action. No UIDs. |

### Let the agent drive the Flipper

Any MCP client (Claude Code with the registered server, any new chat) can operate the Flipper's own apps the way a person would. The tools:

| Tool | What it does |
|---|---|
| `flipper_open_app(name, args="", minutes=5)` | Closes the agent list and starts a stock app: `Sub-GHz`, `NFC`, `125 kHz RFID`, `Infrared`, `iButton`, `GPIO`, `Bad USB`, or a `.fap` path. The NFC app may not start while the Bluetooth link is up; the tool then returns an error. `args` is an optional file to load (for example a `.ir` file). `minutes` is clamped to 1 to 30. Returns a screenshot. |
| `flipper_press(key, long=False, count=1, wait_s=0.6)` | Presses `up`, `down`, `left`, `right`, `ok` or `back`, waits `wait_s` seconds (0 to 30; longer for a scan), returns the screen. `long=True` holds the button; `count` repeats the press, 1 to 20. |
| `flipper_screenshot(wait_s=0)` | The screen as it is, as a PNG at 4x scale. `wait_s` (0 to 30) waits first, so an open app can listen without a key press. |
| `flipper_close_app()` | Closes the app, brings the agent list back and replays every row. Returns `{"closed": true}`. |
| `flipper_ls(path="/ext")`, `flipper_read_file(path, max_kb=64)`, `flipper_write_file(path, text)` | The SD card. `flipper_read_file` returns text, or `base64:` followed by base64 for binary content (`max_kb` 1 to 512). `flipper_write_file` needs the folder to exist and returns the path, size and md5. Captures live in `/ext/subghz`, `/ext/nfc`, `/ext/lfrfid`, `/ext/infrared` and `/ext/ibutton`. |

While the Flipper is in use:

- Row updates are held: the daemon remembers them and replays them when the agent list returns.
- A question from a hook is not shown; the hook falls back to the terminal prompt.
- The daemon's always-connected keeper leaves the screen alone.

The use ends with `flipper_close_app`, or when the minutes run out. After that, the next message closes the other app and brings the agent list back; with `idle_disconnect_s` at `0` the daemon does it by itself within 30 seconds.

The agent reads the screen like a person: it picks menu items with ok and goes up with back. You hold cards, remotes and tags to the Flipper when it tells you to. Three requests to try in any chat:

- "Scan the room for radio signals." The agent opens Sub-GHz, starts Read, and lists the frequencies and protocols as they come in.
- "What is this card?" The agent opens NFC (or 125 kHz RFID) and starts Read. You hold the card to the Flipper; the result screen names the card type and ID.
- "Learn my TV remote's power button." The agent opens Infrared, picks Learn New Remote, you press the button on your remote, and the agent saves the signal as a file. Later, "turn the TV off" sends it.

What the Flipper cannot sense: there is no camera, microphone, Wi-Fi or GPS. Bluetooth scanning is not available, because the radio is busy with the link to the computer. The server's instructions tell the agent that transmitting (sending a signal, emulating a card) happens only when you asked for exactly that.

## 11. Claude Code hooks (automatic sessions)

```sh
flipper-bridge hooks install
```

You should see `installed Flipper hooks in ~/.claude/settings.json (backup: settings.json.bak). New Claude Code sessions pick them up.` The command adds `SessionStart`, `UserPromptSubmit`, `PreToolUse`, `Stop`, `SessionEnd`, `Notification`, `PostToolUseFailure`, `StopFailure`, `PermissionRequest`, `SubagentStart` and `SubagentStop` entries, and your existing hooks are kept. Each entry runs `"<python>" -P -m bridge.cli hook`: the interpreter directly, so each hook is fast. `-P` keeps the agent's working directory off Python's import path, so a project with its own `bridge` folder cannot shadow the package. From a clone the command is prefixed with `PYTHONPATH=<clone>`, because hooks run from the agent's directory.

Start a new Claude Code session anywhere. The Flipper shows a row `claude:<folder>` with an idle ring, the Claude mark and "Idle"; nothing buzzes. The row belongs to that session (its `sid` is `claude:` plus the first 8 characters of the session id), so a second session in the same folder gets a second row, and a session that changes directory keeps its row and its first folder name.

Send a prompt: the badge becomes a spinner and the row reads "New task", then the name of the tool Claude is using (`Bash`, `Read`, `Edit`...), still without buzzing. Open the row with OK to see what is running on the Feed tab: the title is the tool's name exactly as the agent sent it, with the turn's output tokens at its right in the small font (`5.7k`), and the body is a feed of the last four tool calls, oldest first and the newest last, each starting with `> `. Each line is one short detail cut to 80 characters:

| Tool | The detail shown |
|---|---|
| A shell command | The tool's own description when the agent gave one, else the command without a leading `cd <dir> &&`. |
| A file tool | The file name. |
| A search | The pattern. |
| A web tool | The URL or query. |
| A subagent | The task description. |

Any other message for the session (a new task, Done, a notification) shows as it is and starts the feed over.

<img src="images/tab-now.png" width="256" alt="Feed tab: the tab bar with Feed filled and a spinner badge at the right, the bold title Grep with the turn's output tokens 5.7k after a down arrow on the right, then the last four tool calls, oldest first and the newest last, each starting with a greater-than sign">

Once the session has a transcript, press Right for the Stats tab: a bar for the share of the context window in use with its percentage, the model (`opus 4.1`), the number of turns (counted at the end of each turn), `Context tokens` (the context size of Claude's last message, for example `719k`) and `Turn output` (the current turn's output tokens, for example `5.7k`; a very long turn shows none until the next turn). The hooks read all of it from the transcript on every update; nothing to configure, and a value the transcript cannot give is left out. Plan usage and cost come from the status line, see the next section.

While Claude delegates, the Subs tab lists the running subagents by name (`SubagentStart` / `SubagentStop`), and keeps the finished subagents' last text under them.

When Claude needs a permission, the row reads "Allow <tool>?" with the command or path, as a Needs you alert (yellow blink, buzz and sound by default). Claude Code asks in the terminal as it does without the bridge; the bridge only shows it.

To also answer on the Flipper, set `"permission_wait_s": 30` in `config.json` and run `flipper-bridge setup` again. The Flipper then double-buzzes and shows "Allow <tool>?" with Allow / Deny (see the screenshot in step 7). Press OK to answer from the device, or answer in the terminal, where Claude Code shows its own prompt at the same time. An answer in the terminal takes the question off the Flipper; Back on the Flipper leaves the terminal prompt to you.

When the turn ends the Flipper buzzes once and the row reads "Done"; the body is the agent's answer (tidied: code blocks dropped, markdown marks removed, line breaks kept, 600 characters; "Turn finished. Waiting for you." when there is none).

When the session ends the row disappears. Several agents at once each get their own row, with their own mark after the badge (see the home list in step 6).

Cursor users: `flipper-bridge setup` installs the Cursor hooks too (by hand, see [cursor.md](cursor.md)). The agents with hooks are Claude Code, Cursor and pi; any other MCP-capable agent uses the MCP tools only (step 10).

### Plan usage and cost on the Stats tab (optional)

```sh
flipper-bridge statusline install
```

This sets Claude Code's `statusLine` command in `~/.claude/settings.json` (backup in `settings.json.bak`). It is not a hook: Claude Code runs it every few hundred milliseconds and pipes it a JSON status.

The command sends the plan usage, the session's cost, the context share and the model to the daemon, and prints the status line Claude Code shows: `Opus 4.1 | ctx 37% | 5h 42% | wk 17% | $1.23`. If you already had a status line command, it is kept: ours runs it with the same input and prints its output instead. New Claude Code sessions pick it up.

On the Flipper, the Stats tab gains these rows:

| Row | What it shows |
|---|---|
| `Plan 5h`, `Plan week` | A bar and a percentage each, just the ones that are known. |
| `5h resets in`, `Week resets in` | The time until each window resets, for example `2h13m` or `3d4h`, worked out when the status line runs from Claude Code's `resets_at`. Absent once the window has reset or when the status line carries no limits. |
| `Cost` | For example `$1.23`. |

Like a hook, the status line starts the daemon when it is not running. If the daemon cannot be reached, the status line still prints and the Flipper keeps what it had. The session must already have a row (a hook makes it); the status line never makes one.

```sh
# print the current entry; put back the status line you had before (or remove the key)
flipper-bridge statusline show
flipper-bridge statusline uninstall

# print the JSON hooks install would write; remove only this project's entries
flipper-bridge hooks show
flipper-bridge hooks uninstall
```

Limits: Claude Code only gives the plan numbers to Pro, Max and Ultra subscribers, and only after the first API response of a session.

The plan numbers are for the whole account, the same in every session. The cost is Claude Code's own estimate at list prices (unless `modelPricing` is set) and is per session; it starts over on `/clear`. Details in [hooks.md](hooks.md).

## 12. Run the tests

For contributors, in a clone: neither suite touches Bluetooth or a Flipper. The Makefile has `make test` (runs both), `make sync`, `make lint`, `make fmt`, `make fap`, `make icons`, `make setup`, `make install-fap`, `make daemon-install` and `make hooks-install` as shortcuts for the commands on this page.

```sh
# the Python tests
uv run pytest -q

# the C tests of the Flipper app
fap/tests/run.sh
```

`pytest` should end in a line with `passed, 3 skipped` and no failures, after a few seconds. The 3 skipped tests are in `tests/test_diff_tab.py`: they create a temporary repository and run only with `FZ_VCS_TESTS=1` set (CI sets it). The tests under `tests/` drive `rpc.Flipper` with a fake Bleak client and `BridgeDevice` with a fake Flipper, and cover the daemon socket, the MCP tools and the hook mapping.

`fap/tests/run.sh` needs only a C compiler (clang or gcc). It builds `fap/bridge_msg.c`, `fap/bridge_log.c`, `fap/bridge_settings.c`, `fap/bridge_canned.c` and `fap/bridge_hw.c` with AddressSanitizer and UBSan and prints one `ok` line per test and a summary per file (the parser, the log helpers, the settings file and the notification policy, the Queue tab's messages file, and the tag and remote-key debounce). Each file ends with a `0 failures` summary line.

Hardware checks on top of that talk to the Flipper directly, so the daemon must not hold the link. Turn the link off first; after that the direct commands need no `--force`:

```sh
flipper-bridge disconnect

# show a question, press Down then OK on it, and save the screen
flipper-bridge send "Test" "body text" --state ask --opts "A|B|C" --press down,ok --shot /tmp/shot.png --timeout 10

# print the screen as text (-o file.png saves a picture instead)
flipper-bridge screen

# when you are done
flipper-bridge connect
```

`--press` injects button presses so you can exercise the question screen without touching the device; `--shot` and `screen` save or print the 128x64 screen. `send` also takes `--agent`, `--id` and `--hold N` (keep the link open N seconds). `flipper-bridge press <key>` (`--long` to hold) presses one button.

The other direct commands, for checks and for files on the SD card (all need the link off, as above; `--force`, a global option before the command, skips the check if you know the daemon is idle):

| Command | What it does |
|---|---|
| `flipper-bridge alert` | The firmware's LED, buzz and beep. |
| `flipper-bridge ls [path]` | Lists a folder on the SD card (default `/ext`). |
| `flipper-bridge read <path> [-o file]` | Prints a file from the SD card, or saves it. |
| `flipper-bridge write <local> <remote>` | Uploads a file and prints its md5. |
| `flipper-bridge start <name> [args]` | Starts an app by name or `.fap` path. |
| `flipper-bridge exit` | Asks the open app to close. |

## 13. Rebuild the app and icons

For contributors, in a clone. Icons are generated from ASCII art in `fap/tools/make_icons.py`:

| Icon | Notes |
|---|---|
| Agent marks | `agent_<name>_s.png` at 10x10 are the ones the app draws, on the home rows and in the detail and question header. `agent_<name>.png` at 24x24 are kept as larger artwork and are not drawn. |
| The marks themselves | Claude's is the Claude mark redrawn from the official logo's ray angles (12 rays, off-centre hub), then the Cursor cube, Codex `>_`, Gemini sparkle, Copilot helmet, Windsurf wave, the pi mark and a generic robot for any other agent name. |
| State badges | 10x10. The working badge is a four-frame spinner, `badge_running_a` to `badge_running_d`: two opposite arcs turning 45 degrees every 500 ms. |
| Link icons | 8x8. |
| Glyphs | `icon_tokens` (the down arrow before the turn's output tokens on the Feed title line) and `icon_folder` (the Info tab's Folder row). |
| The app's own icon | In the Flipper's Apps menu (`MENU_ICON`, saved as `fap/agent_bridge.png`): a chat bubble with a spark. |

Edit the art, then write `fap/images/*.png` and `fap/agent_bridge.png`, build the app (this writes `fap/dist/agent_bridge.fap`) and upload it (through the daemon if it is running):

```sh
python3 fap/tools/make_icons.py
make fap
./flipper-bridge install
```

`make_icons.py` prints each icon as ASCII so you can check it. A running copy of the app keeps the old code until the daemon restarts it; the daemon does that on the next message. To ship a new build to users, copy it to `bridge/assets/agent_bridge.fap`.

## 14. Update to a new version

Read [CHANGELOG.md](../CHANGELOG.md) for what changed. Then:

```sh
# in the cloned folder
cd flipper-agent-bridge
git pull

# install the new code, then point everything at it
uv tool install --reinstall .
flipper-bridge setup
```

If you deleted the clone, clone it again first (step 2).

`flipper-bridge setup` points the hooks, the status line, the Cursor hooks and the pi extension at the new code, restarts the daemon so it runs the new code, and uploads the new app when its build differs from the one on the Flipper. Open new Claude Code, Cursor and pi sessions afterwards: a running session keeps the hooks it started with. Your `config.json`, your launch templates and the device's `settings.txt` and `messages.txt` are kept.

In a clone, update with `git pull` and `uv sync`, then `./flipper-bridge setup` (build the app again first if you build it yourself, step 4). The hook entries of a clone point at it: run setup again after moving the folder.

## 15. Uninstall

One command is the reverse of setup:

```sh
flipper-bridge uninstall
uv tool uninstall flipper-agent-bridge
```

`flipper-bridge uninstall` removes, in order, each part that is installed (a failing step never stops the next):

- The Claude Code hooks and status line (an older status line it wrapped is restored).
- The Cursor hooks.
- The pi extension and pi's MCP entry.
- The MCP server entry in Claude Code, when its URL is the bridge's.
- The app on the Flipper (`/ext/apps/Tools/agent_bridge.fap`; keep the Flipper on and near, and close the phone app). The daemon deletes it over its own link, because it is the process macOS lets use Bluetooth. With no Flipper near, the step fails after 3 tries and the output names `flipper-bridge uninstall --keep-app`.
- The daemon and the login service: it asks the daemon to close the link, removes the login service, stops the daemon and ends stray ones. It fails this step if a daemon is still running.

Before the last two steps it writes the marker `uninstalled`. When no daemon runs, the app is deleted over a direct link from the terminal, with a limit of 40 seconds per try.

A settings file with no entry of the bridge's is not rewritten and gets no `.bak`; a file it edits keeps its old content as `.bak`. Other tools' entries are never touched (a `flipper` MCP entry with another URL stays), and remotes you saved in `/ext/infrared` are yours and stay. The output ends with "agent sessions that are open keep their hooks until you restart them: they do nothing now", and the last line tells you to run `uv tool uninstall flipper-agent-bridge` (from a clone: `delete the clone to finish: <folder>`).

The marker is the file `uninstalled` in `~/.config/flipper-agent-bridge/`. After an uninstall, open agent sessions cannot start the daemon again, and the daemon refuses to start. `flipper-bridge setup` turns it on again (so do `daemon install` and `connect`; `daemon start` does not).

| Flag | Effect |
|---|---|
| `--purge` | Also deletes the bridge's own files in `~/.config/flipper-agent-bridge` (the saved address, the host settings, your launch templates, `ir.json`, `tags.json`, the logs, and `.tmp` leftovers) and `/ext/apps_data/agent_bridge` on the SD card (settings, messages and log). The folder and the marker go too when nothing else is in it; other files stay, and the marker stays with them. |
| `--keep-app` | Leaves the app on the Flipper. With `--purge` it also keeps the app's data on the SD card. |

Without `--purge` the settings and logs stay, so a later install picks them up. If you added the MCP server to Cursor, Codex or another client by hand (step 10), delete the `flipper` entry from its config file. If macOS paired with the Flipper, you can remove it in System Settings > Bluetooth.

### Remove one part by hand

Skip the parts you never installed. Remove the hooks and the status line first: while they are installed, the next agent turn starts the daemon again. (`flipper-bridge uninstall` avoids this with its marker; by hand there is none.)

```sh
# Claude Code hooks (your other hooks stay; the old file is kept as settings.json.bak)
flipper-bridge hooks uninstall

# the status line (a status line you had before is put back)
flipper-bridge statusline uninstall

# the pi extension (it keeps the MCP server it registered: delete the `flipper` entry from ~/.pi/agent/mcp.json by hand)
flipper-bridge pi uninstall

# the MCP server from Claude Code
claude mcp remove --scope user flipper

# the login service, then the daemon
flipper-bridge daemon uninstall
flipper-bridge daemon stop
```

The Cursor hooks, from a clone: `uv run python -m bridge.hooks_cursor uninstall` ([cursor.md](cursor.md)). To delete the bridge's files by hand: `rm -rf ~/.config/flipper-agent-bridge` on the computer, and on the Flipper the app `/ext/apps/Tools/agent_bridge.fap` and its folder `/ext/apps_data/agent_bridge/`, with the Flipper's Archive app or qFlipper over USB. In a clone, last delete the folder you cloned.

## Troubleshooting

| Symptom | What to do |
|---|---|
| `flipper-bridge: command not found` | Run `uv tool update-shell`, then open a new terminal. |
| Pairing fails, or macOS and the Flipper disagree about an old pairing | Forget the old pairing on the Flipper (Settings > Bluetooth > Forget All Paired Devices) and in the macOS Bluetooth settings. Then run `flipper-bridge setup` again. |
| macOS never asked for Bluetooth permission; `connect failed` | System Settings > Privacy & Security > Bluetooth, enable your terminal app (Terminal, iTerm, VS Code...). Then rerun `flipper-bridge scan`. |
| `no Flipper seen` / `no Flipper found` / `Flipper away for ...` | The Flipper is not advertising. Bluetooth ON on the Flipper, phone app disconnected, device within a few metres; if all three are right, reboot the Flipper. Only one central can be connected, and a connected Flipper stops advertising; the phone app or another computer counts. qFlipper over USB does not matter. |
| The Flipper shows `No agents yet` / `Not linked`, or no app at all, while agents work | Run `flipper-bridge status`. `link: down` means the daemon cannot reach the Flipper: read the hint line (or `down_for_s`, `last_error`, `hint` in `status --json`) and fix the cause above. With `idle_disconnect_s` at `0` the daemon reconnects by itself within about 30 seconds and shows the rows again; otherwise the next message does. `link: idle` is normal: the next message connects. `link: off` means you ran `flipper-bridge disconnect` (or chose Disconnect on the Flipper): run `flipper-bridge connect`. `daemon: not running` means no daemon: `flipper-bridge connect` or `flipper-bridge daemon start`. |
| `the link is off: run flipper-bridge connect` (an MCP tool error) | You turned the link off. Run `flipper-bridge connect`. |
| `the bridge daemon holds the Bluetooth link. Use flipper-bridge notify / flipper-bridge ask, or run flipper-bridge disconnect first.` | You ran a direct command (`scan`, `ping`, `info`, `send`, `press`, `screen`, `ls`, ...) while the daemon runs and the link is on. Use `notify` / `ask`, or run `flipper-bridge disconnect` first; no `--force` is needed after that. `daemon stop` does not free the link: the login service restarts the daemon. `--force` (a global option, before the command) skips the check if you know the daemon is idle. |
| `the bridge is not set up on this computer: run flipper-bridge setup` | You uninstalled the bridge (or never ran setup), so no client starts a daemon: this is why hooks of agent sessions that are still open do nothing. Run `flipper-bridge setup`; `flipper-bridge connect` and `flipper-bridge daemon install` also end that state, `flipper-bridge daemon start` does not. |
| `another app is open on the Flipper` | Press Back on the Flipper until the desktop shows, then retry. The bridge waits 4 seconds for a previous instance to close by itself, then sends one long Back. An app that an agent opened and left open past its time is pressed back to the desktop (short Back, and Left on an `Exit?` dialog). An app you opened by hand is left alone after the long Back. |
| `app not on the Flipper` / `Agent Bridge app is not installed` | Run `flipper-bridge setup` (or `flipper-bridge install`, step 5). |
| `the open app is not ours (or lost its link)` | An app without an RPC link is open. Close it on the Flipper and retry. |
| Flipper frozen, buttons dead | Hold Back + Left for about 5 seconds to reboot. Report it with the daemon log and the device log (below): the app is written to never crash. |
| The app shows something unexpected, ignores a message, or closes by itself | Pull the device log (below): it shows what the app received and why it exited. |
| Daemon misbehaving | `flipper-bridge log`, then `flipper-bridge daemon stop`. It restarts on the next command, or at once if installed as a service. |
| `bridge daemon did not come up` | Read `~/.config/flipper-agent-bridge/daemon.log` (`flipper-bridge log`). A stale `bridge.sock` is removed by `flipper-bridge daemon stop`. If the log says another daemon holds `daemon.lock`, that older process is still alive; see the next row. |
| `daemon: not running`, or `daemon closed the connection`, right after `flipper-bridge daemon install` | An old daemon is still holding the lock and the Bluetooth link, so the new one is waiting. Run `pkill -9 -f bridge.daemon`, then `flipper-bridge daemon install` again. |
| Port 8420 in use | Set `FZ_MCP_PORT` in the daemon's environment and use that port in your MCP client config. |
| Hooks do nothing | `flipper-bridge hooks show` and compare with `~/.claude/settings.json`. Start a new Claude Code session; running sessions do not reload hooks. In a clone the hook command points at the clone's `.venv/bin/python`: rerun `flipper-bridge hooks install` (or `setup`) after moving the clone or recreating `.venv`. |
| `ModuleNotFoundError: No module named 'bridge'` from a hook or the stdio MCP command (a clone) | macOS marked the venv's `.pth` files hidden and Python 3.12 skips hidden `.pth` files. Run `chflags nohidden .venv/lib/python3.12/site-packages/*.pth` in the clone, or keep the `PYTHONPATH="/path/to/flipper-agent-bridge"` prefix on the command (`flipper-bridge hooks install` writes it for you from a clone). |
| `the Flipper is in use: an agent has another app open` | An agent opened a Flipper app with `flipper_open_app`. Ask it to call `flipper_close_app`, or wait until its minutes run out. An `ask` in that time returns `"busy": true` at once. |
| `bridge daemon did not answer in N s` | The daemon is stuck or waits on the Flipper. Read `flipper-bridge log`, then `flipper-bridge daemon stop` and retry. |
| `flipper-bridge: timed out: ...` or `flipper-bridge: disconnected: ...` | The Bluetooth link dropped in the middle of a direct command. Bring the Flipper closer and retry. |
| `flipper-bridge: Flipper said ERROR_... (N)` | The Flipper refused a request, for example a path that does not exist on the SD card. Check the path and that the SD card is in. |
| `launchctl bootstrap failed: ...` | Run `flipper-bridge daemon uninstall`, then `flipper-bridge daemon install` again. Without launchd (not macOS), use `flipper-bridge daemon start`. |
| `flipper-bridge: no device log yet` | The app has not written its log yet. Send one message (`flipper-bridge notify "Hello"`), then retry. |
| qFlipper connected over USB | Fine. Leave it. |

Files the bridge writes on the computer, all under `~/.config/flipper-agent-bridge/`: `config.json` (saved Flipper address and the host settings; path override `FZ_CONFIG`), `bridge.sock`, `daemon.pid`, `daemon.lock`, `daemon.log`, `sessions.json` (the rows, see above), `paused` (only while the link is off), `uninstalled` (the marker an uninstall leaves, see [Uninstall](#15-uninstall)), and when you use them `launch.json`, `runs/`, `ir.json` and `tags.json` (folder override for all of these except `config.json`: `FZ_HOME`). The login service also writes `launchd.log`: in `FZ_HOME` when that was set at `flipper-bridge daemon install` (the service then gets `FZ_HOME` too), else here.

Files the app keeps on the Flipper's SD card: `/ext/apps/Tools/agent_bridge.fap` (the app), and in `/ext/apps_data/agent_bridge/` the files `settings.txt`, `messages.txt`, `log.txt` and `log.1.txt`.

### Pull the device log

The app keeps its own log on the Flipper's SD card at `/ext/apps_data/agent_bridge/log.txt`. At 16 KB it is renamed to `log.1.txt` (replacing the previous one) and a new `log.txt` starts. It records each start (how the app was opened), the settings it loaded and saved, every message received (op, sid, state, title and body lengths as sent, options, quiet, lines the parser ignored, the tab keys as the app parsed them), what each message made the device do, tab switches on a session's detail, questions opened and answered, link drops, rejected input, and why the app exited.

```sh
# print the last 8 KB of log.txt
flipper-bridge device-log

# print log.1.txt and then log.txt, whole
flipper-bridge device-log --all
```

With the daemon running the read goes over the daemon's link; otherwise `flipper-bridge` connects by itself (`--force` skips the daemon). An agent can call the MCP tool `flipper_device_log` (`max_kb`, default 8, at most 32). A session looks like this; each line starts with seconds since the Flipper booted:

```
   812.334 start mode=rpc
   812.340 settings load ok keys=27 sound=on vibro=on led=on wake=on sort=newest link_lost=30s open_on=home banner=buzz nfc=off ir_remote=off night=off silent=off ev_question=all ev_done=all ev_failed=all ev_attention=all ev_update=off ev_tool=off ev_task=off ev_subagent=all ev_subagent_done=off ev_session=off ev_link_lost=light remind_every=2m remind_max=3 remind_light=5m remind_led=yellow
   812.951 msg op=show sid=claude:my-app state=running title=7 body=17 quiet=1 bytes=113 ignored=0 slot=0 head="Fix the login bug"
   813.420 msg op=show sid=claude:my-app state=running title=7 body=41 quiet=1 bytes=174 ignored=0 slot=0 head="> Read checkout.tsx|" ctx=24 turns=3 subn=1 subs=1 model=opus 4.1
   815.102 msg op=show sid=claude:my-app state=ask title=15 body=13 opts=2 bytes=137 ignored=0 slot=0 head="main is green"
   815.102 ask open id=req_20e55c opts=2 slot=0
   815.108 notify ev=question led=magenta:double vibro=double sound=chime wake=1 slot=0
   821.640 ask answer id=req_20e55c index=0 sent=1
   824.200 tab stats slot=0
   830.010 msg op=remove sid=claude:my-app state=- title=0 body=0 bytes=28 ignored=0 slot=-1
   902.007 link closed ask_dropped=0
   902.012 notify ev=link-lost led=red:double vibro=long sound=warn wake=0 slot=-1
   932.010 exit reason=link-lost-timeout free=61240
```

Exit reasons: `app-exit-from-computer`, `long-back`, `held-back`, `back-on-home`, `back-on-disconnected`, `link-lost-timeout`, `not-linked-timeout`, and `disconnect` (you confirmed Settings > General > Disconnect). `free=` on that line is the free memory in bytes with the app still loaded; a value that falls from one exit to the next means the Flipper needs a reboot.

What the other lines mean:

| Line | Meaning |
|---|---|
| `reject ...` | Input the app refused (a data exchange without bytes, an unknown RPC event). |
| `head="..."` | The first 20 characters of the body, with each line break shown as `|`, so the log says what was on screen. |
| `ignored=N` | Lines of a message with no `=` or an unknown key. |
| Tab keys at the end of a message | The values as the app now holds them: `ctx`, `turns` and `subn` as numbers, `subs` as the number of names, then `model`, `plan5h`, `plan7d`, `reset5h`, `reset7d` and `cost`, then `tok` (` tok=5.7k`). `?` marks a value the app dropped, keeping the previous one. |
| `tab <name> slot=N` | A Left/Right press on a session's detail. |
| `keep-on on slot=N` / `keep-on off slot=N` | The Info tab's Keep screen on row. |
| `browse ls path=... sent=1`, `browse cat path=... sent=1`, `browse diff path=... sent=1` | The Files and Diff tabs' requests to the computer (`sent=0` when there was no link). |
| `disconnect op=pause sent=1` | You confirmed Disconnect; the app told the computer to turn the link off. |
| `notify ev=<event> led=<colour>:<pattern> vibro=<x> sound=<x> wake=<0\|1>` | What a message (or the link drop) made the device do, after the level and the master toggles: one line per message, and none when nothing ran, such as a tool call with its level at off. The events are `question`, `done`, `failed`, `attention` (idle, not quiet), `update` (running, not quiet), `tool`, `task`, `subagent`, `subagent_done`, `session`, `quiet` and `link-lost`. |
| `remind blink start led=<colour>`, `remind blink stop`, `remind buzz n=<i> of <max>` | The question reminder. |
| `settings load ok keys=N ...` | N = lines the app could use, followed by every setting's key and value. |
| `settings load defaults reason=no-file\|open-failed\|read-failed err=N` | The file could not be used; all defaults. |
| `settings open` | Left opened the screen. |
| `settings save ok ...` / `settings save failed step=open\|write\|close\|rename err=N` | A save. After a failure the toggles stay as set and the next Back tries again. |

`err` is the firmware's storage error code (3 = no such file).

The readers (Settings > General, both off by default) log these lines. With both settings off and no signal sent, none of them appear:

| Line | Meaning |
|---|---|
| `hw thread start`, `hw thread stop` | The one thread that owns the NFC and infrared hardware; it starts the first time a reader is wanted or a signal is to be sent. |
| `hw fail reason=heap free=<bytes>` | The thread itself could not start. |
| `nfc start`, `nfc stop`, `nfc fail reason=busy\|heap` | The NFC reader. |
| `tag uid_len=<bytes> kind=ISO14443-3A sent=1` | A tag was read (the UID itself is never logged). |
| `tag drop reason=not-linked uid_len=<bytes>` | A tag was dropped. |
| `tagged ok=<0\|1> note=<note>` | The result of a tag's action. |
| `ask badge accepted id=<id>`, `ask badge wrong id=<id>` | A badge question. |
| `ir rx start`, `ir rx stop`, `ir rx fail reason=busy\|heap` | The infrared receiver. |
| `irkey proto=<name> addr=<hex> cmd=<hex> sent=1` | A remote key was received. |
| `irkey drop reason=not-linked\|echo\|bad-proto` | A remote key was dropped. |
| `irdone ok=<0\|1> note=<note>` | The result of a key's action. |
| `ir send proto=<name> n=<times>` | A transmitted signal. |
| `ir drop reason=no-proto\|bad-proto\|bad-addr\|bad-cmd\|bad-n\|unknown-proto\|range\|busy\|superseded\|heap` | A signal that was not sent. |

Over USB the same lines also go to the Flipper's own log (tag `AgentBridge`, info level). The app writes the file only from its main thread, right after each event; while the file cannot be opened (no card, or the computer is reading it) lines wait in a 16-line queue, and once that is full they go to the USB log only. A `log: N lines dropped, queue full` line marks lines lost because the queue was full.
