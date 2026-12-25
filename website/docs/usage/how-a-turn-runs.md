---
title: How an agent turn runs
sidebar_label: How an agent turn runs
description: What happens when a hook runs, when the Flipper asks for permission, when an agent gets a saved message, and when an agent asks a question through MCP.
---

# How an agent turn runs

A hook is a short-lived process. The agent starts it for each event and writes one JSON object to its stdin. The hook sends the event to the daemon. If there is an answer for the agent, the hook prints it. Then the hook exits. The hook never opens Bluetooth, because the daemon holds the Bluetooth link.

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

Three adapters use the socket: `python -P -m bridge.cli hook` (Claude Code), `python -P -m bridge.hooks_cursor` (Cursor), and the pi extension. The pi extension writes to the socket from inside pi. An AI agent that uses MCP over HTTP does not use the socket. For that agent, the daemon calls `BridgeDevice` directly. See [MCP server](../architecture/mcp.md). For the event tables, see [Agent hooks](../architecture/agent-hooks.md).

## The hook process

`-P` keeps the working directory off Python's import path, so a `bridge` folder in your project cannot replace the package. If you install from a clone, the command includes `PYTHONPATH=<clone>`. This is necessary because the hook runs in the folder of the agent, and macOS can hide the `.pth` files of the venv.

:::info The hook never fails the agent
The hook replaces bad JSON with `{}`. On an error, it prints one line to stderr and exits 0. If the daemon does not answer in 15 seconds, the hook stops. A permission question has a longer limit. On an error, the Cursor hook also prints the fallback for that event. The hook never exits 2, because Cursor reads 2 as deny.
:::

Cursor also runs the commands in `~/.claude/settings.json`. Therefore, the Claude hook ignores a call if the payload has `cursor_version` or if `CURSOR_VERSION` is set.

## Finding the daemon

The client writes one line to `~/.config/flipper-agent-bridge/bridge.sock` and waits for one reply line. If no daemon answers there, the client starts `python -m bridge.daemon` and waits up to 20 seconds for it. There is one exception: if the login service is installed, the client starts nothing and waits for launchd to start the daemon. If the bridge is not set up, the client returns an error. A call that waits for its result also waits for the Bluetooth connection.

## Calls that wait and calls that do not

Most hook updates set `fire` and `quiet`. With `fire`, the daemon updates its memory and answers `{"queued": true}` immediately. It sends the data over Bluetooth in the background. If the send fails, the daemon writes the error to the log.

With `quiet`, the row changes, but the Flipper does not open the session. The Flipper can still give a signal. The message has an `ev` value (`tool`, `task`, `session`), and the alert level for that event applies.

The hook waits for the result of these calls:

| Call | Who | Why |
|---|---|---|
| `ask` | Claude `PermissionRequest` | The button press is the result. |
| `notify` without `fire` | Claude `Notification` | The hook ends after the Flipper gets the message. |
| `outbox_pop` | Claude `Stop`, Cursor `stop` | The result is the next saved message. If there is one, the agent continues with it. |
| `remove` | `SessionEnd` / `sessionEnd` | The daemon removes the row before it answers. The call returns even if the daemon cannot reach the Flipper. |

During `ask`, the daemon monitors the socket. If the hook process exits, the daemon cancels the question and removes it from the Flipper. The log shows `asker gone`.

## One tool call

`PreToolUse` sends the tool name and `tool_input`. The title is the tool name, cut to 40 characters. The Flipper shows `mcp__server__name` as `name`. The feed line has at most 80 characters. It comes from the first of these fields that exists: `description`, `command` (without a `cd <dir> &&` at the start), the file name, `pattern`, `url`, `query`, `prompt`.

The hook sends a quiet, fire-and-forget `notify` with `state=running`, `activity=true` and `ev=tool`. The daemon keeps the last 4 feed lines for each session. It sends them oldest first, and each one starts with `> `. A later hook message without `activity` clears them. `flipper_notify` does not change them.

Cursor's `postToolUse` does the same after the tool runs.

## One permission

Claude Code's `PermissionRequest` runs `bridge.cli hook --timeout <permission_wait_s>` (default 600, 0 to 600). The hook timeout is that wait plus 30 seconds. The Flipper does not ask in these cases, and you answer in Claude Code:

- **The wait is `0`, the request comes from a subagent, or its detail is larger than 48 KiB.** The hook sends one `notify` with the title `Allow <tool>?` and the state idle, and exits. The Flipper shows the Needs you alert.
- **The tool is `AskUserQuestion` or `ExitPlanMode`.** The hook sends nothing. The `Notification` hook shows Needs you.

In all other cases, the hook calls `ask` with the title `Allow <tool>?` and the options Allow and Deny. The body comes from `command`, `file_path`, `description` or the full tool input. The daemon remembers the row, shows the question and waits. By default, the Flipper gives a double magenta blink, a double buzz and a sound, and turns on the backlight. The terminal asks at the same time. If the question matches a badge rule, the Flipper shows "Tap badge to approve" instead of the options.

| Ending | Row | Hook prints |
|---|---|---|
| OK on Allow | "Answered" | `behavior: allow` |
| OK on Deny | "Answered" | `behavior: deny`, "Denied from the Flipper" |
| Back | "Dismissed" | nothing |
| The wait ends | The previous row returns | nothing |
| You answer in the terminal | The previous row returns | nothing (Claude Code stops the hook) |

