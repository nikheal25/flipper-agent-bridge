---
title: Sessions, questions, and replay
sidebar_label: Sessions
description: How the daemon identifies a row, keeps it, sends it again, and asks questions.
---

# Sessions, questions, and replay

A session is one row on the Flipper. The daemon keeps a copy of each row. When the app starts again, the daemon sends the rows again.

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

Each message has a `sid` of at most 40 characters. The `sid` identifies the row. The daemon does not parse it.

| Source | `sid` |
|---|---|
| Claude Code hooks | `claude:` + first 8 characters of `session_id` |
| Cursor hooks | `cursor:` + first 8 characters of `conversation_id` |
| pi extension | `pi:` + first 8 characters of the pi session id |
| MCP and `flipper-bridge` without `sid` | Newest row with the same `agent` and `project`, else `agent:project` |

If the payload has no session id, a hook uses `<agent>:<folder>`. Two sessions with different ids in one folder have two rows. A row keeps the first agent and the first project name that it gets.

## Row limits

The daemon and the app each keep a limited number of rows.

| Rule | Value |
|---|---|
| Rows on the daemon | 8. When the list is full, the daemon removes the row that it added first. |
| Rows on the app | 8. When the list is full, the app removes the row with the oldest update. It never removes a row with an open question. |
| Row expiry | A row expires after `session_ttl_s` (6 hours) without an update. If the link is up, the daemon also removes the row from the Flipper. If not, the daemon removes the row only from its memory. |

If the app removed a row that the daemon still has, the row returns on the next replay.

## Replay

When the app starts, `push` first sends a quiet `op=show` for each saved row. Then it sends the new message. The app rebuilds the list without a buzz. A replay occurs after:

- an idle disconnect, a Flipper reboot or a first install
- a daemon restart (the daemon loads the rows from `sessions.json`)
- `flipper_close_app`
- `flipper-bridge settings set` or `messages set`
- `flipper-bridge connect` after a pause

## Questions

The Flipper shows one question at a time.

| Rule | Behavior |
|---|---|
| One on screen | A second `ask` replaces the first question on the screen. The first `ask` continues to wait in the daemon until its timeout. |
| Held messages | During a question, the daemon holds a `notify` for the same `sid`, and the call returns `deferred: true`. If the question times out, the daemon sends the last held message. A button answer deletes the held message. |
| Asker gone | If the asker exits, the daemon cancels the question and restores the row without an alert. For example, Claude Code stops its hook when you answer in the terminal. |
| Link paused | `ask` immediately returns `index: -1`, `timed_out: true` and `paused: true`. |
| Another app open | If an agent has another Flipper app open, `ask` immediately returns `index: -1`, `timed_out: true` and `busy: true`. |
| Answer | A button, a mapped remote key or a badge tap. Only the badge can approve a badge question. Back dismisses the question. |
| Injected keys | `press`, `app_open` and `app_close` fail while a question is open. |

After an answer, the Feed shows "Answered" with the label, or "Dismissed" with "Back pressed". The default timeouts are:

| Timeout | Default |
|---|---|
| `flipper-bridge ask --timeout` | 120 s |
| `flipper_ask`, `timeout_s` | 120 s |
| Claude Code permission hook (`permission_wait_s`) | 600 s, range 0-600. With `0`, the row shows Needs you, and only the computer asks. See [Permissions](agent-hooks.md#permissions). |

## Feed, subagents and saved messages

The daemon keeps three lists for each session.

| Item | Behavior |
|---|---|
| Feed | A `notify` with `activity: true` adds a line to the feed. |
| Subagents | The daemon keeps a list of running subagents and a list of finished subagents. |
| Saved messages | When you confirm a saved message on the Queue tab, the app sends `op=send`. |

The feed has these rules:

- The feed holds 4 lines of 80 characters, newest last.
- A tool call starts with `> `. A saved message starts with `< `.
- A `notify` with a `sid` and without `activity` clears the list and shows its own body.
- `flipper_notify` does not change the list.

The subagent lists have these rules:

- Running: `subs` (first 4 names) and `subn` (count).
- Finished: `subdone` (last 3, `<type>: <text>`).
- Entries expire after 1 hour.
- `remove` deletes both lists.

Saved messages have these rules:

- The daemon keeps the newest 8 messages for each session until the agent takes them. The code calls this list the outbox.
- The Feed shows `< text` and the status, for example `(queued)`.

The hook or extension of each agent takes one message at a time from the daemon and gives it to the agent. For all events, see [Agent hooks](agent-hooks.md).

| Adapter | Delivery |
|---|---|
| Claude Code `Stop` | Returns `{"decision": "block", "reason": <message>}` |
| Cursor `stop` | Returns `{"followup_message": <message>}` |
| pi extension | Asks for a message every 2 seconds. Starts a turn in an idle session or redirects a running turn. |

:::warning
Hooks cannot start a turn in an idle session. A message waits until the next turn ends. When a session ends, the daemon deletes its saved messages.
:::

To send a message from the Flipper, see [Send a saved message](../usage/saved-messages.md).
