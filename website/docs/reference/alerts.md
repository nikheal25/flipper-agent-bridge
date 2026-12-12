---
title: Alerts
sidebar_label: Alerts
description: Which event lights, buzzes, and plays a sound, and how a level cuts that down.
---

# Alerts

The app signals each message once, by the event it was when it arrived. Effects play in this order: backlight, LED, vibration, sound.

## Events

| Event | What arrived | LED | Vibration | Sound | Wake | Default level |
|---|---|---|---|---|---|---|
| Question | `state=ask` or `opts` | magenta, double | double | chime | yes | all |
| Done | `state=done` | green, short | single | success | no | all |
| Failed | `state=failed` | red, long | long | error | no | all |
| Needs you | `state=idle` or an unknown state | yellow, double | single | warn | no | all |
| Update | `state=running` | blue, short | single | tick | no | off |
| Tool call | `ev=tool` | cyan, short | single | tick | no | off |
| New task | `ev=task` | white, short | single | note | no | off |
| Subagent start | `ev=subagent` | blue, double | single | blip-up | no | all |
| Subagent done | `ev=subagent_done` | cyan, double | single | blip-down | no | off |
| Session open | `ev=session` | white, double | single | chirp | no | off |
| Link lost | The computer link drops | red, double | long | warn | no | light |
| Quiet | `quiet=1` without a signalling `ev`, replays, stats refreshes | none | none | none | no | fixed |
| Nothing | `op=remove` and the answers that touch no session | none | none | none | no | fixed |

Done, Failed, Needs you and Update signal only when the message is not quiet. A message that opens a question is always Question. Otherwise a known `ev` wins over `state` and `quiet`.

## Levels

The level cuts down what the event can do. It never adds an effect.

| Level | Effect |
|---|---|
| off | Nothing |
| light | The LED blink only |
| buzz | The vibration only |
| light+buzz | LED and vibration |
| all | Everything in the events table, including sound and wake |

## Switches

| Switch | Effect |
|---|---|
| Sound, Vibration, LED, Wake screen | A master that is off removes that effect from every event |
| Silence | Removes sound and vibration from every event |
| Night mode | Removes sound only. The General row applies it all day. `night=1` from the computer applies it during its night hours. |
| Alert banner | An event that vibrates or makes a sound also shows a banner. The setting changes that: [Settings](../usage/settings.md#on-the-flipper). |

Tool calls and quiet events signal at most once a second. The Flipper's own volume, vibration, LED brightness and silent mode apply on top.

`flipper_alert` and `flipper-bridge alert` call the firmware `System.PlayAudiovisualAlert` and bypass these tables. Levels and the question reminder: [Settings](../usage/settings.md).
