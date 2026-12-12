---
name: flipper-sense
description: Use a Flipper Zero connected through flipper-agent-bridge as a sense of the surroundings through the flipper MCP tools - listen for radio remotes and other Sub-GHz transmitters, find what frequency a remote uses, identify an infrared remote button, tell what kind of card, fob or key something is (NFC, 125 kHz RFID, iButton), and say honestly what the Flipper cannot sense (WiFi, Bluetooth devices, human presence). Use this skill whenever the task is to scan, listen, detect, read or identify something physical with the Flipper, whenever a prompt names one of its playbooks (scan-air, find-frequency, identify-remote, identify-card, watch-signal), and whenever a session was started from the Flipper's Launch screen to sense something, even if the word "sense" is never used.
---

# Flipper sense

The Flipper Zero has radios and readers the computer does not have. This skill is how to use them
as senses: drive the Flipper's own apps like a person would (press a button, look at the screen),
read what they found, and tell the owner.

Everything here was worked out on a real Flipper (official firmware 1.5.1) and checked against the
firmware source. Lines marked "(seen)" were observed on the device; "(source)" comes from the
firmware source and was not exercised. Trust "(seen)" over "(source)", and trust the screen in
front of you over both.

## The tools

All are tools of the `flipper` MCP server.

| Tool | Use |
|---|---|
| `flipper_status` | Is the link up. Call it first. |
| `flipper_ask(title, options, body, agent, project, timeout_s)` | A question on the Flipper screen with 1 to 4 options; `timeout_s` defaults to 120. Returns `{id, index, label, elapsed_ms, timed_out}`; `index` -1 means Back. The way to tell the owner what to do and wait until they are ready. |
| `flipper_open_app(name, args, minutes)` | Start a Flipper app, get its first screen. Names: `Sub-GHz`, `125 kHz RFID`, `Infrared`, `iButton`, `GPIO`, `Bad USB`, `NFC` (does not start over the link, see below), or a `.fap` path. `args` is an optional file to load. `minutes` is 1 to 30, default 5. |
| `flipper_press(key, long, count, wait_s)` | Press `up`, `down`, `left`, `right`, `ok` or `back`; returns the screen after `wait_s` seconds (0 to 30, default 0.6). `long=True` holds the key; `count` repeats it, 1 to 20. |
| `flipper_screenshot(wait_s)` | The screen, after waiting `wait_s` seconds (0 to 30). The way to listen without pressing anything. |
| `flipper_close_app` | Close the app and bring the agent list back. |
| `flipper_ls(path)`, `flipper_read_file(path, max_kb)` | Capture files on the SD card. `max_kb` is 1 to 512, default 64; binary content comes back as `base64:` and the data. |
| `flipper_nfc_wait_tap(timeout_s)` | The bridge's own NFC reader, 1 to 120 seconds, default 30. See `senses/nfc.md`. |

## How a sensing task runs

1. **Check.** `flipper_status`. If the link is not up, say so and stop.
2. **Tell the owner first.** If they must hold, point or press something, ask with `flipper_ask`
   before you open an app: a short title, the instruction in the body, options `Start` and
   `Cancel`. The question cannot be shown once an app is open (it returns at once with `busy: true`),
   and your notifications are held back too. If they answer `Cancel`, dismiss it or do not answer,
   stop without opening anything.
3. **Open** the app with enough `minutes` for the whole task (it closes by itself after that).
4. **Act and look.** One press, then read the returned screen before the next press. Find the
   menu row by its label; do not count on where the cursor is. A round trip takes 1 to 7 seconds,
   so you cannot react in real time: set things up, then wait.
5. **Listen** with `flipper_screenshot(wait_s=30)`, repeated for longer windows.
6. **Close.** Call `flipper_close_app` when you are done and also when something went wrong.
   An app left open keeps the owner's agent list off the screen.
7. **Report.** See "The report".

## Rules

These exist because a wrong key press on a Flipper can send a radio signal or overwrite a card,
and the owner is trusting you with a device in their hand.

