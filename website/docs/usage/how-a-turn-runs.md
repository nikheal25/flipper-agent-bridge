---
title: How a turn runs
sidebar_label: How a turn runs
description: What actually runs when a hook fires, a permission waits, a queued message is delivered, or an MCP tool is called.
---

# How a turn runs

A hook is a short process. The agent starts it, writes one JSON object to its stdin, reads what it prints, and the process exits. It never opens Bluetooth: the daemon already holds the Flipper.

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

Three adapters use the socket: `python -P -m bridge.cli hook` (Claude Code), `python -P -m bridge.hooks_cursor` (Cursor), and the pi extension, which writes to the socket from inside pi. An HTTP MCP client does not: the daemon calls `BridgeDevice` itself ([MCP server](../architecture/mcp.md)). Event tables: [Agent hooks](../architecture/agent-hooks.md).

## The hook process

`-P` keeps the working directory off Python's import path, so a project with its own `bridge` folder cannot shadow the package. From a clone the command gets `PYTHONPATH=<clone>`, because the hook runs in the agent's directory and macOS can hide the venv's `.pth` files.

The hook never fails the agent. Bad JSON becomes `{}`. Any error prints one line to stderr and exits 0 (Cursor's hook prints that event's fallback first). It never exits 2, which Cursor reads as deny. A payload with `cursor_version`, or `CURSOR_VERSION` set, is ignored by the Claude hook, because Cursor also runs `~/.claude/settings.json` commands.

## Finding the daemon

The client writes one line to `~/.config/flipper-agent-bridge/bridge.sock` and waits for one reply line. If the socket is missing it starts `python -m bridge.daemon`, unless the login service plist exists. With the plist, launchd owns the daemon and the client waits up to 20 seconds. The first call of a daemon's life also waits for Bluetooth.

## Fire-and-forget and waiting calls

Most hook updates pass `fire` and `quiet`. The daemon updates its memory, schedules the Bluetooth push in the background and answers `{"queued": true}` at once. A failed push is logged after the hook exited.

`quiet` changes the row without moving the screen. The device may still blink, because the message carries `ev` (`tool`, `task`, `session`) and that event's alert level applies.

These calls wait for the daemon:

| Call | Who | Why |
|---|---|---|
| `ask` | Claude `PermissionRequest` | The button press is the result. |
| `outbox_pop` | Both Stop hooks | The hook must know whether to continue the agent. |
| `remove` | `SessionEnd` / `sessionEnd` | The row must be gone first. It returns even when the Flipper is unreachable. |

For `ask`, the daemon watches the socket. If the hook process exits, the question is cancelled and leaves the Flipper (log: `asker gone`).

## One tool call

`PreToolUse` sends the tool name and `tool_input`. The title is the tool name, cut to 40 characters (`mcp__server__name` shows as `name`). The detail is one line of at most 80 characters from the first field present: `description`, `command` (a leading `cd <dir> &&` removed), the file name, `pattern`, `url`, `query`, `prompt`.

The hook sends a quiet, fire-and-forget `notify` with `state=running`, `activity=true` and `ev=tool`. The daemon keeps the last 4 details per session and sends them oldest first, each starting `> `. A later notify without `activity` clears them. HTTP `flipper_notify` never touches them.

Cursor's `postToolUse` does the same after the tool has run.

## One permission

Claude Code's `PermissionRequest` runs `bridge.cli hook --timeout <permission_wait_s>` (default 600, 0 to 600). The hook timeout is that wait plus 30 seconds. With `0` the hook sends one `notify` (state idle, "Needs you") and exits, so the terminal asks.

Otherwise the hook calls `ask` with the title `Allow <tool>?`, the body from `command`, `file_path` or `description`, and the options Allow and Deny. The daemon remembers the row, shows the question (magenta, double blink, double buzz, backlight) and waits.

| Ending | Row | Hook prints |
|---|---|---|
| OK on Allow | "Answered" | `behavior: allow` |
| OK on Deny | "Answered" | `behavior: deny`, "Denied from the Flipper" |
| Back | "Dismissed" | nothing |
| The wait ends | The previous row returns | nothing |

On Back or timeout Claude uses its own prompt. While the question is open, a `notify` for the same row is held. A button answer drops it; a timeout shows it. If the hook dies, the daemon restores the row and drops the held message.

Cursor puts no permission question on the Flipper: it asks on the computer.

## A turn ends

You confirmed a Queue line, and the app sent `op=send`. The daemon appends it to that session's outbox (newest 8) and shows `< text (queued)`. Nothing is typed into the terminal; hooks cannot start a turn. pi can: it polls the outbox every 2 seconds ([pi](../architecture/agent-hooks.md#pi)).

When the turn ends, the Stop hook calls `outbox_pop`.

- **A line waits.** Claude Code prints `{"decision": "block", "reason": "<line>"}`, which continues the agent with that text, and sends a quiet "Message" update (`ev=task`) instead of Done. Cursor prints `{"followup_message": "<line>"}`.
- **The outbox is empty.** Claude sends `state=done` with the answer (`last_assistant_message`, else the transcript's last assistant text, else "Turn finished. Waiting for you."). Markdown is stripped, blank lines dropped, and the text cut to 600 characters. Done is not quiet: the badge changes, the alert plays, and the session may open (Open alerts decides).

Cursor's `stop` payload has no answer text. `afterAgentResponse` saves it to `~/.config/flipper-agent-bridge/cursor-replies/<conversation>.txt`, and `stop` uses it as the Done body. `sessionEnd` deletes it.

When `Stop` says no subagent or teammate is in `background_tasks`, the daemon clears the session's running subagents. `SessionEnd` removes the row, feed, outbox and both subagent lists.

## Stats and the status line

On `UserPromptSubmit`, `PreToolUse`, `Stop` and `Notification` the Claude hook attaches transcript stats (`meta`, `ctx_pct`, `model`, `tok`, `turns`, `cwd`), read from the last 1 MB of the transcript. Missing data leaves the device's previous value. The keys are in [Claude Code](../architecture/agent-hooks.md#stats).

The status line is a different command, `python -P -m bridge.cli statusline`. It sends a fire-and-forget `stats` op for plan windows, reset text, cost, context percent and model. It updates a session the daemon knows and never creates a row. Cursor has no transcript reader and sends no plan or cost.

## Subagents

`SubagentStart` sends a `subagent` op with an id and name. The daemon keeps running subagents per session and pushes the first 4 names and the count. The tab reads `Subs(N)`. `SubagentStop` removes the id and pushes the final text onto Finished (newest first, 3 kept, 120 characters). Entries older than an hour drop. A session in `ask` is updated in the daemon only, so the open question keeps its options.

Hook events with `agent_id` are ignored unless they are `SubagentStart`, `SubagentStop`, `PreToolUse`, `PostToolUseFailure`, `PermissionRequest` or `Notification`. A subagent's permission request still asks on the Flipper. Its `PreToolUse` refreshes Subs and adds no feed line.

## HTTP MCP is a different door

A `flipper_notify` over HTTP can change the same row when `agent` and `project` match, but it sends no `sid`, `quiet`, `ev` or `activity`. It builds no feed and may open the screen.
