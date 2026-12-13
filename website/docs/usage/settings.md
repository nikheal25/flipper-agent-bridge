---
title: Settings
sidebar_label: Settings
description: Change how the Flipper alerts you, what it shows, and how long the link and the rows stay.
---

# Settings

Settings live in two places. **The Flipper** keeps how it lights, buzzes and sorts the list. **The computer** keeps how long the link and the rows stay.

## On the Flipper

<Screen src="/img/settings.png" alt="Settings on the Flipper: Profile Normal, Silence off, General all on, Alerts Normal" caption="Settings, first page." />

Press **Left** on the home list, or pick the Settings row. Settings works without a computer: open Agent Bridge from Apps, Tools.

| Button | Effect |
|---|---|
| **Up, Down** | Move between rows. |
| **Left, Right** | Change the value. |
| **OK** | Open a group, flip a switch, or play an alert to test it. |
| **Back** | Up one page. On the first page, **save** and return to the list. |

The first page has seven rows:

| Row | What it changes |
|---|---|
| **Profile** | Every alert at once: Loud, Normal, Quiet or Silent. |
| **Silence** | No sound and no buzz, for a meeting. |
| **General** | Sound, Vibration, LED, Wake screen, List order, Link lost, Open alerts, Alert banner, NFC, IR remote, Night mode, Disconnect. |
| **Alerts** | How each event signals. OK plays it as set now. |
| **Question reminder** | How an unanswered question reminds you. |
| **About** | Version, link, sessions and readers. |
| **Reset to defaults** | Everything back to Normal. Asks first. Your Queue lines stay. |

### Profile

A profile sets every alert in one step. Change one alert after that, and the row shows **Custom**.

| Profile | What signals |
|---|---|
| **Loud** | Every event, with light, buzz and sound. Tool calls light and buzz. |
| **Normal** | The default. Questions, Done, Failed, Needs you and subagent starts signal fully. Link lost blinks. |
| **Quiet** | No sound. Questions signal fully. Done, Failed and Needs you light and buzz. |
| **Silent** | No sound, no buzz, no screen wake. Questions and results only light. |

### Silence

One switch for a meeting. On: **no sound and no buzz** for any event, the reminder included. The LED and the screen still work, and the home list shows "silent". A profile never changes it.

Three similar things differ:

| | Sound | Buzz | When |
|---|---|---|---|
| **Silence** | off | off | Until you turn it off. |
| **Night mode** (General) | off | on | Only between two hours you set. |
| **Silent** profile | off | off | Always, and it also dims questions to light only. Silence can still be switched on top. |

### General

