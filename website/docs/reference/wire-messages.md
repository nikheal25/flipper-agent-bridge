---
title: Wire messages
sidebar_label: Wire messages
description: The key=value text the Flipper app understands.
---

# Wire messages

This is the text inside Bluetooth data exchange. For the socket that carries it, see [Daemon socket](daemon-socket.md). For running the project, see [Getting started](../usage/getting-started.md).

Plain UTF-8, one `key=value` per line, ended with `\n`. Unknown keys are ignored. Order does not matter. When a key comes twice, the last line wins. Prefer under 512 bytes: that is about BLE time, not a hard limit. Storage writes are larger. A `show` with every key at its limit is more than 1,500 bytes, so the daemon omits a `subdone` the app already has.

The agent's answer is the `body` of a `state=done` message, at most 600 characters. There is no separate reply key. A line break inside `body` is the two characters `\n`. The app keeps the first 600 bytes as they arrive and then turns each `\n` into a line break, so each line break uses two of the 600.

## Computer to app

| Key | Value | Limit |
|---|---|---|
| `op` | `show` (default) or `remove` | |
| `sid` | Session id. Opaque. | 40 characters. Missing: the app builds `agent:project`, with `agent` for a missing agent name. |
| `agent` | Name. Picks the 10 px mark by prefix. | 12. Kept from the last message if omitted. A new row without one is `agent`. |
| `project` | Bold name on the home row. The agent name when empty. | 24. Kept if omitted. |
| `state` | `idle`, `running`, `ask`, `done`, `failed` | With `opts`, always `ask`. Missing: `running`. Any other value: `idle`. |
| `title` | Bold title. | 60. Replaced every message: missing means empty. |
| `body` | Wrapped text. | 600 bytes as sent. Replaced every message: missing means empty. |
| `opts` | Options separated by `\|`. | 1–4 options, 24 characters each. More are dropped. `ask` with no `opts` shows a single OK. An empty option is not shown; the reply's `index` stays the option's place in the list as sent. |
| `id` | Request id, echoed in the answer. | 24 |
| `badge` | `1`: only a tap of the owner's NFC badge answers this question. See [NFC](#nfc). | Exactly `1`. Read only on a question. |
| `quiet` | `1` updates the row only. Ignored on a question. | Without `ev`, a quiet message signals nothing. |
| `ev` | `tool`, `task`, `subagent`, `subagent_done`, `session` | Optional. Not stored. A replay does not carry it. Unknown values are ignored. |
| `night` | `1` = night mode is on: the app plays no sound (light and buzz unchanged). `0` = off. | Optional and sticky: the app keeps the last value, so the daemon sends it only when it changes. A fresh app start is `0`. |
| `meta` | Context token count, for example `719k`. | 32 printable ASCII characters, no `\|` or newline. Sticky. `meta=` clears it. |
| `ctx_pct` | Context window in use. | Integer 0–100. Digits only. Sticky. A bad value is dropped. |
| `model` | Short model name. | 12 printable ASCII, no `\|`. Sticky. Empty is dropped. Other bytes become `?`. |
| `turns` | Prompts so far. | 0–9999. Digits only. Sticky. |
| `plan5h`, `plan7d` | Plan window used, percent. | 0–100. Digits only. Sticky. |
| `reset5h`, `reset7d` | Time until that window resets, for example `2h13m`. | 8 printable ASCII. Sticky. Empty is dropped. |
| `cost` | Session cost, for example `$1.23`. | 12 printable ASCII. Sticky. Empty is dropped. |
| `tok` | Turn output tokens, for example `5.7k`. Shown as `↓5.7k` on the Feed title. | 8 printable ASCII, no `\|`. Sticky. Empty is dropped. |
| `cwd` | Working directory. Info tab, Folder. | 96 printable ASCII. Sticky. Empty is dropped. |
| `subs` | Running subagent names, separated by `\|`. | At most 4 names, 16 characters each. Spaces around a name are trimmed. `subs=` clears the list. |
| `subn` | How many subagents run. Can exceed the 4 names. | 0–99. Digits only. |
| `subdone` | Finished subagents, newest first: `<type>: <text>`, separated by `\|`. | At most 3 entries, 120 characters each after escaping. Only the daemon sends it. `subdone=` clears. |

Sticky keys stay when a later message omits them. The daemon drops a malformed value instead of sending it. The app does the same and marks that key `?` in the device log.

