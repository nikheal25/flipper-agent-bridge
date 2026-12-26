---
title: Change settings from the terminal
description: The command that reads and changes the settings of the Flipper app from your computer, and every key with its values and default.
---

# Change settings from the terminal

You can change the settings of the Flipper app in a terminal on your computer, without the Flipper's buttons. Keep the Flipper near the computer. The app can be closed, but the connection must not be [turned off](disconnect.md).

## Read the settings

This command prints the settings file of the Flipper. It prints nothing until you change a setting for the first time. A setting that is not in the output has its default value.

```sh
flipper-bridge settings
```

## Change a setting

This command changes one or more settings. If the app is open, the command closes it. The app opens again with the new settings when an agent next sends an update.

```sh
flipper-bridge settings set silent=on ev_tool=light remind_every=5m
```

:::warning
The command **shows no error for a wrong key or value**. The Flipper ignores a wrong key. For a wrong value, it uses the default. Check the result on the Settings screen of the Flipper.
:::

## Keys for Silence, General and the question reminder {#setting-keys}

These keys set the Silence row, the rows of [General settings](general.md) and the rows of the [question reminder](question-reminder.md). The key **silent** sets the [Silence](silence.md) row, not the Silent profile.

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

## Keys for the alert of each event {#alert-keys}

These keys set the rows of [Alerts](alerts.md). The values are off, light, buzz, light+buzz and all.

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

A [profile](profiles.md) has no key. Set it on the Flipper.

## Where the Flipper keeps the settings

The Flipper keeps the settings on its SD card, in the file apps_data/agent_bridge/settings.txt. The settings of the daemon are in a different file, on your computer: see [Settings file on your computer](computer.md).

## Next steps

Read one of these pages next.

<Cards>
  <Card title="General settings" href="/docs/usage/settings/general" img="settings-general.png">The twelve rows of General, with values and defaults.</Card>
  <Card title="Set the alert for each event" href="/docs/usage/settings/alerts" img="settings-alerts.png">The eleven events and the five levels.</Card>
  <Card title="Settings" href="/docs/usage/settings" img="settings.png">All settings of the bridge.</Card>
</Cards>
