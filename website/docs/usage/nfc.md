---
title: NFC tap and badge
sidebar_label: NFC
description: An NFC tag starts a launch template, and a badge approves the commands you marked as risky.
---

# NFC tap and badge

Tap a tag to start a launch template. For commands you mark as risky, the Flipper asks for your badge instead of a button.

## Turn it on

Turn on `NFC` in Settings, General ([Settings](settings.md#on-the-flipper)). Off, the chip is never powered. On, the app reads the UID of ISO 14443-3A tags while the home list or Launch is on screen, and while a badge question is open.

:::warning Security
Anyone who reads a tag can copy its UID. A badge proves an object is present, not who you are. It stops a stray button press and approval from across the room, not a prepared attacker. `tags.json` holds the UIDs and is written owner-only; no log holds a UID.
:::

## Tap to launch

```sh
flipper-bridge nfc learn desk --launch "Morning review"
flipper-bridge nfc list
flipper-bridge nfc remove desk
```

`learn` checks that the [launch template](launch-and-schedule.md) exists, then waits 30 seconds for a tap (`--timeout N`, 1 to 120). It needs the daemon, prints the UID, and refuses a tag stored under another name.

After a tap, the Flipper shows `Started Morning review`, `Unknown tag`, or the reason (`Already running`, `Launching is off`, `Unknown template`).

## Badge to approve

```sh
flipper-bridge nfc learn badge --badge
flipper-bridge nfc rules add "git push --force"
flipper-bridge nfc rules add "re:rm\s+-rf"
flipper-bridge nfc rules list
flipper-bridge nfc rules remove "git push --force"
```

When a permission question matches a rule, the Flipper shows no options and the line `Tap badge to approve`. OK does nothing; Back dismisses. A tag stored as `badge` allows it (`Approved`). Any other tag shows `Wrong badge`. With no badge before `permission_wait_s` ends, the computer's prompt asks.

A rule applies to permission questions only (options exactly `Allow` and `Deny`). It is matched against the title, a space and the body. For Claude Code that is `Allow <tool>? <detail>`, for example `Allow Bash? git push --force origin main`; the detail is the command, else the file path, else the tool's description, else its input as JSON. Cursor and pi ask on the computer, so no rule applies. An agent's own `flipper_ask` keeps its buttons.

A rule is a case-insensitive substring. `re:` starts a case-insensitive Python regular expression, for example `re:^Allow Bash\? .*\bsudo\b`. A rule has up to 200 characters, and there are up to 32 rules. Badge questions need `permission_wait_s` above 0. A remote key never answers one.

## tags.json

`~/.config/flipper-agent-bridge/tags.json` is written owner-only (mode 0600). The daemon re-reads it when it changes.

```json
{
  "tags": {
    "desk": {"uid": "04A1B2C3D4E5F6", "action": "launch:Morning review"},
    "badge": {"uid": "0A1B2C3D", "action": "badge"}
  },
  "badge_rules": ["git push --force", "re:rm\\s+-rf"]
}
```

A `uid` is 8 to 20 hex characters in whole bytes (spaces and colons are dropped). An `action` is `badge` or `launch:<template>`. A name has up to 24 printable ASCII characters. The file holds up to 64 tags, and each tag under one name. `nfc list` shows bad entries as problems.

## Agents

`flipper_nfc_wait_tap(timeout_s)` waits for the next tap (30 seconds, 1 to 120) and returns the tag's name or `unknown`, or `timed_out: true`. With the link off it returns at once with `paused: true`. `flipper_tags` lists names, actions and rules. Neither returns a UID. A badge question takes the tap before a waiting agent.

## Troubleshooting

| The Flipper shows | Cause |
|---|---|
| `Unknown tag` | The tag is not in `tags.json`. |
| `Wrong badge` | A badge question is open and the tag is not a badge. |
| `Nothing to approve` | A badge was tapped with no badge question on screen. |
| `NFC not available` | The chip is busy or did not start. The app retries on the next screen entry. |
| `Not linked` | No computer link at tap time. Nothing is kept. |
| `Turn NFC on in Settings` | A badge question is open and NFC is off. |

See also: [Wire messages](../reference/wire-messages.md#nfc), [Daemon socket](../reference/daemon-socket.md).
