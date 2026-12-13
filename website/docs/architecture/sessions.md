---
title: Sessions, questions, and replay
sidebar_label: Sessions
description: How a row is keyed, remembered, replayed, and asked.
---

# Sessions, questions, and replay

A session is one row on the Flipper. The daemon keeps a copy so it can replay the rows when the app restarts.

```mermaid
sequenceDiagram
  participant A as Asker
  participant D as BridgeDevice
  participant F as Flipper app

  Note over D,F: App just started
  loop each remembered row
    D->>F: op=show quiet=1
  end
  A->>D: ask
  D->>F: op=show state=ask
  alt OK or Back
    F-->>D: index, label
    D-->>A: result
  else timeout or asker gone
    D->>F: restore the row, quietly
  end
```

## Row keys

Each message belongs to a `sid` of at most 40 characters. The daemon does not parse it.

| Source | `sid` |
|---|---|
| Claude Code hooks | `claude:` + first 8 characters of `session_id` |
| Cursor hooks | `cursor:` + first 8 characters of `conversation_id` |
| pi extension | `pi:` + first 8 characters of the pi session id |
| MCP and `flipper-bridge` without `sid` | Newest row with the same `agent` and `project`, else `agent:project` |

A hook falls back to `<agent>:<folder>` when the payload has no id. Two sessions in one folder are two rows. A row keeps the first agent and first non-empty project it saw.

## Slots

| Rule | Value |
|---|---|
| Rows on the daemon | 8. The oldest inserted goes first. |
| Rows on the app | 8. The least recently updated goes first, never one with an open question. |
| Row expiry | No update for `session_ttl_s` (6 hours). Removed on the Flipper when linked, else in memory. |

A row the app dropped and the daemon kept returns on the next replay.

## Replay

When the app has just started, `push` sends a quiet `op=show` for each remembered row before the new message. The list rebuilds without a buzz. This happens after:

- an idle disconnect, a Flipper reboot or a first install
- a daemon restart (rows load from `sessions.json`)
- `flipper_close_app`
- `flipper-bridge connect` after a pause

## One question

| Rule | Behaviour |
|---|---|
| One on screen | A second `ask` replaces the first on the screen. The first keeps waiting on the daemon until its timeout. |
| Held messages | A `notify` for that `sid` returns `deferred: true`. The last one is sent if the question times out. A button answer drops it. |
| Asker gone | The daemon cancels the question and restores the row, quietly. Claude Code kills its hook when you answer in the terminal. |
| Link paused | `ask` returns `index -1`, `timed_out`, `paused` at once. |
| Answer | A button, a mapped remote key, or a badge tap. A badge question takes only the badge. |
| Injected keys | `press`, `app_open`, `app_close` fail while a question is open. |

After an answer the Feed reads "Answered" with the label, or "Dismissed" with "Back pressed".

| Timeout | Default |
|---|---|
| `flipper-bridge ask --timeout` | 120 s |
| Claude Code permission hook (`permission_wait_s`) | 600 s, range 0-600. `0` shows Needs you and the computer asks. |

## Feed, subagents, outbox

| Item | Behaviour |
|---|---|
| Feed | `notify` with `activity: true` appends to a 4-entry feed, 80 characters each, newest last, prefixed `> `. A `notify` without it replaces the feed. HTTP `flipper_notify` never touches it. |
| Subagents | Running: `subs` (first 4 names) and `subn` (count). Finished: `subdone` (last 3, `<type>: <text>`). Entries expire after 1 hour. `remove` forgets both. |
| Outbox | A Queue confirm sends `op=send`. The daemon keeps the newest 8 per session and shows `< text` on the Feed. |

The outbox is delivered by the agent's adapter. Claude Code `Stop` returns `{"decision": "block", "reason": <message>}`. Cursor `stop` returns `{"followup_message": <message>}`. The pi extension polls every 2 seconds, starts a turn in an idle session and steers a running one. Hooks cannot wake an idle session: a message waits for the next turn end. Ending a session drops its outbox.

See [Use it](../usage/the-screen.md#send-a-message-to-the-agent).
