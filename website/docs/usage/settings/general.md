---
title: General settings
description: The twelve rows of General in the Flipper app. Sound, vibration, LED, the session list, the alert banner, NFC, the IR remote, Night mode and Disconnect.
---

# General settings

General has twelve rows. They turn the sound, the buzz and the LED on or off for all events, and they control the session list, the connection, NFC and the IR remote.

## Open General

General is the third row of Settings.

1. On the home screen of Agent Bridge, press **Left** to open Settings.
2. Select **General** and press **OK**.
3. Select a row with **Up** or **Down**, and change its value with **Left** or **Right**.
4. Press **Back** until the home screen shows. The app then saves your changes.

<Screen src="/img/settings-general.png" alt="General on the Flipper: Sound on, Vibration on, LED on, Wake screen on" caption="Settings, General: the first four of twelve rows." />

On the first page of Settings, the General row shows **all on**, or a note of what is off, such as **no sound** or **2 outputs off**.

## Rows of General

The table lists the twelve rows in the order of the screen. A session is one conversation with an agent.

| Row | Values | Default | What it does |
|---|---|---|---|
| **Sound** | on, off | on | Off: no event makes a sound. |
| **Vibration** | on, off | on | Off: the Flipper never buzzes. |
| **LED** | on, off | on | Off: the LED stays dark. |
| **Wake screen** | on, off | on | On: a question turns on the backlight. |
| **List order** | Newest first, Active first | Newest first | The order of the sessions on the home screen. Newest first puts the session with the latest update at the top. Active first uses this order: needs you, working, idle, failed, done. |
| **Link lost** | close 10 s, close 30 s, close 2 min, stay open | close 30 s | How long the app stays open after the connection drops. The alert for this event is a separate row in [Alerts](alerts.md#events). |
| **Open alerts** | from home, always, never | from home | When an alert opens its session on the screen. **from home**: only while the home screen shows. **always**: from other screens too, except Settings and Launch. **never**: not by itself. A new question always opens, even with **never**. |
| **Alert banner** | off, buzz+sound, all | buzz+sound | Which alerts show a [banner](../the-screen.md#alert-banner), a line at the top of the screen that names the event. The banner does not change the alert itself. **off**: no banner. **buzz+sound**: a banner for alerts that buzz or make a sound. **all**: also for alerts that only light the LED. |
| **NFC** | on, off | off | On: the Flipper reads NFC tags. It reads them on the home screen, on the Launch screen (the list of saved agent tasks), and while a question waits for your badge (an NFC tag that you registered). See [NFC tags and badge](../nfc.md). |
| **IR remote** | on, off | off | On: you can answer questions with a TV remote. See [Infrared status light and TV remote](../infrared.md#answer-with-a-tv-remote). |
| **Night mode** | on, off | off | On: no sound, all day. To turn off the sound only at night, see [Mute sound and vibration](silence.md#turn-off-the-sound-at-night). |
| **Disconnect** | | | Turns off the connection to the computer. See [Disconnect the Flipper](disconnect.md). |

To set these rows from your computer, see [Change settings from the terminal](terminal.md).

## Next steps

Read one of these pages next.

<Cards>
  <Card title="Mute sound and vibration" href="/docs/usage/settings/silence" icon="mute">Silence the Flipper for a meeting or at night.</Card>
  <Card title="Disconnect the Flipper" href="/docs/usage/settings/disconnect" img="settings-disconnect.png">Use the Flipper for something else.</Card>
  <Card title="Settings" href="/docs/usage/settings" img="settings.png">All settings of the bridge.</Card>
</Cards>
