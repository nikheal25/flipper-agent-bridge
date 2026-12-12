---
title: Sessions, questions, and replay
sidebar_label: Sessions
description: How a row is keyed, remembered, replayed, and asked.
---

# Sessions, questions, and replay

A **session** is one row on the Flipper. `BridgeDevice.sessions` is the copy that gets replayed. The app keeps its own table of 8 slots. They meet as `key=value` text.

```mermaid
flowchart LR
  sid["sid on the message"] --> row["One row"]
  row --> mem["BridgeDevice.sessions"]
  row --> app["bridge_msg session table"]
  mem -->|"quiet show on app start"| app
```

Hooks and the pi extension set `sid` themselves (`claude:`, `cursor:`, or `pi:` plus 8 characters). MCP tools omit it. `BridgeDevice._sid_for` then picks the newest row with the same `agent` and `project`, or creates `agent:project`.

## The row key

Every message belongs to a `sid` of at most 40 characters. The daemon does not parse it.

| Source | `sid` |
|---|---|
| Claude Code hooks | `claude:` + the first 8 characters of `session_id`. Fallback `claude:<folder>` when the payload has none. |
| Cursor hooks | `cursor:` + the first 8 characters of `conversation_id`. Fallback `cursor:<folder>`. |
| pi extension | `pi:` + the first 8 characters of the pi session id. Fallback `pi:<folder>`. |
| MCP tools and `flipper-bridge`, when they send no `sid` | The newest remembered row with the same `agent` and `project`, otherwise `agent:project` (agent cut to 12, project cut to 24). |

Two Claude Code sessions in one folder are two rows. A session that changes directory keeps its row and the project name from its first message. The daemon stores the first agent and the first non-empty project it saw for a `sid`, and sends those on later messages.

Pass `agent` and `project` on every MCP call. Without them, a call with the defaults can land on another row.

The home row shows the project name in bold. When the project is empty, it shows the agent name. The 10 px mark is chosen from the agent prefix: `claude`, `cursor`, `codex` or `openai`, `gemini`, `copilot`, `windsurf`, `pi`, and a robot for anything else.

## Eight slots

The daemon keeps at most 8 sessions and drops the oldest inserted when a ninth arrives. The app drops the least recently updated, and it never evicts the row that has an open question. After a long run those two policies can disagree. A session the app dropped and the daemon kept comes back on the next replay.

A row with no update for `session_ttl_s` (default 6 hours) is removed by the daemon: over the link when the link is up, from memory otherwise.

## Replay

```mermaid
sequenceDiagram
  participant Push as BridgeDevice.push
  participant App as Flipper app
  Note over Push: App just started, _synced is false
  loop Each remembered sid except the new one
    Push->>App: op=show quiet=1
  end
  Push->>App: the new message
```

`push` sends those quiet shows before the new message, whenever the app has just started (`_synced` is false). The home list is rebuilt without a burst of buzzes or screen changes. That covers:

- the app closing after an idle disconnect
- a Flipper reboot
- the first message after `flipper-bridge install`
- the first message after a daemon restart, with the rows loaded from `sessions.json`
- the first message after an agent closed another Flipper app it had opened (`flipper_close_app`)
- the first connect after the link was paused (`flipper-bridge connect`): the rows kept while it was off are shown then

`quiet=1` updates the row and leaves the current screen where it is. A quiet message with no `ev` signals nothing. Replays omit `ev`.

## One question

```mermaid
sequenceDiagram
  participant Asker as Hook or MCP
  participant Dev as BridgeDevice.ask
  participant App as Flipper
  Asker->>Dev: ask
  Dev->>App: show options
  alt OK or Back
    App-->>Dev: index and label
    Dev-->>Asker: result
    Note over Dev: held notifies are dropped
  else Timeout
    Dev->>App: show the last notify that arrived during the question
    Note over Dev: or restore the previous row, quietly
  else The asker socket closes
    Dev->>App: restore the previous row, quietly
    Note over Dev: held notifies are dropped
  end
```

The app shows one question at a time. A second `ask` for any session replaces it on screen. The first session's badge stays `ask` until its next message. On the daemon, the first question keeps waiting until its timeout.

While a question is open for a `sid`:

