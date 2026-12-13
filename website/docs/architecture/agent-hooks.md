---
title: Agent hooks
sidebar_label: Agent hooks
description: What the Claude Code hooks, the Cursor hooks and the pi extension send, and how to manage them by hand.
---

# Agent hooks

`flipper-bridge setup` installs all of this. This page is for developers: the events each adapter sends, the manual commands, and how to test one event.

## Claude Code

Hooks put every Claude Code session on the Flipper as a row. No MCP server is needed.

### Turn it on

`flipper-bridge setup` installs everything. To manage the hooks alone:

```sh
# write the hooks to ~/.claude/settings.json (backup: settings.json.bak)
flipper-bridge hooks install
# print the entries
flipper-bridge hooks show
# remove them
flipper-bridge hooks uninstall
```

New sessions pick the change up; running sessions do not. Entries of other tools stay. Each event runs `"<python>" -P -m bridge.cli hook`, a short process that reads the event JSON on stdin, sends one line to the daemon socket and exits 0. It never opens Bluetooth and never blocks the agent. From a clone, the command is prefixed with `PYTHONPATH=<clone>`: run `install` again after moving the clone. How a call runs: [How a turn runs](../usage/how-a-turn-runs.md).

`install` writes 11 events: `SessionStart`, `UserPromptSubmit`, `PreToolUse`, `Stop`, `SessionEnd`, `Notification`, `PostToolUseFailure`, `StopFailure`, `PermissionRequest`, `SubagentStart`, `SubagentStop`. `PostToolUse` is not installed. To limit which tools reach the Flipper, add a `matcher` (such as `"Bash"`) to the `PreToolUse` or `PermissionRequest` entry by hand.

### What each event shows

The row key is `claude:` plus 8 characters of `session_id`. The project is the last part of `cwd`. "Quiet" updates change the row without opening the screen.

