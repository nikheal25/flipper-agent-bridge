---
title: How a turn runs
sidebar_label: How a turn runs
description: What actually runs when a hook fires, a permission waits, a queued message is delivered, or an MCP tool is called.
---

# How a turn runs

A hook is a short process. It is not the daemon, and it does not open Bluetooth. Claude Code or Cursor starts it, writes one JSON object to its stdin, reads whatever it prints, and then the process exits.

The daemon is the process that already holds the Flipper.

```mermaid
sequenceDiagram
  participant Agent as Claude Code or Cursor
  participant Hook as Hook process
  participant Sock as bridge.sock
  participant Daemon as Daemon
  participant Dev as BridgeDevice
  participant Flip as Flipper app

  Agent->>Hook: event JSON on stdin
  Hook->>Sock: one JSON line
  Sock->>Daemon: dispatch
  Daemon->>Dev: notify, ask, or remove
  Dev->>Flip: key=value over Bluetooth
  Hook-->>Agent: stdout, then exit 0
```

Three agent adapters use this socket: `python -P -m bridge.cli hook` (Claude Code), `python -P -m bridge.hooks_cursor` (Cursor), and the pi extension, which runs inside pi and writes to the socket itself. An HTTP MCP client does not. HTTP MCP calls `BridgeDevice` inside the daemon.

That split is [MCP server](../architecture/mcp.md). Event tables are on [Claude Code](claude-code.md) and [Cursor](cursor.md).

## The hook process

Claude Code's installed command is the Python interpreter, not the `flipper-bridge` launcher:

```
"<python>" -P -m bridge.cli hook
```

Cursor's is the same idea with `-P -m bridge.hooks_cursor <event>`, and the status line is `-P -m bridge.cli statusline`. `-P` keeps the working directory off Python's import path, so a project with its own `bridge` folder cannot shadow the package.

With a `uv tool` install, `<python>` is the interpreter of the tool's environment, which has `bridge` installed. From a clone the command is prefixed with `PYTHONPATH=<clone>`.

The prefix is needed because the hook's working directory is the agent's directory, not the clone. On macOS, Python 3.13 also skips hidden `.pth` files, and the venv's `.pth` files can be hidden. The prefix covers both.

`cmd_hook` (`bridge/cli.py`) reads stdin with `json.load`; bad JSON becomes `{}`. It never raises out of the process: the `except` prints one line to stderr and the process exits 0, so a dead Flipper does not fail the agent's turn. Cursor's `main` does the same, and on an exception it prints that event's `FALLBACK` JSON first.

It never exits 2, which Cursor reads as deny.

If the payload contains `cursor_version`, or `CURSOR_VERSION` is set, `cmd_hook` exits immediately and sends nothing. Cursor also runs commands from `~/.claude/settings.json`. Without this exit, one Cursor conversation would get a second row from the Claude adapter.

## Finding the daemon

`client.call` opens `~/.config/flipper-agent-bridge/bridge.sock` (`FZ_HOME` moves it) and writes one line, `{"op": "...", ...}`. It waits for one reply line. If the socket is missing, `spawn_daemon` starts `python -m bridge.daemon` in its own session, unless `~/Library/LaunchAgents/com.flipper-agent-bridge.daemon.plist` exists.

With that plist, launchd owns the daemon and the client only waits, up to 20 seconds.

The first call of a daemon's life spends that wait on Bluetooth as well. Later calls are a socket round trip.

## Fire-and-forget, and the calls that wait

Most hook updates pass `fire: true` and `quiet: true`.

`quiet` becomes `quiet=1` on the Flipper. The row changes. The screen stays where it is.

The device may still blink, because the message also carries `ev` (`tool`, `task`, `session`, …) and the alert level for that event still applies. These three events are off by default. Set Tool call to light for a cyan blink, at most once a second.

`fire` is only on the daemon. `Daemon.dispatch` does the in-memory work first (including the activity feed), schedules `BridgeDevice.notify` as a background task, and answers `{"queued": true}`.

- The hook does not wait for Bluetooth.
- A failed push is logged after the hook has already exited 0.
- The session row in `BridgeDevice.sessions` is written when the background call runs.

These calls do not use `fire`. The hook process stays alive until the daemon answers:

| Call | Who | Why it waits |
|---|---|---|
| `ask` | Claude `PermissionRequest` | The button is the result the agent is waiting for. |
| `outbox_pop` | both Stop hooks | The hook must know whether to continue the agent with your line. |
| `remove` | `SessionEnd` / `sessionEnd` | The row has to be gone before the process exits. The call still returns if the Flipper is unreachable. The daemon forgets the session anyway. |

`Daemon.handle` treats `ask` specially. `_dispatch_until_gone` waits on the work and on the socket at the same time. If the hook process exits, the socket closes, the ask is cancelled, and the question leaves the Flipper.

The log line is `asker gone`.

## One tool call

Claude is about to run a tool. It starts the `PreToolUse` hook with the tool name and `tool_input`.

`describe_tool` builds two strings. The title is `tool_label`: the name the agent sent, cut to 40 characters. An MCP tool `mcp__server__name` is shown as `name`.

