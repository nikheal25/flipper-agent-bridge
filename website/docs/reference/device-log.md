---
title: Device log
sidebar_label: Device log
description: The app's own log on the SD card, and how to read it.
---

# Device log

The app writes `/ext/apps_data/agent_bridge/log.txt`. At 16 KB it renames the file to `log.1.txt`, replacing the old one, and starts a new `log.txt`.

| Read with | How |
|---|---|
| `flipper-bridge device-log` | The last 8 KB |
| `flipper-bridge device-log --all` | `log.1.txt` then `log.txt` |
| `--force` | Skips the daemon and uses its own link |
| `flipper_device_log` | `max_kb` 1-32, default 8 |
| `device_log` socket op | `max_bytes`, `rotated` |

Each line starts with seconds since boot (6 places, right-aligned) and milliseconds. A line holds at most 158 characters. A byte outside printable ASCII becomes `?`. The same lines go to the Flipper's USB log with tag `AgentBridge`.

```text
   812.334 start mode=rpc
   812.951 msg op=show sid=claude:my-app state=running title=7 body=17 quiet=1 bytes=113 ignored=0 slot=0 head="Fix the login bug"
   815.102 ask open id=req_20e55c opts=2 slot=0
   815.108 notify ev=question led=magenta:double vibro=double sound=chime wake=1 slot=0
   821.640 ask answer id=req_20e55c index=0 sent=1
   932.010 exit reason=link-lost-timeout free=61240
```

## Lines

| Line | Meaning |
|---|---|
| `start mode=rpc`, `mode=menu`, `mode=args` | How the app started |
| `msg op=… sid=… state=… title=N body=N quiet=N bytes=N ignored=N slot=N head="…"` | A message received. `head` is the first 20 characters of the body, `\|` for a line break. `ignored` counts lines with no `=` or an unknown key. `slot` is `-1` with no session. |
| `msg … ctx= turns= subn= subs= subdone= plan5h= plan7d= tok= reset5h= reset7d= cwd= cost= model=` | Tab keys the message carried. `?` means the app dropped the value and kept the old one. |
| `notify ev=…` | What played after the level and the masters. No line when nothing played. |
| `ask open id=… opts=N slot=N` | A question opened |
| `ask answer id=… index=N sent=0\|1` | A button answer. `index=-1` is Back. |
| `ask badge accepted id=…`, `ask badge wrong id=…` | The computer's verdict on a badge tap |
| `tab <name> slot=N` | A tab switch: `feed`, `stats`, `subs`, `queue`, `files`, `diff`, `info` |
| `keep-on on/off slot=N` | The Info row Keep screen on |
| `browse ls/cat/diff … sent=0\|1` | A Files or Diff request. `sent=0` means no link. |
| `banner open slot=N` | OK on an alert banner |
| `remind blink start/stop`, `remind buzz n=1 of 3` | The question reminder |
| `messages load ok n=N` | The Queue file loaded |
| `send sid=… text=… sent=1` | A Queue confirm. `text` is the first 24 characters. |
| `launch open`, `launch list sent=N`, `launchlist n=N bytes=N`, `launch name=… sent=N`, `launched ok=N name=… note=…` | The Launch screen |
| `nfc start/stop`, `tag uid_len=N kind=… sent=N`, `tagged …`, `ir rx start/stop`, `ir drop reason=…`, `irkey drop reason=…`, `irdone …` | The readers. No UID is logged. See [Settings](../usage/settings.md#on-the-flipper). |
| `settings profile <name>`, `settings silent on/off`, `settings test ev=…`, `settings reset` | The Settings screen |
| `disconnect op=pause sent=1\|0` | OK on Disconnect. `sent=0`: no link, the app stays open. |
| `link closed ask_dropped=N` | The computer link closed |
| `reject …` | Input the app refused |
| `log: N lines dropped, queue full` | The log queue (16 lines) overflowed while the file was unavailable |

## Settings lines

| Line | Meaning |
|---|---|
| `settings load ok keys=N …` | `N` lines applied. A file the app wrote has 27. |
| `settings load defaults reason=no-file\|open-failed\|read-failed err=N` | Defaults used. `err` is the firmware storage code (`3` is no such file). |
| `settings open` | The Settings screen opened |
| `settings save ok`, `settings save failed step=format\|open\|write\|close\|rename err=N` | A save |

## Exit reasons

`exit reason=… free=N` ends a run. `free` is the free memory in bytes. A value that falls from one exit to the next means the Flipper needs a reboot.

| Reason | Cause |
|---|---|
| `app-exit-from-computer` | The computer closed the app |
| `long-back`, `held-back` | Long or held Back |
| `back-on-home` | Back on the home list |
| `back-on-disconnected` | Back on the Disconnected screen |
| `link-lost-timeout` | The link stayed down past the Link lost setting |
| `not-linked-timeout` | The app never got a link |
| `disconnect` | A sent Disconnect. The link stays off until `flipper-bridge connect`. |
