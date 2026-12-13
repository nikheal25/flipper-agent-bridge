---
title: Wire messages
sidebar_label: Wire messages
description: The key=value text the Flipper app understands.
---

# Wire messages

The daemon and the app exchange UTF-8 text, one `key=value` per line, in Bluetooth data exchange. The socket that feeds it is in [Daemon socket](daemon-socket.md).

| Rule | Value |
|---|---|
| Line end | `\n` |
| Line break inside a value | The two characters `\n` |
| Unknown keys | Ignored |
| Key order | Does not matter |
| Repeated key | The last line wins |
| Size | Aim for under 512 bytes. The limit is BLE time, not a hard cap. |

## Computer to app: `op=show` and `op=remove`

| Key | Value | Limit and behaviour |
|---|---|---|
| `op` | `show` (default) or `remove` | `remove` deletes the session. An open question is dropped with no reply. |
| `sid` | Session id | 40 characters. Missing: the app builds `agent:project`. |
| `agent` | Name. The prefix picks the mark. | 12. Kept when omitted. A new row without one is `agent`. |
| `project` | Bold name on the home row | 24. Kept when omitted. |
| `state` | `idle`, `running`, `ask`, `done`, `failed` | With `opts`, always `ask`. Missing: `running`. Other values: `idle`. |
| `title` | Bold title | 60. Replaced every message. |
| `body` | Wrapped text | 600 bytes. Replaced every message. A `state=done` body is the agent's answer. |
| `opts` | Options separated by `\|` | 1-4 options, 24 characters each. No `opts` on an `ask` shows one OK. The reply `index` is the place in the list as sent. |
| `id` | Request id, echoed in the answer | 24 |
| `badge` | `1`: only an NFC badge tap answers | Read only on a question |
| `quiet` | `1` updates the row only | Ignored on a question. Without `ev`, signals nothing. |
| `ev` | `tool`, `task`, `subagent`, `subagent_done`, `session` | Not stored. Replays omit it. |
| `night` | `1` no sound, `0` sound | Sticky. Sent only when it changes. |

Mark prefixes: `claude` starburst, `cursor` cube, `codex` or `openai` the Codex `>_`, `gemini` sparkle, `copilot` helmet, `windsurf` wave, `pi` the Greek letter (whole word: `pi-agent` matches, `pilot` does not), anything else a robot.

## Sticky tab keys

A later message that omits a sticky key leaves the value. A malformed value is dropped and logged as `key=?`.

| Key | Value | Limit |
|---|---|---|
| `meta` | Context tokens, for example `719k` | 32 printable ASCII, no `\|`. `meta=` clears it. |
| `ctx_pct` | Context window used | 0-100, digits only |
| `model` | Short model name | 12 printable ASCII, no `\|`. Empty is dropped. |
| `turns` | Prompts so far | 0-9999 |
| `plan5h`, `plan7d` | Plan window used, percent | 0-100 |
| `reset5h`, `reset7d` | Time until reset, for example `2h13m` | 8 printable ASCII. Empty is dropped. |
| `cost` | Session cost, for example `$1.23` | 12 printable ASCII. Empty is dropped. |
| `tok` | Turn output tokens, for example `5.7k` | 8 printable ASCII, no `\|`. Empty is dropped. |
| `cwd` | Working directory (Info tab) | 96 printable ASCII. Empty is dropped. |
| `subs` | Running subagent names, separated by `\|` | 4 names, 16 characters each. `subs=` clears. |
| `subn` | Running subagent count | 0-99 |
| `subdone` | Finished subagents, newest first, `<type>: <text>` separated by `\|` | 3 entries, 120 characters each. `subdone=` clears. The daemon omits it when the app has it. |

## App to computer

| Message | Keys | Meaning |
|---|---|---|
| Question answer | `id`, `sid`, `index`, `label` | `index` is 0-based. `-1` is Back, with an empty `label`. |
| `op=send` | `sid`, `text` | A confirmed Queue line. `text` is at most 60 printable ASCII characters. The daemon puts it in that session's outbox. |
| `op=pause` | none | Confirmed Disconnect. The app then closes. The daemon pauses the link. |

## Files and Diff

`path` is relative to the session folder and at most 96 characters on the device. `part=staged` means the index; without it, the work tree.

