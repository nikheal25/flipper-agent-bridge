---
title: Agent hooks
sidebar_label: Agent hooks
description: What the Claude Code hooks, the Cursor hooks and the pi extension send, and how to manage each one manually.
---

# Agent hooks

`flipper-bridge setup` installs the hooks for Claude Code and Cursor and the extension for pi. This page is for developers. It lists the events that each one sends. It also gives the manual commands and shows how to test one event.

## Claude Code

The hooks show each Claude Code session as a row on the Flipper. They do not need the MCP server.

### Turn it on

`flipper-bridge setup` installs everything. To manage only the hooks, use these commands:

```sh
# write the hooks to ~/.claude/settings.json (backup: settings.json.bak)
flipper-bridge hooks install
# print the entries
flipper-bridge hooks show
# remove them
flipper-bridge hooks uninstall
```

:::warning
Only new sessions use the change. Sessions that already run do not.
:::

`install` keeps the entries of other tools. Each event runs `"<python>" -P -m bridge.cli hook`. This short process reads the event JSON on stdin, sends a request to the daemon socket and exits 0. It never opens Bluetooth. If the daemon is slow, the hook stops after 15 seconds. Only a permission question can wait longer. If you install from a clone, the command starts with `PYTHONPATH=<clone>`. If you move the clone, run `install` again. For the full sequence, see [How an agent turn runs](../usage/how-a-turn-runs.md).

`install` writes 11 events: `SessionStart`, `UserPromptSubmit`, `PreToolUse`, `Stop`, `SessionEnd`, `Notification`, `PostToolUseFailure`, `StopFailure`, `PermissionRequest`, `SubagentStart`, `SubagentStop`. It does not install `PostToolUse`. To send only some tools to the Flipper, edit the `PreToolUse` or `PermissionRequest` entry. Add a `matcher`, for example `"Bash"`.

### What each event shows

The row key is `claude:` plus 8 characters of `session_id`. The project is the last part of `cwd`. A "Quiet" update changes the row, but it does not open the session on the Flipper.