| Event | On the Flipper | Quiet |
|---|---|---|
| `SessionStart` | Idle, "Session open". | yes |
| `UserPromptSubmit` | Running, "New task", the first 120 characters of the prompt. | yes |
| `PreToolUse` | Running. The title is the tool name; the last four calls fill the feed. | yes |
| `Stop` | Done with the answer. If a [queued message](../usage/the-screen.md#send-a-message-to-the-agent) waits, it continues the agent with it and shows "Message". | no |
| `SubagentStart` / `SubagentStop` | Joins or leaves Subs. The final text joins Finished (last 3). | yes |
| `SessionEnd` | Row removed. | |
| `Notification` | Idle. "Needs you" for `permission_prompt`, "Has a question" for `elicitation_dialog`, "Note" otherwise. `idle_prompt` sends nothing. | no |
| `PermissionRequest` | Question `Allow <tool>?` with Allow / Deny. | |
| `PostToolUseFailure` | A feed line `x <tool>: <error>`, cut to 80 characters. | yes |
| `StopFailure` | Failed. The title is the error name (`rate_limit`, ...). | no |

Tool call, New task and Session open do not signal by default. Set Tool call to `light` for a cyan blink, at most once a second ([Settings](../usage/settings.md#alerts)).

**Tool lines.** The feed line is the first field the call has, cut to 80 characters: `description`; `command` (a leading `cd <dir> &&` removed); `file_path` or `path` (the file name); `pattern`; `url`, `query` or `prompt`. An MCP tool `mcp__<server>__<tool>` shows as `<tool>`.

**The answer.** `Stop` uses `last_assistant_message`, else the last assistant text in the transcript, else "Turn finished. Waiting for you." Code blocks and markdown marks are removed. The result is cut to 600 characters.

**Subagents.** A hook with `agent_id` is ignored, except `SubagentStart`, `SubagentStop`, `PreToolUse`, `PostToolUseFailure`, `PermissionRequest` and `Notification`. A subagent's permission question shows on the Flipper, the only place to answer a background subagent.

### Permissions

`PermissionRequest` asks on the Flipper and in the terminal at once. An answer in either place ends the question.

| You do | Result |
|---|---|
| OK on Allow or Deny | The hook prints the decision, and Claude Code takes it. |
| Back, or the wait ends | The hook prints nothing; the terminal prompt stays. |
| Answer in the terminal | Claude Code kills the hook; the daemon removes the question. |

The wait is `permission_wait_s` (default 600, 0 to 600). `0` never asks on the Flipper: the row shows `Allow <tool>?` as Needs you. Change it with `flipper-bridge hooks install --permission-wait N` or in [config.json](../usage/settings.md#daemon-settings-configjson), then run `flipper-bridge setup`. The hook timeout is that wait plus 30 seconds. A request whose detail is over 48 KiB takes the `0` path.

Only one question is on screen at a time. Messages for that row wait until you answer.

### Stats

On `UserPromptSubmit`, `PreToolUse`, `Stop` and `Notification` the hook reads the transcript's last 1 MB and sends:

| Key | Meaning |
|---|---|
| `meta` | Context size of the last assistant message (`719k`). |
| `ctx_pct` | That size as a percentage of the window: 1,000,000 tokens when the model id has `1m` or the count is over 200,000, else 200,000. Only for `claude-` ids. |
| `model` | `opus 4.1` style, at most 12 characters. |
| `tok` | Output tokens of the current turn, when the whole turn is in the tail. |
| `turns` | `Stop` only: user prompts, up to 9999. Skipped for transcripts over 64 MB. |

### Status line

Plan usage and cost come from the status line, not from hooks.

```sh
flipper-bridge statusline install
flipper-bridge statusline show
flipper-bridge statusline uninstall
```

`install` sets `statusLine` in `~/.claude/settings.json` (backup: `settings.json.bak`). An existing status line is kept: the bridge runs it with `--wrap` and prints its output. `uninstall` restores it.

| Status-line field | Stats tab row |
|---|---|
| `rate_limits.five_hour.used_percentage` | Plan 5h |
| `rate_limits.seven_day.used_percentage` | Plan week |
| `rate_limits.five_hour.resets_at`, `rate_limits.seven_day.resets_at` | The two reset rows |
| `cost.total_cost_usd` | Cost |
| `context_window.used_percentage` | Context |
| `model.display_name` | Model |

The status line adds no row for an unknown session, and errors never break it. Plan numbers exist for Claude Pro, Max and Ultra, for the whole account, after the first API response. API-key users get none. Cost is Claude Code's estimate for the session and restarts on `/clear`.

### Try one event

```sh
echo '{"hook_event_name":"SessionStart","cwd":"/path/to/my-app"}' | flipper-bridge hook
echo '{"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"npm test"},"cwd":"/path/to/my-app"}' | flipper-bridge hook
echo '{"hook_event_name":"SessionEnd","cwd":"/path/to/my-app"}' | flipper-bridge hook
```

A row `my-app` appears after the first and goes after the last. Each prints nothing.

### Limits

- With the link off ([`disconnect`](../usage/daemon.md#turn-the-link-off-and-on)), hooks send nothing and a permission question returns at once.
- After `flipper-bridge uninstall`, open sessions' hooks do nothing.
- The prompt excerpt, tool arguments and answers stay in the daemon's memory and `sessions.json`. See [Security](security.md).

## Cursor

Cursor hooks put each Cursor conversation on the Flipper as a row. They use the same daemon and row model as [Claude Code](#claude-code). MCP is optional: see [MCP](../usage/mcp.md).

### Turn it on

`flipper-bridge setup` writes the hooks when `~/.cursor` exists. `flipper-bridge uninstall` removes them. Cursor is not a subcommand: to manage only its hooks, run the module from a clone.

```sh
uv run python -m bridge.hooks_cursor install
# print the entries without writing
uv run python -m bridge.hooks_cursor show
uv run python -m bridge.hooks_cursor uninstall
```

`install` merges into `~/.cursor/hooks.json` (backup: `hooks.json.bak`). Other tools' entries stay. A `hooks.json` that is not valid JSON is left alone and reported. New sessions pick the change up. For one project, copy the `hooks` object from `show` into `<project>/.cursor/hooks.json`.

Each entry runs `"<python>" -P -m bridge.hooks_cursor <event>` with a 20 second timeout. From a clone it is prefixed with `PYTHONPATH=<clone>`: run `install` again after moving the clone. With the link off, hooks send nothing and the rows return on `connect`.

### What shows

The agent is `cursor`. The row key is `cursor:<conversation_id[:8]>`. The project is the first `workspace_roots` folder, which Info shows as Folder and Files and Diff open. Every call sends `model` for the Stats tab.

`install` writes 10 events. The feed comes from `postToolUse`, so a tool call shows after it has run.

| Event | On the Flipper | Hook prints |
|---|---|---|
| `sessionStart` | Idle, "Session open". | nothing |
| `beforeSubmitPrompt` | Running, "New task", the first 120 characters. | `{"continue": true}` |
| `postToolUse` | Running. Title and one detail line join Feed. | nothing |
| `postToolUseFailure` | Feed line `x <tool>: <error>`. | nothing |
| `subagentStart` / `subagentStop` | The Subs list. A stop with a `summary` joins Finished. | start: `{"permission": "allow"}` (silence would deny it) |
| `afterAgentResponse` | Nothing yet. The text becomes the Done body on `stop`. | nothing |
| `preCompact` | Stats only: context percent and model. | nothing |
| `stop` | `completed`: Done. `aborted`: "Stopped". `error`: Failed. A queued message returns `followup_message`. | nothing, or the follow-up |
| `sessionEnd` | Row removed. | nothing |

Old `hooks.json` entries for `preToolUse`, `beforeShellExecution`, `beforeMCPExecution`, `beforeReadFile` and `afterFileEdit` still answer at once and do not touch the row.

### Permissions

Cursor asks on the computer, as it does without the bridge. The hooks never put a permission question on the Flipper, and `permission_wait_s` does not apply. A [badge rule](../usage/nfc.md#approve-commands-with-a-badge) never matches Cursor.

If a call to the daemon fails, the hook prints a fallback, logs one line to stderr and exits 0. It never exits 2, which Cursor reads as deny.

| Event | Fallback |
|---|---|
| `subagentStart`, `preToolUse`, `beforeReadFile` | `{"permission": "allow"}` |
| `beforeShellExecution`, `beforeMCPExecution` | `{"permission": "ask"}` |
| `beforeSubmitPrompt` | `{"continue": true}` |
| any other | nothing |

### Limits

Cursor writes no transcript the hooks can read, so there is no token count and no plan usage. The context bar comes only from `preCompact`. The status line is a Claude Code feature.

A hook takes an optional event name argument (used when the JSON has no `hook_event_name`) and ignores `--timeout`.

### Try one event

Run from the root of a clone.

```sh
echo '{"hook_event_name":"sessionStart","workspace_roots":["/path/to/my-app"]}' | .venv/bin/python3 -m bridge.hooks_cursor sessionStart
echo '{"hook_event_name":"sessionEnd","workspace_roots":["/path/to/my-app"],"reason":"closed"}' | .venv/bin/python3 -m bridge.hooks_cursor sessionEnd
```

A row `my-app` appears after the first and goes after the second. Both print nothing. `flipper-bridge log` shows what the daemon did.

## pi

The pi extension puts each pi session on the Flipper as a row. The adapter is one TypeScript file, `bridge/pi/flipper-bridge.ts`, that runs inside pi and talks to the daemon socket. Rows and alerts work as for [Claude Code](#claude-code).

### Turn it on

`flipper-bridge setup` installs it when pi is on the machine (a `~/.pi/agent` folder or a `pi` command). On its own:

```sh
flipper-bridge pi install
flipper-bridge pi show
flipper-bridge pi uninstall
```

`install` adds the extension's path to `extensions` in `~/.pi/agent/settings.json` (`PI_CODING_AGENT_DIR` moves the folder). It also runs `pi mcp add flipper --url http://127.0.0.1:8420/mcp`, unless you pass `--no-mcp`.

New pi sessions load the extension; a running one after `/reload`.

### What shows

The agent is `pi`, the project is pi's working folder, and the row key is `pi:<session id[:8]>`.

| pi event | Flipper | Quiet |
|---|---|---|
| `session_start` | Idle, "Session open". Not sent on `/reload`. | yes |
| `before_agent_start` | Running, "New task", the first 120 characters. Skipped for a message from the Flipper. | yes |
| `tool_execution_start` | Running. The tool name is the title; a detail line joins Feed. | yes |
| `tool_execution_end` with an error | `x <tool>: <error>` joins Feed. | yes |
| `ui_prompt_start` | Idle, "Needs you", the dialog title: pi waits on a question from an extension. | no |
| `ui_prompt_end` | Back to "Working". | yes |
| `session_before_compact` | "Compacting". | yes |
| `session_compact`, `model_select` | Stats only. | yes |
| `agent_settled` | A waiting Queue message runs as the next turn. Otherwise Done with the answer, "Stopped" after Escape, or Failed with the provider's error. | no |
| `session_shutdown` | Row removed on quit, `/new`, `/resume`, `/fork`. `/reload` keeps it. | |

### Differences from the hooks

- **Queue messages arrive at once.** The extension checks the outbox every 2 seconds (`FZ_PI_POLL_MS`). A message starts a turn in an idle session and steers a running one. Claude Code and Cursor take a message only when a turn ends.
- **Stats come from pi:** Context, Model, Cost, Turn output and Turns. No transcript is read.
- **No permission question** goes to the Flipper. `permission_wait_s` does not apply, and a [badge rule](../usage/nfc.md#approve-commands-with-a-badge) never matches. An agent can still call `flipper_ask` over [MCP](../usage/mcp.md).

### When the daemon is down

Calls are fire-and-forget with a 5 second limit and errors are swallowed, so pi works as before and only the row is missing. Quitting waits at most 3 seconds.

If nothing listens on the socket at session start, the extension starts the daemon once (from a clone only; with `uv tool` the login service keeps it running). With the link off ([`disconnect`](../usage/daemon.md#turn-the-link-off-and-on)), nothing reaches the Flipper and the rows return on `connect`.
