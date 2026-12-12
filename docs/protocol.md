# Protocol

Reference for people writing their own client or adapter. For running the project see [running.md](running.md); for the hook mappings see [hooks.md](hooks.md) and [cursor.md](cursor.md).

Three layers: the daemon socket on the computer, the stock Flipper RPC over Bluetooth, and the text messages the Flipper app understands. The code is the reference: `bridge/device.py`, `bridge/daemon.py`, `bridge/rpc.py`, and on the device `fap/bridge_msg.c` (parser, session table, question) plus `fap/agent_bridge.c` (screens, RPC callback).

## 1. Computer to Flipper app: messages

Plain UTF-8 text, one `key=value` per line, `\n` terminated. Unknown keys are ignored. Order does not matter.

Keep a message under 512 bytes where you can: that is about BLE time per message, not a hard limit (Storage writes send bigger messages). A `show` with every key at its limit is about 1,100 bytes, so the daemon leaves out a `subdone` the app already has (see the tab keys below).

The agent's answer at the end of a turn travels as the `body` of a `state=done` message (at most 600 characters, line breaks as the two characters `\n`); there is no separate key for it.

Every message belongs to a session, identified by `sid` (at most 40 chars). `sid` is opaque: the hooks send one per agent session (`claude:<8 chars of session_id>`, `cursor:<8 chars of conversation_id>`), and the daemon never parses it. The row shows `agent:project` from the first message of that `sid`: the daemon keeps the first agent and the first non-empty project it saw for a `sid` and sends those on every later message, so a session that changes directory keeps its name.

A request without `sid` (the MCP tools) goes to the newest remembered row with the same agent and project, else to `agent[:12]:project[:24]`; if the app receives a message without `sid` it builds `agent:project` itself.

### Host → app