`op=show` creates the session or updates it. When all 8 slots are full, the app evicts the least recently updated session, never the one with an open question. Unless `quiet=1`, the app signals the event ([Alerts](alerts.md)). It may also open that session: the Open alerts setting decides ([Settings](../usage/settings.md#general)). A question always takes the screen. While Settings or Launch is open, only a question takes the screen.

`op=remove` deletes the session. An open question is dropped with no reply.

```
op=show
sid=claude:my-app
agent=claude
project=my-app
state=ask
title=Deploy to prod?
body=main is green
opts=Ship it|Hold|Rollback
id=req_20e55c
```

```
op=remove
sid=claude:my-app
```

Agent marks, by prefix: `claude` starburst, `cursor` cube, `codex` or `openai` the Codex `>_`, `gemini` sparkle, `copilot` helmet, `windsurf` wave, `pi` the Greek letter pi, anything else a robot. The prefix is matched at the start of the name. `pi` counts only as a whole word: `pi` and `pi-agent` match, `pilot` does not.

## App to computer

### A button on a question

```
id=req_20e55c
sid=claude:my-app
index=2
label=Rollback
```

`index` is 0-based. `-1` means Back, and `label` is empty. The app then sets the session to `running` with title "Answered" (body = the label) or "Dismissed" (body "Back pressed").

### A queued message

Sent when you confirm a Queue line. It is not a question answer. There is no `id`.

```
op=send
sid=claude:my-app
text=Run the tests and fix what fails
```

`text` is one line, at most 60 printable ASCII characters. The daemon puts it in that session's outbox. An unknown `sid` is ignored and logged.

### Disconnect

Sent when you confirm **Settings > General > Disconnect** (Cancel and OK). It has no other key and no answer, and the app closes right after.

```
op=pause
```

The daemon turns the link off and keeps it off, as the `pause` op of the [daemon socket](daemon-socket.md) does, until `flipper-bridge connect`. The app sends nothing and stays open when there is no link.

## Files and Diff

The device asks. `path` is relative to the session folder. Empty is the root.

```
op=ls
sid=claude:my-app
path=src
```

```
op=cat
sid=claude:my-app
path=src/main.py
```

```
op=diff
sid=claude:my-app
path=
```

```
op=diff
sid=claude:my-app
path=src/main.py
part=staged
```

`part=staged` is the index. Without `part`, the path is the work tree. The app sends `part=staged` only for a file under the Staged heading. `path` holds at most 96 characters on the device.

The daemon answers with a message that does not change the session:

```
op=list
sid=claude:my-app
path=src
items=api/|utils/|main.py|.env
more=0
```

```
op=file
sid=claude:my-app
path=src/main.py
text=first line\nsecond line
```

`items` is at most 16 names, each at most 24 characters. A folder ends with `/`, so its name is cut to 23 characters. `more=1` when the folder has more than 16. The app then ends the list with the row `... more not shown`. For a diff list, groups start with `#Staged` and `#Changes`, and each file is a status letter, a space, and the last 22 characters of the name. For `text`, the daemon reads the first 4096 bytes of the file, drops blank lines and runs of spaces, and sends at most 600 characters. A line break counts as its two characters `\n`. `text` for a diff has headers removed and hunks reduced to `@@ <line>`.

Behaviour of the tabs: [Files and Diff](../usage/files-and-diff.md).

## Launch

Sent when the owner opens the Launch screen, and when they pick a template on it. The app asks for the list again after a start result closes, and on OK after `No answer` or `No templates`. Neither message has a `sid`. The device sends a template's name and nothing else: the prompt, the folder and the command come from `launch.json` on the computer ([Launch and schedule](../usage/launch-and-schedule.md)).

```
op=launches
```

The daemon answers with a host-to-app message that touches no session:

```
op=launchlist
items=Morning review|Run tests|Nightly audit
next=09:00|-|Mon 02:30
run=0|1|0
desc=Risks in yesterday's commits||Check the dependencies
```

`items` is at most 8 names (the first 8 templates of `launch.json`), each at most 24 printable ASCII characters without `|`. `next`, `run` and `desc` have the same count and order. `next` is when the schedule starts the template next, as text of at most 10 characters: `in 5m` inside the hour, `09:00` inside 24 hours, `Mon 09:00` inside a week, else `16 Nov`; `-` when the template has no schedule or cannot start (disabled, or launching is off). `run` is `1` while a run of the template is alive, else `0`. `desc` is each template's `description`, at most 40 printable ASCII characters without `|`, empty for a template without one. The app shows it on the `Start <name>?` screen. An app that gets no `desc` key shows its fixed sentence there. With no templates all four keys are sent empty (`items=`). With every value at its limit the message is 666 bytes.

```
op=launch
name=Morning review
```

The daemon starts the template and answers:

```
op=launched
name=Morning review
ok=1
note=Started
```

`ok` is `1` when the run started, else `0`. `note` is at most 40 printable ASCII characters: `Started`, `Opened in Terminal`, `Already running`, `Too many runs`, `Unknown template`, `Disabled`, `Launching is off`, `Folder missing`, `<program> not found`, `Terminal mode needs macOS`, `Start failed: ...`. A name the daemon does not know (or no name) answers `ok=0`, `note=Unknown template`. Every request is a line in the daemon log.

## Infrared

Host to app, only for a signal the owner mapped in `ir.json` ([Infrared](../usage/infrared.md)):

```
op=ir
proto=NEC
addr=00
cmd=46
n=1
```

`proto` is the protocol name exactly as the Flipper's `.ir` file has it (1 to 16 characters of letters, digits, `_`, `-`). `addr` and `cmd` are one hex number each, upper case, whole bytes, no `0x` and no spaces: the file's little-endian byte list `04 EF 00 00` is sent as `EF04`. The app accepts 1 to 8 hex digits in either case. `n` is how often the signal is sent, 1 to 3. Missing `n` means 1. The app skips a signal it cannot send (unknown protocol, bad hex, infrared busy) with one line in its log; there is no answer. The message touches no session.

App to host, when `IR remote` is on and the app decoded a key:

```
op=irkey
proto=NEC
addr=4
cmd=8
```

`addr` and `cmd` are upper-case hex without leading zeros; the daemon compares them as numbers and the protocol name without case. A held key arrives at most once per 1.5 seconds (the daemon also drops a repeat inside that time). A key that is not in `ir.json` is ignored without an answer. For a known key the daemon runs the action and answers:

```
op=irdone
ok=1
note=Approved
```

`ok` is `1` or `0`. `note` is at most 40 printable ASCII characters: `Approved`, `Dismissed`, `Picked <label>`, `Started <template>`, `Learned <name>`, `Nothing to approve`, `No open question`, `No option N to pick`, `Not stored`, or the launcher's reason. When a key answers a question, the daemon also sends the row's quiet `op=show` (`title=Answered` or `Dismissed`), which takes the question off the screen.

## NFC

Usage: [NFC](../usage/nfc.md). App to host, when `NFC` is on and a tag was read:

```
op=tag
uid=04A1B2C3D4E5F6
kind=ISO14443-3A
```

`uid` is 8 to 20 upper-case hex characters (4 to 10 bytes). The daemon compares it without case, and never writes it to its log. `kind` is a short type name, at most 16 characters. The app reads only one type, so it always sends `ISO14443-3A`. The daemon answers every tap:

```
op=tagged
ok=1
note=Started Morning review
```

`note` is at most 40 printable ASCII characters: `Started <template>`, `Approved`, `Learned <name>`, `<tag name>` or `Tag read` (an agent waited for the tap), `Unknown tag`, `Wrong badge`, `Nothing to approve`, `Unreadable tag`, `Not stored`, or the launcher's reason (`Already running`, `Launching is off`, `Unknown template`, ...).

A badge question is an `op=show` question with one more key and one option:

```
op=show
sid=claude:1a2b3c4d
state=ask
title=Allow Bash?
body=git push --force origin main
opts=Tap badge
id=req_20e55c
badge=1
```

Only the tap of a tag registered as `badge` answers it: the daemon then sends `op=tagged` with `ok=1` and `note=Approved`, and the row's quiet `op=show` (`title=Answered`). While a badge question is on screen every other tap is answered with `ok=0` (also a tap that a learn took), so `ok=1` always means the question is approved. Back answers as for any question (`index=-1`). An app that does not know `badge` shows a normal question; the daemon does not accept a button answer (`index` 0 or more) to a badge question: the asker gets `index -1, timed_out true`, as for an unanswered question, and the computer's own prompt asks.

## Replay

Before the new message, whenever the app starts, the daemon sends `op=show` with `quiet=1` and no `ev` for every remembered session. The list rebuilds without a buzz.
