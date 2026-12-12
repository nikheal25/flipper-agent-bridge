---
title: Settings
sidebar_label: Settings
description: Device settings on the SD card, and host settings in config.json.
---

# Settings

Two places. The Flipper stores how it lights, buzzes, and sorts the list, and whether its NFC reader and infrared receiver run. The computer stores how long the link and the rows live.

## On the Flipper

Open Settings from the last row of the home list (OK), or press Left on the home list. On an empty list the Settings row sits under the notice, after the Launch row.

The first page has seven rows:

| Row | At the right | OK |
|---|---|---|
| Profile | `Loud`, `Normal`, `Quiet`, `Silent`, or `Custom` | Next profile. Left and Right step through them. |
| Silence | `on` or `off` | Flips it. Left and Right do the same. |
| General | The masters: `all on`, `no sound`, `2 outputs off` | Opens the group. |
| Alerts | The profile its levels match, or `Custom` | Opens the group. |
| Question reminder | `2m x3`, `blink only`, or `off` | Opens the group. |
| About | `linked` or `no link` | Link state, sessions, version. |
| Reset to defaults | | Asks first. |

Four rows are visible at a time. The header shows the position (`2/7`) and a scrollbar appears at the right edge when the list is longer than the screen. Up and Down move and wrap.

Under the rows, one help line says what the selected row does, for example `A loud alert opens its session` for Open alerts. The bottom band shows the keys for the selected row. On the first page: `<> change   Back=save` (Profile), `OK=on/off   Back=save` (Silence), `OK=open   Back=save` (a group or About), `OK=reset   Back=save` (Reset).

Inside a group: `<> change   Back=up`, or `<> change  OK=test  Back=up` on Alerts.

Inside General and Question reminder, Left and Right change the value and OK steps it forward. Values cycle. Inside Alerts, Left and Right change the level and OK plays that event as it is set now.

Holding Left or Right changes one value per press. Back goes up one page. On About and on `Reset settings?`, Left also goes up.

Back on the first page saves and returns to the home list.

While Settings is open, only a new question takes over the screen. Other messages still update their rows and still signal. Settings works with no computer: open Agent Bridge from Apps → Tools.

An app opened by hand closes 8 seconds after the last key press without a link. It stays open while Settings is on screen.

### Profile

A profile sets the four masters and all 11 event levels in one step. It changes nothing else.

| Profile | Masters | Levels |
|---|---|---|
| Loud | all on | Everything `all`, except Tool call at `light+buzz`. |
| Normal | all on | The defaults in the tables below. |
| Quiet | Sound off | Question `all` (no sound: the master is off). Done, Failed, Needs you `light+buzz`. Subagent start, Link lost `light`. Update, Tool call, New task, Subagent done, Session open `off`. |
| Silent | Sound, Vibration, Wake screen off | Question, Done, Failed, Needs you, Link lost `light`. Everything else `off`. |

The profile is not stored. The app compares the masters and levels with the four presets and shows `Custom` when none matches, so `settings.txt` has no key for it. Change one level by hand and the row reads `Custom`.

While the app runs it keeps your own mix: stepping through the profiles reaches `Custom` again after `Silent` and puts your values back.

### Silence

One switch for a meeting or the night. It is the second row of the first page: from the home list press Left, Down, OK.

On: no event makes a sound or runs the motor, and the question reminder does not buzz. The LED and the screen work as the profile says. The home list shows `silent` in its header.

Off: the device does what the profile says again.

Silence changes no other setting. A profile never turns it on or off, and the Profile row keeps its name. It is saved as `silent` in `settings.txt`.

From the computer: `flipper-bridge settings set silent=on`. Reset to defaults turns it off.

### Test an alert

On an Alerts row, OK plays the event exactly as it is set: its level and the masters apply. The help line then says what played for 3 seconds, for example `green, buzz, sound`, or `nothing: it is off`. The device log records `settings test ev=<event>`, and the `notify` line when something played.

### Reset to defaults

OK on the row opens `Reset settings?`. OK resets every setting to its default (the Normal profile), and the help line says `Defaults restored` for 3 seconds. Back or Left cancels.

The Queue messages in `messages.txt` are kept. The log records `settings reset`.

### About

| Line | Shows |
|---|---|
| Header | The app version, for example `v0.1`. |
| Link | `linked 12m` (how long the link has been up) or `not linked`. |
| Sessions | `3 of 8`: rows in use of the most the list holds. |
| Readers | `NFC off  IR off` by default. `NFC on` and `IR rx` when the General rows are on. `err` in place of `on` or `rx` when that reader could not start. |
| Text | With a link: where the app's files are on the SD card (`apps_data/agent_bridge`). Without a link: what to check (see below). |

Without a link the text is: `No link. Bluetooth on? Phone's Flipper app closed?` The computer connects by itself. A phone that holds the connection hides the Flipper from the computer.

### General