- further `notify` messages for that `sid` are held, not sent (`shown: false`, `deferred: true`)
- the last held message is sent if the question times out
- a button answer (Back included) drops the held message, and so does an asker that hung up

Claude Code shows its own permission prompt in the terminal while the hook is still running. If you answer in the terminal, Claude Code kills the hook. The daemon sees the socket close, cancels the question, and restores the previous row, quietly.

While the link is paused (`flipper-bridge disconnect`), an `ask` returns at once with index `-1`, `timed_out` and `paused` true, and nothing is shown. The terminal's own prompt is the answer.

`flipper-bridge ask` waits up to `--timeout` seconds (default 120). The Claude Code permission hook waits at most `permission_wait_s` (default 600, range 0 to 600). By default the buttons stay on the Flipper until you answer, in the terminal or on the Flipper, for at most 10 minutes. `0` does not ask: the row shows Needs you and the computer's own prompt is the answer. A timeout returns index `-1` and does not write a "No answer" row.

A question is answered on the Flipper: a button, a learned infrared remote key ([Infrared](../usage/infrared.md)), or a badge tap for a badge question ([NFC](../usage/nfc.md)). A badge question takes only the badge; a button press on it counts as no answer. The daemon refuses an injected key while a question is open: `press` (`flipper-bridge press` through the daemon, the MCP tool `flipper_press`), `app_open` and `app_close` fail with `a question is open on the Flipper: only the person holding it can answer`. A direct Bluetooth link without the daemon (`flipper-bridge send --press`) has no such check, but it cannot connect while the daemon holds the link.

After an answer the Feed tab reads "Answered" with the chosen label, or "Dismissed" with "Back pressed".

## Activity feed

A `notify` with `activity: true` (a tool call or a failed tool call from Claude Code, Cursor, or pi) appends its body to that session's feed. The daemon keeps the last 4 entries, each cut to 80 characters, and sends them oldest first, newest last, each prefixed with `> `.

A socket `notify` without `activity` is shown as its own body and clears that feed: "New task", "Done", a notification, or a stdio `flipper_notify`. An HTTP `flipper_notify` never touches the feed. It calls `BridgeDevice.notify` directly and the screen shows the body you passed. The four-line deque is memory only. The row on screen, including that body and the session folder, is written to `sessions.json` and restored when the daemon starts again.

## Subagents

Running subagents are tracked per `sid` in the daemon: `agent_id` to name and start time. The device receives `subs` (first 4 names) and `subn` (the count, which can be higher). Finished subagents are the last 3 `<type>: <text>` lines, newest first, in `subdone`.

Entries older than one hour expire on the next request that touches the list. `remove` forgets both lists. A session in state `ask` is updated in the daemon only, so the open question keeps its options; the next message carries the new list.

## Outbox

```mermaid
sequenceDiagram
  participant You as Queue tab
  participant App as Flipper app
  participant Dev as BridgeDevice
  participant Box as Daemon.outbox
  participant Hook as Stop hook
  You->>App: OK on a line
  App->>Dev: op=send sid text
  Dev->>Box: _queue_message
  Note over Box: newest 8, oldest delivered first
  Hook->>Box: outbox_pop
  Box-->>Hook: text
  Hook-->>Hook: block the stop, followup_message, or a pi message
```

Confirming a line on the Queue tab sends `op=send` with the session `sid` and the text (at most 60 characters). The daemon stores it in that session's outbox (newest 8, oldest delivered first) and shows `< text` on Feed, followed by `(queued)`, `(queued for its next turn)`, or `(sending)` for pi.

Delivery uses the agent's own adapter:

- Claude Code `Stop` returns `{"decision": "block", "reason": "<message>"}` and shows a quiet "Message" update.
- Cursor `stop` returns `{"followup_message": "<message>"}`.
- The pi extension asks for the outbox every 2 seconds. It starts a turn in an idle session and steers a running one.

Hooks cannot wake an idle session, and the bridge does not type into a terminal. A message queued for an idle Claude Code or Cursor session waits until the next turn ends. Ending the session drops the outbox. A message for an unknown `sid` is ignored and logged.

See [Questions and the queue](../usage/questions-and-queue.md).
