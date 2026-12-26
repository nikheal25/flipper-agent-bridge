---
title: Mute sound and vibration
description: How to silence the Flipper for a meeting, turn off only the sound, and turn off the sound at night.
---

# Mute sound and vibration

The Flipper buzzes (vibrates) and makes a sound when an agent needs you. This page shows how to mute it: for a meeting, all day, or only at night, like a do-not-disturb mode.

## Silence the Flipper for a meeting {#silence}

The Silence switch turns off the sound and the buzz for every event. The LED and the screen still work.

1. On the home screen of Agent Bridge, press **Left** to open Settings.
2. Select the **Silence** row.
3. Press **Right** to set it to **on**.
4. Press **Back**. The app then saves the setting.

While Silence is on, the home screen shows **silent**. To hear the alerts again, set the row to **off**.

You can also set the switch from a terminal on your computer. See [Change settings from the terminal](terminal.md).

```sh
flipper-bridge settings set silent=on
```

## Compare the ways to turn off sound

Six settings turn off the sound or the buzz. They are separate.

| Setting | Where | Sound | Buzz | When it applies |
|---|---|---|---|---|
| **Silence** | A row on the first page of Settings | off | off | All day, until you turn it off. |
| **Silent** | A [profile](profiles.md) | off | off | All day, until you select another profile. The screen also stays dark. |
| **Sound** | A row in [General settings](general.md) | off | stays on | All day, until you turn it on. |
| **Vibration** | A row in [General settings](general.md) | stays on | off | All day, until you turn it on. |
| **Night mode** | A row in [General settings](general.md) | off | stays on | **All day**, until you turn it off. It has no hours. |
| **night_mode** | A key in the [settings on your computer](computer.md) | off | stays on | **Only between two hours**, every night. |

To turn off the sound or the buzz of one event only, see [Set the alert for each event](alerts.md).

## Turn off the sound at night

The key **night_mode** turns off the sound between two hours, by the clock of your computer. The buzz stays on. The default hours are 22 and 6.

Add these lines to the settings file on your computer, directly below the first line. Then run setup again. For the steps, see [Settings file on your computer](computer.md).

```json title="Lines to add to config.json"
  "night_mode": 1,
  "night_start_h": 22,
  "night_end_h": 6,
```

If both hours are the same, the sound stays on.

## Next steps

Read one of these pages next.

<Cards>
  <Card title="Choose an alert profile" href="/docs/usage/settings/profiles" img="settings.png">Set all alerts at once: Loud, Normal, Quiet or Silent.</Card>
  <Card title="Set the alert for each event" href="/docs/usage/settings/alerts" img="settings-alerts.png">Choose the light, buzz and sound of one event.</Card>
  <Card title="Settings" href="/docs/usage/settings" img="settings.png">All settings of the bridge.</Card>
</Cards>