The detail is one line, at most 80 characters, from the first of these that the call has: `description`, the command with one leading `cd <dir> &&` or `;` removed (`plain_command`), the file name, `pattern`, then `url` or `query` or `prompt`.

The hook calls:

```
notify  title, body=detail, state=running, quiet, fire, activity=true, ev=tool, sid, agent, project
```

plus the stats keys when the transcript has them.

`activity: true` is handled in `Daemon._activity_body` before `BridgeDevice.notify`. The daemon keeps a deque of the last 4 details for that `sid` (`ACTIVITY_KEEP`), each cut to 80 characters. The body it sends is those lines oldest first, newest last, each prefixed with `> `.

A later notify without `activity` deletes that deque and sends its own body. HTTP `flipper_notify` never sets `activity` and never touches this deque. It calls `BridgeDevice.notify` directly.

On the Flipper the home row's right side becomes the tool name. Feed shows the four lines. The screen does not jump, because the update is quiet.

Cursor's `preToolUse` does the same quiet notify, then prints `{"permission": "ask"}` and exits. That `ask` is not a Flipper question. It tells Cursor to keep its own permission check.

The Flipper is not in the path of an ordinary tool approval.

A `PreToolUse` whose payload has `agent_id` does not join the feed. `cmd_hook` sends `subagent` start instead, so the Subs list stays current while the main row's title and feed stay as they were.

## One permission

### Claude Code

`PermissionRequest` is installed as `bridge.cli hook --timeout <permission_wait_s>`. The default is `0` (`permission_wait_s` in `config.json`, 0 to 600, or `flipper-bridge hooks install --permission-wait`). Claude's own hook timeout is that value plus 30 seconds, so Claude does not kill the process while the Flipper is still waiting.

Cursor hooks do not use it. Run `flipper-bridge setup` again after changing it.

`0`, the default, does not call `ask`. The hook sends one `notify` with the question title and body, state idle, prints nothing and exits at once. The row becomes Needs you, and Claude Code asks in the terminal as it does without the bridge.

A request whose detail is over 48 KiB takes the same path.

To also ask on the Flipper, set `"permission_wait_s": 30` and run `flipper-bridge setup` again. The Flipper question is an extra, and the terminal prompt stays. The rest of this section is what happens when `permission_wait_s` is above 0.

The hook calls `ask` with title `Allow <tool>?`, body from `command`, `file_path`, or `description` (else the whole input as JSON, not cut), and options Allow and Deny. No `fire`. No `quiet`.

The process blocks in `client.call`.

`BridgeDevice.ask` remembers the row as it was, pushes `state=ask` with `opts` and an `id`, and waits on a future. The Flipper shows the question, magenta, double blink, double buzz, backlight on, at the Question level (default all).

The endings:

| Ending | What the daemon does | What the hook prints |
|---|---|---|
| OK on Allow (`index` 0) | Row becomes "Answered" with that label. Held notifies for this `sid` are dropped. | `hookSpecificOutput` with `behavior: allow` |
| OK on Deny (`index` 1) | Same, label Deny. | `behavior: deny`, message "Denied from the Flipper" |
| Back (`index` -1) | Row becomes "Dismissed", body "Back pressed". Held notifies are dropped. | nothing |
| The wait ends | The question comes off the screen. The previous row is restored, quietly, or the last notify that arrived during the question is shown. | nothing |

Printing nothing is the point of Back and timeout. Claude then uses its own prompt. The Flipper does not write a "No answer" row.

While the question is open, `BridgeDevice.notify` for that same `sid` does not push. It stores one held message (`_after_ask`) and returns `shown: false, deferred: true`. A button answer, Back included, drops it.

A timeout shows it, if there is one.

If the hook process dies first, `_dispatch_until_gone` cancels the future. `ask` logs `asker gone`, restores the previous row, and does not show the held message. That is the path when something stops the hook before it prints.

### Cursor

The Cursor hooks put no permission question on the Flipper. Cursor asks on the computer, as it does without the bridge. Cursor's shell hook fires for every command, also the ones Cursor runs without asking, so `beforeShellExecution` and `beforeMCPExecution` are not installed.

`preToolUse` shows each shell and MCP call on the row and in the Feed, and prints `{"permission": "ask"}`, which leaves the decision with Cursor.

An older `hooks.json` that still runs the two events gets `{"permission": "ask"}` at once, with no call to the daemon.

## One turn ending, and a line you queued

You confirmed a line on the Queue tab. The app sent `op=send`. `Daemon._queue_message` appended it to that `sid`'s outbox (newest 8) and pushed a quiet feed line: `< text (queued)` while the agent works, `< text (queued for its next turn)` while it is idle, or `< text (sending)` for a pi session.

The agent is still in its turn. Nothing is typed into the terminal. Hooks cannot start a turn.

The pi extension can: it polls the outbox every 2 seconds and hands the line to pi at once. See [pi](pi.md).

When the turn ends, the Stop hook calls `outbox_pop` and gets the oldest line.