- **Receive only.** Listen, read and identify. Do not send, emulate, write or erase. Each
  `senses/` file has a section "Keys that transmit..." with the exact keys to avoid on each
  screen; read it before you press `ok` anywhere past a menu. The usual trap: on a result
  screen `ok` can mean Send, and the `More` menu on `right` holds Emulate and Write.
- **Sending needs the owner's exact request.** Only when the owner asked for that specific signal
  to be sent, and never from a session started by a launch template that is about sensing.
- **Do not save unless asked.** Read the result off the screen and leave without saving. Saving
  puts card IDs and remote codes on the SD card.
- **IDs are private.** A card UID, a key ID or a remote's code can open a door. Report the type
  and at most the last 4 hex digits. Do not write full values into files, logs or the report
  unless the owner asked for the full value.
- **Say what you did not find.** "Nothing heard in 90 seconds on these frequencies" is a result.
  It does not prove nothing is there: the radios hear only what transmits, at close range, on the
  frequency they are tuned to. Never fill a quiet scan with guesses.
- **Leave it as you found it.** Change a setting only for the task, and close the app.

## The report

When the session was started from the Flipper (a launch template), the owner reads your last
message on a 128x64 screen: the Flipper shows the first 600 characters of your last message,
with code blocks and Markdown marks removed. So the last message is the whole report:

- Plain text, no Markdown, no table, at most 500 characters.
- First line: the answer ("433.92 MHz, Princeton 24 bit, fixed code").
- Then what you did in one line (what you listened on, for how long).
- Then the limit that matters, if any, in one line.

In an interactive session, answer normally and include the same three things.

## The senses

Read the file for the sense the task needs, before you open the app.

| Sense | File | In one line |
|---|---|---|
| Sub-GHz radio | `senses/subghz.md` | Remotes, doorbells, sockets on 300-928 MHz. Finds what transmits and on which frequency; names the protocol only when memory allows. |
| 125 kHz RFID | `senses/rfid.md` | Low-frequency access cards and fobs: type and ID. |
| Infrared | `senses/infrared.md` | A remote's button: protocol, address, command. |
| NFC | `senses/nfc.md` | The stock NFC app does not start over the link. The bridge's own reader tells that an ISO 14443-3A tag was tapped. |
| iButton | `senses/ibutton.md` | Contact keys: type and ID. |
| What is missing | `senses/gpio-and-missing-senses.md` | WiFi, Bluetooth scanning, presence, motion, light, temperature: not on board. What would add them. |

## Playbooks

A playbook is a start-to-finish task. A launch template names one; run it as written. scan-air
and watch-signal were run on the device from the Flipper's Launch screen. The other three follow
the firmware source and the screens seen up to the point where a remote, card or key is needed;
no real one was presented, so read their result screens with extra care.

| Playbook | File | The owner's question |
|---|---|---|
| scan-air | `playbooks/scan-air.md` | What is transmitting around me? |
| find-frequency | `playbooks/find-frequency.md` | What frequency is this radio remote on, and what is it? |
| identify-remote | `playbooks/identify-remote.md` | What does this infrared remote button send? |
| identify-card | `playbooks/identify-card.md` | What kind of card or fob is this? |
| watch-signal | `playbooks/watch-signal.md` | What transmits here in the next five minutes? |

## Known limits of the link (seen)

- The stock `NFC` app does not start through the bridge: `flipper_open_app("NFC")` returns an
  error (`ERROR_APP_CANT_START` in the daemon log). Try once at most, then use `senses/nfc.md`.
- Sub-GHz `Read` shows "Free heap LOW" on its bottom line during a Bluetooth session. In that
  state the app drops every decoded signal (source), so the Read list stays empty and protocols
  cannot be named. The Frequency Analyzer still works (seen). The playbooks check the bottom line
  and fall back to the analyzer. Memory is tight in general: open one app at a time.
- An open app closes by itself after the `minutes` you asked for (30 at most). Plan the task to
  fit, or reopen.

## Launch templates

`launch/templates.json` holds the launch templates that start these playbooks from the Flipper's
Launch screen, and `launch/README.md` says how to install them.
