---
title: Wire messages
sidebar_label: Wire messages
description: The key=value text messages between the daemon and the Flipper app.
---

# Wire messages

The daemon and the app exchange UTF-8 text over the Bluetooth data exchange channel. Each line is one `key=value` pair. Clients send requests to the daemon through the [Daemon socket](daemon-socket.md).

| Rule | Value |
|---|---|
| Line end | `\n` |
| Line break inside a value | The two characters `\n` |
| Unknown keys | The app ignores them |
| Key order | Any order |
| Repeated key | The last line wins |
| Size | The app sets no limit on the message size. A larger message takes longer to send over Bluetooth. |
| Text limits | The app counts bytes, not characters. It cuts a value that is too long. |

## Computer to app: `op=show` and `op=remove`

The daemon sends these keys to create, update or remove a session.

| Key | Value | Limit and behavior |
|---|---|---|
| `op` | `show` (default) or `remove` | `remove` deletes the session. The app discards an open question and sends no reply. |
| `sid` | Session id | 40 bytes. If it is missing, the app builds `agent:project`. |
| `agent` | Name. The start of the name selects the mark (the agent icon). | 12 bytes. If omitted, the old value stays (`agent` on a new row). |
| `project` | Bold name on the home screen row | 24 bytes. If omitted, the old value stays. |
| `state` | `idle`, `running`, `ask`, `done`, `failed` | With `opts`, the state is always `ask`. A missing state is `running`, and the app reads an unknown value as `idle`. |
| `title` | Bold title | 60 bytes. Each message replaces it. |
| `body` | Wrapped text | 600 bytes. Each message replaces it. With `state=done`, the body is the agent's answer. |
| `opts` | Options separated by `\|` | 1-4 options, 24 bytes each. The reply `index` is the position in this list. The app hides an empty option but keeps its position. An `ask` with no `opts` shows one OK button. |
| `id` | Request id. The answer contains the same id. | 24 bytes |
| `badge` | `1`: only an NFC badge tap answers | The app reads it only in a question |
| `quiet` | With `1`, the app only updates the row | The app ignores it in a question. A quiet message without `ev` gives no signal. |
| `ev` | `tool`, `task`, `subagent`, `subagent_done`, `session` | The app does not store it. Replayed messages do not include it. |
| `night` | `1` no sound, `0` sound | The app keeps the value. The daemon sends it only when it changes. |

The start of the agent name selects one of these marks:

| Name starts with | Mark |
|---|---|
| `claude` | Starburst |
| `cursor` | Cube |
| `codex` or `openai` | The Codex `>_` |
| `gemini` | Sparkle |
| `copilot` | Helmet |
| `windsurf` | Wave |
| `pi` | The Greek letter. `pi` must be a whole word: `pi-agent` matches, `pilot` does not. |
| Any other name | Robot |

## Session detail keys

The app keeps the value of a session detail key until a later message replaces it. The app discards a number that is not valid, and an empty value where the table says so. It then logs `key=?`, for example `ctx=?`. In other text values, it shows `?` for each byte that is not printable ASCII.

| Key | Value | Limit |
|---|---|---|
| `meta` | Context tokens, for example `719k` | 32 printable ASCII, no `\|`. `meta=` clears it. |
| `ctx_pct` | Context window used | 0-100, digits only |
| `model` | Short model name | 12 printable ASCII, no `\|`. The app ignores an empty value. |
| `turns` | Prompts so far | 0-9999 |
| `plan5h`, `plan7d` | Plan window used, percent | 0-100 |
| `reset5h`, `reset7d` | Time until reset, for example `2h13m` | 8 printable ASCII. The app ignores an empty value. |
| `cost` | Session cost, for example `$1.23` | 12 printable ASCII. The app ignores an empty value. |
| `tok` | Turn output tokens, for example `5.7k` | 8 printable ASCII, no `\|`. The app ignores an empty value. |
| `cwd` | Working directory (Info tab) | 96 printable ASCII. The app ignores an empty value. |
| `subs` | Running subagent names, separated by `\|` | 4 names, 16 characters each. `subs=` clears the list. |
| `subn` | Running subagent count | 0-99 |
| `subdone` | Finished subagents, newest first, `<type>: <text>` separated by `\|` | 3 entries, 120 characters each. `subdone=` clears the list. The daemon does not send a list that the app already has. |

## App to computer

The app sends these messages when you do something on the Flipper.

| Message | Keys | Meaning |
|---|---|---|
| Question answer | `id`, `sid`, `index`, `label` | `index` starts at 0. `-1` is Back, with an empty `label`. |
| `op=send` | `sid`, `text` | A message that you confirmed on the Queue tab (at most 60 printable ASCII characters). The daemon adds it to the saved messages of that session. |
| `op=pause` | none | You confirmed Disconnect. The app then closes, and the daemon pauses the link. |

## Files and Diff

The Files and Diff tabs use these messages. `path` is relative to the session folder. On the Flipper, `path` has at most 96 characters. `part=staged` selects the staged changes in the Git index. Without it, the message is about the working tree.

