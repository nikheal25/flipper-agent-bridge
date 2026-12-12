---
title: Infrared light and clicker
sidebar_label: Infrared
description: A lamp with an infrared remote shows agent state, and any remote answers questions or starts a template.
---

# Infrared light and clicker

A lamp with an infrared remote shows what your agents do. Any remote is a clicker: one key approves a question, one dismisses it, one starts a launch template.

Both are off until you map something. The daemon transmits only what `ir.json` names.

## Status light

Save the lamp's remote with the Flipper's Infrared app (`Learn New Remote`) as `Lamp`, with buttons `Green`, `Red`, `Blue`, `Off`. Then map events to buttons:

```sh
# the saved remotes and their buttons
flipper-bridge ir remotes
flipper-bridge ir on done Lamp:Green
flipper-bridge ir on failed Lamp:Red
flipper-bridge ir on question Lamp:Blue
flipper-bridge ir on idle Lamp:Off
# test: sends Lamp:Green now
flipper-bridge ir send done
# show the mappings; remove one
flipper-bridge ir list
flipper-bridge ir off done
```

`ir on` checks the file and button through the daemon when it runs; without a daemon it writes unchecked. `ir send` needs the daemon, takes an event name or `Remote:Button`, and sends only mapped signals. `--repeat N` (1 to 3) repeats it.

| Event | When |
|---|---|
| `question` | A question opens on the Flipper. |
| `done` | A turn ends (a `done` message that is not quiet). |
| `failed` | A turn or a launch fails. |
| `needs_you` | An agent waits for you on the computer. |
| `working` | A row starts to run and no question waits. Also after a question is answered. |
| `idle` | No row runs or asks any more. |

**Rate limit.** One signal per second (the newest wins). An event does not resend the last signal within 10 seconds. A manual send inside the second is refused.

**Remote files.** The daemon reads a `.ir` file once and keeps it. `ir reload` re-reads it. Only decoded signals can be sent, not raw ones. With the link down, or another Flipper app open, no light signal is sent.

## Clicker

Turn on `IR remote` in Settings, General ([Settings](settings.md#on-the-flipper)). A key the app decodes goes to the computer, which looks it up in `ir.json`. `learn` waits 30 seconds for a key (`--timeout N`, 1 to 120) and fails at once while the link is off.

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
| `approve` | Picks the first option of the open question. |
| `deny` | Dismisses it, like Back. The computer's prompt then asks. Use `option:2` to pick Deny. |
| `option:N` | Picks option N (1 to 4). |
| `launch:<template>` | Starts that [launch template](launch-and-schedule.md). |

`learn NAME` needs `--action`, unless the name is `approve`, `deny` or `option:N`.

A key answers like a button. Unmapped keys are ignored. A key never answers a [badge question](nfc.md#badge-to-approve). With nothing to answer, the box shows `Nothing to approve`, `No open question` or `No option N to pick`.

## ir.json

`~/.config/flipper-agent-bridge/ir.json` is written owner-only (mode 0600) by `flipper-bridge ir`. The daemon re-reads it when it changes.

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
| `on` | Event to `Remote:Button`. The remote is the file name without `.ir` (letters, digits, space, `_.+-`; up to 32 characters). |
| `allow` | More `Remote:Button` signals that `ir send` and agents may send (up to 64). Edit by hand. |
| `keys` | Name (up to 24 printable ASCII characters) to a remote key (`proto`, and `addr` and `cmd` as 1 to 8 hex digits) and its `action`. Up to 64. Written by `ir learn`. |

`ir list` shows bad entries as problems.

## Agents

`flipper_ir_send(signal)` sends an event's signal or a `Remote:Button` in `on` or `allow`. `flipper_ir_remotes` lists remotes and buttons.

## Troubleshooting

| You see | Cause |
|---|---|
| `/ext/infrared/Lamp.ir is not on the Flipper` | Save the remote first. |
| `... has no button 'Purple' (buttons: ...)` | The button name is wrong (case-sensitive). |
| `Lamp:Blue is not in ir.json: map it first ...` | Map it with `ir on`, or add it to `allow`. |
| `too soon after the last signal (one per second)` | The rate limit. |
| `the Flipper is in use by another app` | An agent has another Flipper app open. |
| `No key in 30 s` | `IR remote` is off, the app is not open, or the protocol is not decoded. |

See also: [Wire messages](../reference/wire-messages.md#infrared), [Daemon socket](../reference/daemon-socket.md).