| Event | On the Flipper | Quiet |
|---|---|---|
| `SessionStart` | Idle, "Session open". | yes |
| `UserPromptSubmit` | Running, "New task", the first 120 characters of the prompt. | yes |
| `PreToolUse` | Running. The title is the tool name. The Feed tab shows the last four calls. | yes |
| `Stop` | Done with the answer. If a [saved message](../usage/saved-messages.md) waits, the hook gives it to the agent, and the agent continues. The row then shows "Message". | no ("Message": yes) |
| `SubagentStart` / `SubagentStop` | Adds the subagent to Subs or removes it. Its final text goes to Finished (last 3). | yes |
| `SessionEnd` | Row removed. | |
| `Notification` | Idle. The title depends on the notification type. | no |
| `PermissionRequest` | Question `Allow <tool>?` with Allow / Deny. For the exceptions, see [Permissions](#permissions). | no |
| `PostToolUseFailure` | A feed line `x <tool>: <error>`, cut to 80 characters. | yes |
| `StopFailure` | Failed. The title is the error name (`rate_limit`, ...). | no |

The `Notification` title follows the notification type:

- `permission_prompt`: "Needs you".
- `elicitation_dialog`: "Has a question".
- `idle_prompt`: the hook sends nothing.
- Any other type: "Note".

Tool call, New task and Session open do not signal by default. If you set Tool call to `light`, the Flipper blinks cyan, at most one time each second ([Settings](../usage/settings.md#alerts)).

**Tool lines.** The feed line comes from the first of these fields that the call has. The hook cuts the line to 80 characters.

1. `description`
2. `command`, without a `cd <dir> &&` at the start
3. `file_path` or `path` (only the file name)
4. `pattern`
5. `url`, `query` or `prompt`

The Flipper shows an MCP tool `mcp__<server>__<tool>` as `<tool>`.

**The answer.** `Stop` uses `last_assistant_message`. If that field is empty, it uses the last assistant text in the transcript. If there is no text, it uses "Turn finished. Waiting for you." The hook removes code blocks and markdown marks. Then it cuts the result to 600 characters.

**Subagents.** An event from a subagent has an `agent_id`. The hook ignores these events, except `SubagentStart`, `SubagentStop`, `PreToolUse`, `PostToolUseFailure`, `PermissionRequest` and `Notification`. A `PreToolUse` from a subagent keeps the subagent on the Subs tab and adds no feed line. A permission request from a subagent shows only an alert on the Flipper. You answer it in Claude Code.

### Permissions

For `PermissionRequest`, the Flipper and the terminal ask at the same time. You can answer in either place.

| You do | Result |
|---|---|
| OK on Allow or Deny | The hook prints the decision, and Claude Code applies it. |
| Back, or the wait ends | The hook prints nothing. The terminal prompt stays. |
| Answer in the terminal | Claude Code stops the hook. The daemon removes the question. |

In these cases, the Flipper shows no Allow or Deny, and only Claude Code asks:

| Case | On the Flipper |
|---|---|
| `permission_wait_s` is `0` | The row shows `Allow <tool>?` with the Needs you alert. |
| The request comes from a subagent (it has an `agent_id`) | The row shows `Allow <tool>?` with the Needs you alert. The hook returns immediately, because Claude Code shows no prompt while the hook waits. |
| The request detail is larger than 48 KiB as JSON | The row shows `Allow <tool>?` with the Needs you alert. |
| The tool is `AskUserQuestion` or `ExitPlanMode` | The `PermissionRequest` hook sends nothing, because the answer is not a yes or no. The `Notification` hook shows Needs you. |

`permission_wait_s` sets how long the question waits (default 600, 0 to 600). Change it with `flipper-bridge hooks install --permission-wait N` or in [config.json](../usage/settings.md#daemon-settings-configjson), then run `flipper-bridge setup`. The hook timeout in `settings.json` is that wait plus 30 seconds.

:::info
The Flipper shows only one question at a time. New messages for that row wait until you answer.
:::

### Stats

On `UserPromptSubmit`, `PreToolUse`, `Stop` and `Notification`, the hook reads the last 1 MB of the transcript and sends these keys:

| Key | Meaning |
|---|---|
| `meta` | Context size of the last assistant message (`719k`). |
| `ctx_pct` | That size as a percentage of the context window. Sent only for `claude-` ids. |
| `model` | A short model name such as `opus 4.1`, at most 12 characters. |
| `tok` | Output tokens of the current turn. Sent only if the last 1 MB contains the full turn. |
| `turns` | Number of user prompts, up to 9999. Only `Stop` sends it, and only for transcripts up to 64 MB. |

For `ctx_pct`, the context window is 1,000,000 tokens if the model id has `1m` or the count is over 200,000. If not, it is 200,000 tokens.

### Status line

Plan usage and cost come from the status line, not from hooks.

```sh
flipper-bridge statusline install
flipper-bridge statusline show
flipper-bridge statusline uninstall
```

`install` sets `statusLine` in `~/.claude/settings.json` (backup: `settings.json.bak`). If you already have a status line, the bridge keeps it. The bridge stores your command after `--wrap`, runs it and prints its output. `uninstall` restores your status line.

| Status-line field | Stats tab row |
|---|---|
| `rate_limits.five_hour.used_percentage` | Plan 5h |
| `rate_limits.seven_day.used_percentage` | Plan week |
| `rate_limits.five_hour.resets_at`, `rate_limits.seven_day.resets_at` | The two reset rows |
| `cost.total_cost_usd` | Cost |
| `context_window.used_percentage` | Context |
| `model.display_name` | Model |

The status line does not add a row for an unknown session. An error in the bridge does not break the status line. The Cost value is the estimate from Claude Code for the session. It starts again after `/clear`.

:::info Plan numbers
Claude Pro, Max and Ultra accounts have plan numbers. The numbers are for the whole account and arrive after the first API response. API-key users do not get them.
:::

### Try one event

Send test events to the hook without Claude Code.

```sh
echo '{"hook_event_name":"SessionStart","cwd":"/path/to/my-app"}' | flipper-bridge hook
echo '{"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"npm test"},"cwd":"/path/to/my-app"}' | flipper-bridge hook
echo '{"hook_event_name":"SessionEnd","cwd":"/path/to/my-app"}' | flipper-bridge hook
```

The first command adds a row `my-app`. The last command removes it. No command prints output.

### Limits

These limits apply to the Claude Code hooks.

- With the link off ([`disconnect`](../usage/daemon.md#turn-the-link-off-and-on)), the hooks still update the rows in the daemon. Nothing goes to the Flipper until `connect`. A permission question returns immediately.
- After `flipper-bridge uninstall`, the hooks of open sessions do nothing.
- The daemon keeps the prompt excerpt, tool arguments and answers in memory and in `sessions.json`. See [Security](security.md).

## Cursor

The Cursor hooks show each Cursor conversation as a row on the Flipper. They use the same daemon and the same type of row as [Claude Code](#claude-code). They do not need the MCP server. See [MCP](../usage/mcp.md).

### Turn it on

`flipper-bridge setup` writes the hooks when `~/.cursor` exists. `flipper-bridge uninstall` removes them. `flipper-bridge` has no subcommand for the Cursor hooks. To manage only the Cursor hooks, run the module from a clone.

```sh
uv run python -m bridge.hooks_cursor install
# print the entries without writing
uv run python -m bridge.hooks_cursor show
uv run python -m bridge.hooks_cursor uninstall
```

`install` adds its entries to `~/.cursor/hooks.json` (backup: `hooks.json.bak`). It keeps the entries of other tools. If `hooks.json` is not valid JSON, `install` reports it and does not change it. Only new sessions use the change. To add the hooks to one project only, copy the `hooks` object from `show` into `<project>/.cursor/hooks.json`.

Each entry runs `"<python>" -P -m bridge.hooks_cursor <event>` with a 20 second timeout. If you install from a clone, the command starts with `PYTHONPATH=<clone>`. If you move the clone, run `install` again. With the link off, the hooks still update the rows in the daemon. The Flipper gets the rows on `connect`.

### What Cursor shows

The agent is `cursor`. The row key is `cursor:<conversation_id[:8]>`. The project is the first `workspace_roots` folder. The Info tab shows this folder as Folder. The Files and Diff tabs use this folder. Every call sends `model` for the Stats tab.

`install` writes 10 events. The feed comes from `postToolUse`. Therefore, a tool call shows after it runs.

| Event | On the Flipper | Hook prints |
|---|---|---|
| `sessionStart` | Idle, "Session open". | nothing |
| `beforeSubmitPrompt` | Running, "New task", the first 120 characters. | `{"continue": true}` |
| `postToolUse` | Running. The title and one detail line go to Feed. | nothing |
| `postToolUseFailure` | Feed line `x <tool>: <error>`. | nothing |
| `subagentStart` / `subagentStop` | Updates the Subs list. If `subagentStop` has a `summary` or a `description`, that text goes to Finished. | start: `{"permission": "allow"}` (with no output, Cursor denies the subagent) |
| `afterAgentResponse` | No change. The hook saves the answer text, and `stop` shows it as the Done body. | nothing |
| `preCompact` | Stats only: context percent and model. | nothing |
| `stop` | The row shows how the turn ended. | nothing, or the follow-up |
| `sessionEnd` | Row removed. | nothing |

The `stop` event gives these results:

- `completed`: the row shows Done.
- `aborted`: the row shows "Stopped".
- `error`: the row shows Failed.
- If a saved message waits, the hook returns it as `followup_message`.

For a subagent, the hook uses only `subagentStart` and `subagentStop`. It ignores all other events from inside the subagent.

Old `hooks.json` entries for `preToolUse`, `beforeShellExecution`, `beforeMCPExecution`, `beforeReadFile` and `afterFileEdit` still get an immediate reply, but they do not change the row.

### Permissions

Cursor asks for permission on the computer, as it does without the bridge. The hooks never put a permission question on the Flipper, and `permission_wait_s` does not apply. A [badge rule](../usage/nfc.md#approve-commands-with-a-badge) never matches Cursor.

If a call to the daemon fails, the hook prints a fallback, logs one line to stderr and exits 0. It never exits 2, because Cursor reads 2 as deny.

| Event | Fallback |
|---|---|
| `subagentStart`, `preToolUse`, `beforeReadFile` | `{"permission": "allow"}` |
| `beforeShellExecution`, `beforeMCPExecution` | `{"permission": "ask"}` |
| `beforeSubmitPrompt` | `{"continue": true}` |
| any other | nothing |

### Limits

The hooks cannot read a Cursor transcript. Therefore, there is no token count and no plan usage. The context bar comes only from `preCompact`. The status line is a Claude Code feature.

The Cursor hook accepts an optional event name argument. It uses the argument if the JSON has no `hook_event_name`. It ignores `--timeout`.

### Try one event

Run these commands from the root of a clone.

```sh
echo '{"hook_event_name":"sessionStart","workspace_roots":["/path/to/my-app"]}' | .venv/bin/python3 -m bridge.hooks_cursor sessionStart
echo '{"hook_event_name":"sessionEnd","workspace_roots":["/path/to/my-app"],"reason":"closed"}' | .venv/bin/python3 -m bridge.hooks_cursor sessionEnd
```

The first command adds a row `my-app`. The second command removes it. They print nothing. `flipper-bridge log` shows what the daemon did.

## pi

The pi extension shows each pi session as a row on the Flipper. The extension is one TypeScript file, `bridge/pi/flipper-bridge.ts`. It runs inside pi and connects to the daemon socket. Rows and alerts work the same as for [Claude Code](#claude-code).

### Turn it on

`flipper-bridge setup` installs it when pi is on the computer (a `~/.pi/agent` folder or a `pi` command). To manage only the extension, use these commands:

```sh
flipper-bridge pi install
flipper-bridge pi show
flipper-bridge pi uninstall
```

`install` adds the extension's path to `extensions` in `~/.pi/agent/settings.json` (`PI_CODING_AGENT_DIR` moves the folder). It also runs `pi mcp add flipper --url http://127.0.0.1:8420/mcp`, unless you pass `--no-mcp`.

New pi sessions load the extension. A session that already runs loads it after `/reload`.

### What pi shows

The agent is `pi`, the project is pi's working folder, and the row key is `pi:<session id[:8]>`.

| pi event | Flipper | Quiet |
|---|---|---|
| `session_start` | Idle, "Session open". Not sent on `/reload`. | yes |
| `before_agent_start` | Running, "New task", the first 120 characters. Skipped for a message from the Flipper. | yes |
| `tool_execution_start` | Running. The title is the tool name. One detail line goes to Feed. | yes |
| `tool_execution_end` with an error | Feed line `x <tool>: <error>`. | yes |
| `ui_prompt_start` | Idle, "Needs you" and the dialog title. A pi extension asks a question, and pi waits for the answer. | no |
| `ui_prompt_end` | Back to "Working". | yes |
| `session_before_compact` | "Compacting". | yes |
| `session_compact`, `model_select` | Stats only. | yes |
| `agent_settled` | The row shows how the run ended. | no |
| `session_shutdown` | Row removed on quit, `/new`, `/resume`, `/fork`. `/reload` keeps the row. | |

The `agent_settled` event gives these results:

- After a normal end, the row shows Done with the answer.
- After Escape, the row shows "Stopped".
- After a provider error, the row shows Failed with the error.
- If a saved message waits after a normal end, the message starts the next turn instead of Done.

### Differences from the hooks

The pi extension differs from the Claude Code and Cursor hooks in these ways.

- **Saved messages do not wait for the end of a turn.** The extension asks the daemon for a message every 2 seconds (`FZ_PI_POLL_MS`). In an idle session, a message starts a turn. In a running session, it redirects the current turn. Claude Code and Cursor accept a message only when a turn ends.
- **Stats come from pi:** Context, Model, Cost, Turn output and Turns. The extension does not read a transcript.
- **No permission question** goes to the Flipper. `permission_wait_s` does not apply, and a [badge rule](../usage/nfc.md#approve-commands-with-a-badge) never matches. An agent can still call `flipper_ask` over [MCP](../usage/mcp.md).

### When the daemon is down

pi works as usual, but the Flipper has no row. The extension ignores errors, and each call has a limit of 5 seconds. When a session starts, pi waits at most 5 seconds for the daemon. When a turn ends or you quit pi, it waits at most 3 seconds.

If no daemon listens on the socket when a session starts, the extension starts the daemon one time. It does this only from a clone. If you installed with `uv tool`, the login service keeps the daemon running. With the link off ([`disconnect`](../usage/daemon.md#turn-the-link-off-and-on)), nothing reaches the Flipper. The Flipper gets the rows on `connect`.
