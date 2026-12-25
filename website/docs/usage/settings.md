---
title: Settings
sidebar_label: Settings
description: Every setting of the Flipper app and of the daemon, with its values and default, and how to turn off the connection.
---

# Settings

This page lists every setting of the bridge. The settings control how the Flipper alerts you, what it shows, and how long the Bluetooth connection stays on. The defaults work, so you do not need to change anything.

The daemon is the bridge's background program on your computer. A session is one conversation with an agent, and each session has one row on the Flipper.

| Settings | Where you change them | What they control |
|---|---|---|
| [Flipper settings](#on-the-flipper) | On the Flipper, or [from the terminal](#set-flipper-settings-from-the-terminal) | Light, buzz and sound, the session list, the question reminder, NFC and the IR remote. |
| [Daemon settings](#daemon-settings-configjson) | In a file on your computer | How long the connection, the session rows and the permission prompts last, and the hours without sound at night. |

To use the Flipper for something else, see [Turn off the connection](#turn-off-the-connection).

These features keep their data in their own files: [launch templates](launch-and-schedule.md#the-template-file), [infrared signals and keys](infrared.md#the-mapping-file), [NFC tags and badge rules](nfc.md#the-tag-file) and [saved messages](saved-messages.md#change-the-messages).

## On the Flipper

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

The first page has seven rows.

| Row | What it does | Values |
|---|---|---|
| **[Profile](#profile)** | Sets all alerts at once. | Loud, Normal (default), Quiet, Silent. Custom shows your own mix. |
| **[Silence](#silence)** | No sound and no buzz, for a meeting. | on, off (default) |
| **[General](#general)** | Opens twelve rows: outputs, session list, connection and readers. | **all on**, or a note of what is off, such as **no sound** or **2 outputs off**. |
| **[Alerts](#alerts)** | Opens the list of events, each with its alert level. | The name of a profile, or Custom. |
| **[Question reminder](#question-reminder)** | Opens the settings of the reminder for unanswered questions. | **2m x3** (every 2 minutes, 3 times), **blink only** or **off**. |
| **[About](#about)** | Shows the version, connection, sessions and readers. | linked, no link |
| **[Reset to defaults](#reset-to-defaults)** | Sets all settings on the Flipper back to their defaults. | |

### Profile

A profile sets the level of every alert in one step. It also sets Sound, Vibration, LED and Wake screen in General. It does not change any other setting. If you change one of these settings later, the row shows **Custom**. If you then select a profile, you can go back to Custom only until the app closes.

| Profile | What it does |
|---|---|
| **Loud** | All [events](#alerts) light, buzz and sound, except tool calls, which only light and buzz. |
| **Normal** | The default. Question, Done, Failed, Needs you and Subagent start use light, buzz and sound. Link lost only lights. |
| **Quiet** | No sound. Questions, Done, Failed and Needs you light and buzz. Subagent start and Link lost only light. |
| **Silent** | No sound, no buzz, and the screen stays dark. Questions, Done, Failed, Needs you and Link lost only light. |

### Silence

Use this switch in a meeting. When it is on, there is **no sound and no buzz** for any event. The LED and the screen still work, and the home screen shows **silent**.

These four settings are separate.

| Setting | Sound | Buzz | When it applies |
|---|---|---|---|
| **Silence**, a row on the Flipper | off | off | All day, until you turn it off. |
| **Silent**, a profile on the Flipper | off | off | All day, until you select another profile. |
| **Night mode**, a row in General on the Flipper | off | stays on | **All day**, until you turn it off. It has no hours. |
| **night_mode**, a key in the [daemon settings](#daemon-settings-configjson) on the computer | off | stays on | **Only between two hours**, every night. |

### General

General has twelve rows.

<Screen src="/img/settings-general.png" alt="General on the Flipper: Sound on, Vibration on, LED on, Wake screen on" caption="Settings, General: the first four of twelve rows." />

| Row | Values | Default | What it does |
|---|---|---|---|
| **Sound** | on, off | on | Off: no event makes a sound. |
| **Vibration** | on, off | on | Off: the Flipper never buzzes. |
| **LED** | on, off | on | Off: the LED stays dark. |
| **Wake screen** | on, off | on | On: a question turns on the backlight. |
| **List order** | Newest first, Active first | Newest first | The order of the sessions on the home screen. Newest first puts the session with the latest update at the top. Active first uses this order: needs you, working, idle, failed, done. |
| **Link lost** | close 10 s, close 30 s, close 2 min, stay open | close 30 s | How long the app stays open after the connection drops. The alert for this event is a separate row in [Alerts](#alerts). |
| **Open alerts** | from home, always, never | from home | When an alert opens its session on the screen. **from home**: only while the home screen shows. **always**: from other screens too, except Settings and Launch. **never**: not by itself. A new question always opens, also with **never**. |
| **Alert banner** | off, buzz+sound, all | buzz+sound | Which alerts show a [banner](the-screen.md#alert-banner), a line at the top of the screen that names the event. The banner does not change the alert itself. **off**: no banner. **buzz+sound**: a banner for alerts that buzz or make a sound. **all**: also for alerts that only light. |
| **NFC** | on, off | off | On: the Flipper reads NFC tags. It reads them on the home screen, on the Launch screen (the list of saved agent tasks), and while a question waits for your badge (an NFC tag that you registered). See [NFC tags and badge](nfc.md). |
| **IR remote** | on, off | off | On: you can answer questions with a TV remote. See [Infrared status light and TV remote](infrared.md#answer-with-a-tv-remote). |
| **Night mode** | on, off | off | On: no sound, all day. To compare it with the night hours, see [Silence](#silence). |
| **Disconnect** | | | Turns off the connection to the computer. See [Turn off the connection](#turn-off-the-connection). |

### Alerts

Alerts has one row for each of the eleven events, such as a finished turn. A turn is the work of an agent on one prompt. The level in a row sets what the Flipper does for that event. An effect that is off in General (Sound, Vibration or LED) stays off. Silence and Night mode also limit the effects.

Press **OK** to test the selected alert. The line below the rows then shows what played, such as **green, buzz, sound**. If the alert has no effect, the line shows **nothing: it is off**.

<Screen src="/img/settings-alerts.png" alt="Alerts on the Flipper: Question, Done, Failed and Needs you, each set to all" caption="Settings, Alerts. OK plays the selected alert." />

| Level | Effect |
|---|---|
| **all** | Light, buzz and sound. A question also lights the screen. |
| **light+buzz** | Light and buzz. |
| **buzz** | Buzz only. |
| **light** | Light only. |
| **off** | Nothing. |

These are the events and their default levels.

| Event | When it happens | Default |
|---|---|---|
| **Question** | An agent asks you a question. | all |
| **Done** | A turn finished. | all |
| **Failed** | A turn stopped with an error. | all |
| **Needs you** | An agent waits for you on the computer, or sends you a note. | all |
| **Update** | An agent uses a Flipper tool to report that it is working. | off |
| **Tool call** | The agent calls a tool. The Flipper gives at most one alert each second. | off |
| **New task** | A prompt or a saved message reaches the agent. | off |
| **Subagent start** | The agent starts a subagent, a second agent that does a part of the task. | all |
| **Subagent done** | A subagent finished. | off |
| **Session open** | A session starts. | off |
| **Link lost** | The Bluetooth connection to the computer drops. | light |

For the color and sound of each event, see [Alerts](../reference/alerts.md).

:::note No sound or buzz?
The settings of the Flipper itself also apply. On the Flipper, check the volume and the vibration in Settings, Notifications.
:::

### Question reminder

While a question waits for your answer, the LED blinks. The Flipper also buzzes again at set times, without sound. The reminder stops when you answer, when the connection drops, or when the app closes.

The blink needs **LED** on in General. The buzz needs **Vibration** on, Silence off, and a **Question** alert level that includes buzz.

<Screen src="/img/settings-reminder.png" alt="Question reminder on the Flipper: Buzz again every 2 min, Buzz at most 3, Keep blinking 5 min, Blink colour yellow" caption="Settings, Question reminder." />

| Row | Values | Default | What it does |
|---|---|---|---|
| **Buzz again** | off, every 1 min, every 2 min, every 5 min | every 2 min | How often the Flipper buzzes again. |
| **Buzz at most** | 1, 2, 3, 5 | 3 | The highest number of extra buzzes for one question. |
| **Keep blinking** | off, 1 min, 2 min, 5 min, until answered | 5 min | How long the LED blinks. |
| **Blink colour** | none, magenta, green, red, yellow, blue, cyan, white | yellow | The color of the blink. **none** also means yellow. To stop the blink, set Keep blinking to off. |

### About

About shows the state of the app. You cannot change anything on this page.

| Line | Shows |
|---|---|
| **Header** | The app version. |
| **Link** | **linked** and the time since the connection started, or **not linked**. |
| **Sessions** | How many rows are in use, such as **3 of 8**. |
| **Readers: NFC** | **off**: the setting is off. **on**: the setting is on. **err**: the reader did not start. |
| **Readers: IR** | **off**: the setting is off. **rx**: the setting is on, and the Flipper can receive remote keys. **err**: the receiver did not start. |
| **Last lines** | The folder of the app's files on the SD card. Without a connection, these lines show what to check. |

### Reset to defaults

This row sets every setting on the Flipper back to its default. It also turns off Silence, NFC and the IR remote. Your saved messages and the daemon settings do not change.

The Flipper first asks **Reset settings?** Press **OK** to reset, or **Back** to cancel. The Settings screen then shows **Defaults restored**.

## Set Flipper settings from the terminal

You can also change these settings in a terminal on your computer. Keep the Flipper near the computer. The app can be closed, but the connection must not be [turned off](#turn-off-the-connection).

This command prints the settings file of the Flipper. It prints nothing until you change a setting for the first time. A setting that is not in the output has its default value.

```sh
flipper-bridge settings
```

This command changes one or more settings. If the app is open, the command closes it. The app opens again with the new settings at the next activity of an agent.

```sh
flipper-bridge settings set silent=on ev_tool=light remind_every=5m
```

:::warning
The command **shows no error for a wrong key or value**. The Flipper ignores a wrong key. For a wrong value, it uses the default. Check the result on the Settings screen of the Flipper.
:::

These keys set the rows of the first page, General and Question reminder. The key **silent** sets the Silence row, not the Silent profile.

| Key | Row on the Flipper | Values | Default |
|---|---|---|---|
| **silent** | Silence | on, off | off |
| **sound** | Sound | on, off | on |
| **vibro** | Vibration | on, off | on |
| **led** | LED | on, off | on |
| **wake** | Wake screen | on, off | on |
| **sort** | List order | newest, active | newest |
| **link_lost** | Link lost | 10s, 30s, 2m, stay | 30s |
| **open_on** | Open alerts | home, always, never | home |
| **banner** | Alert banner | off, buzz (**buzz+sound** on the Flipper), all | buzz |
| **nfc** | NFC | on, off | off |
| **ir_remote** | IR remote | on, off | off |
| **night** | Night mode | on, off | off |
| **remind_every** | Buzz again | off, 1m, 2m, 5m | 2m |
| **remind_max** | Buzz at most | 1, 2, 3, 5 | 3 |
| **remind_light** | Keep blinking | off, 1m, 2m, 5m, always | 5m |
| **remind_led** | Blink colour | none, magenta, green, red, yellow, blue, cyan, white | yellow |

These keys set the rows of Alerts. The values are off, light, buzz, light+buzz and all.

| Key | Event | Default |
|---|---|---|
| **ev_question** | Question | all |
| **ev_done** | Done | all |
| **ev_failed** | Failed | all |
| **ev_attention** | Needs you | all |
| **ev_update** | Update | off |
| **ev_tool** | Tool call | off |
| **ev_task** | New task | off |
| **ev_subagent** | Subagent start | all |
| **ev_subagent_done** | Subagent done | off |
| **ev_session** | Session open | off |
| **ev_link_lost** | Link lost | light |

A profile has no key. Set it on the Flipper.

The Flipper keeps the settings on its SD card, in the file apps_data/agent_bridge/settings.txt.

## Daemon settings (config.json)

These settings are in a file on your computer. You cannot change them on the Flipper. The path of the file is **~/.config/flipper-agent-bridge/config.json**.

1. Open the file in a text editor. It already contains the address and the name of your Flipper. Do not change these lines.

2. Add your keys directly below the first line, which contains only an opening brace. End each new line with a comma. For example, add these two lines:

   ```json title="Lines to add"
     "idle_disconnect_s": 0,
     "permission_wait_s": 300,
   ```

3. Run setup again, with the Flipper near the computer. Then check the values under **settings** in the output of the second command.

   ```sh
   flipper-bridge setup
   flipper-bridge status --json
   ```

:::warning
If the file is not valid JSON, the daemon ignores it. At the next connection, it writes a new file and **your keys are lost**.
:::

These are all the keys.

| Key | Range | Default | What it does |
|---|---|---|---|
| **idle_disconnect_s** | 0 to 86400 (24 hours) | 900 (15 minutes) | The daemon closes the Bluetooth connection after this many seconds without agent activity. With **0**, the connection stays on all the time and uses more battery. |
| **session_ttl_s** | 300 (5 minutes) to 604800 (7 days) | 21600 (6 hours) | The Flipper removes the row of a session that sends no update for this many seconds. |
| **permission_wait_s** | 0 to 600 (10 minutes) | 600 (10 minutes) | How many seconds a Claude Code permission prompt stays on the Flipper. With **0**, you answer only in the terminal, and the Flipper only gives an alert. [Badge questions](nfc.md#3-answer-with-the-badge) need a value above 0. |
| **night_mode** | 0 or 1 | 0 (off) | With **1**, the Flipper makes no sound between the two hours below, by the clock of the computer. See [Silence](#silence). |
| **night_start_h** | 0 to 23 | 22 | The hour when the time without sound starts. |
| **night_end_h** | 0 to 23 | 6 | The hour when it ends, also on the next day. If both hours are the same, sound stays on. |

Each value must be a whole number inside its range, without quotation marks. If a value is wrong, the daemon uses the default and writes a warning to its log. To read the log:

```sh
flipper-bridge log
```

## Turn off the connection

The Flipper accepts only one Bluetooth connection. To use the Flipper for something else, such as its phone app, turn off the connection to the computer. The connection **stays off until you turn it on, even after a restart**.

On the Flipper, open **Settings, General, Disconnect**. Press **OK** to turn off the connection and close the app, or **Back** to cancel. If the computer is not connected, the Settings screen shows **Not connected** and nothing changes.

<ScreenRow>
  <Screen src="/img/settings-disconnect.png" alt="Settings, General on the Flipper with the Disconnect row selected" caption="Settings, General, Disconnect." />
  <Screen src="/img/disconnect-confirm.png" alt="The confirm screen on the Flipper: Disconnect? Link stays off. Reconnect: flipper-bridge connect, with Cancel and OK" caption="The Flipper asks first." />
</ScreenRow>

Or run this command on the computer. It also closes the app on the Flipper.

```sh
flipper-bridge disconnect
```

To turn the connection on again, run this command on the computer. You cannot do it on the Flipper.

```sh
flipper-bridge connect
```

While the connection is off, the Flipper shows nothing from your agents. Answer every permission prompt on the computer.

If a setting or the connection does not work, see [Troubleshooting](troubleshooting.md).
