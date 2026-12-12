---
title: Infrared light and clicker
sidebar_label: Infrared
description: A lamp with an infrared remote shows agent state, and any remote answers questions or starts a template.
---

# Infrared light and clicker

A lamp or LED strip with an infrared remote shows what your agents do. Any infrared remote is a clicker: one key approves a question, one dismisses it, one starts a launch template.

Both parts are off until you map something. **Nothing is transmitted that `ir.json` does not name.** With no `ir.json`, or an empty one, the daemon sends nothing and a remote key does nothing.

## The status light

1. Save the lamp's remote with the Flipper's own Infrared app (`Learn New Remote`), for example as `Lamp` with the buttons `Green`, `Red`, `Blue`, `Off`. The file is `/ext/infrared/Lamp.ir` on the SD card.
2. Map events to buttons on the computer:

```sh
# the saved remotes and their buttons
flipper-bridge ir remotes
flipper-bridge ir on done Lamp:Green
flipper-bridge ir on failed Lamp:Red
flipper-bridge ir on question Lamp:Blue
flipper-bridge ir on idle Lamp:Off
# test it: sends Lamp:Green now
flipper-bridge ir send done
flipper-bridge ir list
```

- `Lamp:Green` means the button `Green` in `/ext/infrared/Lamp.ir`.
- `flipper-bridge ir on` asks the daemon to check the file and the button on the Flipper before it writes. Without a running daemon it writes unchecked and says so.
- `flipper-bridge ir off done` removes a mapping.
- `flipper-bridge ir send` needs the daemon. It takes an event name or a `Remote:Button` and sends only a mapped signal. `--repeat N` (1 to 3) sends it N times. While the link is off (`flipper-bridge disconnect`) it answers `ok: false` with the note `the link is off: run flipper-bridge connect`, and so does the `flipper_ir_send` MCP tool.

| Event | When |
|---|---|
| `question` | A question opens on the Flipper. |
| `done` | A turn ends (a `done` message that is not quiet). |
| `failed` | A turn or a launch fails (a `failed` message that is not quiet). |
| `needs_you` | An agent waits for you on the computer (an `idle` message that is not quiet). |
| `working` | The sessions start to work: at least one row runs and no question waits, and that was not so before. This is also the event after a question is answered. |
| `idle` | No row runs or asks any more, and one did before; or the last row that showed a result (done, failed) went away or back to idle. |

The first four are the events the Flipper itself signals, by the same rule. One row change is at most one event, in the order of the table.

**Rate limit.**

- At most one signal per second. Of the event signals inside that second, only the newest is sent.
- An event does not resend the last signal within 10 seconds.
- A send by hand (`flipper-bridge ir send`, or an agent) inside the second is refused. Outside it, the send goes out even when it repeats the last signal.

**The remote file.**

- The daemon reads a `.ir` file over the link once and keeps the decoded signals (protocol, address, command). `flipper-bridge ir reload` makes it read again.
- `flipper-bridge ir send` and `flipper-bridge ir on` read the file again by themselves when a button is not in the kept copy. `flipper-bridge ir remotes` always reads every file again.
- Only decoded (`parsed`) signals can be sent. A raw signal is reported as not supported.

**Link down.** There is no light change, and nothing is kept for later. The one exception: the message that brings an idle link up again still gets its event, when the link is up within 15 seconds. While an agent has another Flipper app open, no event signal is sent.

## The clicker

Turn on `IR remote` in the device's Settings (General). The receiver then runs while the app is open, except on the disconnected screen. A key the app decodes is sent to the computer, which looks it up in `ir.json`.

Each `learn` waits up to 30 seconds for the next key on the remote. `--timeout N` changes the wait (1 to 120 seconds). While the link is off, `learn` fails at once with `the link is off: run flipper-bridge connect`.

```sh
flipper-bridge ir learn approve
flipper-bridge ir learn deny
flipper-bridge ir learn play --action launch:"Run tests"
flipper-bridge ir learn two --action option:2
# forget a key
flipper-bridge ir remove play
```

