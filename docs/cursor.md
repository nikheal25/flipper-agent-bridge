# Cursor hooks

With the Cursor hooks installed, every Cursor agent session registers itself on the Flipper and keeps its row up to date while it works (every tool call on the Feed, failures, subagents, the agent's answer on Done). Permission prompts stay in Cursor: the hooks put no question on the Flipper. It is the Cursor counterpart of the [Claude Code hooks](hooks.md): same daemon, same row model, the `cursor` icon (cube) instead of the Claude asterisk, and the agent needs no MCP server for this.

Cursor runs each entry in `hooks.json` as a process with the event JSON on stdin and reads a JSON answer on stdout. `bridge/hooks_cursor.py` is one entry point for all events.

## Install

`flipper-bridge setup` installs these hooks along with everything else, when a `~/.cursor` folder exists. It updates them the same way after you upgrade; see [running.md](running.md).

Without `setup`, the hooks have their own entry point. From a clone, run it with `uv run`, so the command written into `hooks.json` points at the clone's `.venv/bin/python`:

```sh
# install (creates ~/.cursor/hooks.json, or merges into it)
uv run python -m bridge.hooks_cursor install

# print the JSON that install writes, without writing it
uv run python -m bridge.hooks_cursor show
```

You should see `installed Flipper hooks in ~/.cursor/hooks.json (10 of ours now; backup: hooks.json.bak). New Cursor agent sessions pick them up.` (with your home folder in the path). The old file is kept as `~/.cursor/hooks.json.bak`.

`install` creates `~/.cursor/hooks.json` if it is missing, and otherwise merges into it. Entries of other tools are kept, and entries from this project are replaced (the command recognises them by `bridge.hooks_cursor` in the command). A `hooks.json` that is not valid JSON is left alone: the command prints the error and exits 1.

New Cursor agent sessions pick up the change.

Each entry runs the Python interpreter directly, not the `flipper-bridge` launcher, so a hook does not pay a launcher's startup time on every event. With a `uv tool` install the command is the tool's own interpreter:

```
"<tool env>/bin/python" -P -m bridge.hooks_cursor <event>
```

From a clone it also carries a `PYTHONPATH` prefix, so run `install` again after you move the clone or recreate `.venv`:

```
PYTHONPATH="/path/to/flipper-agent-bridge" "/path/to/flipper-agent-bridge/.venv/bin/python" -P -m bridge.hooks_cursor <event>
```

`-P` keeps the working directory off Python's import path, so a project with its own `bridge` folder cannot shadow the package.

The prefix is there for two reasons, the same as in the Claude Code hooks. User-level hooks run from `~/.cursor/`, not from the clone. And macOS can mark the venv's `.pth` files hidden, which makes Python 3.12 skip them.

What `show` prints from a clone (paths shortened):

```json
{
  "version": 1,
  "hooks": {
    "sessionStart":         [{"command": "PYTHONPATH=\"/path/to/flipper-agent-bridge\" \"/path/to/flipper-agent-bridge/.venv/bin/python\" -P -m bridge.hooks_cursor sessionStart", "timeout": 20}],
    "beforeSubmitPrompt":   [{"command": "... -m bridge.hooks_cursor beforeSubmitPrompt", "timeout": 20}],
    "postToolUse":          [{"command": "... -m bridge.hooks_cursor postToolUse", "timeout": 20}],
    "postToolUseFailure":   [{"command": "... -m bridge.hooks_cursor postToolUseFailure", "timeout": 20}],
    "subagentStart":        [{"command": "... -m bridge.hooks_cursor subagentStart", "timeout": 20}],
    "subagentStop":         [{"command": "... -m bridge.hooks_cursor subagentStop", "timeout": 20}],
    "afterAgentResponse":   [{"command": "... -m bridge.hooks_cursor afterAgentResponse", "timeout": 20}],
    "preCompact":           [{"command": "... -m bridge.hooks_cursor preCompact", "timeout": 20}],
    "stop":                 [{"command": "... -m bridge.hooks_cursor stop", "timeout": 20}],
    "sessionEnd":           [{"command": "... -m bridge.hooks_cursor sessionEnd", "timeout": 20}]
  }
}
```

`timeout` is in seconds. Ten events are installed, each with a 20 second timeout.

`preToolUse`, `beforeShellExecution`, `beforeMCPExecution`, `beforeReadFile` and `afterFileEdit` are not installed (`postToolUse` lists shell commands, MCP calls, reads and edits as tool calls). Cursor takes only `allow` or `deny` from a `preToolUse` hook and refuses the call on `ask`, so the bridge has no use for it there. A `hooks.json` from an older version that still carries these events keeps working: the hook answers at once without calling the daemon.

- `{"permission": "allow"}` for `preToolUse` and `beforeReadFile`.
- `{"permission": "ask"}` for `beforeShellExecution` and `beforeMCPExecution`.
- Nothing for `afterFileEdit`.
- An old `--timeout N` flag in such an entry is ignored.

Run `flipper-bridge setup` (or `install`) again to refresh the file: `install` removes this project's entries under events it no longer installs, and `uninstall` removes this project's entries under every event.

To install for one project instead of your user, copy the `hooks` object from `show` into `<project>/.cursor/hooks.json`. Project hooks run from the project root; the `PYTHONPATH` prefix makes the command work from there too.

### Update

The hook command runs the code that is installed, so after an update new hook runs use the new version at once. Run `flipper-bridge setup` after each upgrade anyway: a new version can add or retire events, and `install` writes the full list.

### Uninstall

```sh
# the hooks only (from a clone)
uv run python -m bridge.hooks_cursor uninstall

# the Cursor hooks and everything else the bridge installed
flipper-bridge uninstall
```

`uninstall` removes this project's entries under every event in `~/.cursor/hooks.json` and keeps everything else (backup in `hooks.json.bak`). It creates no file when there is none, and a copy you made in a project's `.cursor/hooks.json` you remove by hand.

The answer files under `~/.config/flipper-agent-bridge/cursor-replies/` are deleted at the end of each turn; delete the folder if one is left.

### While the link is off

After `flipper-bridge disconnect` the hooks still run, but nothing is sent to the Flipper; the rows are remembered and shown again after `flipper-bridge connect`. Cursor asks its permission questions in the editor anyway, and `flipper-bridge uninstall` removes the hooks for good (sessions that are still open keep them until restarted, and they do nothing).

### Where permission questions are asked

In Cursor, on the computer, exactly as without the bridge. The Cursor hooks never put a permission question on the Flipper: Cursor's `beforeShellExecution` fires for every shell command, including ones Cursor runs without asking.

Shell commands and MCP calls still show on the row and in the Feed through `postToolUse`, after the call has run. `permission_wait_s` in `config.json` applies to Claude Code only ([hooks.md](hooks.md#permission-decisions)).

## What shows on the Flipper

Every call passes `agent="cursor"` and `project` = the folder name of the first entry in `workspace_roots` (fallbacks: `CURSOR_PROJECT_DIR`, the payload's `cwd`, the hook's working directory).

- The same full path is sent as `cwd` on every call. The Info tab shows it as `Folder`, and the Files and Diff tabs open that folder read-only.
- Every update also carries Cursor's model name (`model_id` or `model` from the payload) for the Stats tab.
- The row key is `sid` = `cursor:<conversation_id[:8]>` (fallback `cursor:<folder>` when the payload has no `conversation_id`), so there is one row per Cursor conversation.

| Cursor event | Daemon op | Flipper | Quiet | Hook prints |
|---|---|---|---|---|
| `sessionStart` | `notify` | state `idle`, title "Session open", body "Waiting for a task". Row appears with a ring badge. | yes | nothing |
| `beforeSubmitPrompt` | `notify` | state `running`, title "New task", body = first 120 characters of `prompt` (newlines flattened). Spinner badge. | yes | `{"continue": true}` |
| `postToolUse` | `notify` | state `running`, every tool call on the Feed once it has run: the title is the tool's name as Cursor gives it (`Shell`, `Read`, `Write`, `Grep`, `Delete`, `Task`, `MCP:<tool>`), the body its detail (the command without a leading `cd <dir> &&`, the file name, the pattern...), cut to 80 characters. | yes | nothing |
| `postToolUseFailure` | `notify` | a quiet Feed line `x <tool>: <error_message>` (the error up to 120 characters, the line cut to 80). | yes | nothing |
| `subagentStart` | `subagent` | the subagent joins the session's Subs tab; `subagent_type` is its name. The payload must carry `subagent_id` (or `tool_call_id`); without one the daemon ignores the event. | yes | `{"permission": "allow"}` (a permission hook: printing nothing would block the subagent) |
| `subagentStop` | `subagent` | the subagent leaves the running list; its `summary` is kept as the finished subagents' last text on the Subs tab (up to 120 characters). | yes | nothing |
| `afterAgentResponse` | none | nothing on the device. The hook keeps the agent's answer (`text`, its last 20,000 characters) in a small file for this conversation under `~/.config/flipper-agent-bridge/cursor-replies/` (`$FZ_HOME/cursor-replies/` when `FZ_HOME` is set) until the `stop` hook uses it. | | nothing |
| `preCompact` | `stats` | the Stats tab shows Context from `context_usage_percent`, and Model. Only for a row the daemon already has. | yes | nothing |
| `stop` | `notify` | by `status`: `completed` -> "Done" / state `done` / "Turn finished. Waiting for you."; `aborted` -> "Stopped" / `done` / "Aborted. Waiting for you."; `error` -> "Failed" / `failed` / "Ended with an error."; anything else -> "Done" with the raw status as body. When `afterAgentResponse` kept the agent's answer, that answer (tidied like a Claude answer: markdown stripped, line breaks kept, 600 characters) is the body instead of the standard text. The Done (or Failed) event: by default a blink, a buzz and a sound. If you queued a message on the Flipper's Queue tab, the hook instead returns `{"followup_message": "<message>"}`, Cursor's own follow-up prompt, and sends a quiet "Message" update with `> <message>` (no "Done"). | no | nothing, or the `followup_message` |
| `sessionEnd` | `remove` | Row removed; a kept answer file for the conversation is deleted. | | nothing |
| `preToolUse`, `beforeShellExecution`, `beforeMCPExecution`, `beforeReadFile`, `afterFileEdit` (old `hooks.json` only) | none | nothing on the device. | | `{"permission": "allow"}` for `preToolUse` and `beforeReadFile`, `{"permission": "ask"}` for `beforeShellExecution` and `beforeMCPExecution`, nothing for `afterFileEdit` |
| anything else | `notify` | state `idle`, title = the event name (up to 40 characters). Sent with `ev=tool`. | yes | nothing |

A tool call without a tool name gets an empty title, and the device shows the state word instead.

The quiet updates name their event so Cursor sessions signal like Claude ones:

- `sessionStart` sends `ev=session`.
- `beforeSubmitPrompt` and the quiet "Message" of a queued follow-up send `ev=task`.
- `postToolUse`, `postToolUseFailure` and unknown events send `ev=tool`.

All of these are off by default (see [What buzzes when](protocol.md#what-buzzes-when)). A loud update (`stop`) opens the session's detail screen when the device's Open alerts setting allows it: by default only while the home list is on screen.

**Quiet** updates change the row (badge, title) without buzzing, lighting the LED or changing the screen. They are sent fire-and-forget: the daemon answers at once and pushes in the background, so a hook on every tool call costs Cursor only the socket round trip.

### The Stats tab

Cursor's hooks give the Flipper two Stats rows: Model (Cursor's model name, sent on every update) and Context after a compaction (`preCompact`, from `context_usage_percent`). Cursor exposes no token counts, cost or plan usage to hooks, so Context tokens, Turn output, Cost, Plan 5h and Plan week stay empty for Cursor sessions, and so does the turn count. Nothing is estimated.

### Why a Cursor session has one row

Cursor runs the Claude Code hooks in `~/.claude/settings.json` as well as its own `hooks.json`. Its payloads carry `cursor_version` and `workspace_roots`, and `CURSOR_*` environment variables are set. The Claude hook (`bridge.cli hook`) checks for `cursor_version` in the payload or the `CURSOR_VERSION` variable and exits at once without sending anything.

So Cursor's own hooks are the only source for a Cursor conversation: one row, `cursor:...`.

### Permission decisions

The hooks decide nothing. Cursor shows its own prompt in the editor when it wants one, and the Flipper has no Allow / Deny for a Cursor session.

Cursor blocks the action if a permission hook prints invalid JSON, so the events that can decide always print exactly one JSON object:

| Event | stdout | Cursor |
|---|---|---|
| `subagentStart` | `{"permission": "allow"}` | starts the subagent, as it does with no hook |
| `preToolUse`, `beforeReadFile` (old `hooks.json` only) | `{"permission": "allow"}` | accepts only `allow` or `deny` there |
| `beforeShellExecution`, `beforeMCPExecution` (old `hooks.json` only) | `{"permission": "ask"}` | shows its own prompt in the editor |

The bridge installs no hook that decides a tool call. `postToolUse` runs after the call and prints nothing, so Cursor's own confirmation is not touched.

On any error (daemon or Flipper unreachable) the hook prints the permissive default for the event, logs one line to stderr and exits 0. It never exits 2, which Cursor reads as `deny`. The defaults:

- `{"permission": "allow"}` for `subagentStart`.
- `{"continue": true}` for `beforeSubmitPrompt`.
- Nothing for the rest of the installed events, `postToolUse` included.
- Each old event keeps its usual answer.

## Options

| Option | Default | Meaning |
|---|---|---|
| `event` (positional) | from stdin | Cursor sends `hook_event_name` in every payload; the argument is the fallback and what `install` writes. The payload wins when both are present. |

There are no flags.

## Testing one event by hand

Pipe the JSON Cursor would send. These talk to the daemon (starting it if needed) and the Flipper. Run them from a clone; `.venv/bin/python3` is the clone's interpreter.

```sh
# the session opens: a row cursor:my-app appears, state word "Idle", no buzz, nothing printed
echo '{"hook_event_name":"sessionStart","workspace_roots":["/path/to/my-app"]}' | .venv/bin/python3 -m bridge.hooks_cursor sessionStart

# a tool call that has run: the badge becomes a spinner, the right column reads "Read", the Feed lists app.py, the hook prints nothing, still no buzz
echo '{"hook_event_name":"postToolUse","workspace_roots":["/path/to/my-app"],"tool_name":"Read","tool_input":{"file_path":"/path/to/my-app/src/app.py"}}' | .venv/bin/python3 -m bridge.hooks_cursor postToolUse
```

The next three carry a `conversation_id`, so they use the row `cursor:abcd1234`, not the `cursor:my-app` row of the first two:

```sh
# the agent's answer: nothing changes on the device yet
echo '{"hook_event_name":"afterAgentResponse","conversation_id":"abcd1234-0000","text":"Added the test.","workspace_roots":["/path/to/my-app"]}' | .venv/bin/python3 -m bridge.hooks_cursor afterAgentResponse

# the end of the turn: the row reads "Done" with a buzz and the body "Added the test."
echo '{"hook_event_name":"stop","conversation_id":"abcd1234-0000","workspace_roots":["/path/to/my-app"],"status":"completed","loop_count":0}' | .venv/bin/python3 -m bridge.hooks_cursor stop

# the end of the session: the row disappears
echo '{"hook_event_name":"sessionEnd","conversation_id":"abcd1234-0000","workspace_roots":["/path/to/my-app"],"reason":"closed"}' | .venv/bin/python3 -m bridge.hooks_cursor sessionEnd
```

Then remove the `cursor:my-app` row of the first two, look at what the daemon did, and run the unit tests (they run the same mapping with a fake daemon):

```sh
flipper-bridge remove --sid cursor:my-app
flipper-bridge log
uv run pytest -q tests/test_hooks_cursor.py
```

## Limitations

- **No permission questions on the Flipper.** Claude Code's `PermissionRequest` fires only when Claude Code would prompt you; Cursor has no such event. Its `beforeShellExecution` fires for every shell command, including ones Cursor would run without asking, so the hooks do not ask and Cursor's own prompt is the only one. NFC badge rules do not apply to Cursor either ([hardware.md](hardware.md)).
- **No token counts, cost or plan usage.** Cursor does not give them to hooks, so those Stats rows stay empty for Cursor sessions (see The Stats tab).
- **The Done answer comes from `afterAgentResponse`.** Cursor's `stop` payload has only `status` and `loop_count`, so the answer is kept by the `afterAgentResponse` hook in a per-conversation file and read by `stop`. When Cursor sends no `afterAgentResponse` (an old `hooks.json` without it, or a turn with no text), Done shows the standard text for the status.
- **A tool call shows after it has run.** The Feed line comes from `postToolUse`, so it appears when the call is done, not while it runs.
- **One row per Cursor conversation.** Each conversation has its own row, keyed by `cursor:<conversation_id[:8]>`, so two conversations in the same folder get two rows. The folder shown is the first workspace root seen for that conversation; the daemon does not rename the row later.
- **The Cursor CLI.** Cursor's docs do not say whether `cursor-agent` loads `~/.cursor/hooks.json`. The tested path is the desktop app.
- **`allow` semantics.** The bridge installs no hook that decides a tool call, so it does not matter whether a hook's `allow` skips Cursor's own confirmation. The one installed hook that answers `allow` is `subagentStart`.
- **Cloud and background agents** run only project and enterprise hooks, not `~/.cursor/hooks.json`.
- **macOS only**, like the rest of the bridge. On Windows Cursor runs hooks through PowerShell, where the `PYTHONPATH="..." "python" -m ...` command form does not work.

### Privacy

The prompt excerpt (`beforeSubmitPrompt`), each tool call's detail such as a shell command, MCP tool input, file name or pattern (`postToolUse`), tool error messages (`postToolUseFailure`) and the agent's answer (`afterAgentResponse`, via the Done screen) are shown on the Flipper screen and kept in the daemon's session list (`flipper-bridge status --json`).

The answer text is also written to a file under `~/.config/flipper-agent-bridge/cursor-replies/` until the turn's `stop` hook (or `sessionEnd`) removes it. File contents, `user_email` and `transcript_path` are never read.

## Reference

Cursor's hooks reference: <https://cursor.com/docs/agent/hooks>. It lists the `hooks.json` locations, the schema, every event, the stdin fields and the stdout contracts. An exit code of 2 means deny, and invalid JSON from a permission hook blocks the action.