| Key | Value | Limit on the device |
|---|---|---|
| `op` | `show` (default when missing) or `remove` | |
| `sid` | Session id | 40 chars |
| `agent` | Agent name, picks the 10 px mark by prefix (`claude` = the Claude starburst, `cursor` = cube, `codex` or `openai` = the Codex `>_`, `gemini` = sparkle, `copilot` = helmet, `windsurf` = wave, `pi` = the pi mark, anything else = robot; `pi` counts only as a whole word, so `pi` and `pi-agent` match and `pilot` does not) | 12 chars. Kept from the last message if omitted. |
| `project` | Project name, shown in bold on the home row (the agent name when empty) | 24 chars. Kept from the last message if omitted. |
| `state` | `idle`, `running`, `ask`, `done`, `failed` | Missing: `ask` if `opts` is present, else `running`. |
| `title` | Bold title: up to two lines on the Feed tab (one line rolls sideways when wider than the screen), one cut line on the question screen | 60 chars. Replaced on every message. |
| `body` | Wrapped text: up to four lines on the Feed tab (three under a two-line title), up to two on the question screen | 600 chars. Replaced on every message. A literal backslash-n (two characters) forces a line break. The daemon builds it as the activity feed while an agent works (lines `> <tool call>`, oldest first and the newest last; section 3, `notify`) and as the answer in a `state=done` message. |
| `opts` | Options separated by `\|` | 1 to 4 options, 24 chars each. `ask` with no `opts` shows a single `OK`. An empty option (`a\|\|b`) is not shown; the reply's `index` is still the option's place in the list as sent. |
| `id` | Request id echoed back in the reply | 24 chars |
| `quiet` | `1` = update the row only: no screen change. It signals only if `ev` names an event whose level allows it (see [What buzzes when](#what-buzzes-when)); without `ev` a quiet message signals nothing. `0` or absent = normal. | Ignored when the message is a question. |
| `ev` | Names the event for the notification policy: `tool`, `task`, `subagent`, `subagent_done` or `session` (see [What buzzes when](#what-buzzes-when)). | Optional. A message without it is classified by its `state` (and `quiet`) as before; an unknown value is ignored. Transient: the app does not remember it and a replay does not carry it. |
| `night` | `1` = night mode is on: the app plays no sound (light and buzz unchanged). `0` = off. | Optional and sticky: the app keeps the last value, so the daemon sends it only when it changes. A fresh app start is `0`. |
| `meta` | Short stats line, at most 32 printable ASCII characters, no `|` or newline, the context token count, e.g. `719k` (the input tokens of the last assistant message: input + cache read + cache creation). | Optional. The app keeps the last `meta` it saw for the session and shows it on the Stats tab, under the context bar, model and turns; a message without the key leaves the previous value in place; `meta=` (empty) clears it. The daemon replaces `|` and non-printable characters with spaces, collapses whitespace and cuts to 32 before sending; the app cuts and sanitises again, never a crash. |
| `ctx_pct` | Share of the session's context window in use, integer 0..100 (Stats tab bar) | Optional, sticky per session. The daemon clamps out-of-range numbers and drops anything that is not a number. The app takes plain digits only (no sign, space or decimal point); anything else, or a number above 100, is dropped and the previous value stays. |
| `model` | Short model name, e.g. `opus 4.1` (Stats tab) | Optional, sticky. At most 12 printable ASCII characters, no `\|`. The app cuts to 12 and turns any other byte into `?`; an empty `model=` is dropped, so the previous name stays. |
| `turns` | Prompts so far in the session, integer 0..9999 (Stats tab) | Optional, sticky. Clamped like `ctx_pct`. The app checks it like `ctx_pct`: digits only, at most 9999. |
| `plan5h` | Share of the plan's 5-hour usage window used, integer 0..100 (Stats tab, `Plan 5h` bar) | Optional, sticky per session. Digits only, above 100 is dropped. Comes from Claude Code's status line (`flipper-bridge statusline`), only for Pro, Max and Ultra subscribers. |
| `plan7d` | Share of the plan's 7-day usage window used, integer 0..100 (Stats tab, `Plan week` bar) | Same as `plan5h`. |
| `reset5h` | Time until the 5-hour plan window resets, as text, e.g. `2h13m` (Stats tab, `5h resets in` row) | Optional, sticky per session. Printable ASCII, up to 8 characters. Computed by `flipper-bridge statusline` from `rate_limits.five_hour.resets_at` when the status line runs; absent once the window has reset or when the status line carries no limits. |
| `reset7d` | Time until the 7-day plan window resets, e.g. `3d4h` (Stats tab, `Week resets in` row) | Same as `reset5h`, from `rate_limits.seven_day.resets_at`. |
| `cost` | The session's cost as text, e.g. `$1.23` (Stats tab, `Cost` row) | Optional, sticky. At most 12 printable ASCII characters. The app cuts to 12 and turns any other byte into `?`; an empty `cost=` is dropped, so the previous value stays. |
| `tok` | The turn's output tokens as text, e.g. `5.7k` (Feed tab, right-aligned on the title line after a down-arrow glyph, e.g. `↓5.7k`; nothing is drawn when unknown) | Optional, sticky per session. At most 8 printable ASCII characters, no `\|`. The app cuts to 8 and turns any other byte into `?`; an empty `tok=` is dropped. Comes from the Claude Code transcript (the assistant entries since the last prompt), and is sent only when the whole turn lies inside the 1 MB transcript tail the hook reads: there is no partial value, so a very long turn shows no count until the next turn; Cursor has no transcript, so it sends none. |
| `cwd` | The agent's working directory as text (Info tab, `Folder` row) | Optional, sticky per session. Up to 96 printable ASCII characters; the app cuts to 96 and turns any other byte into `?`; an empty `cwd=` is dropped. The 96-character limit is for the screen only: for the Files and Diff tabs the daemon keeps the full path as the hook sent it, and a path that is not absolute gives empty pages. Logged in the tab-key suffix as ` cwd=<length>`. Claude Code hooks send the payload's own `cwd` on `SessionStart` and `UserPromptSubmit`; the Cursor adapter sends the first `workspace_roots` entry (else `CURSOR_PROJECT_DIR`, else the hook's directory) on `beforeSubmitPrompt`. |
| `subs` | Names of running subagents separated by `\|`, at most 4, each at most 16 printable ASCII characters (Subs tab) | Optional, sticky. `subs=` (empty) clears the list; the daemon sends it explicitly, even though it leaves out other empty values. The app reads the first 4 names, cuts each to 16, trims spaces, skips empty names and turns any other byte into `?`. |
| `subn` | How many subagents run, integer 0..99, can exceed the 4 names in `subs` | Optional, sticky. Never below the number of names the daemon puts in `subs`. The app takes digits only, at most 99; the Subs tab counts the larger of `subn` and the number of names. |
| `subdone` | The last finished subagents, newest first, separated by `\|`: at most 3 entries `<type>: <final text>`, each at most 120 characters counted after escaping (Subs tab, "Finished" section) | Optional, sticky. Only the daemon sends it (from `SubagentStop`); a `notify` client cannot. A line break inside an entry is the two characters `\n` (as in `body`); pipes inside an entry become spaces. Sent only when it differs from what the app has, and `subdone=` (empty) is sent explicitly to clear the list. The app keeps the first 3 entries, cuts each to 120 bytes, turns any other byte into `?` and each `\n` into a line break. |

The tab keys (`ctx_pct` to `cost`, `tok`, `cwd` and `subdone`) are all optional (missing = not shown) and sanitised on both sides. The daemon drops a malformed value instead of sending it, so the session keeps its previous one. The app does the same with a value it cannot use, and its log marks that key `?` (running.md, "Pull the device log").

Longer values are cut on the device. The daemon cuts them first to the same limits.

`op=show` creates the session if it is new (evicting the least recently updated one when all 8 slots are full, never the one with an open question) and updates it otherwise. Unless `quiet=1`, the app jumps to that session's detail screen (or question screen) and signals the message by its kind, as in [What buzzes when](#what-buzzes-when). With `quiet=1` only the home-list row changes; whatever screen was showing stays.

While the device's Settings screen is open, only a question takes over the screen; other messages update their rows and still signal. Hooks use quiet for streamed activity (`PreToolUse`, `UserPromptSubmit`, `SessionStart`), each with its `ev`; the daemon uses it for replay (no `ev`, so no signal).

On the home list each row shows the state badge, the agent's 10 px mark, the project name in bold (the agent name when there is no project), and on the right the state word (`Idle`, `Working`, `Needs you`, `Done`, `Failed`), except that a `running` session with a title shows the title instead. So a running session's title is what you see at a glance; keep it short (a tool's name such as "Bash" or "Edit", or "New task").

The selected row's name rolls sideways when it does not fit: a hold of 2 seconds, one character per 0.5 seconds, a hold at the end, repeat. The device's List order setting sorts the rows: *Newest first* (default; an update moves the session to the top and the selection follows the session) or *Active first* (ask, running, idle, failed, done; newest first within a state). A session in state `ask` is drawn in bold and the header shows a bell while any question is pending.

A session's detail screen has no header. A labelled tab bar across the top (`Feed | Stats | Subs | Queue | Files | Diff | Info`, open tab filled, a short underline under tabs with content) with the state badge at its right end is the only chrome; the tab's body runs from 2 px off the left edge down to the bottom of the screen, with a 1 px scrollbar in the rightmost column when it does not fit.

- **Feed**: the session title in bold (rolling sideways when wider than the screen), then the body.
  - While an agent works the title is the tool's name exactly as the agent sent it (the bridge renames nothing) and the body is a terminal-style feed: the last 4 tool calls, oldest first and the newest last, each `> <detail>`.
  - On the title line, right-aligned in the small font after a down-arrow glyph, are the turn's output tokens (`tok`, e.g. `↓5.7k`; a turn longer than the 1 MB transcript tail the hook reads shows no count until the next turn).
  - The window stays pinned to the newest line while the session works; Up/Down scroll, and scrolling back to the bottom pins it again.
  - When the turn ends the body is the answer, shown from the top.
- **Stats**: one stat per line, a bar for every percentage, each row only when known: `Context` (bar and `ctx_pct`), `Plan 5h` (bar, `plan5h`), `5h resets in` (`reset5h`), `Plan week` (bar, `plan7d`), `Week resets in` (`reset7d`), `Cost`, `Model`, `Turns`, `Context tokens` (the `meta` value, the context size) and `Turn output` (`tok`, the current turn's output tokens); "No stats yet" when nothing is known.
- **Subs** (its tab label reads `Subs(N)` while N run, `Subs` otherwise): "N running" where N is the larger of `subn` and the number of names, the `subs` names as a bulleted list and `+N more` when `subn` is larger (`none`, or `none running` when some have finished), then a "Finished" heading with the `subdone` entries, newest first.
- **Files** and **Diff** have no button: arriving on the tab sends the root request below and the page shows when the computer answers. `Files` shows the folder listing, with the path and a folder icon on the first line below the root; `Diff` shows the changed files under `Staged` and `Changes` headings; both show a note instead when no folder was sent.
- **Info**: one selectable row first (OK acts), `Keep screen on` (off/on), then `Agent` (the `agent` name), `Session` (the row key, e.g. `claude:1a2b3c4d`), `Model` when known, then a folder glyph with `Folder` and the `cwd` value broken over up to four lines (`Folder unknown` when no hook sent it).
- **Queue**: the canned messages from `messages.txt` on the SD card (up to 8 of 60 printable ASCII characters, one per line, the selected one inverted).
  - OK opens the confirmation "Queue for <project>?" with the message in full.
  - Queue (OK) sends it as below, returns to Feed and shows a notice ("Queued", or "Not queued" when there is no computer link; any key or 4 s closes it). Cancel (Back) does not send it.

The tab bar always shows the open tab: it is a window of as many tabs as fit, with a 2 px mark at its left or right edge when tabs are hidden that way. Left/Right switch tabs, Up/Down scroll the tab or select a message, Back goes home, OK opens the session's pending question. Back on the home list closes the app; holding Back closes it from any screen.

On the Feed tab the body gets up to 4 lines (3 under a two-line title); Stats, Subs and Info get 5; the question screen gets up to 2 (1 with four options). A longer body wraps to at most 48 lines, with the scrollbar, and is read with Up/Down. Only the question screen rolls its body by itself (one line per second with a 2-second pause at each end; Left/Right scroll it by hand and stop the roll); Feed, Stats, Subs and Info do not roll.

While a session works, Feed stays pinned to the newest line of its feed; a message that opens the detail screen, and the Done answer, show Feed from the top. Stats scrolls with Up/Down when it is longer than the screen.

The question screen's first row is the agent's mark, the question as a bold title and the bell badge; then up to two body lines, the options as full-width rounded rows with the cursor filled, and at the bottom, when the options leave room, the text `Back: skip` on the left and the stock button hint `Pick` (OK) in the middle.

`op=remove` deletes the session with that `sid`. If it had an open question, the question is dropped without a reply.

Example question:

```
op=show
sid=claude:my-app
agent=claude
project=my-app
state=ask
title=Deploy to prod?
body=main is green
opts=Ship it|Hold|Rollback
id=req_20e55c
```

Example removal:

```
op=remove
sid=claude:my-app
```

### App → host

Sent when the user presses OK on an option or Back on a question.

```
id=req_20e55c
sid=claude:my-app
index=2
label=Rollback
```

`index` is 0-based. `-1` means dismissed with Back; `label` is then empty. After replying the app sets the session to `running` with title "Answered" (body = label) or "Dismissed" (body "Back pressed"), shows that detail screen for about 6 seconds (longer if the body is still rolling through), then returns home.

#### Send (a canned message)

Sent when the owner confirms a message on a session's Queue tab (the op keeps the name `send`). It is not an answer to a question; it has no `id`.

```
op=send
sid=claude:my-app
text=Run the tests and fix what fails
```

`sid` is the row the Queue tab belongs to, `text` one line of at most 60 printable ASCII characters. The daemon puts the text in that session's outbox and shows `< <text>` on the session's Feed; a `sid` it does not know is ignored with a log line. The agent receives the text from the hook of its next `Stop` (hooks.md, "Messages from the Queue tab"; cursor.md); the pi extension polls the outbox instead (pi.md).

The Feed shows `< <text> (queued)` for a working agent, `< <text> (queued for its next turn)` for an idle one, or `< <text> (sending)` for a pi session, until it is taken, then `> <text>`.

#### Pause (Settings > General > Disconnect)

Sent when the owner confirms **Disconnect**, the last row of Settings > General. The confirm screen is titled "Disconnect?", reads "Link stays off." and "Reconnect: flipper-bridge connect", and has Cancel and OK; OK sends the line, which has no other key (no `sid`, no `id`).

```
op=pause
```

The app sends it, then closes itself. Without a computer link nothing is sent, the app stays open and the Settings help line reads "Not connected".

The daemon answers nothing on the wire. It writes the marker file `paused` in its folder, closes the link and keeps the remembered rows; the app has closed itself, so the daemon does not send it an exit. The link stays off, also across a daemon restart and a restart of the computer, until `flipper-bridge connect` (the socket op `resume`, section 3) or `flipper-bridge setup`.

The daemon log reads `the app asked to disconnect`, then a line that starts `paused from the Flipper`.

#### Browse (the Files and Diff tabs)

Sent when the owner arrives on a session's Files tab (the root, no button), enters a folder or opens a file, or goes back up, and by the Diff tab (below). Read-only. `path` is relative to the session's working directory (the `cwd` its hooks sent); empty is the root.

```
op=ls
sid=claude:my-app
path=src
```

```
op=cat
sid=claude:my-app
path=src/main.py
```

The daemon answers with a host-to-app message that touches no session:

```
op=list
sid=claude:my-app
path=src
items=api/|utils/|main.py|.env
more=0
```

```
op=file
sid=claude:my-app
path=src/main.py
text=first line\nsecond line
```

`items` is `|`-separated names, at most 16 per page, each at most 24 characters, a folder ending with `/`: folders first, then files, hidden entries (`.git`, `.venv`, ...) last; `more=1` when the folder has more than 16, and the device then ends the list with the row `... more not shown`. `text` is the head of the file: the daemon reads the first 4096 bytes and the device keeps 600 characters, line breaks sent as the two characters `\n`.

Paths stay inside the session folder (the daemon resolves them with `realpath`): anything that leaves it, a missing folder or an unreadable file gives an empty page. The device shows `Loading...` while it waits and `No answer from the computer (OK: retry)` after 8 seconds. Device log: `browse ls path=... sent=1`, `browse cat path=... sent=1`, `browse diff path=... sent=1`, `browse diff path=... staged sent=1`.

The Diff tab uses the same two answers and is requested on arrival, like the Files tab. `op=diff` with an empty `path` asks for the list of changed files; `op=diff` with a `path` asks for one file's diff, on the staged side with `part=staged` and on the work-tree side without a `part`:

```
op=diff
sid=claude:my-app
path=
```

```
op=diff
sid=claude:my-app
path=src/main.py
part=staged
```

The daemon runs git in the session folder (8 second timeout) and answers with `op=list` or `op=file`. In the list, `items` starts each group with a heading, `#Staged` then the staged files and `#Changes` then the work-tree files, every file as a status letter, a space and the name (`M` modified, `A` added, `D` deleted, `R` renamed, `?` untracked, `U` unmerged: a merge conflict, listed once under `#Changes`; the letters `git status` prints). The names are relative to the session folder, and only changes inside it are listed, `|` separated like any listing; the device shows a heading in bold and the cursor skips it.

In `op=file`, `text` is that file's diff for the device: `git diff --cached` for `part=staged`, else `git diff`, with the file header lines (`diff`, `index`, `---`, `+++`, ...) dropped, each hunk header reduced to `@@ <line>` (the line in the new file) and the indentation after the `+`, `-` or space marker removed; an untracked file gives `(new file)` and its head.

The device draws it line by line, cut to the width: `+` lines inverted, `-` lines plain, context lines plain, a hunk mark with a rule above it. Special texts: `(not a repository)`, `(clean: nothing changed)` (as the single item), `(no diff)` (a file with nothing on that side), `(no version control tool)` (git is not installed or took longer than 8 seconds) and `(changes unavailable)` (git gave an answer the daemon could not read). Read-only: nothing is staged, committed or changed.

The app holds one open question at a time. A second `ask` for any session replaces it on screen; the first session's badge stays `ask` until its next message, and on the daemon side the first question waits until its timeout.

#### Launch (the Launch screen)

Sent when the owner opens the Launch screen, and when they pick a template on it. Neither has a `sid`. The device sends a template's name and nothing else: the prompt, the folder and the command come from `launch.json` on the computer ([launch.md](launch.md)).

```
op=launches
```

The daemon answers with a host-to-app message that touches no session:

```
op=launchlist
items=Morning review|Run tests|Nightly audit
next=09:00|-|Mon 02:30
run=0|1|0
desc=Risks in yesterday's commits||Check the dependencies
```

`items` is at most 8 names (the first 8 templates of `launch.json`), each at most 24 printable ASCII characters without `|`. `next`, `run` and `desc` have the same count and order:

- `next` is when the schedule starts the template next, as text of at most 10 characters: `in 5m` inside the hour, `09:00` inside 24 hours, `Mon 09:00` inside a week, else `16 Nov`; `-` when the template has no schedule or cannot start (disabled, or launching is off).
- `run` is `1` while a run of the template is alive, else `0`.
- `desc` is each template's `description`, at most 40 printable ASCII characters without `|`, empty for a template without one. The app shows it on the `Start <name>?` screen.

An app that gets no `desc` key shows its fixed sentence there. With no templates all four keys are sent empty (`items=`). With every value at its limit the message is 666 bytes.

```
op=launch
name=Morning review
```

The daemon starts the template and answers:

```
op=launched
name=Morning review
ok=1
note=Started
```

`ok` is `1` when the run started, else `0`. `note` is at most 40 printable ASCII characters: `Started`, `Opened in Terminal`, `Already running`, `Too many runs`, `Unknown template`, `Disabled`, `Launching is off`, `Folder missing`, `<program> not found`, `Terminal mode needs macOS`, `Start failed: ...`.

A name the daemon does not know (or no name) answers `ok=0`, `note=Unknown template`. Every request is a line in the daemon log.

#### Infrared

Host to app, only for a signal the owner mapped in `ir.json` ([hardware.md](hardware.md)):

```
op=ir
proto=NEC
addr=00
cmd=46
n=1
```

`proto` is the protocol name exactly as the Flipper's `.ir` file has it (1 to 16 characters of letters, digits, `_`, `-`). `addr` and `cmd` are one hex number each, upper case, whole bytes, no `0x` and no spaces: the file's little-endian byte list `04 EF 00 00` is sent as `EF04`. `n` is how often the signal is sent, 1 to 3.

The app skips a signal it cannot send (unknown protocol, bad hex, infrared busy) with one line in its log; there is no answer. The message touches no session.

App to host, when `IR remote` is on and the app decoded a key:

```
op=irkey
proto=NEC
addr=4
cmd=8
```

`addr` and `cmd` are hex; the daemon compares them as numbers and the protocol name without case. A held key arrives at most once per 1.5 seconds (the daemon also drops a repeat inside that time). A key that is not in `ir.json` is ignored without an answer. For a known key the daemon runs the action and answers:

```
op=irdone
ok=1
note=Approved
```

`ok` is `1` or `0`. `note` is at most 40 printable ASCII characters: `Approved`, `Dismissed`, `Picked <label>`, `Started <template>`, `Learned <name>`, `Nothing to approve`, `No open question`, `No option N to pick`, `Not stored`, or the launcher's reason. When a key answers a question, the daemon also sends the row's quiet `op=show` (`title=Answered` or `Dismissed`), which takes the question off the screen.

#### NFC

App to host, when `NFC` is on and a tag was read:

```
op=tag
uid=04A1B2C3D4E5F6
kind=ISO14443-3A
```

`uid` is 8 to 20 hex characters (whole bytes). The daemon compares it without case, and never writes it to its log. `kind` is a short type name. The daemon answers every tap:

```
op=tagged
ok=1
note=Started Morning review
```

`note` is at most 40 printable ASCII characters: `Started <template>`, `Approved`, `Learned <name>`, `<tag name>` or `Tag read` (an agent waited for the tap), `Unknown tag`, `Wrong badge`, `Nothing to approve`, `Unreadable tag`, `Not stored`, or the launcher's reason (`Already running`, `Launching is off`, `Unknown template`, ...).

A badge question is an `op=show` question with one more key and one option:

```
op=show
sid=claude:1a2b3c4d
state=ask
title=Allow Bash?
body=git push --force origin main
opts=Tap badge
id=req_20e55c
badge=1
```

Only the tap of a tag registered as `badge` answers it: the daemon then sends `op=tagged` with `ok=1` and `note=Approved`, and the row's quiet `op=show` (`title=Answered`). While a badge question is on screen every other tap is answered with `ok=0` (also a tap that a learn took), so `ok=1` always means the question is approved. Back answers as for any question (`index=-1`).

An app that does not know `badge` shows a normal question; the daemon does not accept a button answer (`index` 0 or more) to a badge question: the asker gets `index -1, timed_out true`, as for an unanswered question, and the computer's own prompt asks.

### Replay

The daemon keeps the last known state of every session (up to 8). Whenever it (re)starts the app, before sending the new message it sends `op=show` with `quiet=1` for every remembered session so the home list is rebuilt without a burst of buzzes or screen changes. This covers the app closing after an idle disconnect, a reboot of the Flipper, and the first message after `flipper-bridge install`.

### What buzzes when

The app signals each message once, by the event the message was when it arrived. All signals go through one function (`fire_notification` in `fap/agent_bridge.c`). The events table and the level filter are in `fap/bridge_settings.c`, and `fap/tests/test_bridge_settings.c` tests every event under every level and combination of masters.

Blinks are 100 ms (a long blink is 500 ms; a double blink is two short ones). A single buzz is 100 ms, a double buzz is 100 ms twice with a 100 ms pause, and a long buzz is 300 ms. The effects play one after another: backlight, LED, vibration, sound.

The colours have one meaning each: magenta = a question for you, green = done, red = failed or lost, yellow = needs you, blue = the agent reports, cyan = activity, white = lifecycle (task, session).

| Event (Settings row) | What the app received | LED | Vibration | Sound | Wake | Default level |
|---|---|---|---|---|---|---|
| Question | a message that opens a question (`state=ask` or `opts`) | magenta, double blink | double | chime (E5 G5 C6) | on | all |
| Done | `state=done`, not quiet | green, short blink | single | success (C5 E5 G5 C6) | no | all |
| Failed | `state=failed`, not quiet | red, long blink (500 ms) | long | error (C5 C5, low) | no | all |
| Needs you | `state=idle`, not quiet: "Needs you", "Waiting for you" | yellow, double blink | single | warn (A4, 250 ms) | no | all |
| Update | `state=running`, not quiet: an agent's own `flipper_notify`, `flipper-bridge notify` without `--state` | blue, short blink | single | tick (C7, 25 ms) | no | off |
| Tool call | `ev=tool` (the `PreToolUse` hook) | cyan, short blink | single | tick | no | off |
| New task | `ev=task` (the `UserPromptSubmit` hook) | white, short blink | single | note (one short G5) | no | off |
| Subagent start | `ev=subagent` | blue, double blink | single | blip-up (E6 A6) | no | all |
| Subagent done | `ev=subagent_done` | cyan, double blink | single | blip-down (A6 E6) | no | off |
| Session open | `ev=session` (the `SessionStart` hook) | white, double blink | single | chirp (C6 E6 G6, rising) | no | off |
| Link lost | the computer link drops (the Disconnected screen) | red, double blink | long | warn | no | light |
| Quiet | any other `quiet=1` message: the replay, a stats refresh | none | none | none | no | not configurable |
| Nothing | `op=remove`, a data exchange without bytes | none | none | none | no | not configurable |

The table is the most each event can do. Each event has a level on the device's Settings screen, and the level cuts the event down:

| Level | What the event does |
|---|---|
| off | nothing |
| light | the LED blink only |
| buzz | the vibration only |
| light+buzz | the LED blink and the vibration |
| all | everything in the table: LED, vibration, sound and, for a question, the backlight |

Four master toggles apply on top: Sound, Vibration, LED and Wake screen. A master that is off removes that effect from every event, whatever the level. A toggle or a level can only remove an effect, never add one.

Tool calls signal at most once a second (`QUIET_BLINK_GAP_MS`), so a burst of tool calls is one blink. When a message has a known `ev`, that event wins over its `state` and `quiet`. The Flipper's own notification settings (volume, vibration, LED brightness, silent mode) apply on top of all this.

**Question reminder.** While a question waits, the app keeps nudging, driven by four settings (running.md, "Settings"): `remind_light` (off, 1m, 2m, 5m, always; default 5m) keeps the LED blinking in the `remind_led` colour (default yellow; `none` reads as yellow) with the blink running in the LED hardware, so it costs no CPU and no Bluetooth traffic; and every `remind_every` seconds (off, 1m, 2m, 5m; default 2m), at most `remind_max` times (1, 2, 3, 5; default 3), the device buzzes again with the question's vibration pattern, with no sound and no backlight. The blink stops when the question is answered or dismissed, when the link drops, when the session is removed and when the app exits; the LED master toggle off disables it. The device log has `remind blink start led=yellow`, `remind blink stop` and `remind buzz n=1 of 3`.

The settings live on the device (running.md, "Settings") and no message key changes them. Besides the per-event levels, the General group has two rows for what a message does on screen:

- `open_on` (`always`, `home` or `never`; default `home`): whether a loud message (done, failed, needs you, update) opens its session's screen by itself. `home` does so only while the home list is on screen, `always` for every loud message, `never` only updates the row; a question always takes the screen.
- `banner` (`off`, `buzz` or `all`; default `buzz`): whenever an event lights, buzzes or sounds (per the Alerts levels), an inverted band appears across the top of whatever screen is showing for 3 seconds. It shows the session's agent mark, the event's name in bold (Question, Done, Failed, Needs you, Update, Tool call, New task, Subagent start, Subagent done, Session open or Link lost), the session's project, and "OK>" at the right.

On the banner, OK jumps to that session (its question screen if it has one, else its Feed tab); Back closes the banner; any other key closes it and acts as usual. There is no banner for the session that is already on screen.

`buzz` shows the banner for events that vibrate or sound, `all` also for LED-only events (tool calls, every second while an agent works), `off` never. The device log records `banner open slot=N`.

The computer can read and rewrite the settings file with the `device_settings` op (section 3, `flipper-bridge settings`). `flipper_alert` / the daemon's `alert` op is different: it is the firmware's own `System.PlayAudiovisualAlert`, so it bypasses the app and its settings.

## 2. Transport: stock Flipper RPC over Bluetooth LE

No custom firmware. The computer uses the Flipper's BLE serial service and the protobuf RPC schema from [flipperzero-protobuf](https://github.com/flipperdevices/flipperzero-protobuf). Generated modules are in `bridge/proto/`.

| Step | RPC message | Notes |
|---|---|---|
| Start the app | `App.StartRequest{name="/ext/apps/Tools/agent_bridge.fap", args="RPC"}` | The firmware replaces `"RPC"` with `"RPC <hex>"`, the address of the session's RPC app context. The app parses it, registers its callback and sends `started`. |
| App is up | `App.AppStateResponse{state=APP_STARTED}` | Unsolicited, from `rpc_system_app_send_started`. The daemon waits up to 3 s for it. |
| Push a message | `App.DataExchangeRequest{data=<bytes>}` | The app copies and parses the bytes under its mutex, then `rpc_system_app_confirm(true)`, which the host sees as `CommandStatus OK`. |
| Reply from the app | `App.DataExchangeRequest{data=<bytes>}` | Unsolicited, from `rpc_system_app_exchange_data`. |
| App closed | `App.AppStateResponse{state=APP_CLOSED}` | Sent when the app exits while the session is alive. The daemon fails any open question with "app closed on the Flipper". |
| Session close | (BLE disconnect) | The firmware delivers `SessionClose`. The app clears its RPC callback at once (the firmware waits for that), drops any open question, keeps the session rows, and shows a full-screen "Disconnected" notice ("Computer link lost. Waiting N s, then closing. Back = close now.", with a shrinking bar); Back exits at once, otherwise it exits when the Link lost delay ends (10 s, 30 s by default, or 2 min). With Link lost = stay open the notice reads "Computer link lost. Waiting for it to come back. Back = close." and the app stays until Back. Rows are kept so the replay after a reconnect does not flicker. |

Error statuses the bridge handles:

| `CommandStatus` | Meaning here |
|---|---|
| 17 `ERROR_APP_SYSTEM_LOCKED`, 2 `ERROR_BUSY` | Another app is open (possibly a previous bridge instance still closing). The daemon retries `App.Start` once per second, 10 times. After 4 tries it sends one long Back to close the open app. |
| 15 `ERROR_INVALID_PARAMETERS` on `App.Start` | The `.fap` is not on the SD card. |
| 21 `ERROR_APP_NOT_RUNNING` on `DataExchange` | The open app has no RPC callback for this session. The daemon marks the app as not running and restarts it once. |

Wire details: each `PB.Main` is varint-length-prefixed; writes are chunked to the negotiated MTU minus 3 (capped at 200 bytes); multi-part responses are reassembled on `has_next`. Requests are matched by `command_id`; messages with an unknown id are events.

Storage writes send 512-byte parts under one `command_id`. A corrupt frame drops the receive buffer and fails every pending request.

Button injection (`press`) and screen capture (`screen`) use the stock GUI RPC (`Gui.SendInputEvent`, `Gui.StartScreenStream`), the same as the mobile app's remote.

## 3. Daemon socket

The daemon listens on a Unix socket at `~/.config/flipper-agent-bridge/bridge.sock` (directory override: `FZ_HOME`), mode 0600, in a folder the daemon keeps at mode 0700 (`config.json`, `sessions.json` and `daemon.log` are 0600). One JSON object per line in, one per line out; a line may be up to 4 MiB.

A client may send several requests on one connection. `bridge/client.py` starts the daemon if the socket is missing.

Request:

```json
{"op": "ask", "title": "Deploy to prod?", "options": ["Ship it", "Hold"], "body": "", "agent": "claude", "project": "my-app", "timeout": 120}
```

Response:

```json
{"ok": true, "result": {"id": "req_20e55c", "index": 0, "label": "Ship it", "elapsed_ms": 3018, "timed_out": false}}
```

or

```json
{"ok": false, "error": "RuntimeError: another app is open on the Flipper; press Back to the desktop"}
```

| `op` | Parameters | Result |
|---|---|---|
| `status` | none | `{connected, flipper, address, app_running, open_questions, sessions, link, up_for_s, down_for_s, down_since, last_connected, attempts, next_try_in_s, last_error, hint, mcp_url, pid, settings, inputs}`. The link fields: `link` is `up`, `idle` (closed on purpose after `idle_disconnect_s` or not needed yet; the next message connects), `down` (dropped or not found), or `paused` (the link is off on purpose: `flipper-bridge disconnect` or the app's Disconnect row; `attempts` is 0, `next_try_in_s` and `last_error` are `null`, and `hint` reads "the link is off: run flipper-bridge connect"). `up_for_s` and `down_for_s` are seconds, `down_since` and `last_connected` are local times as in `daemon.log`, `attempts` counts failed connect attempts since the link was last up, `next_try_in_s` is the wait before the next scan, `last_error` says why the link is down, and `hint` lists what to check on the Flipper when no Flipper advertises. A field that does not apply is `null`. `inputs` counts what is mapped for the Flipper's hardware, `{tags, badges, badge_rules, ir_events, ir_keys}` ([hardware.md](hardware.md)); never a UID. `settings` holds the effective host settings (`idle_disconnect_s`, `session_ttl_s`, `permission_wait_s`, `night_mode`, `night_start_h`, `night_end_h`; [running.md](running.md#host-settings)). Does not connect. (`flipper-bridge daemon status` adds `managed_by`: `login service` or `started on demand`; that key is computed by the CLI, not sent by the daemon.) |
| `ping` | none | `{ms}`. Connects if needed. |
| `alert` | none | `{alerted: true}` |
| `notify` | `title`, `body`, `state`, `agent`, `project`, `sid` (optional), `quiet` (optional bool), `ev` (optional: `tool`, `task`, `subagent`, `subagent_done`, `session`; passed to the device as `ev=`), `fire` (optional bool), `activity` (optional bool: this message describes a tool call, see below), `meta` (optional stats line, 32 ASCII chars, sticky per session; omitted or malformed = keep the previous one), the tab keys `ctx_pct`, `model`, `turns`, `subs` (list of names or `\|`-separated string), `subn`, `plan5h`, `plan7d`, `reset5h`, `reset7d`, `cost`, `tok`, `cwd` (all optional, raw: the daemon sanitises them, section 1), `subagents_idle` (optional bool, from the `Stop` hook: no subagent in flight, so the session's subagent list is cleared) | `{shown: true, sid}`. With `fire: true` the daemon answers `{queued: true}` at once and pushes in the background; failures go to the log only. While the link is paused: `{shown: false, sid, paused: true}`; the row is remembered and shown after `resume`. |
| `ask` | `title`, `options`, `body`, `agent`, `project`, `timeout` (seconds), `sid` (optional) | `{id, index, label, elapsed_ms, timed_out}`. A permission question (options exactly `Allow` and `Deny`) that matches a badge rule of `tags.json` is asked as a badge question ([hardware.md](hardware.md)): only a badge tap answers it, with `index 0`; a button answer gives `index -1, timed_out true, badge_needed true`. While the link is paused the question is not shown and the answer comes at once: `{id, index: -1, label: null, timed_out: true, paused: true}` (the asker's own prompt asks). |
| `remove` | `agent`, `project`, `sid` (optional) | `{removed: sid}`. Forgets the session and sends `op=remove`; succeeds even if the Flipper is unreachable. |
| `subagent` | `event` (`start` or `stop`; sent to the device as `ev=subagent` / `ev=subagent_done`), `agent_id`, `name`, `sid`, `agent`, `project`, `result` (optional, `stop` only: the subagent's final text), `fire` (optional bool) | `{shown, sid, subn}` after a quiet row update with the session's new `subs` / `subn` (and `subdone` when the finished list changed) (state, title and body unchanged); `{queued: true, subn}` with `fire`; `{ignored: true}` when the list did not change (a repeated start, a stop for an agent never seen) or `agent_id` / `event` is missing. A session in state `ask` is updated in the daemon only (`{shown: false, deferred: true}`). |
| `stats` | `sid`, any of the tab keys `notify` takes (`plan5h`, `plan7d`, `reset5h`, `reset7d`, `cost`, `ctx_pct`, `model`, `turns`, `tok`, `cwd`, `subs`, `subn`), `fire` (optional bool) | `{shown, sid}`, plus `ignored`, `unchanged` or `deferred` when nothing was sent. Updates the Stats keys of a session the daemon already knows: an unknown `sid` is ignored (no phantom rows), a request that changes nothing is skipped, and while the session has a question open the keys wait for the next message. Otherwise a quiet row update with state, title and body unchanged. Sent by `flipper-bridge statusline`. |
| `sessions` | none | list of `{sid, agent, project, state, title, body}` plus `meta` and the tab keys when known |
| `install` | `path` (optional; default: a clone's `fap/dist/agent_bridge.fap`, else the copy inside the package) | `{installed, bytes, md5}`. Uploads the app over the daemon's link. When the file on the Flipper already has the same md5, nothing is written and the answer is `{installed, bytes, unchanged: true}`. |
| `remove_app` | `purge` (optional boolean) | `{deleted}`, the list of paths deleted on the Flipper. Closes the app, deletes `/ext/apps/Tools/agent_bridge.fap` and, with `purge`, the folder `/ext/apps_data/agent_bridge`. The link is off afterwards, as after `pause`. `flipper-bridge uninstall` sends it. |
| `device_settings` | `text` (optional string) | Without `text`: `{path, text}`, the app's `settings.txt` (`""` when there is none). With `text`: writes it (cut to 1024 bytes, what the app reads) and stops the app, so it reads the file when the next message starts it; `{path, bytes, restarted: true}`. The app validates every line itself: an unknown key or value is ignored. `flipper-bridge settings` is the client. |
| `device_file` | `name` (`settings` or `messages`), `text` (optional string) | One of the app's files on the SD card, `/ext/apps_data/agent_bridge/<name>.txt`. Without `text`: `{path, text}` (`""` when there is none). With `text`: writes it (cut to what the app reads: 1024 bytes for `settings`, 768 for `messages`) and stops the app, so it reads the file when the next message starts it; `{path, bytes, restarted: true}`. An unknown `name` is an error. `flipper-bridge messages` is the client for `messages`; `device_settings` stays as it was and is the same as `name=settings`. |
| `outbox_pop` | `sid` | The Stop hooks' call: removes and returns the oldest message waiting in that session's outbox, `{text, left}`; `{text: null}` when none waits. |
| `outbox` | none | What waits: `{sid: [messages, oldest first]}` for every session with an outbox (each keeps the newest 8). |
| `device_log` | `max_bytes` (default 8192, 0 = everything), `rotated` (optional bool: put `log.1.txt` in front when `log.txt` alone is shorter than `max_bytes`) | `{text}`: the end of the app's own log, `/ext/apps_data/agent_bridge/log.txt`, read with `Storage.Read`; starts on a whole line; `""` when there is no log. Line format: running.md, "Pull the device log". |
| `screen` | none | `{frame_b64}`: 1024 bytes, 8 pages of 128 columns, bit *b* of byte `page*128 + x` is pixel `(x, page*8 + b)` |
| `press` | `key`: `up`, `down`, `left`, `right`, `ok`, `back`; `long` (optional bool: hold the button), `count` (optional, 1 to 20 presses) | `{pressed}` |
| `app_open` | `name` (a stock app such as `Sub-GHz`, `NFC`, `125 kHz RFID`, `Infrared`, `iButton`, `GPIO`, `Bad USB`, or a `.fap` path), `args` (optional, a file to load), `minutes` (optional, default 5, clamped to 1 to 30) | `{opened, in_use: true}`. Closes the bridge app and starts that app; the Flipper is then in use until `app_close` or the minutes run out: `notify` and `remove` updates are remembered and not sent, an `ask` returns at once with `timed_out: true` and `busy: true` (the hook then uses the terminal prompt), and the keeper does not restart the bridge app. An unknown name is an error. |
| `app_close` | none | `{closed: true, in_use: false}`. Closes the app, restarts the bridge app and replays every remembered row. |
| `storage_list` | `path` (default `/ext`) | list of `{name, size, dir}`. Only paths under `/ext`. |
| `storage_read` | `path`, `max_bytes` (default 65536) | `{data_b64, bytes}`: the first `max_bytes` of the file. Only paths under `/ext`. |
| `storage_write` | `path`, `data_b64` | `{written, bytes, md5}`. The folder must exist. Paths must be under `/ext`. Writes under `/ext/apps`, `/ext/apps_data/agent_bridge` and `/ext/update` are refused, so a client cannot replace the app, its settings or a firmware update. |
| `launch_list` | none | `{enabled, templates, problems}`. `templates` is every template of `launch.json` as `{name, description, cwd, agent, mode, schedule, enabled, next_run, next, running}` (`description` is `""` when there is none, `next_run` is `YYYY-MM-DD HH:MM` or null, `next` the device's short text, `running` the runs alive); `problems` lists what was skipped in the file and why. Reads the file again when it changed. Does not connect. |
| `launch_run` | `name`, `source` (optional, who asked, for the log and `launch_runs`: `cli`, `mcp`, `device`, `schedule`, `nfc` or `ir`; default `cli`) | `{name, ok, note}`, plus `pid` and `log` when it started. Never an error for a template that cannot start: `ok` is false and `note` says why (see [launch.md](launch.md)). |
| `launch_runs` | none | The runs the daemon started, newest first: `{template, pid, started, source, mode, log, alive, exit_code, ended}` (times in seconds since the epoch). Finished runs are kept up to `keep_runs`. |
| `ir_send` | `signal` (an event mapped in `ir.json`, or a `Remote:Button` it names), `n` (optional, 1 to 3), `source` (optional, for the log) | `{ok, signal, note}`, plus `proto`, `addr`, `cmd` when sent. Never an error for a signal that cannot be sent: `ok` is false and `note` says why (not mapped, file or button missing, raw signal, too soon, no link). |
| `ir_check` | `signal` (`Remote:Button`) | `{ok, signal, note}`, plus `proto`, `addr`, `cmd` when found. Reads the remote file again. Sends nothing. |
| `ir_remotes` | none | `{remotes: {name: {buttons: [{name, proto, addr, cmd}], unsupported: [{name, why}]}}, problems, more}`: the `.ir` files in `/ext/infrared` (the first 24), read again. |
| `ir_reload` | none | `{forgotten}`: drops the remotes read so far; each is read again when next needed. |
| `ir_learn` | `name`, `action` (`approve`, `deny`, `option:N`, `launch:<template>`), `timeout` (optional seconds, 1 to 120, default 30) | Waits for the next `op=irkey` and stores it in `ir.json`: `{ok: true, name, action, replaced, proto, addr, cmd, note}`; `{ok: false, name, note}` when no key came. An error for a bad name or action, a second learn, or a key that already has another name. Cancelled when the client hangs up. |
| `nfc_tags` | none | `{tags: [{name, action}], badge_rules, problems}`. No UIDs. Does not connect. |
| `nfc_wait` | `timeout` (optional seconds, 1 to 120, default 30) | Waits for the next tap: `{tag, action, kind, timed_out: false}` with `tag` the name of a known tag or `unknown`; `{tag: null, timed_out: true}`. The tag's action does not run. Cancelled when the client hangs up. |
| `nfc_learn` | `name`, `action` (`badge` or `launch:<template>`), `timeout` (as above) | Waits for the next tap and stores the tag in `tags.json`: `{ok: true, name, action, replaced, uid, kind, note}` (the one answer that carries a UID; it is for `flipper-bridge nfc learn`); `{ok: false, name, note}` when no tap came. Errors as for `ir_learn`. |
| `disconnect` | none | `{disconnected: true}`. Closes the link for now; the next request that needs it connects again. |
| `pause` | none | `{paused: true}`. Turns the link off and keeps it off: writes the marker file `paused` in the daemon's folder (so it holds across a daemon restart and a restart of the computer), closes the Agent Bridge app on the Flipper first (when the request comes from the computer; after the app's own Disconnect it has closed itself), then the link, keeps the rows, and stops everything that would connect or restart the app. A pause that lands while a connect is in progress wins. `flipper-bridge disconnect` sends it; the app's Disconnect row (`op=pause`, section 1) does the same. |
| `resume` | none | Deletes the `paused` file, connects now (a retry delay left by earlier failures is dropped), starts the app and replays the rows. The answer is the `status` result, so `link` says whether the Flipper was there (`up`) or not (`down`). `flipper-bridge connect` sends it and exits 1 unless `link` is `up`. |
| `stop` | none | `{stopping: true}`; the daemon exits |

Behaviour:

- `sid` defaults to `agent[:12]:project[:24]`. `state` for `notify` is one of `idle`, `running`, `done`, `failed`; anything else becomes `running`.
- `quiet` is passed through to the app as `quiet=1` (see section 1). `fire` is for hooks that must not slow the agent down; a fired request still updates the daemon's session list immediately.
- The daemon connects on the first request that needs the Flipper, not when it starts (unless `idle_disconnect_s` is 0), and starts the app on the first `notify`, `ask` or `remove`.
- While the link is paused (`link: "paused"`) nothing connects and nothing restarts the app:
  - `notify` is remembered and answers `{shown: false, sid, paused: true}`; `remove` forgets the row and succeeds; an `ask` returns at once with `paused: true`.
  - An op that needs the Flipper itself (`ping`, `alert`, `screen`, `press`, `app_open`, the storage ops, `install`, ...) fails with the error `the link is off: run flipper-bridge connect`. The MCP tools return it as their tool error.
  - `ir_send` answers `{ok: false, note: "the link is off: run flipper-bridge connect"}`, `ir_learn` and `nfc_learn` fail at once with that text, and `nfc_wait` returns at once `{tag: null, timed_out: true, paused: true, note}`.
  - `status`, `sessions` and `resume` still work, and so do the ops that only read the computer's own files (`launch_list`, `nfc_tags`).
- Device operations are serialised with a lock. An `ask` holds no lock while waiting, so other requests go through.
- On timeout, `ask` returns `index -1, timed_out true` and the row goes back to what it showed before the question (quietly), or shows the message held meanwhile; nothing is written to it.
- While a question is open for a `sid`, any `notify` for that `sid` is held, not sent (the reply is `{"shown": false, "deferred": true}`): the app would close the question when its row changed. The last held message is sent when the question ends without an answer from the device (timeout, or the asker gone); an answer from the device drops it. The hook client hanging up (Claude Code kills the `PermissionRequest` hook when the terminal prompt is answered) cancels the question: the daemon watches the socket while an `ask` waits. Daemon log: `ask req_xxx open for <sid>: 'title'`, `ask req_xxx for <sid>: answered 'Allow'` or `dismissed` or `no answer in 600s` or `asker gone`, and `ask open for <sid>: held 'Needs you'`.
- Running subagents are kept per `sid` in the daemon's memory (`running_subagents`: `agent_id` -> name and start time), fed by the `subagent` op. `subs` lists the first 4 names in start order, `subn` counts all. Entries older than one hour expire on every request that touches the list (`notify`, `subagent`); when that changes a session's list, its next `notify` carries the new `subs` / `subn`. `remove` forgets the session's list. At most 99 subagents per session and 16 sessions are tracked (oldest dropped).
- Finished subagents are kept per `sid` too (`finished_subagents`: the last 3 `<type>: <text>` entries, newest first): a `stop` with a non-empty `result` for a subagent that was started adds one. They survive a `Stop` that clears the running list, expire one hour after they finished (the next `notify` or `subagent` for that session then carries the shorter list, `subdone=` when empty), and `remove` forgets them.
- The daemon keeps at most 8 sessions and drops the oldest inserted when a ninth arrives; the device drops the least recently updated. These can differ after long runs; a session the app dropped but the daemon kept comes back on the next replay.
- Activity feed: a `notify` with `activity: true` (the `PreToolUse` hook) adds its `body` to the session's feed. The daemon keeps the last 4 entries per session (`ACTIVITY_KEEP`), each cut to 80 characters (`ACTIVITY_ENTRY_MAX`), and sends the body as those entries oldest first, newest last, each prefixed `> ` and joined with the two-character `\n` escape, so it always fits the 600-character body. A `notify` without `activity` is sent as it is and starts the feed over. The feed is kept for 16 sessions in memory only.
- After `idle_disconnect_s` seconds (default 900, 15 minutes) with no requests and no open question the daemon drops the Bluetooth link; the app shows its Disconnected notice and closes after the Link lost delay. The next request reconnects (a few seconds, up to about 40 s if the Flipper is slow to advertise) and replays the session list.
- Every 30 seconds the daemon removes sessions with no update for `session_ttl_s` seconds (default 21600, 6 hours): over the link when it is up, from its memory otherwise. This catches sessions whose `SessionEnd` never came. The host settings live in `~/.config/flipper-agent-bridge/config.json`; see [running.md](running.md#host-settings).
- Single instance: the daemon holds an exclusive `flock` on `daemon.lock`. A second daemon blocks on the lock until the first exits, then takes over the socket and port. If the MCP port is already in use the daemon logs it and exits with code 3; under launchd that means a restart.
- A daemon that waited for the lock reads the `paused` file again once it has the lock, so a `pause` made while it waited is kept.
- While the file `uninstalled` exists in the daemon's folder, or the folder does not exist, no client starts a daemon and the daemon refuses to start (`flipper-bridge uninstall` writes the file). `flipper-bridge setup`, `daemon install` and `connect` remove it; `daemon start` does not. A client that needs a daemon then fails with `the bridge is not set up on this computer: run flipper-bridge setup`.
- Clients (`bridge/client.py`) start a daemon on demand only while no LaunchAgent plist exists at `~/Library/LaunchAgents/com.flipper-agent-bridge.daemon.plist`. With the plist present they wait up to 20 s for launchd's daemon instead.
- Launch templates: the daemon keeps a `Launcher` (`bridge/launch.py`) that reads `launch.json` again whenever its modification time or size changes, starts runs as detached child processes (argument lists, no shell), collects their exit codes, and once a minute, at the start of the minute, starts the templates whose schedule matches. A minute is handled once; minutes missed while the computer slept are logged in one line and not caught up. See [launch.md](launch.md).
- Hardware inputs: the daemon keeps `ir.json` and `tags.json` like `launch.json` (read again when the file changes, bad entries skipped). Session events for the infrared light are derived in one place, from every change of a row's state. A learn or a wait for a tap that is open takes the next key or tap instead of its action. See [hardware.md](hardware.md).
- Files under `~/.config/flipper-agent-bridge/`: `config.json` (path override `FZ_CONFIG`), `launch.json`, `ir.json`, `tags.json`, `runs/` (one log per headless run), `sessions.json` (the rows, see running.md), `daemon.log`, `daemon.pid`, `daemon.lock`, `bridge.sock`, `paused` (an empty marker, present while the link is off, see `pause`), `uninstalled` (an empty marker an uninstall leaves, see above) (folder override `FZ_HOME` for all of these except `config.json`), and `launchd.log` (written by the login service, always in this folder).

## 4. MCP endpoint

The same daemon serves MCP over streamable HTTP at `http://127.0.0.1:8420/mcp` (`FZ_MCP_PORT` to change the port), stateless, JSON responses, loopback only, no authentication. A request must carry the `Host` header `127.0.0.1:<port>` or `localhost:<port>`, and a browser `Origin` other than those is refused, so a web page cannot call the tools. While a question is open on the Flipper, `flipper_press`, `flipper_open_app` and `flipper_close_app` (socket ops `press`, `app_open`, `app_close`) are refused with `a question is open on the Flipper: only the person holding it can answer`.

A tool that fails returns an MCP tool error whose text is the reason. While the link is off (`flipper-bridge disconnect`), the tools that need the Flipper itself fail with `the link is off: run flipper-bridge connect`, while `flipper_notify` and `flipper_ask` return `paused: true`. Tools call `BridgeDevice` in-process.

`python -m bridge.mcp_server` (run with `PYTHONPATH` set to the repo, see running.md) serves the same tools over stdio and forwards every call through the socket above. Tool list, arguments and return shapes: [running.md](running.md#the-mcp-tools).
