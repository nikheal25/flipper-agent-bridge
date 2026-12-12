---
title: Device log
sidebar_label: Device log
description: The app's own log on the SD card, and how to read it.
---

# Device log

The app keeps a log at `/ext/apps_data/agent_bridge/log.txt`. At 16 KB it is renamed to `log.1.txt` (replacing the previous one) and a new `log.txt` starts.

It records each start, the settings it loaded and saved, every message (op, session, state, lengths, tab keys as parsed), what the message made the device do, tab switches, questions, link drops, rejected input, and why it exited.

```sh
# The last 8 KB of the log
flipper-bridge device-log

# The whole log, log.1.txt and then log.txt
flipper-bridge device-log --all
```

With the daemon running, the read uses the daemon's link. Otherwise `flipper-bridge` connects itself. `--force` skips the daemon.

An agent can call `flipper_device_log` (`max_kb`, default 8, at most 32).

Each line starts with seconds since the Flipper booted, right-aligned in six places, and milliseconds. A line holds at most 158 characters; a longer one is cut. A byte outside printable ASCII becomes `?`.

```
   812.334 start mode=rpc
   812.340 settings load ok keys=27 sound=on vibro=on led=on wake=on sort=newest link_lost=30s open_on=home banner=buzz nfc=off ir_remote=off night=off silent=off ...
   812.951 msg op=show sid=claude:my-app state=running title=7 body=17 quiet=1 bytes=113 ignored=0 slot=0 head="Fix the login bug"
   815.102 ask open id=req_20e55c opts=2 slot=0
   815.108 notify ev=question led=magenta:double vibro=double sound=chime wake=1 slot=0
   821.640 ask answer id=req_20e55c index=0 sent=1
   902.007 link closed ask_dropped=0
   902.012 notify ev=link-lost led=red:double vibro=long sound=warn wake=0 slot=-1
   932.010 exit reason=link-lost-timeout free=61240
```

## How to read a line

| Piece | Meaning |
|---|---|
| `head="..."` | First 20 characters of the body. A line break is shown as `\|`. |
| `ignored=N` | Lines with no `=` or an unknown key. |
| `slot=N` | Session slot. `-1` when there is none. |
| tab keys at the end | Only the keys the message carried, in this order: `ctx`, `turns`, `subn` as numbers, `subs` and `subdone` as entry counts, `plan5h`, `plan7d`, `tok`, `reset5h`, `reset7d`, `cwd` as a length, `cost`, `model`. |
| `?` on a key | The app dropped that value and kept the previous one. |
| `ask open id=… opts=N slot=N` | A message opened a question. |
| `ask answer id=… index=N sent=0\|1` | A button answer. `index=-1` is Back. |
| `ask badge accepted id=…`, `ask badge wrong id=…` | The computer's answer to a tap on a badge question. |
| `tab <name> slot=N` | Left or Right on a session. |
| `keep-on on/off slot=N` | The Info row Keep screen on. |
| `browse ls/cat/diff … sent=0\|1` | A Files or Diff request. `sent=0` means there was no link. |
| `notify ev=…` | What ran after the level and the masters. No line when nothing ran. |
| `banner open slot=N` | OK on an alert banner. |
| `remind blink start/stop`, `remind buzz n=1 of 3` | The question reminder. |
| `messages load ok n=5` | Queue file loaded. |
| `send sid=… text=… sent=1` | A Queue confirm. The text is the first 24 characters. |
| `launch open`, `launch list sent=1`, `launchlist n=3 bytes=…`, `launch name=… sent=1`, `launched ok=1 name=… note=…` | The Launch screen. |
| `nfc start`, `nfc stop`, `tag …`, `tagged ok=… note=…`, `ir rx start`, `ir send …`, `irkey …`, `irdone ok=… note=…` | The readers. See [Settings](../usage/settings.md#nfc). |
| `settings profile <name>`, `settings silent on/off`, `settings test ev=…`, `settings reset` | Keys on the Settings screen. |
| `disconnect op=pause sent=1\|0` | OK on the Disconnect confirm screen (Settings > General). `sent=1`: the app sent `op=pause` and closes. `sent=0`: there was no link, nothing was sent, and the app stays open. |
| `exit reason=disconnect` | The app closed after a sent Disconnect. The link stays off until `flipper-bridge connect`. |

Exit reasons: `app-exit-from-computer`, `long-back`, `held-back`, `back-on-home`, `back-on-disconnected`, `link-lost-timeout`, `not-linked-timeout`, `disconnect`. `free=` on that line is the free memory in bytes with the app still loaded; a value that falls from one exit to the next means the Flipper needs a reboot.

`reject …` is input the app refused, such as a data exchange with no bytes.

Settings: `settings load ok keys=N …`, or `settings load defaults reason=no-file|open-failed|read-failed err=N`, then `settings open`, and `settings save ok` or `settings save failed step=format|open|write|close|rename err=N`. `keys=N` is the number of lines the app applied. A file the app wrote itself has 27. `err` is the firmware storage code (`3` means no such file).

The same lines also go to the Flipper's USB log, tag `AgentBridge`, info level. The file is written from the main thread, just after each event. While the file cannot be opened, lines wait in a 16-line queue. When that queue is full they go to the USB log only, and a line `log: N lines dropped, queue full` marks the loss.
