---
title: NFC tags and badge
sidebar_label: NFC tags and badge
description: Tap an NFC tag to start a launch template, and require your badge to approve risky commands on the Flipper.
---

# NFC tags and badge

An NFC tag is a sticker or card that the Flipper reads when you hold it to the Flipper's back. The bridge, the program that you installed on your computer, uses tags in two ways. You can set up one or both.

| Use | What it does |
|---|---|
| [Tap to launch](#start-a-template-with-a-tag) | You tap a tag, and an agent starts on your computer from a [launch template](launch-and-schedule.md), which is a saved agent, folder and prompt. |
| [Approve with a badge](#approve-commands-with-a-badge) | You mark commands as risky. On the Flipper, only your own tag, the badge, can approve them. This applies to Claude Code permission prompts, and to a question from an agent whose options are exactly Allow and Deny. It does **not** apply to Cursor, pi or Claude Code subagents, because their prompts show only on the computer. |

## Before you begin

Check that you have these things.

- The bridge, installed with the [Quickstart](getting-started.md), and the Flipper on and near your computer.
- An NFC tag of the type ISO 14443-3A. Most NFC stickers and cards have this type, such as NTAG and MIFARE. Cards that use 125 kHz do not work.

Run the commands on this page in a terminal on your computer.

## Turn NFC on

On the Flipper, open the Agent Bridge app (**Apps, Tools, Agent Bridge**). Then set **Settings, General, NFC: on**.

<Screen src="/img/settings-nfc.png" alt="Settings, General on the Flipper with the NFC row selected: Read tags, home and Launch" caption="Settings, General, NFC." />

You can also turn it on from the computer. The first command changes the setting and closes the Agent Bridge app. The second command opens the app again.

```sh
flipper-bridge settings set nfc=on
flipper-bridge connect
```

The Flipper reads tags only while the app shows the home screen (the list of sessions), the Launch screen (your templates) or a [badge question](#3-answer-with-the-badge).

## Start a template with a tag

You need a launch template first. See [Create a template](launch-and-schedule.md#create-a-template). This example uses the template Morning review and gives the tag the name desk.

<Steps>

1. Open the home screen of the Agent Bridge app on the Flipper.
2. Run this command:

   ```sh
   flipper-bridge nfc learn desk --launch "Morning review"
   ```

3. Within 30 seconds, hold the tag to the back of the Flipper. The Flipper shows "Learned desk".
4. Take the tag away for a few seconds, then tap it again. The template starts, and the Flipper shows "Started Morning review", or the reason why it did not start.

</Steps>

To list your tags, or forget one:

```sh
flipper-bridge nfc list
flipper-bridge nfc remove desk
```

## Approve commands with a badge

When Claude Code needs your permission to run a command, it asks in the terminal and on the Flipper. See [Answer permission prompts](questions.md). For a command that you marked as risky, the Flipper asks for your badge, so an accidental button press cannot approve it.

:::warning What the badge does not protect
- **The terminal is not blocked.** Any person at your keyboard can approve the command there without the badge.
- **A command that runs without a prompt needs no badge.** If your Claude Code settings already allow a command, Claude Code does not ask, and your rule has no effect.
- **A person who can read your tag can copy it.** The badge shows only that the tag is near the Flipper, not who holds it.
:::

### 1. Register your badge

Open the home screen of the Agent Bridge app. Run this command, then hold the tag to the back of the Flipper within 30 seconds. The Flipper shows "Learned badge".

```sh
flipper-bridge nfc learn badge --badge
```

To replace your badge, run the command again with a new tag. To add a second badge, use another name in place of **badge**. To remove the badge:

```sh
flipper-bridge nfc remove badge
```

### 2. Mark risky commands

A rule is a piece of text. A permission prompt that contains this text, for example in its command or file path, needs the badge. Uppercase and lowercase letters count as the same.

```sh
flipper-bridge nfc rules add "git push --force"
```

To match a pattern, start the rule with **re:** and then write a regular expression.

```sh
flipper-bridge nfc rules add "re:rm\s+-rf"
```

To list the rules, or remove one:

```sh
flipper-bridge nfc rules list
flipper-bridge nfc rules remove "git push --force"
```

### 3. Answer with the badge

When a permission prompt matches a rule, the Flipper shows **no options**, only "Tap badge to approve". This is a badge question.

| You do | Result |
|---|---|
| **Tap the badge** | The command is allowed. The Flipper says "Approved". |
| **Tap another tag** | The Flipper says "Wrong badge". The question stays open. |
| **Press Back** | The question leaves the Flipper. |
| **Nothing** | The question leaves the Flipper after 10 minutes. |

If NFC is off, the Flipper shows "Turn NFC on in Settings" in place of "Tap badge to approve". If you have no badge, every tag gives "Wrong badge". To deny a command, use the terminal.

### 4. Test the badge

These commands add a rule, show a test question on the Flipper for up to 2 minutes, and then remove both.

```sh
flipper-bridge nfc rules add "badge-test"
flipper-bridge ask "badge-test" --opts "Allow|Deny" --agent test --project test
flipper-bridge remove --agent test --project test
flipper-bridge nfc rules remove "badge-test"
```

The Flipper shows "Tap badge to approve". Tap your badge. The Flipper says "Approved".

### When the badge question does not appear

The Flipper shows no badge question in these cases:

- Your Claude Code settings already allow the command, or no rule matches it.
- An agent uses another Flipper app at that moment.
- You set **permission_wait_s** to **0** in the settings of the daemon, the [bridge's background program](settings.md#daemon-settings-configjson).

## Problems

For other problems, see [Troubleshooting](troubleshooting.md).

| The Flipper shows | Fix |
|---|---|
| **Unknown tag** | Teach the bridge the tag first. See [Tap to launch](#start-a-template-with-a-tag) and [Approve with a badge](#approve-commands-with-a-badge). |
| **Wrong badge** | Use the tag that you registered as your badge. |
| **Turn NFC on in Settings** | A badge question is open, but NFC is off. [Turn NFC on](#turn-nfc-on). |
| **Unreadable tag** | Tap the tag again. If the message returns, use another tag. |
| **NFC not available** | The NFC chip is busy, or the Flipper has too little free memory. Go back to the home screen. The Flipper then tries again. |
| **Not linked** | The connection to the computer is down. The Flipper sent nothing. [Connect again](troubleshooting.md#bluetooth-connection). |

After a tap, the Flipper can also show why a template did not start. See [the messages of the Launch screen](launch-and-schedule.md#from-the-flipper).

A command can show these messages.

| The command says | Fix |
|---|---|
| **No tap in 30 s** | Turn NFC on, and keep the home screen of Agent Bridge open. If the message returns, the Flipper cannot read this type of tag. |
| **no template named ...** | Create the [launch template](launch-and-schedule.md#create-a-template) first. |
| **this tag is already ...** | You already taught the bridge this tag under another name. Remove that name first. |
| **the link is off**, **the daemon is not running** | The connection is off, or the daemon stopped. [Connect again](troubleshooting.md#bluetooth-connection). |

## The tag file

Your tags and rules are in the file ~/.config/flipper-agent-bridge/tags.json. You can edit it yourself.
