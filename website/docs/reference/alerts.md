---
title: Alerts
sidebar_label: Alerts
description: Which event lights, buzzes, and plays a sound, and how a level cuts that down.
---

# Alerts

The app signals each message once, by the event it was when it arrived. All signals go through `fire_notification`. Effects play in order: backlight, LED, vibration, sound.

Blinks are 100 ms. A long blink is 500 ms. A double blink is two short ones. A single buzz is 100 ms. A double buzz is 100 ms twice with a 100 ms pause. A long buzz is 300 ms.

Colours: magenta is a question, green is done, red is failed or the link lost, yellow is needs you, blue is the agent reporting, cyan is activity, white is lifecycle (a task or a session).

| Event | What arrived | LED | Vibration | Sound | Wake | Default level |
|---|---|---|---|---|---|---|
| Question | `state=ask` or `opts` | magenta, double | double | chime (E5 G5 C6) | on | all |
| Done | `state=done`, not quiet | green, short | single | success (C5 E5 G5 C6) | no | all |
| Failed | `state=failed`, not quiet | red, long | long | error (C5 C5, low) | no | all |
| Needs you | `state=idle` or an unknown state, not quiet | yellow, double | single | warn (A4, 250 ms) | no | all |
| Update | `state=running`, not quiet | blue, short | single | tick (C7, 25 ms) | no | off |
| Tool call | `ev=tool` | cyan, short | single | tick | no | off |
| New task | `ev=task` | white, short | single | note (G5) | no | off |
| Subagent start | `ev=subagent` | blue, double | single | blip-up (E6 A6) | no | all |
| Subagent done | `ev=subagent_done` | cyan, double | single | blip-down (A6 E6) | no | off |
| Session open | `ev=session` | white, double | single | chirp (C6 E6 G6) | no | off |
| Link lost | the computer link drops | red, double | long | warn | no | light |
| Quiet | replay, stats refresh, other `quiet=1` without a signalling `ev` | none | none | none | no | not configurable |
| Nothing | `op=remove`, a data exchange with no bytes, and the answers that touch no session (`op=list`, `op=file`, `op=launchlist`, `op=launched`, `op=ir`, `op=irdone`, `op=tagged`) | none | none | none | no | not configurable |

The table is the most each event can do. The level cuts it down:

| Level | Effect |
|---|---|
| off | nothing |
| light | the LED blink only |
| buzz | the vibration only |
| light+buzz | LED and vibration |
| all | everything in the table, including the backlight for a question |

Sound, Vibration, LED, and Wake screen are masters. A master that is off removes that effect from every event. A level or a master never adds an effect the event does not have. Tool calls signal at most once a second.

Two more switches cut effects. Silence removes sound and vibration from every event. Night mode removes sound only: the General row does it all day, and `night=1` from the computer does it during the computer's night hours.

A message that opens a question is the Question event, whatever else it carries. Otherwise a known `ev` wins over `state` and `quiet`.

An event that vibrates or makes a sound also shows the alert banner. The Alert banner setting changes that ([Settings](../usage/settings.md#general)).

The Flipper's own volume, vibration, LED brightness, and silent mode apply on top.

`flipper_alert` and `flipper-bridge alert` are different. They call the firmware `System.PlayAudiovisualAlert` and bypass this table.

How to change a level: [Settings](../usage/settings.md). The question reminder (a hardware blink and a repeated buzz while a question waits) is on that page too.
