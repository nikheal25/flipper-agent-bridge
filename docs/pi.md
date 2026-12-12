# pi coding agent

The pi extension is the counterpart of the Claude Code hooks: the same daemon, the same row model, a π mark on the row. pi has no hook commands; it loads extensions into its own process. So the adapter is one TypeScript file, `bridge/pi/flipper-bridge.ts`, that talks to the daemon socket itself, and no process starts per event.

Checked with pi 1.5.2 (`@earendil-works/pi-coding-agent`).

## Install

`flipper-bridge setup` installs the extension when pi is on the machine (a `~/.pi/agent` folder or a `pi` command), and again after you update. To install it alone, or to look at what it writes:

```sh
# install the extension (and register the MCP server with pi)
flipper-bridge pi install

# print the `extensions` entry that install adds, without writing it
flipper-bridge pi show

# try it for one run, without installing (from a clone)
pi -e bridge/pi/flipper-bridge.ts
```

You should see `installed the Flipper extension in ~/.pi/agent/settings.json (backup: settings.json.bak). New pi sessions pick it up; a running one after /reload.` (with your home folder in the path), then one line about the MCP server.

`install` does two things:

1. It adds the extension's path to the `extensions` list in `~/.pi/agent/settings.json`.
   - The `PI_CODING_AGENT_DIR` environment variable moves that folder.
   - Other entries stay, an older path of ours is replaced, and the old file is kept as `settings.json.bak`.
   - A `settings.json` that is not valid JSON is left alone: the command prints the error and exits 1.
2. It registers the bridge's MCP server with pi: `pi mcp add flipper --url http://127.0.0.1:8420/mcp`, which writes `~/.pi/agent/mcp.json`.
   - This is skipped when a `flipper` server is already there, with `--no-mcp`, or without a `pi` command on your `PATH`.
   - pi's built-in MCP support and `pi-mcp-adapter` both read that file.
   - When `pi mcp add` fails, the command prints `flipper pi: MCP server not registered: <reason>` and exits 1.

New pi sessions pick the extension up; a running one after `/reload`.

## Update

The path in `settings.json` points at the extension file inside the installed package (or inside your clone). After an update, run `flipper-bridge setup`: it writes the new path and updates the rest. Running pi sessions pick it up after `/reload`.

## Uninstall

```sh
flipper-bridge pi uninstall
```

This removes only our entry from the `extensions` list (and the list itself when nothing else is in it), with a backup in `settings.json.bak`. It creates no file when there is none. It leaves the MCP registration in place: to remove it, delete the `flipper` entry under `mcpServers` in `~/.pi/agent/mcp.json`.

`flipper-bridge uninstall` removes the extension, pi's MCP entry (only when its URL is the bridge's) and everything else the bridge installed in one go.

## While the link is off

After `flipper-bridge disconnect` the extension still runs, but nothing is sent to the Flipper:

- The rows are remembered and shown again after `flipper-bridge connect`.
- A permission question goes straight to the agent's own prompt. An MCP `flipper_ask` returns at once with `timed_out` and `paused` set, which means the question was not shown.
- MCP tools that need the Flipper itself answer with an error that says `the link is off: run flipper-bridge connect`.
- `flipper-bridge uninstall` removes the extension for good.

## What each event shows

`agent` is `pi`, and `project` is the folder name of pi's working directory. `sid` is `pi:<first 8 characters of the session id>` (`pi:<folder>` when pi gives no id), so there is one row per pi session. Every call carries `cwd`, so the Files and Diff tabs work.

| pi event | Flipper | Quiet |
|---|---|---|
| `session_start` | Idle, "Session open", "Waiting for a task". `ev=session`. Not sent on `/reload`. | yes |
| `before_agent_start` (a user prompt) | Running, "New task", the first 120 characters of the prompt. `ev=task`. Not sent for a message from the Queue tab, which already shows as "Message". | yes |
| `tool_execution_start` | Running. The tool's name is the title, and one detail line joins the Feed (the same rules as the Claude Code hooks). `ev=tool`. | yes |
| `tool_execution_end` with an error | `x <tool>: <error>` (cut to 80 characters) joins the Feed. `ev=tool`. | yes |
| `ui_prompt_start` | Idle, "Needs you", with the dialog's title (or "Check the terminal") as the body. pi waits on a question from an extension (a permission gate, a confirm). The Needs you event. | no |
| `ui_prompt_end` | Running, "Working", when pi is still busy. | yes |
| `session_before_compact` | Running, "Compacting", "Summarising the conversation". | yes |
| `session_compact`, `model_select` | Stats only. | yes |
| `agent_settled` | Done with the answer (tidied like a Claude answer, 600 characters; "Turn finished. Waiting for you." when there is none). "Stopped" with "Aborted. Waiting for you." after Escape. Failed with the provider's error message ("Ended with an error." when there is none). When a message from the Queue tab waits, pi takes it instead and no Done is sent. | no |
| `session_shutdown` | The row goes on quit and on `/new`, `/resume`, `/fork` (the new session gets its own row). `/reload` keeps it. | |

The extension listens to `agent_settled`, not `agent_end`: pi may still retry or compact after `agent_end`, and Done must mean pi stopped.

## What pi does better than hooks

- **A message from the Flipper arrives at once.** The extension asks the daemon for the session's outbox every 2 seconds (`FZ_PI_POLL_MS` changes it). A message you pick on the Queue tab starts a turn in an idle pi session, and steers a running one (pi delivers it after the current tool calls). The Feed shows `< <message> (sending)`, then `> <message>` under the title "Message". Claude Code and Cursor only take a message when a turn ends.
- **Stats come from pi itself.**
  - `Context` (the bar) and `Context tokens` as used/limit (for example `11k/200k`) come from `ctx.getContextUsage()`.
  - `Model` is the active model's id after its last `/`, up to 12 characters.
  - `Cost` is the sum of the session's message costs; a resumed session starts from what it already spent.
  - `Turn output` counts the output tokens since the last prompt, and `Turns` counts your prompts in the session.
  - No transcript is read.
- **Needs you.** The row says so while pi waits on a dialog.

pi has no permission prompts of its own, so the extension puts no permission question on the Flipper. `permission_wait_s` is a Claude Code setting and does nothing here. An agent can still ask you through the MCP tool `flipper_ask`.

## When the daemon is down

- Every daemon call is fire-and-forget with a 5 second limit, counted from when the call is made, and every handler swallows its errors. So pi works as before and only the row is missing.
- The end of a turn and quitting pi wait for the daemon at most 3 seconds.
- The extension registers nothing on `tool_call`, the one event where a failing handler blocks the tool.
- When nothing listens on the socket at session start, and the extension runs from a clone with a `.venv`, it starts the daemon once (`.venv/bin/python3 -m bridge.cli daemon start` in the clone) and sends the row again 4 seconds later. With a `uv tool` install it starts nothing: the login service that `flipper-bridge setup` installs starts the daemon at login.
- While the daemon answers, pi's footer shows `flipper`. The extension finds the daemon's socket in `~/.config/flipper-agent-bridge/` (`FZ_HOME` moves it).

## Tests

`tests/test_hooks_pi.py` covers the `settings.json` install. It also runs the extension under Node (22.18 or newer) with a fake pi against a fake daemon socket: it checks every row above, the stats keys and the message from the Flipper. Without a new enough Node that one test is skipped.