Claude Code then prints:

```json
{"decision": "block", "reason": "<the line>"}
```

and sends a quiet running notify titled "Message", body `> <the line>`, `ev=task`, `activity: true`. It does not send Done. Claude treats `decision: block` as "continue, and this text is the next instruction."

Cursor prints `{"followup_message": "<the line>"}` and a quiet "Message" update, `ev=task`, without `activity`. Cursor's `stop` payload has no answer text. `afterAgentResponse` wrote the text to `~/.config/flipper-agent-bridge/cursor-replies/<conversation>.txt`.

`stop` reads that file and uses it as the Done body when the outbox is empty. `sessionEnd` deletes the file.

If the outbox is empty, Claude's Stop sends `state=done`, title Done, body from `stop_body`: `last_assistant_message` if it has text, else the last assistant text in the transcript (last 256 KB), else "Turn finished. Waiting for you." `tidy_reply` drops code blocks, bold, code marks, table pipes, and heading or quote markers, keeps line breaks, drops blank lines, and cuts to 600 characters.

The notify is not quiet: the row gets the check badge, the Done alert plays, and the Flipper may open the session's Feed (the Open alerts setting decides; by default only from the home list).

`_stop_keys` sets `subagents_idle` only when `background_tasks` is a list and none of its entries have type `subagent` or `teammate`. A Stop payload with no `background_tasks` key leaves the running list alone. When the flag is set, the daemon clears that session's running subagents on this notify.

`SessionEnd` / `sessionEnd` is `remove`. The daemon drops the row, the feed, the outbox, and both subagent lists, and sends `op=remove`.

## Stats, which are not the status line

On `UserPromptSubmit`, `PreToolUse`, `Stop`, and `Notification`, the Claude hook also attaches transcript stats from `_hook_meta` / `session_stats`. It reads the last 1 MB of the JSONL for the token counts, and on Stop it may scan the whole file for the turn count (not if the file is over 64 MB).

| Key | Where it is computed |
|---|---|
| `meta` | Input + cache read + cache creation of the last assistant message, short form such as `719k`. |
| `ctx_pct` | That size against 200k, or 1M when the model id contains `1m` or the count is already above 200k. Other model families send no percentage. |
| `model` | `opus 4.1` style, at most 12 characters, Claude ids only. |
| `tok` | Output tokens since the last prompt, only when the whole turn sits in the 1 MB tail. |
| `turns` | Stop only. User prompts. Tool results, slash commands, and subagent sidechains do not count. |
| `cwd` | Every hook call. The payload's `cwd`, or the process directory when the payload has none. A restarted daemon relearns the folder at the next event. |

Missing data means the key is omitted. The Flipper keeps the previous value.

The status line is a different command, `python -P -m bridge.cli statusline`, run by Claude every few hundred milliseconds. It is not a hook. `cmd_statusline` reads the status JSON, sends a `stats` op with `fire: true` for plan windows, reset text, cost, context percent, and model, then prints the line Claude shows in the terminal.

`Daemon.dispatch` for `stats` updates a session the daemon already knows. It does not create a row. Unchanged values are not sent.

Values that arrive during a question wait. A daemon error goes to stderr and the process still exits 0, so Claude's status line keeps drawing.

Cursor has no transcript reader. Every Cursor call sends `model` from the payload. `preCompact` can send `ctx_pct` from `context_usage_percent`.

There is no plan usage and no cost.

## Subagents

`SubagentStart` / `subagentStart` is the `subagent` op, `event: start`, with `agent_id` and a short name. The daemon's `running_subagents[sid]` maps id to name and time. The push carries `subs` (first 4 names) and `subn` (the count).

State, title, and body on the device stay. The tab label becomes `Subs(N)` while N is non-zero.

`SubagentStop` removes that id. A non-empty final text is pushed onto `finished_subagents`, newest first, three kept, as `subdone`. Claude's text is `last_assistant_message`, tidied, first 120 characters.

Cursor's is `summary`.

Entries older than an hour drop on the next request that touches the list. `remove` forgets both maps. A session in `ask` is updated in the daemon only, so the open question keeps its options.

A hook event with `agent_id` set is ignored unless it is in `SUBAGENT_EVENTS`: `SubagentStart`, `SubagentStop`, `PreToolUse`, `PostToolUseFailure`, `Notification`. A subagent's permission request is not asked on the Flipper. Its `PostToolUseFailure` still joins the main feed.

Its `PreToolUse` refreshes the Subs list and does not add a feed line.

## What this path never does

The hook does not type into a terminal. It does not start a turn on an idle session. A queued line waits until a turn ends, which for an idle session means you send a prompt and that turn finishes.

The pi extension is the exception: it starts a turn in an idle pi session.

The hook does not open Bluetooth. Direct `flipper-bridge` commands such as `scan` and `send` do, and they refuse while the daemon holds the radio.

A notify from HTTP MCP is a different door. It can change the same row, if `agent` and `project` match, but it does not pass `sid`, `quiet`, `ev`, or `activity`, so it will not build the feed, and it is a loud message that may open the screen.
