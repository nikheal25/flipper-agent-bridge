---
title: Settings
sidebar_label: Settings
description: Change how the Flipper alerts you, and how long the link and the rows stay.
---

# Settings

Change alerts on the Flipper or from the computer. Both write the same file on the Flipper.

## On the Flipper

![Settings: Profile Normal, Silence off, General all on, Alerts Normal](/img/settings.png)

Press Left on the home list. Left and Right change a value. Back saves.

| Row | What it changes |
|---|---|
| Profile | All alerts at once: Loud, Normal, Quiet or Silent. |
| Silence | No sound and no buzz, for a meeting. The LED still blinks. |
| General | Sound, vibration, LED, screen wake, list order, banners, NFC, IR remote, Night mode, Disconnect. |
| Alerts | How each event signals. |
| Question reminder | How often an unanswered question buzzes and blinks again. |
| About | Version, link and sessions. |
| Reset to defaults | Everything back to Normal. Your Queue lines stay. |

## Profiles

| Profile | Effect |
|---|---|
| Loud | Every event signals, tool calls too. |
| Normal | The default. Questions, Done, Failed, Needs you and subagent starts signal fully. |
| Quiet | No sound. Questions signal fully. Done, Failed and Needs you light and buzz. |
| Silent | No sound, no buzz, no screen wake. Questions and results only light. |

## Alerts

Each event has a level: `off`, `light`, `buzz`, `light+buzz`, or `all` (light, buzz, sound, and the screen for a question).

| Event | Key | Default |
|---|---|---|
| Question | `ev_question` | all |
| Done | `ev_done` | all |
| Failed | `ev_failed` | all |
| Needs you | `ev_attention` | all |
| Subagent start | `ev_subagent` | all |
| Subagent done | `ev_subagent_done` | off |
| Update | `ev_update` | off |
| Tool call | `ev_tool` | off |
| New task | `ev_task` | off |
| Session open | `ev_session` | off |
| Link lost | `ev_link_lost` | light |

Colours and sounds: [Alerts](../reference/alerts.md).

## From the computer

```sh
# show the current settings
flipper-bridge settings
# change one or more; the app restarts
flipper-bridge settings set silent=on ev_tool=light
```

| Key | Values | Default |
|---|---|---|
| `silent` | `on`, `off` | off |
| `sound`, `vibro`, `led`, `wake` | `on`, `off` | on |
| `night` | `on`, `off`: no sound, light and buzz stay | off |
| `sort` | `newest`, `active` | newest |
| `link_lost` | `10s`, `30s`, `2m`, `stay`: how long the app stays open without a link | 30s |
| `open_on` | `home`, `always`, `never`: when an alert opens its session | home |
| `banner` | `off`, `buzz`, `all`: the alert band at the top | buzz |
| `nfc`, `ir_remote` | `on`, `off`: see [NFC](nfc.md) and [Infrared](infrared.md) | off |
| `remind_every` | `off`, `1m`, `2m`, `5m` | 2m |
| `remind_max` | `1`, `2`, `3`, `5` | 3 |
| `remind_light` | `off`, `1m`, `2m`, `5m`, `always` | 5m |
| `remind_led` | `magenta`, `green`, `red`, `yellow`, `blue`, `cyan`, `white` | yellow |
| `ev_*` | the levels above | |

## On the computer

Add a key to `~/.config/flipper-agent-bridge/config.json`, for example `"idle_disconnect_s": 0`. Keep the keys already in the file. Then run `flipper-bridge setup`.

| Key | Default | Effect |
|---|---|---|
| `idle_disconnect_s` | 900 | Seconds without agent activity before the Bluetooth link goes. `0` keeps it up. |
| `session_ttl_s` | 21600 | A row with no update for this long goes away. |
| `permission_wait_s` | 600 | Seconds a Claude Code permission question stays on the Flipper. `0` keeps it in the terminal only. |
| `night_mode` | 0 | `1` turns Night mode on between `night_start_h` (22) and `night_end_h` (6), on the computer's clock. |