| Row | Default | What it does |
|---|---|---|
| **Sound** | on | Off: no event makes a sound. |
| **Vibration** | on | Off: the motor never runs. |
| **LED** | on | Off: the LED stays dark. |
| **Wake screen** | on | Off: a question leaves the backlight alone until you press a button. |
| **List order** | Newest first | Or Active first: Needs you, working, idle, failed, done. |
| **Link lost** | close 30 s | How long the app stays open after the link is lost: 10 s, 30 s, 2 min, or stay. |
| **Open alerts** | from home | When an alert opens its session: only from the home list, always, or never. A question always takes the screen. |
| **Alert banner** | buzz | A band at the top for 3 seconds with the event and the project. OK jumps to that session. Off, buzz (events that buzz or sound; the Flipper shows buzz+sound), or all. |
| **NFC** | off | Read NFC tags. See [NFC](nfc.md). |
| **IR remote** | off | Receive a TV remote's keys. See [Infrared](infrared.md#use-a-remote-as-a-clicker). |
| **Night mode** | off | No sound for any event. Light and buzz still work. |
| **Disconnect** | | Turns the computer link off. See [Turn the link off and on](the-screen.md#turn-the-link-off-and-on). |

### Alerts

Each event has a level. A level only removes effects; Sound, Vibration and LED in General still apply.

| Level | Effect |
|---|---|
| **all** | Light, buzz, sound, and the screen for a question. |
| **light+buzz** | Light and buzz. |
| **buzz** | Buzz only. |
| **light** | Light only. |
| **off** | Nothing. |

| Event | Default |
|---|---|
| **Question** | all |
| **Done** | all |
| **Failed** | all |
| **Needs you** | all |
| **Subagent start** | all |
| **Subagent done** | off |
| **Update** | off |
| **Tool call** | off |
| **New task** | off |
| **Session open** | off |
| **Link lost** | light |

The colour and sound of each event are in [Alerts](../reference/alerts.md).

### Question reminder

While a question waits, the LED blinks and the Flipper buzzes again on a timer, with no sound. The reminder stops when you answer, when the link drops, or when the app closes.

| Row | Default | Choices |
|---|---|---|
| **Buzz again** | every 2 min | off, 1 min, 2 min, 5 min |
| **Buzz at most** | 3 times | 1, 2, 3, 5 |
| **Keep blinking** | 5 min | off, 1 min, 2 min, 5 min, until answered (the key value always) |
| **Blink colour** | yellow | magenta, green, red, yellow, blue, cyan, white |

### About

| Line | Shows |
|---|---|
| **Header** | The app version. |
| **Link** | How long the link has been up, or "not linked". |
| **Sessions** | Rows in use of the eight the list holds, such as "3 of 8". |
| **Readers** | Whether NFC and the IR receiver are on, or "err" when one did not start. |

## Set Flipper settings from the terminal

Every Flipper setting has a key you can set from the computer. To show the current settings:

```sh
flipper-bridge settings
```

To change one or more (the app restarts, and the next message opens it again):

```sh
flipper-bridge settings set silent=on ev_tool=light remind_every=5m
```

A wrong key or value is **ignored without an error**. Show the settings again to check what was kept.

| Key | Values | Default |
|---|---|---|
| silent | on, off | off |
| sound, vibro, led, wake | on, off | on |
| night | on, off | off |
| sort | newest, active | newest |
| link_lost | 10s, 30s, 2m, stay | 30s |
| open_on | home, always, never | home |
| banner | off, buzz, all | buzz |
| nfc, ir_remote | on, off | off |
| remind_every | off, 1m, 2m, 5m | 2m |
| remind_max | 1, 2, 3, 5 | 3 |
| remind_light | off, 1m, 2m, 5m, always | 5m |
| remind_led | magenta, green, red, yellow, blue, cyan, white | yellow |
| ev_question, ev_done, ev_failed, ev_attention, ev_subagent, ev_subagent_done, ev_update, ev_tool, ev_task, ev_session, ev_link_lost | off, light, buzz, light+buzz, all | see Alerts |

The settings are stored on the Flipper's SD card in apps_data/agent_bridge/settings.txt.

## Daemon settings (config.json)

The computer keeps these settings in **~/.config/flipper-agent-bridge/config.json**, next to the Flipper's address. Open the file and add your keys inside the braces, after a comma. **Keep the keys already in the file**, and never type the address yourself. The file must stay valid JSON, for example:

```json
{"address": "...", "idle_disconnect_s": 0, "permission_wait_s": 300}
```

A wrong value is skipped and the default is used; the daemon log says which one. Then run setup, so the daemon reads the file:

```sh
flipper-bridge setup
```

| Key | Default | What it does |
|---|---|---|
| **idle_disconnect_s** | 900 (15 min) | Seconds without agent activity before the daemon releases Bluetooth. **0** keeps the link up all the time. |
| **session_ttl_s** | 21600 (6 h) | A row with no news for this long leaves the list. |
| **permission_wait_s** | 600 (10 min) | How long a Claude Code permission question stays on the Flipper. **0** keeps it in the terminal only. |
| **night_mode** | 0 (off) | **1** turns Night mode on between two hours, on the computer's clock. |
| **night_start_h** | 22 | The hour Night mode starts. |
| **night_end_h** | 6 | The hour it ends. It may cross midnight. |

A wrong value is skipped, and the default is used.