| Action | What the key does |
|---|---|
| `approve` | Picks the first option of the question on the Flipper's screen. |
| `deny` | Dismisses that question, like Back. The computer's own prompt then asks. Use `option:2` to pick `Deny`. |
| `option:N` | Picks option N (1 to 4). |
| `launch:<template>` | Starts that [launch template](launch-and-schedule.md). |

`flipper-bridge ir learn NAME` needs `--action`, except when the name is itself `approve`, `deny` or `option:N`. While a learn waits, the next key goes to it and its old action does not run. Only one learn waits at a time.

- An answer by key takes the same path as a button press, so the agent cannot tell them apart.
- A key that is not mapped is ignored silently. A held key counts once per 1.5 seconds.
- A key never answers a [badge question](nfc.md#badge-to-approve).
- With no open question, or with a badge question open, `approve` shows `Nothing to approve`, `deny` shows `No open question`, and `option:N` shows `No option N to pick`.
- A `launch:` key shows `Started <template>` or the launcher's reason.

## `ir.json`

The file is `~/.config/flipper-agent-bridge/ir.json`. `flipper-bridge ir` writes it as an owner-only file (mode 0600). You can edit it by hand; the daemon reads it again when it changes.

```json
{
  "on": {"done": "Lamp:Green", "failed": "Lamp:Red", "question": "Lamp:Blue", "idle": "Lamp:Off"},
  "allow": ["Lamp:White"],
  "keys": {
    "approve": {"proto": "NEC", "addr": "04", "cmd": "08", "action": "approve"}
  }
}
```

| Key | Meaning |
|---|---|
| `on` | Event to `Remote:Button`. The remote name is the file name without `.ir`: letters, digits, space and `_.+-`, starting with a letter or digit, at most 32 characters. The button name is at most 32 printable characters. |
| `allow` | More `Remote:Button` names that `flipper-bridge ir send` and an agent may send, at most 64. Edit by hand. |
| `keys` | Name (at most 24 printable ASCII characters) to a remote key (`proto`, and `addr` and `cmd` as 1 to 8 hex digits) and its `action`. At most 64 keys, and one remote key under one name only. `flipper-bridge ir learn` writes these. |

A bad entry is skipped and listed by `flipper-bridge ir list` as a problem; the rest work.

## Agents

`flipper_ir_send(signal)` sends an event's signal (`done`) or a `Remote:Button` that `ir.json` names in `on` or `allow`. Anything else is refused. `flipper_ir_remotes` lists the saved remotes and buttons and sends nothing.

## When something is wrong

| You see | Cause |
|---|---|
| `/ext/infrared/Lamp.ir is not on the Flipper` | The remote file is missing. Save it with the Infrared app. |
| `/ext/infrared/Lamp.ir has no button 'Purple' (buttons: ...)` | The button name is wrong. Names are case-sensitive. |
| `Lamp:Fade cannot be sent: raw signal (not decoded), not supported` | The Flipper could not decode that button. |
| `Lamp:Blue is not in ir.json: map it first ...` | The signal is not mapped. Map it with `flipper-bridge ir on`, or add it to `allow`. |
| `too soon after the last signal (one per second)` | The rate limit. |
| `the Flipper is in use by another app` | An agent has another Flipper app open. Wait until it closes. |
| `No key in 30 s` | `flipper-bridge ir learn` saw no key: `IR remote` is off, the app is not open, or the remote uses a protocol the Flipper does not decode. |
| `IR not available` (on the Flipper) | The infrared receiver did not start. |

The daemon log has one warning per signal that cannot be sent, not one per event. On the device, a signal the app cannot send (unknown protocol, infrared busy) is skipped with one line in the device log.

Wire messages: [Wire messages](../reference/wire-messages.md#infrared). Daemon ops: [Daemon socket](../reference/daemon-socket.md).