| Row | Key | Default | What it does |
|---|---|---|---|
| Sound | `sound` | on | Master. Off: no event makes a sound. |
| Vibration | `vibro` | on | Master. Off: the motor never runs. |
| LED | `led` | on | Master. Off: the LED stays dark. |
| Wake screen | `wake` | on | Master. Off: a question changes the screen and leaves the backlight alone until you press a button. |
| List order | `sort` | Newest first (`newest`) | `newest` or `active`. See [The screen](the-screen.md). |
| Link lost | `link_lost` | close 30 s (`30s`) | `10s`, `30s`, `2m`, or `stay`. |
| Open alerts | `open_on` | from home (`home`) | Whether a loud message opens its session. `home` only from the home list. `always` for every loud message. `never` updates the row only. A question always takes the screen. |
| Alert banner | `banner` | buzz+sound (`buzz`) | `off`, `buzz` (events that vibrate or sound), or `all` (LED-only events too). |
| NFC | `nfc` | off | On: the Flipper reads NFC tags. See [NFC](#nfc). |
| IR remote | `ir_remote` | off | On: the infrared receiver runs and a remote's keys go to the computer. See [IR remote](#ir-remote). |
| Night mode | `night` | off | On: no sound for any event, all day. The light and the buzz still work. The computer can also switch sound off by itself between two hours: see `night_mode` in the host settings below. |
| Disconnect | none | | Not a setting: an action. The last row (12 of 12). OK opens a confirm screen. See [Disconnect](#disconnect). |

The two reader rows are not part of a profile. A profile never turns a reader on or off. Reset to defaults turns both off.

An alert banner is an inverted band for 3 seconds: the agent's mark, the event name, the project, and `OK>` at the right. OK jumps to that session (its question, or else Feed). Back closes the banner.

Any other key closes it and acts as usual. There is no banner for the session already on screen. The log records `banner open slot=N`.

### Disconnect

The last row of General (12 of 12) turns the computer link off. Its help line says `Turn the computer link off`, and OK opens the confirm screen.

![General, last row: Disconnect selected](/img/settings-disconnect.png)

The confirm screen reads `Disconnect?` and `Link stays off. Reconnect: flipper-bridge connect`, with Cancel at the left and OK in the middle. Back and Left cancel too.

![The Disconnect? confirm screen](/img/disconnect-confirm.png)

OK sends the line `op=pause` to the computer and closes the app. The computer drops the link and keeps it off, also across a daemon restart and a restart of the computer, until you run `flipper-bridge connect` ([The daemon](daemon.md#turn-the-link-off-and-on)). Without a link nothing is sent: the help line says `Not connected` and the app stays open.

### NFC

Off is the default: the NFC chip is never powered and the app never touches it.

On: the app reads tags while the home list or the Launch screen is on screen, and while a badge question is open (see [The screen](the-screen.md#badge-question)). It does not read on any other screen. About three times a second the field comes on for one short read.

- The app reads the tag's UID and nothing else, and sends it to the computer. The computer decides what the tag means: the device holds no table of tags.
- A tag is sent once per tap. A tag that stays on the Flipper is not sent again. It must be away for 2 seconds first.
- Tag type: ISO 14443-3A (NTAG, MIFARE and most stickers and cards). Other types are not read.
- The computer's answer shows for 4 seconds in a box over the screen, for example `Started Morning review`, `Unknown tag` or `Already running`. Any key closes the box and still does what it does.
- No computer link: the box says `Not linked`. Nothing is sent and nothing is kept for later.
- The reader cannot start (the chip does not answer, or memory is short): the box says `NFC not available`, About shows `NFC err`, and the app keeps working. It tries again the next time the home list or the Launch screen opens.

The setting takes effect when you go back to the home list. The device log records `nfc start`, `nfc stop`, `nfc fail reason=busy|heap`, `tag uid_len=7 kind=ISO14443-3A sent=1`, `tag drop reason=not-linked` and `tagged ok=1 note=<note>`. The log never holds a UID.

### IR remote

Off is the default: the infrared receiver never starts.

On: the receiver runs while the app is open, on every screen. It stops on the Disconnected notice.

- A key the Flipper can decode (NEC, Samsung, RC5, RC6, SIRC, Kaseikyo, RCA, Pioneer) goes to the computer as protocol, address and command. The computer decides what the key does. A signal the Flipper cannot decode is ignored.
- A held key counts once every 1.5 seconds.
- The computer's answer, when it sends one, shows for 4 seconds in a box over the screen.
- No computer link: the key is dropped with a log line.
- The receiver cannot start: the box says `IR not available` and About shows `IR err`.

The setting takes effect at once. The device log records `ir rx start`, `ir rx stop`, `ir rx fail reason=busy|heap`, `irkey proto=NEC addr=4 cmd=8 sent=1`, `irkey drop reason=not-linked|echo|bad-proto` and `irdone ok=1 note=<note>`.

This row is about receiving only. The computer can also ask the Flipper to send an infrared signal that you mapped there. That works with this row off.

The receiver pauses for the length of a send, and for 0.3 seconds after it nothing received counts as a key, so the Flipper never reads its own signal. The log records `ir send proto=NEC n=1`, or `ir drop reason=<why>` when a signal was not sent: `no-proto`, `bad-proto`, `bad-addr`, `bad-cmd`, `bad-n` (the message was not valid), `unknown-proto` (the firmware has no such protocol), `range` (the address or command is too wide for the protocol), `busy` (the infrared port was in use), `superseded` (a newer signal arrived first) or `heap`.

### Alerts

Each event has a level: off, light (LED only), buzz (vibration only), light+buzz, or all (LED, vibration, sound, and for a question the backlight). A level can only remove an effect. Quiet updates and replays have no row.

They never signal. OK on a row plays the event (see [Test an alert](#test-an-alert)).

| Row | Key | Default |
|---|---|---|
| Question | `ev_question` | all |
| Done | `ev_done` | all |
| Failed | `ev_failed` | all |
| Needs you | `ev_attention` | all |
| Update | `ev_update` | off |
| Tool call | `ev_tool` | off |
| New task | `ev_task` | off |
| Subagent start | `ev_subagent` | all |
| Subagent done | `ev_subagent_done` | off |
| Session open | `ev_session` | off |
| Link lost | `ev_link_lost` | light |

Colours and sounds: [Alerts](../reference/alerts.md).

Most events are off by default. To get a cyan blink on every tool call:

```sh
flipper-bridge settings set ev_tool=light
```

### Question reminder

While a question waits, the LED blinks in hardware (no CPU, no Bluetooth traffic) and the device buzzes again on a timer. The buzz uses the question's vibration pattern, with no sound and no backlight.

| Row | Key | Default | Choices |
|---|---|---|---|
| Buzz again | `remind_every` | every 2 min | `off`, `1m`, `2m`, `5m` |
| Buzz at most | `remind_max` | 3 | `1`, `2`, `3`, `5` |
| Keep blinking | `remind_light` | 5 min | `off`, `1m`, `2m`, `5m`, `always` |
| Blink colour | `remind_led` | yellow | `none`, `magenta`, `green`, `red`, `yellow`, `blue`, `cyan`, `white` |

`remind_led=none` is read as yellow, so the reminder is never invisible. The blink stops when the question is answered or dismissed, when the link drops, when the session is removed, or when the app exits. LED master off disables it too.

```sh
flipper-bridge settings set remind_light=off
```

### The file

`/ext/apps_data/agent_bridge/settings.txt`. The app reads at most 1024 bytes of it, once at start. It writes the file when Back leaves Settings with a change, when a question takes the screen from Settings, or when the app closes with unsaved changes.

It writes `settings.tmp` and renames it into place.

Toggles (the four masters, `nfc`, `ir_remote`, `night` and `silent`) accept `on`/`off`, and also `1`/`0`, `true`/`false`, `yes`/`no`. Keys and values are case-insensitive. Lines that start with `#` or `;` are comments.

Unknown keys are skipped. A bad value is skipped too, and that setting keeps its default. When a key comes twice, the last good line wins.

A missing file means all defaults. A file written by an older version still loads: keys it does not have take their defaults, so a file without `nfc` and `ir_remote` leaves both readers off. Profiles add no key.

```sh
flipper-bridge settings
```

Prints the settings file from the Flipper.

```sh
flipper-bridge settings set ev_tool=off remind_every=5m
```

`set` rewrites those lines (the daemon cuts the file to 1024 bytes, which is what the app reads) and stops the app. The next message starts it again. An unknown key or value is ignored by the app.

## On the computer

`~/.config/flipper-agent-bridge/config.json` holds the Flipper address and six integers. Add the keys next to the address. `FZ_CONFIG` overrides the path.

```json
{"address": "...", "idle_disconnect_s": 1800, "session_ttl_s": 43200}
```

| Key | Default | Range | Effect |
|---|---|---|---|
| `idle_disconnect_s` | 900 (15 min) | 0–86400 | Seconds without agent traffic before the daemon drops Bluetooth. `0` keeps the link up: the daemon connects at start and brings it back within about 30 seconds whenever it is down. |
| `session_ttl_s` | 21600 (6 h) | 300–604800 | A row with no update for this long is removed. |
| `permission_wait_s` | 0 | 0–600 | Where a Claude Code permission question is asked. `0` (the default): the computer asks, and the Flipper only shows the question as a Needs you row. A number of seconds from 1 to 600 (opt-in, for example `30`): the question also shows on the Flipper as Allow / Deny for that long. Claude Code shows its own prompt in the terminal at the same time, and an answer in either place ends the question. The value is written into the hook commands. Run `flipper-bridge setup` again after changing it. Cursor always asks on the computer. |
| `night_mode` | 0 (off) | 0 or 1 | `1` turns night mode on: between `night_start_h` and `night_end_h` the Flipper plays no sound. The light and the buzz still work, so a question can still wake you. The computer's clock decides. Restart the daemon to apply it. |
| `night_start_h` | 22 (10 pm) | 0 to 23 | The hour night mode starts. |
| `night_end_h` | 6 (6 am) | 0 to 23 | The hour night mode ends. The window may cross midnight. Equal to `night_start_h` means never. |

A value of the wrong type or outside its range is logged, and the default is used. Restart the daemon after editing: `flipper-bridge daemon stop`. The login service starts it again.

Otherwise the next command does, or `flipper-bridge daemon start`. `flipper-bridge daemon status` prints the effective values under `settings`.
