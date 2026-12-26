---
title: Alerts
sidebar_label: Alerts
description: The light, vibration and sound for each event, and how levels and switches limit them.
---

# Alerts

The app gives at most one signal for each message. The event decides the signal. Effects play in this order: backlight, LED, vibration, sound.

## Events

This table shows the signal for each event.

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
| Quiet | `quiet=1` without an `ev` that gives a signal, replayed rows, stats updates | none | none | none | no | fixed |
| Nothing | `op=remove`, and computer replies that change no session | none | none | none | no | fixed |

Done, Failed, Needs you and Update give a signal only if the message is not quiet. A message that opens a question is always a Question event. For all other messages, a known `ev` has priority over `state` and `quiet`.

## Levels

A level limits the effects of an event. It never adds an effect.

| Level | Effect |
|---|---|
| off | Nothing |
| light | The LED blink only |
| buzz | The vibration only |
| light+buzz | LED and vibration |
| all | Everything in the events table, including sound and wake |

## Switches

After the level applies, the switches remove effects. Only Alert banner adds an effect.

| Switch | Default | Effect |
|---|---|---|
| Sound, Vibration, LED, Wake screen | on | Each switch controls one effect for all events. When it is off, no event has that effect. |
| Silence | off | Removes sound and vibration from every event |
| Night mode | off | Removes sound only |
| Alert banner | buzz+sound | Shows a 3-second banner for an event that vibrates or plays a sound, but not for the session on the screen. Other choices: `off`, `all`. |

Night mode has two other triggers. The Night mode setting under General on the Flipper turns it on all day. `night=1` from the computer turns it on during the night hours.

Tool calls give at most one signal per second. The Flipper's own volume, vibration, LED brightness and silent mode also apply.

:::note
`flipper_alert` and `flipper-bridge alert` call the firmware `System.PlayAudiovisualAlert` and **bypass these tables**.
:::

## Question reminder

While a question waits, the LED blinks and the Flipper vibrates again. The reminder makes no sound.

| Setting | Default |
|---|---|
| Buzz again | every 2 min |
| Buzz at most | 3 times |
| Keep blinking | 5 min |
| Blink colour | yellow |

A [profile](../usage/settings/profiles.md) sets Sound, Vibration, LED, Wake screen and all the levels at one time. The levels in the events table are those of the Normal profile. To change a level, a switch or the reminder, see [Settings](../usage/settings.md#on-the-flipper).