| Direction | Message | Keys | Limit and behaviour |
|---|---|---|---|
| App to computer | `op=ls` | `sid`, `path` | List a folder |
| App to computer | `op=cat` | `sid`, `path` | Read a file head |
| App to computer | `op=diff` | `sid`, `path`; optional `part=staged` | List changes (empty `path`) or show one file's diff |
| Computer to app | `op=list` | `sid`, `path`, `items`, `more` | `items`: up to 16 names separated by `\|`, 24 characters each. A folder ends with `/`. `more=1` when cut. A diff list has `#Staged` and `#Changes` group lines, then a status letter, a space and the last 22 characters of the name. |
| Computer to app | `op=file` | `sid`, `path`, `text` | `text` is at most 600 characters, from the first 4096 bytes. Blank lines and runs of spaces are dropped. A diff has headers removed and hunks reduced to `@@ <line>`. |

The answers touch no session. Tabs: [Use it](../usage/the-screen.md#look-inside-a-session).

## Launch

| Direction | Message | Keys | Limit and behaviour |
|---|---|---|---|
| App to computer | `op=launches` | none | Ask for the templates |
| App to computer | `op=launch` | `name` | Start a template |
| Computer to app | `op=launchlist` | `items`, `next`, `run`, `desc` | Up to 8 templates. All four keys have the same count and order, empty when there are none. |
| Computer to app | `op=launched` | `name`, `ok`, `note` | `ok` is `1` when the run started. `note` is at most 40 characters. |

`launchlist` keys:

| Key | Content | Limit |
|---|---|---|
| `items` | Template names | 8 names, 24 printable ASCII characters, no `\|` |
| `next` | When the schedule starts it next: `in 5m`, `09:00`, `Mon 09:00`, `16 Nov`, or `-` | 10 characters |
| `run` | `1` while a run is alive, else `0` | |
| `desc` | The template's description | 40 printable ASCII characters, no `\|`. Empty when none. |

`launched` notes: `Started`, `Opened in Terminal`, `Already running`, `Too many runs`, `Unknown template`, `Disabled`, `Launching is off`, `Folder missing`, `<program> not found`, `Terminal mode needs macOS`, `Start failed: ...`.

## Infrared

| Direction | Message | Keys | Limit and behaviour |
|---|---|---|---|
| Computer to app | `op=ir` | `proto`, `addr`, `cmd`, `n` | Transmit a signal. `proto` is 1-16 characters of letters, digits, `_`, `-`. `addr` and `cmd` are 1-8 hex digits. `n` is 1-3, default 1. No answer. |
| App to computer | `op=irkey` | `proto`, `addr`, `cmd` | A decoded remote key, when IR remote is on. Upper-case hex without leading zeros. A held key arrives at most once per 1.5 s. |
| Computer to app | `op=irdone` | `ok`, `note` | The result of a key. `note` is at most 40 characters. |

`irdone` notes: `Approved`, `Dismissed`, `Picked <label>`, `Started <template>`, `Learned <name>`, `Nothing to approve`, `No open question`, `No option N to pick`, `Not stored`, or the launcher's reason. Usage: [Infrared](../usage/infrared.md).

## NFC

| Direction | Message | Keys | Limit and behaviour |
|---|---|---|---|
| App to computer | `op=tag` | `uid`, `kind` | A tag read, when NFC is on. `uid` is 8-20 upper-case hex characters. `kind` is always `ISO14443-3A`. |
| Computer to app | `op=tagged` | `ok`, `note` | The result of a tap. `note` is at most 40 characters. |

`tagged` notes: `Started <template>`, `Approved`, `Learned <name>`, `<tag name>`, `Tag read`, `Unknown tag`, `Wrong badge`, `Nothing to approve`, `Unreadable tag`, `Not stored`, or the launcher's reason. Usage: [NFC](../usage/nfc.md).

A badge question is an `op=show` with `state=ask`, `opts=Tap badge` and `badge=1`. Only a tap of a tag registered as `badge` answers it: the daemon sends `op=tagged` with `ok=1`, `note=Approved`, and a quiet `op=show` with `title=Answered`. Every other tap gets `ok=0`. A button answer gets `index -1` and `timed_out true` at the asker.

## Replay

When the app starts, the daemon sends a quiet `op=show` without `ev` for every remembered session before the new message.