| Direction | Message | Keys | Limit and behavior |
|---|---|---|---|
| App to computer | `op=ls` | `sid`, `path` | List a folder |
| App to computer | `op=cat` | `sid`, `path` | Read the start of a file |
| App to computer | `op=diff` | `sid`, `path`; optional `part=staged` | List changes (empty `path`) or show one file's diff |
| Computer to app | `op=list` | `sid`, `path`, `items`, `more` | The reply to `op=ls`, or to `op=diff` with an empty `path` |
| Computer to app | `op=file` | `sid`, `path`, `text` | `text`: at most 600 characters from the first 4096 bytes, without blank lines or repeated spaces. A diff has no file headers, and each hunk header becomes `@@ <line>`. |

The keys of `op=list` follow these rules:

- `items` holds up to 16 names separated by `\|`, 24 characters each.
- A folder ends with `/`.
- `more=1` means that the list is not complete.

In a diff list, the lines `#Staged` and `#Changes` start the groups. Each file line has a status letter, a space and the last 22 characters of the name. These are the status letters:

| Letter | Status |
|---|---|
| `M` | Modified |
| `A` | Added |
| `D` | Deleted |
| `R` | Renamed |
| `U` | Unmerged |
| `?` | Untracked |

These replies do not change any session. For the tabs, see [View sessions on the Flipper](../usage/the-screen.md#session-screen).

## Launch

The Launch screen uses these messages to list and start templates. For the templates, see [Launch and schedule agents](../usage/launch-and-schedule.md).

| Direction | Message | Keys | Limit and behavior |
|---|---|---|---|
| App to computer | `op=launches` | none | Ask for the list of templates |
| App to computer | `op=launch` | `name` | Start a template |
| Computer to app | `op=launchlist` | `items`, `next`, `run`, `desc` | Up to 8 templates. The four keys list them in the same order, and are empty if there are none. |
| Computer to app | `op=launched` | `name`, `ok`, `note` | `ok` is `1` when the run started. `note` is at most 40 characters. |

`launchlist` keys:

| Key | Content | Limit |
|---|---|---|
| `items` | Template names | 8 names, 24 printable ASCII characters, no `\|` |
| `next` | The next scheduled start: `in 5m`, `09:00`, `Mon 09:00`, `16 Nov`, or `-` | 10 characters |
| `run` | `1` if a run is active, `0` if not | |
| `desc` | The template's description | 40 printable ASCII characters, no `\|`. Empty if there is no description. |

`launched` notes: `Started`, `Opened in Terminal`, `Already running`, `Too many runs`, `Unknown template`, `Disabled`, `Launching is off`, `Folder missing`, `<program> not found`, `Terminal mode needs macOS`, `Start failed: ...`.

## Infrared

These messages send infrared signals and report the remote keys that the Flipper receives.

| Direction | Message | Keys | Limit and behavior |
|---|---|---|---|
| Computer to app | `op=ir` | `proto`, `addr`, `cmd`, `n` | Transmit a signal, with no reply. `proto`: 1-16 letters, digits, `_`, `-`. `addr` and `cmd`: 1-8 hex digits. `n`: 1-3, default 1. |
| App to computer | `op=irkey` | `proto`, `addr`, `cmd` | A decoded remote key, sent when IR remote is on |
| Computer to app | `op=irdone` | `ok`, `note` | The result of a remote key. `note` is at most 40 characters. |

The values in `op=irkey` are upper-case hex without leading zeros. The app sends a held key at most one time each 1.5 s. It ignores all keys for 300 ms after it transmits a signal.

`irdone` notes: `Approved`, `Dismissed`, `Picked <label>`, `Started <template>`, `Learned <name>`, `Nothing to approve`, `No open question`, `No option N to pick`, `Not stored`, or the reason from the launcher. See [Infrared status light and TV remote](../usage/infrared.md).

## NFC

These messages report NFC tag taps and their results.

| Direction | Message | Keys | Limit and behavior |
|---|---|---|---|
| App to computer | `op=tag` | `uid`, `kind` | Sent when the app reads a tag |
| Computer to app | `op=tagged` | `ok`, `note` | The result of a tap. `note` is at most 40 characters. |

The app sends `op=tag` only if NFC is on and one of these is open: the home screen, the Launch screen or a badge question. It sends the same tag again only after the tag was away for 2 s. `uid` is 8-20 upper-case hex characters. `kind` is always `ISO14443-3A`.

`tagged` notes: `Started <template>`, `Approved`, `Learned <name>`, `<tag name>`, `Tag read`, `Unknown tag`, `Wrong badge`, `Nothing to approve`, `Unreadable tag`, `Not stored`, or the reason from the launcher. See [NFC tags and badge](../usage/nfc.md).

A badge question is an `op=show` with `state=ask`, `opts=Tap badge` and `badge=1`. Only a tap of a tag that you registered as `badge` answers it. The daemon then sends `op=tagged` with `ok=1` and `note=Approved`. It also sends a quiet `op=show` with `title=Answered`. Every other tap gets `ok=0`. If you press a button instead, the client that asked gets `index -1`, `timed_out true` and `badge_needed true`.

## Rows sent at app start

When the app starts, the daemon first sends every session that it remembers. Each one is a quiet `op=show` without `ev`. Then it sends the new message.
