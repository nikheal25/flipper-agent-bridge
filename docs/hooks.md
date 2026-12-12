# Claude Code hooks

With the hooks installed, every Claude Code session registers itself on the Flipper, keeps its row up to date while it works, and shows its permission prompts on the device. You can also turn on answering them there (see [Permission decisions](#permission-decisions)). The agent needs no MCP server for this; the hooks talk to the daemon directly.

## Install

`flipper-bridge setup` installs the hooks and the status line along with everything else, and installs them again after you upgrade ([running.md](running.md)). To install only the hooks, or to look at what they write:

```sh
# install the hooks
flipper-bridge hooks install

# print the JSON that install writes, without writing it
flipper-bridge hooks show
```

You should see `installed Flipper hooks in ~/.claude/settings.json (backup: settings.json.bak). New Claude Code sessions pick them up.` (with your home folder in the path). The old file is kept as `~/.claude/settings.json.bak`.

`install` adds one entry per event below. Each entry runs the Python interpreter directly, not the `flipper-bridge` launcher, so a hook does not pay a launcher's startup time on every tool call. With a `uv tool` install the command is the tool's own interpreter:

```
"<tool env>/bin/python" -P -m bridge.cli hook
```

From a clone it also carries a `PYTHONPATH` prefix:

```
PYTHONPATH="/path/to/flipper-agent-bridge" "/path/to/flipper-agent-bridge/.venv/bin/python" -P -m bridge.cli hook
```

`-P` keeps the agent's working directory off Python's import path, so a project with its own `bridge` folder cannot shadow the package. The prefix is there for two reasons. Hooks run from the agent's working directory, not from the clone. And macOS can mark the venv's `.pth` files hidden, which makes Python 3.12 skip them, so the editable install of `bridge` is not found.

- Entries of other tools are kept. Entries from this project are replaced (the command recognises them by `bridge.cli hook` or `flipper-agent-bridge` in the command).
- With a clone, run `install` (or `flipper-bridge setup`) again after you move the clone or recreate `.venv`. A `uv tool` install does not point at a clone, so there is nothing to redo.
- New Claude Code sessions pick up the change; running sessions do not.

What `show` prints from a clone (the `PermissionRequest` entry with the default `permission_wait_s` of 0):

```json
{
  "hooks": {
    "SessionStart":       [{"hooks": [{"type": "command", "command": "PYTHONPATH=\"/path/to/flipper-agent-bridge\" \"/path/to/flipper-agent-bridge/.venv/bin/python\" -P -m bridge.cli hook", "timeout": 20}]}],
    "UserPromptSubmit":   [{"hooks": [{"type": "command", "command": "... -m bridge.cli hook", "timeout": 20}]}],
    "PreToolUse":         [{"hooks": [{"type": "command", "command": "... -m bridge.cli hook", "timeout": 20}]}],
    "Stop":               [{"hooks": [{"type": "command", "command": "... -m bridge.cli hook", "timeout": 20}]}],
    "SessionEnd":         [{"hooks": [{"type": "command", "command": "... -m bridge.cli hook", "timeout": 20}]}],
    "Notification":       [{"hooks": [{"type": "command", "command": "... -m bridge.cli hook", "timeout": 20}]}],
    "PostToolUseFailure": [{"hooks": [{"type": "command", "command": "... -m bridge.cli hook", "timeout": 20}]}],
    "StopFailure":        [{"hooks": [{"type": "command", "command": "... -m bridge.cli hook", "timeout": 20}]}],
    "PermissionRequest":  [{"hooks": [{"type": "command", "command": "... -m bridge.cli hook --timeout 0", "timeout": 30}]}],
    "SubagentStart":      [{"hooks": [{"type": "command", "command": "... -m bridge.cli hook", "timeout": 20}]}],
    "SubagentStop":       [{"hooks": [{"type": "command", "command": "... -m bridge.cli hook", "timeout": 20}]}]
  }
}
```

`timeout` is in seconds. Eleven events are installed. The `PermissionRequest` entry carries `--timeout <permission_wait_s>`, and its own `timeout` is 30 seconds more than that.

```sh
# write N (0 to 600) instead of the config.json value
flipper-bridge hooks install --permission-wait N

# print what that would write
flipper-bridge hooks show --permission-wait N
```

`PostToolUse` is not installed: the next `PreToolUse` or `Stop` says what happens next. To limit which tools reach the Flipper, add a `matcher` (for example `"Bash"`) to the `PreToolUse` or `PermissionRequest` entry by hand. `install` replaces that entry, so add the matcher again after each `install` or `flipper-bridge setup`.

## Update

The hook command runs the code that is installed, so after an update new hook runs use the new code at once. Run `flipper-bridge setup` (or `flipper-bridge hooks install`) after each upgrade anyway: a new version can add events, and `install` writes the full list.

## Uninstall

```sh
flipper-bridge hooks uninstall
```

This removes only this project's entries from `~/.claude/settings.json` and keeps every other hook. The old file is kept as `settings.json.bak`. The status line has its own command, see [Status line](#status-line-plan-usage-and-cost).

`flipper-bridge uninstall` removes the hooks, the status line and everything else the bridge installs in one go; see [running.md](running.md).

## While the link is off

After `flipper-bridge disconnect` the hooks still run, but nothing is sent to the Flipper: the rows are remembered and shown again after `flipper-bridge connect`. A permission question goes straight to Claude Code's own prompt in the terminal. `flipper-bridge uninstall` removes the hooks for good; sessions that are still open keep them until restarted, and they do nothing.

## How the hook works

`flipper-bridge hook` (or `python -P -m bridge.cli hook`) is one entry point for all events. It reads the hook JSON from stdin and looks at `hook_event_name` (case-insensitive). It calls the daemon and always exits 0, so a dead Flipper never blocks the agent.

When no daemon runs, the hook starts one and waits up to 20 seconds for it; with the login service installed it waits for that one instead. After `flipper-bridge uninstall` (or before the first `setup`) no hook starts a daemon: the hooks of sessions that are still open do nothing until `flipper-bridge setup` turns the bridge on again. Expect a few seconds on the first hook while the daemon connects over Bluetooth.

Every call passes:

- `agent`: `claude` (change it with `--agent`).
- `project`: the last path component of the hook's `cwd`.
- `sid`: `claude:` plus the first 8 characters of the payload's `session_id` (`claude:<folder>` when the payload has none).
- `cwd`: the hook's `cwd`, on every call, so a restarted daemon learns the folder again at the next event.

So there is one row per Claude Code session, and two sessions in one folder get two rows.

- A session that `cd`s into a subfolder keeps its row, and the row keeps the folder name of its first event (the daemon never renames a row).
- `Stop` updates that row and `SessionEnd` removes it.

Cursor also runs the hooks in `~/.claude/settings.json`. A call that comes from Cursor (its payload carries `cursor_version`, or the `CURSOR_VERSION` environment variable is set) exits at once and sends nothing. Cursor's own hooks feed that conversation's row, see [cursor.md](cursor.md#why-a-cursor-session-has-one-row).

| Hook event | Daemon op | Flipper | Quiet |
|---|---|---|---|
| `SessionStart` | `notify` | State `idle`, title "Session open", body "Waiting for a task". The row appears with a ring badge. Sent with `ev=session`. | yes |
| `UserPromptSubmit` | `notify` | State `running`, title "New task", body = the first 120 characters of the prompt (line breaks flattened). Spinner badge. Sent with `ev=task`. | yes |
| `PreToolUse` | `notify` | State `running`. The title is the tool's name, the body one short detail line about the call (table below), sent with `activity: true`. The row's right column shows the title, so the home list reads like a live log. The session's Feed tab shows the last four lines (see [Activity feed](#activity-feed)). Sent with `ev=tool`. | yes |
| `PostToolUseFailure` | `notify` | State `running`, title = the tool's name, body = `x <tool>: <error>` with the error as Claude Code gives it (one line, the whole line cut to 80 characters). Sent with `activity: true`, so it joins the Feed tab's list. Sent with `ev=tool`. | yes |
| `Stop` | `notify` | State `done`, title "Done", body = the turn's answer (see [The answer](#the-answer-stop)). The Done event: at its default level a green blink, one buzz and the success tones. When you queued a message on the Queue tab, the hook sends that message instead (see [Messages from the Queue tab](#messages-from-the-queue-tab)). | no |
| `StopFailure` | `notify` | State `failed`. The title is the error name Claude Code gives (`rate_limit`, `overloaded`, ...; "Failed" when there is none), cut to 40 characters. The body is `last_assistant_message` as one line, up to 600 characters. The Failed event: at its default level a red long blink, a long buzz and the error tones. | no |
| `Notification` | `notify` | State `idle`. The title comes from `notification_type`: "Needs you" (`permission_prompt`), "Has a question" (`elicitation_dialog`), else "Note". The body is the message (else the notification's title), up to 600 characters, or "Check the terminal". The Needs you event: at its default level a yellow double blink, one short buzz and the warn sound. `idle_prompt` (sent about a minute after the turn ended) sends nothing: the row keeps "Done" and the answer. | no |
| `PermissionRequest` | `ask` (`notify` by default) | By default (`permission_wait_s` is 0) the row reads "Allow `<tool_name>`?" with the command or path, as a Needs you update, and the terminal asks. With `permission_wait_s` above 0 it is the question "Allow `<tool_name>`?" with the options **Allow** / **Deny**. The body is `command`, `file_path` or `description` from `tool_input`, else `tool_input` as JSON. The hook sends it whole, so the [badge rules](hardware.md) see all of it; the screen shows the first 600 characters. A body over 48 KiB is not asked on the Flipper: the row shows a Needs you update and the terminal asks. Double buzz. See [Permission decisions](#permission-decisions). | |
| `SubagentStart` | `subagent` | The session's running subagents (`subs`, `subn`) gain this one; state, title and body stay. Sent with `ev=subagent`. | yes |
| `SubagentStop` | `subagent` | The subagent leaves the running list. Its final text joins the session's last 3 finished ones (`subdone`). A stop for an agent that never started (Claude Code's internal agents) changes nothing. Sent with `ev=subagent_done`. | yes |
| `SessionEnd` | `remove` | The row is removed. | |
| `PostToolUse` | none | Not installed. When it runs anyway (an entry you added by hand), it sends nothing. | |
| anything else | `notify` | State `idle`, title = the event name (up to 40 characters). The row updates; the screen stays where it is and nothing buzzes. | yes |

**Quiet** updates change the row (badge, title) without buzzing, lighting the LED or changing the screen. They are also sent fire-and-forget: the daemon answers `{"queued": true}` at once and pushes in the background, so a hook on every tool call costs the agent only the socket round trip.

A quiet update still names its event in the `ev` key, which the device uses for its notification policy (`session`, `task`, `tool`, `subagent`, `subagent_done`). `ev` is not stored or replayed.

With the default levels (the Normal profile) a tool call, a new task, a session open and a subagent finishing do nothing, and a subagent starting blinks, buzzes and plays a sound. You change that per event in the device's Settings, or from the computer, for example `flipper-bridge settings set ev_tool=light` (see [running.md](running.md#settings)).

A loud update (`Stop`, `StopFailure`, `Notification`) opens that session's detail screen when the device's **Open alerts** setting allows it: by default only while the home list is on screen. The full list of events and levels is in [protocol.md, "What buzzes when"](protocol.md#what-buzzes-when).

### `PreToolUse` titles

`describe_tool` in `bridge/cli.py` turns a tool call into a title and a detail.

- The title is the tool's name exactly as the agent sent it (`tool_label`), up to 40 characters. Nothing is renamed on the bridge side, and an MCP tool (`mcp__<server>__<tool>`) shows its own name, `<tool>`.
- The body is one line about the call, not its raw arguments, cut to 80 characters (`ACTIVITY_ENTRY_LIMIT`).

The first of these that the call has wins:

| Source in `tool_input` | Detail (line in the feed) |
|---|---|
| `description` | the tool's own description, when the agent gave one (usually `Bash`, `Agent`) |
| `command` | the command with a leading `cd <dir> &&` (or `;`) removed |
| `file_path` or `path` | the file name |
| `pattern` | the pattern (`Grep`, `Glob`) |
| `url`, `query` or `prompt` | the URL, query or task (`WebFetch`, `WebSearch`) |

So `Bash` shows `Bash` with the command's description, `Read` and `Edit` show the file name, and `Grep` shows the pattern. A tool with none of these gets an empty detail. A payload without a tool name gets an empty title, and the device shows the state word instead.

### Activity feed

The hook marks the `notify` with `activity: true`. The daemon keeps the last 4 lines per session (`ACTIVITY_KEEP` in `bridge/daemon.py`). It sends the body as those lines, oldest first and the newest last (like a terminal), each with `> ` in front:

```
> Read checkout.tsx
> Edit checkout.tsx
> Run the unit tests
> Search for coupon validation
```

Any other message for the session (`UserPromptSubmit` "New task", `Stop` "Done", a `Notification`, an MCP `flipper_notify`) shows as it is and starts the feed over. The list of lines lives in the daemon's memory, so after a daemon restart the row keeps the body it last showed and the next tool call starts a new list.

### The answer (`Stop`)

`Stop` sends the title "Done" and the turn's answer as the body, which is the body of the Done message on the Feed tab. The answer is the payload's `last_assistant_message`, else the last assistant text in the transcript (its last 256 KB), else "Turn finished. Waiting for you.".

The text is tidied: code blocks dropped; bold and code marks, table pipes and heading or quote markers removed; line breaks kept; blank lines dropped; cut to 600 characters (`REPLY_LIMIT`). The daemon sends each line break as the two characters `\n`.

When the payload's `background_tasks` lists no `subagent` or `teammate` task, `Stop` also clears the session's running subagents.

### Messages from the Queue tab

The Queue tab on the Flipper lists your canned messages ([running.md](running.md#queue-a-message-for-the-agent)). A confirmed message goes to the daemon, which keeps it in an outbox for that session (up to 8). The session's next `Stop` hook asks the daemon for the oldest one (`outbox_pop`) and, when there is one, answers Claude Code with:

```json
{"decision": "block", "reason": "<message>"}
```

This is Claude Code's own way of making the agent continue, with that text as its next instruction. Instead of "Done", the Feed shows a quiet running update titled "Message" with `> <message>`. It carries `ev=task`, the New task event (off by default).

A message reaches a Claude Code session only through this hook, that is, when a turn ends.

- A working agent takes it at the end of its current turn. An idle agent takes it when you next type something and that turn ends.
- Hooks cannot wake an idle session, and the bridge does not type into terminals.
- Until the agent takes it, the Feed shows `< <message> (queued)` or `< <message> (queued for its next turn)`.
- `SessionEnd` drops the session's outbox.

### Permission decisions

The bridge shows what the agent does and does not change how Claude Code runs. By default (`permission_wait_s` is 0) the hook only shows the permission prompt on the Flipper, prints no decision and returns at once, and Claude Code asks in the terminal as it does without the bridge. Allow / Deny on the Flipper is an extra you turn on, and even then the terminal prompt stays.

The rest of this section is what happens when `permission_wait_s` is above 0. The hook then prints a decision only when a button was pressed. OK on **Allow**:

```json
{"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": {"behavior": "allow"}}}
```

OK on **Deny**:

```json
{"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": {"behavior": "deny", "message": "Denied from the Flipper"}}}
```

On Back (dismiss), a timeout or any error it prints nothing, so the terminal prompt stays the way to answer. After an answer or Back on the device the row reads "Answered" with the option, or "Dismissed" with "Back pressed".

Claude Code does not wait for this hook before it shows its own prompt. Its prompt appears in the terminal while the hook still runs, so the Flipper and the terminal show the question at the same time, and either can answer. What the daemon does about that:

- While a question is open on the Flipper, any other show for that row (the terminal's "Needs you" notification, a tool call) is held. The daemon sends it only when the question ends without an answer from the device. An answer from the device drops it.
- When you answer in the terminal, Claude Code kills the hook. The daemon sees the socket close and cancels the question. The row goes back to what it showed before, quietly (or shows the held message).
- A question that times out writes no "No answer": the row goes back to its previous content, or shows the held message.
- While an agent drives one of the Flipper's own apps (`flipper_open_app`), the question is not shown at all. The terminal asks.

**Where the question is asked** is `permission_wait_s` in `config.json` (default 0, 0 to 600; [running.md](running.md#host-settings)). With a number from 1 to 600 it is how many seconds the question stays on the Flipper.

- With 0 (the default) the hook does not ask: it sends a loud "Allow `<tool_name>`?" row update in state `idle` (the Needs you event: yellow blink, buzz and sound by default), prints nothing, and the terminal asks.
- To turn the question on, set `"permission_wait_s": 30` in `config.json` and run `flipper-bridge setup` again. The value is written into the hook command when the hooks are installed.
- While the link is off (`flipper-bridge disconnect`) the hook does not ask either: the daemon returns at once and the terminal asks.

**Other answers.** With `permission_wait_s` above 0, a learned infrared remote key can answer the question too, and a question that matches an NFC badge rule shows one option, "Tap badge": only a tap of a learned badge approves it, and a button press does not count. Both are off until you set them up; see [hardware.md](hardware.md).

A turn that ends in an API error, such as a rate or usage limit, turns the row Failed through the `StopFailure` hook, with the error name Claude Code gives (`rate_limit`, `overloaded`, ...). Without that hook the row stays as it was, for example Working.

Daemon log lines: `ask req_xxx open for <sid>: 'title'`, then `ask req_xxx for <sid>: answered 'Allow'`, `dismissed`, `no answer in 30s` or `asker gone`; `ask open for <sid>: held 'Needs you'` for a held message; and `ask for <sid>: the Flipper is in use, not shown`.

### Events inside a subagent

A hook fired inside a subagent carries `agent_id`. The main row is about the main conversation, so most of these events are ignored. The exceptions are in `SUBAGENT_EVENTS` in `bridge/cli.py`:

- `SubagentStart` and `SubagentStop` keep the Subs tab up to date.
- `PreToolUse` inside a subagent keeps that subagent listed as running on the Subs tab. It does not touch the main row or its Feed, because the main turn may already be over.
- `PostToolUseFailure` reaches the main row's Feed.
- `PermissionRequest` inside a subagent is not asked on the device, and the hook prints no decision. Claude Code shows no terminal prompt for a background subagent, and the Flipper asks only where the terminal asks too.
- `Notification` updates the main row.

### Privacy

The prompt excerpt (`UserPromptSubmit`), the tool details (`PreToolUse`, `PermissionRequest`), tool errors, the agent's answer (the `Stop` body) and the names of running subagents show on the Flipper screen.

They are kept in the daemon's session list (`flipper-bridge status --json`) and in `~/.config/flipper-agent-bridge/sessions.json`, which lets the rows survive a daemon restart. The daemon log names question titles and queued messages, and logs the start of a request that fails. More in [faq.md](faq.md).

## Stats keys from the transcript

For `UserPromptSubmit`, `PreToolUse`, `Stop` and `Notification` the hook reads the session transcript (`transcript_path`, its last 1 MB) and sends what it finds. If the transcript is missing, unreadable or has no usage block, the key is not sent and the Flipper keeps what it last showed for that session. Subagent entries do not count.

| Key | Value |
|---|---|
| `meta` | The context size of the last assistant entry: `input_tokens` + cache read + cache creation, as a short count (`719k`; under 1,000 the plain number, then whole thousands with `k`, then millions with one decimal and `M`). At most 32 printable ASCII characters. The Stats tab shows it as `Context tokens`. |
| `ctx_pct` | That context size as a percentage of the model's context window, 0 to 100. The window is 1,000,000 tokens when the model id contains `1m` (`claude-sonnet-4-5[1m]`), else 200,000 for any `claude-` id. The transcript records the API model id, which does not carry the `[1m]` alias, so a count above 200,000 is read as the 1M window. For any other model family no `ctx_pct` is sent. |
| `model` | Family and version from the last assistant entry's model id, at most 12 characters: `claude-opus-4-1-20250805` gives `opus 4.1`, `claude-3-5-sonnet-20241022` gives `sonnet 3.5`. Not sent for non-Claude ids. |
| `tok` | Output tokens of the current turn as short text (`5.7k`): the sum over the assistant entries since the last prompt. The Feed shows it right-aligned on the title line after a down-arrow glyph (`↓5.7k`), the same count Claude Code prints in its spinner line. It is sent only when the whole turn lies inside the 1 MB the hook reads; there is no partial value, so a very long turn shows no count until the next turn. |
| `turns` | `Stop` only. Prompts you typed in this session, counted over the whole transcript (tool results, meta entries, slash commands, interruption notices, compaction summaries and subagent entries do not count), at most 9999. Not sent when the transcript is over 64 MB. |

MCP clients can set `meta`, `ctx_pct` and `model` through the optional parameters of `flipper_notify`.

## Status line: plan usage and cost

The plan usage and the session's cost on the Stats tab do not come from a hook. Claude Code has a separate `statusLine` setting: a command it runs every few hundred milliseconds, with a JSON status on stdin ([fields](https://code.claude.com/docs/en/statusline.md)).

`flipper-bridge statusline` is such a command, and `flipper-bridge setup` installs it. To manage it alone:

```sh
# install it
flipper-bridge statusline install

# print the current entry
flipper-bridge statusline show

# remove it
flipper-bridge statusline uninstall
```

`install` writes `statusLine` into `~/.claude/settings.json` (backup in `settings.json.bak`). The command is the interpreter running `bridge.cli statusline`: `"<tool env>/bin/python" -P -m bridge.cli statusline` with a `uv tool` install, and from a clone:

```
PYTHONPATH="/path/to/flipper-agent-bridge" "/path/to/flipper-agent-bridge/.venv/bin/python" -P -m bridge.cli statusline
```

If a status line command was already set, it is kept: ours gets `--wrap "<that command>"`, runs it with the same input and prints its output, so your status line looks the same. New Claude Code sessions pick up the change.

`uninstall` puts back the status line you had before, or removes the key. When the entry is not ours it prints `no Flipper status line installed; nothing changed`. `flipper-bridge uninstall` does the same along with everything else it removes.

What the command sends on each run:

| Status line field | Key | Value on the Flipper |
|---|---|---|
| `rate_limits.five_hour.used_percentage` | `plan5h` | 0 to 100, rounded |
| `rate_limits.seven_day.used_percentage` | `plan7d` | 0 to 100, rounded |
| `rate_limits.five_hour.resets_at` | `reset5h` | Time left when the status line runs, for example `2h13m`, `45m` or `<1m`, at most 8 characters. Absent once the window has reset. |
| `rate_limits.seven_day.resets_at` | `reset7d` | The same, for example `3d4h`. |
| `cost.total_cost_usd` | `cost` | `$1.23`, at most 12 characters |
| `context_window.used_percentage` | `ctx_pct` | 0 to 100, rounded |
| `model.display_name` | `model` | at most 12 characters |

It sends them to the daemon as the `stats` op ([protocol.md](protocol.md#3-daemon-socket)), fire-and-forget, for the session's row: `claude:<first 8 characters of session_id>`, the same row the hooks use.

- A session the daemon does not know gets no row from this.
- Values that did not change are not sent again.
- While a question is open the values wait for the next message.

Then it prints the status line: the wrapped command's output (it gets 5 seconds), else a summary such as `Opus 4.1 | ctx 37% | 5h 42% | wk 17% | $1.23` with only the parts that are known. It never fails Claude Code: a daemon error goes to stderr and the exit code is 0.

Options of `flipper-bridge statusline`: `--agent NAME` (default `claude`) picks the row prefix; `--wrap COMMAND` is the status line command to run and print, which `install` writes for you.

Limits:

- `rate_limits` is only present for Claude Pro, Max and Ultra subscribers, and only after the first API response of a session. So the plan lines can take a moment to appear, and they never appear for API-key users.
- The plan numbers are for the whole account.
- The cost is Claude Code's estimate (list prices unless `modelPricing` is set), per session, and starts over on `/clear`.

## Tab keys: folder and subagents

The hooks also send the keys behind the Info and Subs tabs (contract and limits in [protocol.md](protocol.md)). Each key is optional, cleaned by the daemon before it is sent, and sticky per session: a message without the key leaves the last value on the device.

| Key | Sent with | Value |
|---|---|---|
| `cwd` | every event | The agent's working directory, from the hook payload's `cwd` (up to 96 printable ASCII characters). The Info tab shows it as `Folder`, and the Files and Diff tabs open it. |
| `subs`, `subn` | `SubagentStart`, `SubagentStop`, and any `notify` after a change | The running subagents: `subs` = the first 4 names in start order (each at most 16 characters), `subn` = how many. Empty `subs=` with `subn=0` when none run. |
| `subdone` | `SubagentStop`, and any `notify` after an expiry | The last 3 finished subagents, newest first, each `<type>: <final text>` in at most 120 characters. |

The daemon tracks running subagents per session: `running_subagents[sid]` maps each `agent_id` to its name and start time.

- `SubagentStart` adds the agent; a repeated start of the same `agent_id` (for example a resumed subagent) only refreshes its time. `SubagentStop` removes it.
- Both push the new list as a quiet row update that keeps the state, title and body.
- A row in state `ask` is updated in the daemon only, so the open question keeps its options; its next message carries the list.
- A session without a row gets one in state `running`, with the subagent names as the body.

The name is `agent_type` without a plugin scope (`my-plugin:reviewer` becomes `reviewer`), or `agent` when it is empty. When the list is dropped or cleared:

- Entries older than one hour are dropped on the next request that touches the list, which covers a `SubagentStop` that never came.
- A `Stop` whose `background_tasks` lists no `subagent` or `teammate` task also clears the list, and `SessionEnd` forgets it.
- The list lives in the daemon's memory only, so a daemon restart starts it empty.

A `SubagentStop` also sends the subagent's final text as `result` on the `subagent` op: `last_assistant_message`, tidied like the answer, its first 120 characters.

- When that stop ends a subagent the daemon saw start, the daemon adds `<type>: <text>` to the front of the session's finished list and keeps the newest 3. It cuts each entry to 120 characters, with each line break escaped as `\n` and pipes turned into spaces.
- The push carries them as `subdone`, and the Subs tab lists them under "Finished" below the running ones.
- A stop without text, or for an internal agent that never started, adds nothing.
- Finished entries stay when a `Stop` clears the running list. They expire one hour after they finished (the next push for that session sends the shorter list, `subdone=` when none are left), and `SessionEnd` forgets them. Like the running list they live in the daemon's memory only.
- For a subagent that reports through `SubagentHandback`, `last_assistant_message` is only its closing text, so that is what the tab shows.

### What the hook payloads carry

From the Claude Code hooks reference, <https://code.claude.com/docs/en/hooks>:

- `SubagentStart`: the common fields (`session_id`, `transcript_path`, `cwd`, `hook_event_name`, ...) plus `agent_id` (unique per subagent) and `agent_type` (the name the matcher filters on: `general-purpose`, `Explore`, `Plan`, a custom agent's frontmatter `name`, or `plugin:name` for plugin agents). There is no separate display name and no task description. The description is in the `Agent` tool's `PreToolUse` input, which the Feed shows as the `Agent` line. The event also fires when a subagent is resumed, and each time an in-process agent-team teammate handles a new message, so one `agent_id` can start several times.
- `SubagentStop`: the common fields plus `stop_hook_active`, `agent_id`, `agent_type`, `agent_transcript_path` (the subagent's own transcript, in a `subagents/` folder next to the session's), `last_assistant_message` (the text of the subagent's final response), and `background_tasks` / `session_crons` of the parent session. It also fires for Claude Code's internal agents (prompt suggestions, `/btw` side questions), with `agent_type` empty or set to the session's own agent. For a subagent that reports through the `SubagentHandback` tool, `last_assistant_message` is only its closing text; the report is that tool call's `tool_input.message`.
- `Stop`: the common fields plus `stop_hook_active`, `last_assistant_message` (the text of the final response; the reference recommends it over reading `transcript_path`, which may not hold the final message yet at Stop time), `background_tasks` (in-flight tasks: `id`, `type` such as `shell`, `subagent`, `teammate`, `status`, `description`, and `agent_type` for subagents) and `session_crons`.
- Context window: no hook payload carries the context-window size or the main session's token usage. Hence the transcript reading and the per-model window rule above.

## Options

| Option | Default | Meaning |
|---|---|---|
| `event` (positional) | from stdin | Used only when the JSON has no `hook_event_name`. |
| `--agent NAME` | `claude` | Agent name: picks the mark on the row and the `sid` prefix. |
| `--timeout SECONDS` | `240` | How long `PermissionRequest` keeps the question on the Flipper when you run `flipper-bridge hook` by hand. `flipper-bridge hooks install` writes `permission_wait_s` instead (default 0, 0 to 600). `0` sends a Needs you update and does not ask. |

## Testing a hook by hand

Each command below talks to the daemon (it starts one if needed) and the Flipper.

```sh
# a row claude:my-app appears with the state word "Idle", no buzz
echo '{"hook_event_name":"SessionStart","cwd":"/path/to/my-app"}' | flipper-bridge hook

# the row's badge becomes a spinner and its right column reads "Bash" (the tool's name), still no buzz
echo '{"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"npm test"},"cwd":"/path/to/my-app"}' | flipper-bridge hook

# with --timeout above 0 the Flipper double-buzzes and shows "Allow Bash?" with the command and Allow / Deny
# with --timeout 0 it shows "Allow Bash?" as a Needs you update and prints nothing
echo '{"hook_event_name":"PermissionRequest","tool_name":"Bash","tool_input":{"command":"npm test"},"cwd":"/path/to/my-app"}' | flipper-bridge hook --timeout 30

# the row disappears
echo '{"hook_event_name":"SessionEnd","cwd":"/path/to/my-app"}' | flipper-bridge hook
```

On the question (with `--timeout 30`), press OK and the decision JSON appears on stdout; press Back and nothing is printed. `flipper-bridge log` shows what the daemon did.

A subagent, on its own row:

```sh
# the session claude:abcd1234 lists subs "Explore", subn 1
echo '{"hook_event_name":"SubagentStart","session_id":"abcd1234","agent_id":"a1","agent_type":"Explore","cwd":"/path/to/my-app"}' | flipper-bridge hook

# the same line with SubagentStop empties the list again
echo '{"hook_event_name":"SubagentStop","session_id":"abcd1234","agent_id":"a1","agent_type":"Explore","cwd":"/path/to/my-app"}' | flipper-bridge hook

# remove the test row
flipper-bridge remove --sid claude:abcd1234
```

The Subagent start event is at `all` by default, so the device blinks, buzzes and plays a sound. A session without a row gets one in state `running` with `Explore` as the body. `flipper-bridge status --json` shows `subs` and `subn`.

## Other agents

Cursor has its own adapter, see [cursor.md](cursor.md). The pi coding agent has an extension, see [pi.md](pi.md).

Any other agent that speaks MCP (Codex, Gemini CLI, ...) has no hook adapter, but it can use the MCP tools (`flipper_notify`, `flipper_ask`, `flipper_end_session`) with its own `agent` name. It can also call `flipper-bridge notify` / `flipper-bridge ask` or the daemon socket from its own hooks (see [protocol.md](protocol.md)).

MCP `flipper_notify` calls are never quiet.
