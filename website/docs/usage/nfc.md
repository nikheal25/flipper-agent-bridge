---
title: NFC tap and badge
sidebar_label: NFC
description: An NFC tag starts a launch template, and a badge approves the commands you marked as risky.
---

# NFC tap and badge

Tap the Flipper on an NFC tag and the launch template tied to that tag starts. For commands you mark as risky, a button press is not enough: the Flipper asks for your badge.

NFC is off by default: turn on `NFC` in the device's Settings (General). Off, the NFC chip is never powered.

- On, the app scans while the home list or the Launch screen is on screen, and always while a badge question is open. It never scans on the disconnected screen.
- It reads ISO 14443-3A tags, and only their UID.
- One tap is one read: the same tag is read again only after it was away for 2 seconds.

:::warning Security
A UID can be copied by anyone who reads the tag. The badge proves the presence of an object, not your identity. It protects against a stray button press and against approving from across the room, not against a prepared attacker.

`tags.json` holds the UIDs: `flipper-bridge nfc` writes it as an owner-only file, and the UIDs are in no log.
:::

## Tap to launch

```sh
flipper-bridge nfc learn desk --launch "Morning review"
flipper-bridge nfc list
flipper-bridge nfc remove desk
```

After `learn`, tap the tag on the back of the Flipper within 30 seconds. `--timeout N` changes the wait (1 to 120 seconds). `learn` needs the daemon, and fails at once with `the link is off: run flipper-bridge connect` while the link is off.

- `learn` checks that the [launch template](launch-and-schedule.md) exists, waits for the next tap and stores the tag. The Flipper shows `Learned desk`.
- It prints the tag's UID; no other command and no log line does.
- While a learn waits, the tap goes to it and the tag's old action does not run. Only one learn waits at a time.
- A tag already stored under another name is refused: remove that name first.

After a tap the Flipper shows the result: `Started Morning review`, `Unknown tag`, or the launcher's reason (`Already running`, `Launching is off`, `Unknown template`, ...).

## Badge to approve

```sh
flipper-bridge nfc learn badge --badge
flipper-bridge nfc rules add "git push --force"
flipper-bridge nfc rules add "re:rm\s+-rf"
flipper-bridge nfc rules list
flipper-bridge nfc rules remove "git push --force"
```

Badge approval needs `permission_wait_s` turned on: set `"permission_wait_s": 30` in `config.json` and run `flipper-bridge setup` again. With the default `0` no permission question is asked on the Flipper.

When a permission question matches a rule, the Flipper shows it with no option rows and the line `Tap badge to approve`.

- OK does nothing. Back dismisses the question.
- A tag registered as `badge` answers allow, and the Flipper shows `Approved`.
- Any other tag gives `Wrong badge` and the question stays.
- With no badge before `permission_wait_s` ends, the computer's own prompt asks, as for any unanswered question.

**What a rule matches.** A rule applies to permission questions only: questions whose options are exactly `Allow` and `Deny`, which is what the hooks send. An agent's own `flipper_ask` keeps its buttons. The rule is matched against the question's title, a space, and its body:

| Agent | The text |
|---|---|
| Claude Code | `Allow <tool>? <detail>`, for example `Allow Bash? git push --force origin main`. The detail is the command, else the file path, else the tool's own description, else the tool's input as JSON. A rule sees the whole detail, also the part the screen does not show. |
| Cursor | None. Cursor asks on the computer, so no badge rule applies to it. |
| pi | None. pi asks on the computer, so no badge rule applies to it. |

A rule is a substring, compared without case. A rule that starts with `re:` is a regular expression (Python syntax, also without case), for example `re:^Allow Bash\? .*\bsudo\b`. A rule is at most 200 characters, and `tags.json` holds at most 32 rules.

Badge questions need `permission_wait_s` above 0: with 0 (the default) no permission question goes to the Flipper. A remote key never answers a badge question. An older app that does not know badge questions shows a normal question with the one button `Tap badge`; the daemon does not accept that button as approval, and the computer asks.

To try a rule without an agent:

```sh
flipper-bridge ask "Allow Bash?" --body "git push --force" --opts "Allow|Deny"
```

## `tags.json`

The file is `~/.config/flipper-agent-bridge/tags.json`. `flipper-bridge nfc` writes it as an owner-only file (mode 0600). You can edit it by hand; the daemon reads it again when it changes.

```json
{
  "tags": {
    "desk": {"uid": "04A1B2C3D4E5F6", "action": "launch:Morning review"},
    "badge": {"uid": "0A1B2C3D", "action": "badge"}
  },
  "badge_rules": ["git push --force", "re:rm\\s+-rf"]
}
```

A `uid` is 8 to 20 hex characters in whole bytes (an even count), compared without case; spaces and colons between the bytes are dropped. An `action` is `badge` or `launch:<template>`. A name is at most 24 printable ASCII characters.

The file holds at most 64 tags, and one tag under one name only. A bad entry is skipped and listed by `flipper-bridge nfc list` as a problem; the rest work. Rules without a badge tag are a problem too: a matching question can then only be answered on the computer.

The daemon log names a tag by its name, or by a short hash (`tag#1a2b3c4d`) while it has none. It never holds a UID.

## Agents

`flipper_nfc_wait_tap(timeout_s)` waits for the next tap (30 seconds by default, 1 to 120) and returns the name of a known tag or `unknown`. It returns `timed_out: true` when no tag came. While the link is off it returns at once with `tag: null`, `timed_out: true`, `paused: true` and a note that says `the link is off`. The tag's own action does not run for that tap.

`flipper_tags` lists names, actions and the badge rules. Neither returns a UID. While a badge question is open, a tap goes to that question and not to a waiting agent.

## When something is wrong

| The Flipper shows | Cause |
|---|---|
| `Unknown tag` | The tag is not in `tags.json`. |
| `Wrong badge` | A badge question is open and the tag is not a badge. |
| `Nothing to approve` | A badge was tapped and no badge question is on screen. |
| `NFC not available` | The NFC chip is busy or did not start. The app tries again on the next screen entry. |
| `Not linked` | No computer link at tap time. Nothing is kept for later. |
| `Turn NFC on in Settings` | A badge question is open and NFC is off. Turn NFC on to answer it, or let the computer ask when `permission_wait_s` ends. |
| `Unreadable tag` | The UID the app sent is not 4 to 10 bytes. |
| `Not stored` | A learn saw the tap but could not store the tag, for example because it is already stored under another name. |

Wire messages: [Wire messages](../reference/wire-messages.md#nfc). Daemon ops: [Daemon socket](../reference/daemon-socket.md).
