---
title: pi
sidebar_label: pi
description: Install the pi extension so each pi coding agent session is a row on the Flipper.
---

# pi

The pi extension is the counterpart of the [Claude Code hooks](claude-code.md): the same daemon, the same row model, a π mark on the row. pi has no hook commands; it loads extensions into its own process. So the adapter is one TypeScript file, `bridge/pi/flipper-bridge.ts`, that talks to the daemon socket itself. No process starts per event.

Checked with pi 1.5.2 (`@earendil-works/pi-coding-agent`).

## Install

`flipper-bridge setup` installs it when pi is on the machine (a `~/.pi/agent` folder or a `pi` command), and again after an update. On its own:

```sh
flipper-bridge pi install
flipper-bridge pi show
flipper-bridge pi uninstall
```

`install` does two things:

1. It adds the extension's path to the `extensions` list in `~/.pi/agent/settings.json` (`PI_CODING_AGENT_DIR` moves that folder). Other entries stay, an older path of ours is replaced, and the old file is kept as `settings.json.bak`.

   The path points into the installed package (or into the clone), so an update changes the extension. Run `install` again after moving a clone.
2. It registers the bridge's MCP server with pi: `pi mcp add flipper --url http://127.0.0.1:8420/mcp`, which writes `~/.pi/agent/mcp.json`. Skipped when it is already there, with `--no-mcp`, or without a `pi` command. pi's built-in MCP support and `pi-mcp-adapter` both read that file.

New pi sessions pick the extension up; a running one after `/reload`. To try it for one run without installing: `pi -e bridge/pi/flipper-bridge.ts`.

## What each event shows

`agent` is `pi`. `project` is the folder name of pi's working directory. `sid` is `pi:<session id[:8]>`, so there is one row per pi session.

Without a session id it is `pi:<project>`. Every call carries `cwd`, so Files and Diff work.

| pi event | Flipper | Quiet |
|---|---|---|
| `session_start` | Idle, "Session open", "Waiting for a task". `ev=session`. Not sent on `/reload`. | yes |
| `before_agent_start` | Running, "New task", the first 120 characters of the prompt. `ev=task`. Skipped for a message from the Flipper, which already shows "Message". | yes |
| `tool_execution_start` | Running. The tool's name is the title, one detail line joins the Feed. `ev=tool`. | yes |
| `tool_execution_end` with an error | `x <tool>: <error>` joins the Feed. | yes |
| `ui_prompt_start` | Idle, "Needs you", the dialog's title (or "Check the terminal"). pi waits on a question from an extension (a permission gate, a confirm). | no |
| `ui_prompt_end` | Running, "Working", when pi is not idle. | yes |
| `session_before_compact` | Running, "Compacting", "Summarising the conversation". | yes |
| `session_compact`, `model_select` | Stats only. | yes |
| `agent_settled` | First a waiting Queue message, if any: it runs as the next turn. Else Done with the answer; "Stopped" after Escape; Failed with the provider's error. | no |
| `session_shutdown` | The row goes on quit and on `/new`, `/resume`, `/fork` (the new session gets its own row). `/reload` keeps it. | |

The extension listens to `agent_settled`, not `agent_end`: pi may still retry or compact after `agent_end`, and Done must mean pi stopped.

## What pi does better than hooks

- **A message from the Flipper arrives at once.** The extension asks the daemon for the session's outbox every 2 seconds (`FZ_PI_POLL_MS` changes that). A message you pick on the Queue tab starts a turn in an idle pi session and steers a running one (it is delivered after the current tool calls). Claude Code and Cursor only take a message when a turn ends.
- **Stats come from pi itself.** `Context` (the bar) and `Context tokens` as used/limit (for example `11k/200k`) from `ctx.getContextUsage()`, `Model` from the active model, `Cost` as the sum of the session's message costs (a resumed session starts from what it already spent), `Turn output` and `Turns`. No transcript is read.
- **Needs you.** The row says so while pi waits on a dialog.

pi has no permission prompts of its own, so the extension puts no permission question on the Flipper. `permission_wait_s` is a Claude Code setting and does nothing here. An agent can still ask you through the MCP tool `flipper_ask`.

## When the daemon is down

Every daemon call is fire-and-forget with a 5 second limit, counted from when the call is made, and every handler swallows its errors, so pi works as before and only the row is missing.

- The end of a turn and quitting pi wait for the daemon at most 3 seconds.
- The extension registers nothing on `tool_call`, the one event where a failing handler blocks the tool.

When nothing listens on the socket at session start, the extension starts the daemon once (from a clone: `.venv/bin/python3 -m bridge.cli daemon start`) and sends the row again. While the daemon answers, pi's footer shows `flipper`. That start works from a clone only (it needs the clone's `.venv`): with a `uv tool` install, the login service that `flipper-bridge setup` installs keeps the daemon running.

While the link is off ([`flipper-bridge disconnect`](daemon.md#turn-the-link-off-and-on)), the extension still runs but nothing is sent to the Flipper. The rows are remembered and shown when you reconnect.

## Tests

`tests/test_hooks_pi.py` covers the settings.json install, and runs the extension under Node (22.18 or newer) with a fake pi against a fake daemon socket: it checks every row above, the stats keys and the message from the Flipper. Without a new enough Node that one test is skipped.
