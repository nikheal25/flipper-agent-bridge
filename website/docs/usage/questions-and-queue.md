---
title: Questions and the queue
sidebar_label: Questions and the queue
description: Ask from the computer, answer on the Flipper, and queue a canned message for the agent.
---

# Questions and the queue

There are two directions. A question travels from the computer to you. A queued message travels from you to the agent, and only when a turn ends.

The process that carries both, including the socket close that cancels a question, is [How a turn runs](how-a-turn-runs.md).

## Ask from the computer

```sh
flipper-bridge ask "Deploy to prod?" --opts "Ship it|Hold|Rollback" --body "main is green" --agent claude --project demo
```

With the default settings the Flipper turns the backlight on, blinks magenta, double-buzzes, plays a chime, and shows the question. Up and Down move; OK picks. The command prints JSON and exits 0:

```json
{"id": "req_1a2b3c", "index": 0, "label": "Ship it", "elapsed_ms": 2140, "timed_out": false}
```

Back prints `"index": -1, "label": null` and exits 3. No button before `--timeout` (default 120 seconds) sets `"timed_out": true` and also exits 3. The row returns to what it showed before the question.

There is no "No answer" row.

`--opts` is a pipe-separated list, 1 to 4 options, 24 characters each. The default is `Yes|No`. An ask with no options shows a single OK.

One question is on screen at a time. A second ask replaces it. See [Sessions](../architecture/sessions.md#one-question).

MCP clients use `flipper_ask` with the same result shape. [MCP tools](../reference/mcp-tools.md).

### Answering in the terminal as well

By default (`permission_wait_s` is `0`) the Flipper only shows a Claude Code permission prompt, and the terminal answers it. The bridge does not take part in the decision. Allow / Deny on the Flipper is an extra you turn on with `"permission_wait_s": 30` in `config.json`, then `flipper-bridge setup` again.

With it on, Claude Code shows its own permission prompt while the hook is still running. Either place can answer.

- Answer on the Flipper: the hook prints allow or deny, and Claude Code takes that decision.
- Answer in the terminal: Claude Code kills the hook. The daemon cancels the question and restores the row.
- Back, or the wait expiring: the hook prints nothing, so the terminal prompt stays.

Cursor is different. Its hooks put no permission question on the Flipper: `preToolUse` prints `{"permission": "ask"}` and Cursor shows its own prompt. Details are in [Cursor](cursor.md).

## Queue a message for the agent

The Queue tab lists the lines in `/ext/apps_data/agent_bridge/messages.txt`. Up to 8 lines, 60 printable ASCII characters each. Blank lines and lines starting with `#` are skipped.

The app reads at most 768 bytes of the file. When the file is missing or has no usable line, the app writes a comment line and these defaults:

```
# Agent Bridge: one message per line for the Queue tab
Continue
Review your changes with a subagent
Run the tests and fix what fails
Summarise what you did so far
Stop here and wait for me
```

The app reads the file once, at start.

```sh
# print the current lines from messages.txt
flipper-bridge messages
# replace the file (up to 8 lines) and restart the app so the new lines load
flipper-bridge messages set "Continue" "Run the tests"
```

Up and Down select a line. OK on a line opens "Queue for \<project\>?" with the full text. Cancel (Back) goes back to the Queue tab and sends nothing.

Queue (OK) sends it, and a notice says **Queued** or **Not queued** ("No computer link. Reconnect and try again.", or "The session has ended." when the session went away meanwhile). The notice closes on any key or after 4 seconds, and the session then shows Feed.

| Agent state when you queue | Notice | When the agent sees it |
|---|---|---|
| Working | "The agent takes it when its current turn ends." | At the end of this turn. |
| Idle | "The agent is idle: it takes it when its next turn ends." | After you type something and that turn ends. |

Until then, Feed shows `< message (queued)` or `< message (queued for its next turn)`. After the hook takes it, Feed shows `> message`.

How it is delivered:

- **Claude Code.** The next `Stop` hook pops the oldest line and answers `{"decision": "block", "reason": "<message>"}`. That is Claude Code's way of continuing the agent with that text. The row shows a quiet "Message" update (the New task event, off by default) instead of Done.
- **Cursor.** The `stop` hook returns `{"followup_message": "<message>"}`.
- **pi.** The extension checks the outbox every 2 seconds and sends the message as a user message: it starts a turn in an idle session and steers a running one. [pi](pi.md).

The bridge does not type into terminals. Hooks cannot start a turn by themselves. A spoken or free-text message is not implemented.

`flipper-bridge` has no command that prints the outbox. The daemon op `outbox` does. Ending the session drops that session's outbox.

The device log records `messages load ok n=5`, `messages load defaults reason=…` and `messages defaults written=1` when the file was missing or empty, and `send sid=… text=… sent=1` when you confirm a line.
