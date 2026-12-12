---
title: Cursor
sidebar_label: Cursor
description: Install Cursor hooks so each agent conversation is a row on the Flipper.
---

# Cursor

Cursor hooks are the counterpart of the [Claude Code hooks](claude-code.md): the same daemon, the same row model, the Cursor cube instead of the Claude mark. The agent does not need MCP for the row to appear. MCP is optional and separate. [MCP](mcp.md).

Cursor runs each entry in `hooks.json` as its own process. The event JSON is on stdin. Cursor reads one JSON object on stdout, if the hook prints one.

`bridge/hooks_cursor.py` is that process for every event. It talks to the same daemon socket as the Claude hooks. The shared path (fire-and-forget, the blocking ask, the outbox) is [How a turn runs](how-a-turn-runs.md).

`handle` returns the object to print, or `None` for silence. `main` prints it and `sys.exit(0)`. On any exception it prints that event's `FALLBACK` and still exits 0.

Exit 2 would be deny, so a traceback must not be the exit code. `subagentStart` is in `FALLBACK` as `{"permission": "allow"}`, which is what Cursor does with no hook, and a dead bridge does not block the agent.

## Install

`flipper-bridge setup` writes these hooks when a `~/.cursor` folder exists, and refreshes them after an update. `flipper-bridge uninstall` removes them. Cursor is not a `flipper-bridge` subcommand: to install, show or remove only the Cursor hooks, run the module from a clone of the repository, so the command written into `hooks.json` points at the clone's `.venv/bin/python3`:

```sh
uv run python -m bridge.hooks_cursor install
# print the entries without writing them
uv run python -m bridge.hooks_cursor show
# removes only this project's entries
uv run python -m bridge.hooks_cursor uninstall
```

`install` creates `~/.cursor/hooks.json` or merges into it, and keeps a backup at `hooks.json.bak`.

