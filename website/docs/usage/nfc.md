---
title: NFC
sidebar_label: NFC
description: Tap an NFC tag to start a launch template, and require your badge before risky commands run.
---

# NFC

The Flipper reads NFC tags. The bridge uses that two ways:

- **Tap to launch.** Tap a sticker or card to start a [launch template](launch-and-schedule.md).
- **Approve with a badge.** For commands you mark as risky, the Flipper asks for your badge instead of a button.

## Turn NFC on

On the Flipper: **Settings, General, NFC: on**. Or from the computer:

```sh
flipper-bridge settings set nfc=on
```

When NFC is off, the chip is never powered. When it is on, the Flipper reads tags only while the home list or Launch is on screen, or a badge question is open. Most stickers and cards work (NTAG, MIFARE).

:::warning
Anyone who can read your tag can copy it. A badge proves that the object is near, **not who you are**. It stops a stray button press, not a prepared attacker.
:::

## Start a template with a tag

Teach the bridge a tag. The command waits 30 seconds for the tap:

```sh
flipper-bridge nfc learn desk --launch "Morning review"
```

Now a tap on that tag starts Morning review. The Flipper shows "Started Morning review", "Unknown tag", or why it did not start.

To list your tags:

```sh
flipper-bridge nfc list
```

To forget one:

```sh
flipper-bridge nfc remove desk
```

## Approve commands with a badge

### 1. Register your badge

```sh
flipper-bridge nfc learn badge --badge
```

### 2. Mark risky commands

A rule matches when its text appears in the permission question, ignoring case:

```sh
flipper-bridge nfc rules add "git push --force"
```

For a pattern, start the rule with **re:** and write a regular expression:

```sh
flipper-bridge nfc rules add "re:rm\s+-rf"
```

To list the rules:

```sh
flipper-bridge nfc rules list
```

To remove a rule:

```sh
flipper-bridge nfc rules remove "git push --force"
```

### 3. Answer with the badge

When a Claude Code permission question matches a rule, the Flipper shows **no options**, only "Tap badge to approve". Hold your badge to the back of the Flipper.

| You do | Result |
|---|---|
| **Tap the badge** | The command is allowed. The Flipper says "Approved". |
| **Tap another tag** | The Flipper says "Wrong badge". |
| **Back** | Skips. The terminal asks. |
| **Nothing** | After 10 minutes the terminal asks. |

Rules apply to **Claude Code permission questions only**. Cursor and pi ask on the computer. Badge questions need **permission_wait_s** above **0**, and a remote key never answers them.

## Problems

| The Flipper shows | Fix |
|---|---|
| **Unknown tag** | Teach the tag first. See [Tap to launch](#start-a-template-with-a-tag) and [Approve with a badge](#approve-commands-with-a-badge). |
| **Wrong badge** | Use the tag you taught as badge. |
| **Nothing to approve** | No badge question is open. |
| **Turn NFC on in Settings** | A badge question waits, and NFC is off. |
| **NFC not available** | The chip is busy. It tries again when you return to the home list. |
| **Not linked** | The computer link is off. Nothing was sent. |

## The tag file

Tags and rules live in ~/.config/flipper-agent-bridge/tags.json, readable by you only. The bridge reads it again when it changes. No log holds a tag's ID.
