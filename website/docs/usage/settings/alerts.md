---
title: Set the alert for each event
description: The eleven events of the Flipper app, the five alert levels, the default level, light and sound of each event, and how to test an alert.
---

# Set the alert for each event

An alert is the notification that the Flipper gives when something happens in a session, such as a question from an agent. An alert can use a light, a buzz and a sound. Alerts has one row for each of the eleven events. You choose a level for each event.

## Change the level of an event

You change a level on the Alerts page of the Flipper app.

1. On the home screen of Agent Bridge, press **Left** to open Settings.
2. Select **Alerts** and press **OK**.
3. Select an event with **Up** or **Down**.
4. Press **Left** or **Right** to change its level.
5. Press **OK** to test the alert.
6. Press **Back** until the home screen shows. The app then saves your changes.

<Screen src="/img/settings-alerts.png" alt="Alerts on the Flipper: Question, Done, Failed and Needs you, each set to all" caption="Settings, Alerts. OK plays the selected alert." />

After a test, the line below the rows shows what played, such as **green, buzz, sound**. If the alert has no effect, the line shows **nothing: it is off**.

## Levels

The level in a row sets what the Flipper does for that event.

| Level | Effect |
|---|---|
| **all** | Light, buzz and sound. A question also lights the screen. |
| **light+buzz** | Light and buzz. |
| **buzz** | Buzz only. |
| **light** | Light only. |
| **off** | Nothing. |

An effect that is off in [General settings](general.md) (Sound, Vibration or LED) stays off. Silence and Night mode also limit the effects: see [Mute sound and vibration](silence.md).

## Events

The table lists the eleven events. A turn is the work of an agent on one prompt.

| Event | When it happens | LED | Sound | Default |
|---|---|---|---|---|
| **Question** | An agent asks you a question. | magenta | chime | all |
| **Done** | A turn finished. | green | success | all |
| **Failed** | A turn stopped with an error. | red | error | all |
| **Needs you** | An agent waits for you on the computer, or sends you a note. | yellow | warn | all |
| **Update** | An agent uses a Flipper tool to report that it is working. | blue | tick | off |
| **Tool call** | The agent calls a tool. The Flipper gives at most one alert each second. | cyan | tick | off |
| **New task** | A prompt or a saved message reaches the agent. | white | note | off |
| **Subagent start** | The agent starts a subagent, a second agent that does a part of the task. | blue | blip-up | all |
| **Subagent done** | A subagent finished. | cyan | blip-down | off |
| **Session open** | A session starts. | white | chirp | off |
| **Link lost** | The Bluetooth connection to the computer drops. | red | warn | light |

To set all levels at once, see [Choose an alert profile](profiles.md). The defaults in this table are the levels of the Normal profile.

:::note No sound or buzz?
The settings of the Flipper itself also apply. On the Flipper, check the volume and the vibration in Settings, Notifications.
:::

## Set a level from the terminal

Each event has a key for the terminal command. The values are off, light, buzz, light+buzz and all. For all keys, see [Change settings from the terminal](terminal.md#alert-keys).

```sh
flipper-bridge settings set ev_tool=light ev_done=light+buzz
```

## Next steps

Read one of these pages next.

<Cards>
  <Card title="Choose an alert profile" href="/docs/usage/settings/profiles" img="settings.png">Set all alerts at once: Loud, Normal, Quiet or Silent.</Card>
  <Card title="Set the question reminder" href="/docs/usage/settings/question-reminder" img="settings-reminder.png">The blink and the extra buzzes while a question waits.</Card>
  <Card title="Settings" href="/docs/usage/settings" img="settings.png">All settings of the bridge.</Card>
</Cards>