- Other tools' entries stay. Entries whose command contains `bridge.hooks_cursor` are replaced.
- A `hooks.json` that is not valid JSON is left alone and reported.
- New agent sessions pick the change up.
- While the link is off ([`flipper-bridge disconnect`](daemon.md#turn-the-link-off-and-on)), the hooks still run but nothing is sent. The rows are remembered and shown when you reconnect.

Each entry runs:

```
"<python>" -P -m bridge.hooks_cursor <event>
```

`-P` keeps the working directory off Python's import path, so a project with its own `bridge` folder cannot shadow the package. With a `uv tool` install, `<python>` is the interpreter of the tool's environment. From a clone the entry is prefixed with `PYTHONPATH=<clone>`: run `install` again after moving the clone or recreating `.venv`.

Every entry has a hook timeout of 20 seconds. No entry asks a permission question. 
For one project instead of your user, copy the `hooks` object from `show` into `<project>/.cursor/hooks.json`.

## What shows on the Flipper

`agent` is `cursor`. `project` is the folder name of the first `workspace_roots` entry (then `CURSOR_PROJECT_DIR`, the payload `cwd`, the hook's directory). Every event sends that path as `cwd`, so a restarted daemon relearns the folder at the next hook.

Info shows it as Folder. Files and Diff open it read-only.

`sid` is `cursor:<conversation_id[:8]>`, or `cursor:<folder>` when there is no conversation id. One row per Cursor conversation.

Every call also sends `model`, from the payload's `model_id` or `model`, for the Stats tab.

`install` writes 10 events: `sessionStart`, `beforeSubmitPrompt`, `postToolUse`, `postToolUseFailure`, `subagentStart`, `subagentStop`, `afterAgentResponse`, `preCompact`, `stop`, and `sessionEnd`. The feed comes from `postToolUse`, not from a separate read or edit hook, so a tool call shows after it has run.

| Event | On the Flipper | Hook prints |
|---|---|---|
| `sessionStart` | Idle, "Session open", "Waiting for a task". `ev=session`. | nothing |
| `beforeSubmitPrompt` | Running, "New task", first 120 characters of `prompt`. `ev=task`. | `{"continue": true}` |
| `postToolUse` | Running. Title and one detail line join the Feed. `ev=tool`. | nothing |
| `postToolUseFailure` | A feed line `x <tool>: <error>`, from `error_message`. `ev=tool`. | nothing |
| `subagentStart` / `subagentStop` | The Subs list. The id is `subagent_id` (else `tool_call_id`), the name is `subagent_type`. A stop with a `summary` is kept as finished text. | start prints `{"permission": "allow"}`. A stop prints nothing. Silence on start would deny the subagent. |
| `afterAgentResponse` | Nothing yet. The text is saved and becomes the Done body on `stop`. | nothing |
| `preCompact` | Stats only: context percent (`context_usage_percent`) and model, when present. No new row. | nothing |
| `stop` | By `status`: `completed` → Done; `aborted` → "Stopped" / done; `error` → Failed. The body is the saved reply when there is one. A queued message returns `followup_message` and shows "Message" quietly (`ev=task`). | nothing, or the follow-up |
| `sessionEnd` | Row removed. The saved reply file is deleted. | nothing |
| anything else | Idle, title = the event name. Quiet, no `ev`, so no alert. | nothing |

`preToolUse`, `beforeShellExecution`, `beforeMCPExecution`, `beforeReadFile` and `afterFileEdit` are not installed. If an older `hooks.json` still calls them, the hook answers at once and does not update the row: allow for `preToolUse` and `beforeReadFile`, `{"permission": "ask"}` for shell and MCP, nothing for `afterFileEdit`. `postToolUse` is the feed.

Quiet updates are fire-and-forget, same as Claude Code.

### Permissions

Cursor asks on the computer, as it does without the bridge. The hooks never put a permission question on the Flipper: Cursor's shell hook fires for every command, also the ones Cursor runs without asking, so the Flipper asked far too often. `permission_wait_s` is a Claude Code setting and does nothing here.

The bridge installs no hook that decides a tool call. Cursor takes only allow or deny from a `preToolUse` hook and refuses the call on `ask`, so the bridge does not use that event. `postToolUse` runs after the call and prints nothing.

`subagentStart` prints allow, which is what Cursor does with no hook. When a call to the daemon fails, the hook prints that event's fallback, logs one line to stderr, and exits 0:

| Event | Fallback |
|---|---|
| `subagentStart`, `preToolUse`, `beforeReadFile` | `{"permission": "allow"}` |
| `beforeShellExecution`, `beforeMCPExecution` | `{"permission": "ask"}` |
| `beforeSubmitPrompt` | `{"continue": true}` |
| any other | nothing |

The hook never exits 2, which Cursor reads as deny.

Cursor writes no transcript the hooks can read, so a Cursor session has no token count and no plan usage. The context bar comes only from `preCompact`. The status line is a Claude Code feature.

## Options

| Option | Default | Meaning |
|---|---|---|
| event (positional) | from stdin | Fallback when the JSON has no `hook_event_name`. The payload wins when both are present. |
| `--timeout N` | none | Ignored. An older `hooks.json` passes it; the hook skips it so it never fails on it. |

## Try one event

```sh
# a row appears
echo '{"hook_event_name":"sessionStart","workspace_roots":["/path/to/my-app"]}' | .venv/bin/python3 -m bridge.hooks_cursor sessionStart
# a tool call that has run
echo '{"hook_event_name":"postToolUse","workspace_roots":["/path/to/my-app"],"tool_name":"Shell","tool_input":{"command":"npm test"}}' | .venv/bin/python3 -m bridge.hooks_cursor postToolUse
# the turn ends
echo '{"hook_event_name":"stop","workspace_roots":["/path/to/my-app"],"status":"completed","loop_count":0}' | .venv/bin/python3 -m bridge.hooks_cursor stop
# the row goes
echo '{"hook_event_name":"sessionEnd","workspace_roots":["/path/to/my-app"],"reason":"closed"}' | .venv/bin/python3 -m bridge.hooks_cursor sessionEnd
# what the daemon did
flipper-bridge log
```

Run them from the root of a clone. `postToolUse` and `sessionStart` print nothing. The row `my-app` appears after the first and goes after the last.