After Back or a timeout, the terminal prompt stays open. While the question is open, the daemon holds any `notify` for the same row. A button answer deletes the held message. After a timeout, the Flipper shows it. If the hook stops, the daemon restores the row and deletes the held message.

Cursor and pi do not put permission questions on the Flipper. They ask on the computer.

## One question from an agent

An AI agent asks its own question with the MCP tool `flipper_ask`. No hook sends this question. Over HTTP, the daemon calls `BridgeDevice.ask` directly. Over stdio, `python -m bridge.mcp_server` sends an `ask` to the socket.

The tool sends no `sid`. The daemon uses the newest row with the same `agent` and `project`. If there is none, it creates a row. The tool call waits until one of these events:

| Ending | The tool returns |
|---|---|
| OK on an option | `index` 0 to 3 and the `label` of the option |
| Back | `index: -1`, `timed_out: false` |
| `timeout_s` ends (default 120) | `index: -1`, `timed_out: true`. The previous row returns. |
| The link is off | `index: -1`, `timed_out: true`, `paused: true`, immediately |
| An agent has another Flipper app open | `index: -1`, `timed_out: true`, `busy: true`, immediately |
| The Flipper is away, the link drops or the app closes | An error with the reason |

For how to use the tool, see [Let an agent ask you a question](../usage/ask-a-question.md). For its arguments, see [MCP tools](../reference/mcp-tools.md).

## A turn ends

On the Queue tab, you can send a [saved message](saved-messages.md) to the agent. When you confirm it, the app sends `op=send`. The daemon keeps the newest 8 messages for each session. The Feed shows `< text (queued)`, or `(queued for its next turn)` if the agent is idle. For pi, it shows `(sending)`.

:::info
The bridge does not type into the terminal, and **hooks cannot start a turn**. In an idle session, the message waits until the next turn ends.
:::

The pi extension can start a turn. It asks the daemon for a message every 2 seconds. See [pi](../architecture/agent-hooks.md#pi).

When the turn ends, the Stop hook calls `outbox_pop`.

- **A message waits.** The Claude Code hook prints `{"decision": "block", "reason": "<message>"}`, and the agent continues with that text. The hook sends a quiet "Message" update (`ev=task`) instead of Done. The Cursor hook prints `{"followup_message": "<message>"}`.
- **No message waits.** The Claude Code hook sends `state=done` with the answer. The answer is `last_assistant_message`. If that field is empty, it is the last assistant text in the transcript. If there is no text, it is "Turn finished. Waiting for you." The hook removes code blocks, markdown marks and blank lines, then cuts the text to 600 characters. The Done update is not quiet. The state icon changes and the alert plays. The Open alerts setting controls whether the session opens.

The `stop` payload of Cursor has no answer text. The `afterAgentResponse` hook saves the answer text to `~/.config/flipper-agent-bridge/cursor-replies/<conversation>.txt`. The `stop` hook shows it as the Done body and deletes the file. `sessionEnd` deletes the file if it is still there.

If `background_tasks` in `Stop` has no subagent or teammate, the daemon clears the session's running subagents. `SessionEnd` removes the row, the feed, the saved messages that wait and both subagent lists.

## Stats and the status line

On `UserPromptSubmit`, `PreToolUse`, `Stop` and `Notification`, the Claude hook adds stats from the last 1 MB of the transcript: `meta`, `ctx_pct`, `model` and `tok`. `Stop` also counts `turns` in the full transcript, up to 64 MB. Every call sends `cwd`. If a value is missing, the Flipper keeps the previous value. The keys are in [Claude Code](../architecture/agent-hooks.md#stats).

The status line uses a different command, `python -P -m bridge.cli statusline`. It sends a `stats` op and does not wait for the result. The op has the plan usage, the time until each reset, the cost, the context percent and the model. It updates only a session that the daemon knows. It never creates a row. The bridge cannot read Cursor transcripts, and Cursor sends no plan usage or cost.

## Subagents

`SubagentStart` sends a `subagent` op with an id and name. The daemon keeps a list of running subagents for each session. It sends the first 4 names and the count to the Flipper. The tab label is `Subs(N)`. `SubagentStop` removes the id and adds the final text to Finished. Finished keeps 3 entries of up to 120 characters, newest first. The daemon deletes entries older than one hour. If a session has an open question, the daemon updates only its own memory. Thus, the question keeps its options.

An event from a subagent has an `agent_id`. The hook also handles `PreToolUse`, `PostToolUseFailure`, `PermissionRequest` and `Notification` from a subagent. It ignores all other subagent events. A subagent's `PreToolUse` refreshes Subs and adds no feed line. Its permission request shows only the Needs you alert on the Flipper. You answer it in Claude Code, because Claude Code shows no prompt while the hook waits.

## Updates through MCP

An AI agent can also update a row with the MCP tool `flipper_notify`. Over HTTP, the call goes directly to `BridgeDevice` and does not use the socket. It changes the same row as the hooks if `agent` and `project` match. It sends no `sid`, `quiet`, `ev` or `activity`. Therefore, it does not add to the feed. It can give a signal and open the session on the screen.
