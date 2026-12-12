---
title: Claude Code
sidebar_label: Claude Code
description: Install the hooks, what each event shows, permissions, and the status line.
---

# Claude Code

With the hooks installed, every Claude Code session registers itself on the Flipper. The agent does not need an MCP server for that. Each event starts a short process, `python -P -m bridge.cli hook`.

That process reads one JSON object on stdin, writes one line to the daemon socket, and exits 0. It does not open Bluetooth. The step-by-step of a tool call, a permission, and a queued line is [How a turn runs](how-a-turn-runs.md).

## Install

```sh
# writes the hooks; expect a line that starts with "installed Flipper hooks in"
flipper-bridge hooks install
# print the entries it writes
flipper-bridge hooks show
# remove them
flipper-bridge hooks uninstall
```

`install` writes `~/.claude/settings.json` and keeps a backup at `settings.json.bak`.

- Entries of other tools stay. Entries whose command contains `bridge.cli hook` are replaced.
- New sessions pick the change up. Running sessions do not.
- After `flipper-bridge uninstall`, hooks of sessions that are still open do nothing: no daemon is started until you run `flipper-bridge setup` again.
- While the link is off ([`flipper-bridge disconnect`](daemon.md#turn-the-link-off-and-on)), the hooks still run but nothing is sent. The rows are remembered and shown when you reconnect, and a permission question returns at once, so Claude Code's own prompt asks.

Each hook runs the Python interpreter directly, not the `flipper-bridge` launcher, so a tool call does not pay for startup:

```
"<python>" -P -m bridge.cli hook
```

`-P` keeps the working directory off Python's import path, so a project with its own `bridge` folder cannot shadow the package. With a `uv tool` install, `<python>` is the interpreter of the tool's environment and the entry does not point at a clone. From a clone the entry is prefixed with `PYTHONPATH=<clone>`, because hooks run from the agent's directory and macOS can mark the venv's `.pth` files hidden. Python 3.13 then skips them and cannot find `bridge`.

For a clone, run `install` again after moving it or recreating `.venv`.

`install` writes 11 events: `SessionStart`, `UserPromptSubmit`, `PreToolUse`, `Stop`, `SessionEnd`, `Notification`, `PostToolUseFailure`, `StopFailure`, `PermissionRequest`, `SubagentStart`, and `SubagentStop`. Each has a hook timeout of 20 seconds, except `PermissionRequest`.

`PermissionRequest` is installed with `--timeout <permission_wait_s>` (default 0, so `--timeout 0`) and a hook timeout of that many seconds plus 30 (30 by default), so Claude Code does not kill the hook before the Flipper wait ends. `flipper-bridge hooks install --permission-wait N` overrides the config value for that install. A value outside 0 to 600 is pulled into that range.

Run `flipper-bridge hooks install` again on an older settings file to add `PostToolUseFailure` and `StopFailure`. `PostToolUse` is not installed: the next `PreToolUse` or `Stop` says what happened next.

To limit which tools reach the Flipper, add a `matcher` (for example `"Bash"`) on the `PreToolUse` or `PermissionRequest` entry by hand.

## What each event does

`flipper-bridge hook` reads JSON on stdin, looks at `hook_event_name` (case-insensitive), calls the daemon, and always exits 0. A dead Flipper does not block the agent.

Every call passes `agent` `claude` (`--agent` to change), `project` as the last path component of `cwd`, `cwd` itself, and `sid` `claude:` plus 8 characters of `session_id`. Without a `session_id` the `sid` is `claude:<project>`.

| Event | On the Flipper | Quiet |
|---|---|---|
| `SessionStart` | Row appears, idle, title "Session open", body "Waiting for a task". `ev=session`. | yes |
| `UserPromptSubmit` | Running, title "New task", body = first 120 characters of the prompt. `ev=task`. | yes |
| `PreToolUse` | Running. Title = the tool name as sent. Body = one short line, kept as the last four feed lines. `ev=tool`. | yes |
| `Stop` | Done, body = the answer. Or, if a Queue message is waiting, block the stop with that message and show "Message". | no |
| `SubagentStart` | The subagent joins Subs. State and title stay. | yes |
| `SubagentStop` | It leaves the running list. Its final text joins Finished (last 3). | yes |
| `SessionEnd` | Row removed. Outbox dropped. | |
| `Notification` | Idle. Title from the type: "Needs you" for `permission_prompt`, "Has a question" for `elicitation_dialog`, "Note" for the rest. Body = the message, or "Check the terminal". `idle_prompt` (about a minute after the turn) sends nothing, so Done and the answer stay. | no |
| `PermissionRequest` | By default the row reads "Allow \<tool\>?" with the command or path, as a Needs you alert, and the terminal asks. With `permission_wait_s` above 0 it is also a question with Allow / Deny. | |
| `PostToolUseFailure` | A feed line `x <tool>: <error>`, cut to 80 characters. `ev=tool`. | yes |
| `StopFailure` | Failed. Title = the error name (`rate_limit`, …), at most 40 characters. Body = the last assistant message. | no |
| anything else | Idle, title = the event name. No buzz. | yes |

Quiet updates change the row without opening the screen. They are fire-and-forget: the daemon answers `{"queued": true}` at once and pushes in the background. The device still applies the event's alert level.

Tool call, New task and Session open are off by default, so these updates do not signal. Set Tool call to light and each one blinks cyan, at most once a second.

### Tool lines

The title is the tool's own name. An MCP tool `mcp__<server>__<tool>` shows `<tool>`. The feed line is the first of these that the call has, cut to 80 characters:

| Field in `tool_input` | Line |
|---|---|
| `description` | The tool's own description (usually Bash). |
| `command` | The command, with a leading `cd <dir> &&` or `;` removed. |
| `file_path` or `path` | The file name. |
| `pattern` | The pattern (Grep, Glob). |
| `url`, `query`, or `prompt` | The URL, query, or task. |

### The answer

`Stop` uses `last_assistant_message`, else the last assistant text in the transcript (last 256 KB), else "Turn finished. Waiting for you." Code blocks are dropped.

Bold, code marks, table pipes, and heading or quote markers are removed. Line breaks stay. Blank lines are dropped.

The result is cut to 600 characters.

### Events inside a subagent

A hook with `agent_id` set is ignored, except `SubagentStart`, `SubagentStop`, `PreToolUse`, `PostToolUseFailure`, and `Notification`.

- A subagent's permission request is not asked on the Flipper. Claude Code shows no terminal prompt for a background subagent, and the Flipper asks only where the terminal asks too.
- `PostToolUseFailure` still joins the Feed.
- `PreToolUse` sends a `subagent` start so the Subs list stays current, and leaves the main row's feed alone.

If the payload has `cursor_version`, or `CURSOR_VERSION` is set, `cmd_hook` exits without a row. Cursor's own adapter owns that session.

### Permissions

The bridge shows what Claude Code does and does not change how it runs. Allow / Deny on the Flipper is an extra you turn on, and even then the terminal prompt stays.

The installed command is `bridge.cli hook --timeout <permission_wait_s>` (default 0, range 0 to 600).

`permission_wait_s` of `0`, the default, does not ask. The hook sends a Needs you notify (title `Allow <tool>?`, the command or path as the body), prints nothing and returns at once, so Claude Code asks in the terminal as it does without the bridge. A request whose detail is over 48 KiB takes the same path.

To turn the Flipper question on, set `"permission_wait_s": 30` in `config.json`, then run `flipper-bridge setup` again. The value is read when the hooks are installed.

The rest of this section is what happens when `permission_wait_s` is above 0. The hook blocks in `client.call("ask")` and does not use `fire`.

The Flipper question stays up until a button, that wait, or the hook process exiting. If the process is killed first, `Daemon._dispatch_until_gone` sees the socket close and cancels the ask (`asker gone`). Back and timeout print nothing, so Claude uses its own prompt.

There is no "No answer" row.

The hook prints a decision only when a button was pressed:

```json
{"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": {"behavior": "allow"}}}
```

```json
{"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": {"behavior": "deny", "message": "Denied from the Flipper"}}}
```

On Back, timeout, or any error it prints nothing. The terminal prompt remains. While the question is open, other messages for that row are held.

A button answer, Back included, drops them. A timeout sends the last held message, or restores the previous row. A killed hook drops the held message and restores the previous row.

Daemon log: `ask req_xxx open for <sid>: 'title'`, then `answered 'Allow'`, `dismissed`, `no answer in 30s`, or `asker gone`.

## Try one event

```sh
# a row appears
echo '{"hook_event_name":"SessionStart","cwd":"/path/to/my-app"}' | flipper-bridge hook
# a tool call
echo '{"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"npm test"},"cwd":"/path/to/my-app"}' | flipper-bridge hook
# a permission question: with --timeout 30 you can press a button on the Flipper; with --timeout 0 it only shows
echo '{"hook_event_name":"PermissionRequest","tool_name":"Bash","tool_input":{"command":"npm test"},"cwd":"/path/to/my-app"}' | flipper-bridge hook --timeout 30
# the row goes
echo '{"hook_event_name":"SessionEnd","cwd":"/path/to/my-app"}' | flipper-bridge hook
```

Each command prints nothing and exits 0, except the permission one with `--timeout 30`: it prints a decision JSON after you press a button on the Flipper, and nothing on Back or timeout. A row `my-app` appears after the first and goes after the last.

## Stats from the transcript

On `UserPromptSubmit`, `PreToolUse`, `Stop`, and `Notification` the hook also sends:

| Key | Meaning |
|---|---|
| `meta` | Context size of the last assistant message, for example `719k`. Input plus cache read plus cache creation. Read from the last 1 MB of the JSONL. |
| `ctx_pct` | That size as a percentage of the window. 1,000,000 tokens when the model id contains `1m` or the count is above 200,000. 200,000 for any other `claude-` id. Other model families send no percentage. |
| `model` | Family and version, at most 12 characters. `claude-opus-4-1-20250805` becomes `opus 4.1`. |
| `tok` | Output tokens of the current turn, for example `5.7k`. Sent only when the whole turn is inside the 1 MB tail the hook reads. |
| `turns` | On `Stop` only. User prompts in the transcript, at most 9999. Not sent when the transcript is over 64 MB. |
| `cwd` | Every event. The payload's `cwd`, or the process directory. Up to 96 characters on the device. |

A missing transcript leaves the previous values on the device.

## Status line

Plan usage and cost do not come from a hook. Claude Code runs a status-line command every few hundred milliseconds.

```sh
flipper-bridge statusline install
# print the current statusLine entry
flipper-bridge statusline show
flipper-bridge statusline uninstall
```

`install` sets `statusLine` in `~/.claude/settings.json` and keeps a backup at `settings.json.bak`. If you already had a status line, it is kept: this command runs it with `--wrap` and prints its output. `uninstall` puts that command back.

`show` prints the current `statusLine` entry.

Without a wrapped command, the printed line looks like `Opus 4.1 | ctx 37% | 5h 42% | wk 17% | $1.23`. On the Flipper, Stats gains Plan 5h, Plan week, the two reset rows, and Cost.

| Status-line field | Device key |
|---|---|
| `rate_limits.five_hour.used_percentage` | `plan5h` |
| `rate_limits.seven_day.used_percentage` | `plan7d` |
| `rate_limits.five_hour.resets_at` | `reset5h`, for example `2h13m` |
| `rate_limits.seven_day.resets_at` | `reset7d`, for example `3d4h` |
| `cost.total_cost_usd` | `cost`, for example `$1.23` |
| `context_window.used_percentage` | `ctx_pct` |
| `model.display_name` | `model` |

The command sends a `stats` op for the same `sid` the hooks use. An unknown session gets no new row from the status line. Unchanged values are not sent again.

Values that arrive during a question wait for the next message. A daemon error goes to stderr and the exit code stays 0, so Claude Code's status line keeps working.

Plan numbers exist for Claude Pro, Max, and Ultra, and only after the first API response of a session. They are for the whole account. Cost is Claude Code's estimate for this session (list prices unless `modelPricing` is set) and starts over on `/clear`.

API-key users do not get plan numbers.

## Privacy

The prompt excerpt, tool arguments, the answer, and subagent names are on the Flipper and in `flipper-bridge daemon status`. They are not written to `daemon.log` unless a request fails. More in [Security](../architecture/security.md).
