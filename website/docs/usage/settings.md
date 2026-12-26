---
title: Settings
sidebar_label: Settings
description: The settings of the Flipper app and of the daemon. One page for each group, such as profiles, sound and buzz, alerts and the connection.
---

# Settings

The settings control how the Flipper notifies you, what it shows, and how long the Bluetooth connection stays on. The defaults work, so you do not need to change anything. Each group of settings has its own page.

The daemon is the bridge's background program on your computer. A session is one conversation with an agent, and each session has one row on the Flipper.

| Settings | Where you change them | What they control |
|---|---|---|
| **Flipper settings** | [On the Flipper](#on-the-flipper), or [from the terminal](settings/terminal.md) | Light, buzz and sound, the session list, the question reminder, NFC and the IR remote. |
| **Daemon settings** | In a [file on your computer](settings/computer.md) | How long the connection, the session rows and the permission prompts last, and the hours without sound at night. |

## Settings pages

The cards show the eight pages of this section.

<FeatureCards group="settings" />

## Open Settings on the Flipper {#on-the-flipper}

The Flipper needs the Agent Bridge app, which setup installed ([Quickstart](getting-started.md)). You do not need the computer.

1. On the Flipper, open **Apps, Tools, Agent Bridge**. The home screen shows the list of sessions.
2. Press **Left**, or select the **Settings** row at the end of the list.
3. Change a setting with the buttons in the table.
4. Press **Back** until the home screen shows. The app then saves your changes.

<Screen src="/img/settings.png" alt="Settings on the Flipper: Profile Normal, Silence off, General all on, Alerts Normal" caption="Settings, first page." />

The line below the rows explains the selected row.

| Button | Effect |
|---|---|
| **Up, Down** | Move between rows. |
| **Left, Right** | Change the value. |
| **OK** | Open a group, or change to the next value. In Alerts, play the selected alert to test it. |
| **Back** | Go back one page. On the first page, **save** and return to the home screen. |
| **Hold Back** | Save and close the app. |

## Rows of the first page

The first page has seven rows.

| Row | What it does | Values |
|---|---|---|
| **[Profile](settings/profiles.md)** | Sets all alerts at once. | Loud, Normal (default), Quiet, Silent. Custom shows your own mix. |
| **[Silence](settings/silence.md)** | No sound and no buzz, for a meeting. | on, off (default) |
| **[General](settings/general.md)** | Opens twelve rows: outputs, session list, connection and readers. | **all on**, or a note of what is off, such as **no sound** or **2 outputs off**. |
| **[Alerts](settings/alerts.md)** | Opens the list of events, each with its alert level. | The name of a profile, or Custom. |
| **[Question reminder](settings/question-reminder.md)** | Opens the settings of the reminder for unanswered questions. | **2m x3** (every 2 minutes, 3 times), **blink only** or **off**. |
| **[About](#about)** | Shows the version, connection, sessions and readers. | linked, no link |
| **[Reset to defaults](#reset-to-defaults)** | Sets all settings on the Flipper back to their defaults. | |

## About

About shows the state of the app. You cannot change anything on this page.

| Line | Shows |
|---|---|
| **Header** | The app version. |
| **Link** | **linked** and the time since the connection started, or **not linked**. |
| **Sessions** | How many rows are in use, such as **3 of 8**. |
| **Readers: NFC** | **off**: the setting is off. **on**: the setting is on. **err**: the reader did not start. |
| **Readers: IR** | **off**: the setting is off. **rx**: the setting is on, and the Flipper can receive remote keys. **err**: the receiver did not start. |
| **Last lines** | The folder of the app's files on the SD card. Without a connection, these lines show what to check. |

## Reset to defaults

This row sets every setting on the Flipper back to its default. It also turns off Silence, NFC and the IR remote. Your saved messages and the [settings on your computer](settings/computer.md) do not change.

The Flipper first asks **Reset settings?** Press **OK** to reset, or **Back** to cancel. The Settings screen then shows **Defaults restored**.

## Settings of other features

These features keep their data in their own files: [launch templates](launch-and-schedule.md#the-template-file), [infrared signals and keys](infrared.md#the-mapping-file), [NFC tags and badge rules](nfc.md#the-tag-file) and [saved messages](saved-messages.md#change-the-messages).

If a setting or the connection does not work, see [Troubleshooting](troubleshooting.md).
