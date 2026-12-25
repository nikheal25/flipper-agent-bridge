---
title: Device log
sidebar_label: Device log
description: The log that the Agent Bridge app writes to the SD card, and how to read it.
---

# Device log

The app writes its log to `/ext/apps_data/agent_bridge/log.txt`. At 16 KB, the app renames this file to `log.1.txt` and starts a new `log.txt`. The new `log.1.txt` replaces the old one.

| Read with | How |
|---|---|
| `flipper-bridge device-log` | The last 8 KB |
| `flipper-bridge device-log --all` | `log.1.txt` then `log.txt` |
| `--force` | With this flag, the command opens its own link and does not use the daemon. |
| `flipper_device_log` | `max_kb` 1-32, default 8 |
| `device_log` socket op | `max_bytes`, `rotated` |

Each line starts with the time since boot: seconds (6 places, right-aligned) and milliseconds. A line has at most 158 characters. The app writes `?` for each byte that is not printable ASCII. The app also sends the same lines to the Flipper's USB log with the tag `AgentBridge`.

```text
   812.334 start mode=rpc
   812.951 msg op=show sid=claude:my-app state=Working title=7 body=17 quiet=1 bytes=113 ignored=0 slot=0 head="Fix the login bug"
   815.102 ask open id=req_20e55c opts=2 slot=0
   815.108 notify ev=question led=magenta:double vibro=double sound=chime wake=1 slot=0
   821.640 ask answer id=req_20e55c index=0 sent=1
   932.010 exit reason=link-lost-timeout free=61240
```

## Log lines

This table explains each type of log line.

| Line | Meaning |
|---|---|
| `start mode=rpc`, `mode=menu`, `mode=args args=…` | The way the app started: by the computer, from the Flipper menu, or with other arguments |
| `msg op=… sid=… state=… title=N body=N quiet=N bytes=N ignored=N slot=N head="…"` | A message arrived |
| `msg … ctx= turns= subn= subs= subdone= plan5h= plan7d= tok= reset5h= reset7d= cwd= cost= model=` | The session detail keys in the message (`subs` and `subdone` are counts, `cwd` is a length). `?` means that the app dropped the value and kept the old one. |
| `notify ev=… led=… vibro=… sound=… wake=0\|1 slot=N` | The effects that played, after the level and the switches. If nothing played, there is no line. |
| `ask open id=… opts=N slot=N` | The app opened a question |
| `ask answer id=… index=N sent=0\|1` | You answered with a button. `index=-1` is Back. |
| `ask badge accepted id=…`, `ask badge wrong id=…` | The computer accepted or refused a badge tap |
| `tab <name> slot=N` | You changed the tab: `feed`, `stats`, `subs`, `queue`, `files`, `diff`, `info` |
| `keep-on on/off slot=N` | You changed Keep screen on (a row on the Info tab) |
| `keep-on off reason=screen-gone` | The session screen closed, so the backlight follows the Flipper's own setting again |
| `key dropped: screen gone` | The app ignored a button, because its session or question was already closed |
| `browse ls/cat/diff … sent=0\|1` | The app asked for data for the Files or Diff tab. `sent=0` means that there is no link. |
| `banner open slot=N` | You pressed OK on an alert banner |
| `remind blink start/stop`, `remind buzz n=1 of 3` | The question reminder |
| `messages load ok n=N` | The app loaded the Queue file |
| `messages load defaults reason=no-file\|open-failed\|read-failed\|empty err=N n=N` | The app uses the default Queue messages |
| `messages defaults written=0\|1` | The app wrote the default Queue messages to the SD card |
| `send sid=… text=… sent=0\|1` | You confirmed a message on the Queue tab. `text` is the first 24 characters. |
| `launch open`, `launch list sent=N`, `launchlist n=N bytes=N`, `launch name=… sent=N`, `launched ok=N name=… note=…` | Events on the Launch screen |
| NFC and infrared lines | See [NFC and infrared lines](#nfc-and-infrared-lines) |
| `settings profile <name>`, `settings silent on/off`, `settings test ev=…`, `settings reset` | The Settings screen |
| `disconnect op=pause sent=1\|0` | You pressed OK on Disconnect. `sent=0` means that there is no link, and the app stays open. |
| `link closed ask_dropped=0\|1` | The computer link closed. `1` means that a question was open. |
| `app exit requested by the computer` | The computer asked the app to close |
| `reject data type=N` | The app refused a data message that has no bytes |
| `reject rpc event type=N` | The app refused an RPC event that it does not know |
| `log: N lines dropped, queue full` | The file was not available and the log queue (16 lines) became full |

The `msg op=…` line has these fields:

| Field | Meaning |
|---|---|
| `op` | `show` or `remove` |
| `sid` | The session id |
| `state` | The label on the screen: `Idle`, `Working`, `Needs you`, `Done` or `Failed` |
| `title`, `body`, `bytes` | Lengths |
| `head` | The first 20 characters of the body. `\|` is a line break. |
| `ignored` | The number of lines with no `=` or with an unknown key |
| `slot` | `-1` if there is no session. Then `sid` and `state` are `-`. |

## NFC and infrared lines

These lines come from the NFC reader and the infrared port. The log never contains a UID.

| Line | Meaning |
|---|---|
| `hw thread start`, `hw thread stop` | The thread that runs both readers started or stopped |
| `hw fail reason=heap free=N` | The thread did not start, because there is too little free memory |
| `nfc start`, `nfc stop` | The NFC reader started or stopped |
| `nfc fail reason=busy\|heap` | The NFC reader did not start: the hardware is in use, or there is too little free memory |
| `tag uid_len=N kind=… sent=0\|1` | The app read a tag |
| `tag drop reason=not-linked uid_len=N` | The app read a tag without a link to the computer |
| `tagged ok=0\|1 note=…` | The computer's answer to a tag |
| `ir rx start`, `ir rx stop` | The infrared receiver started or stopped |
| `ir rx fail reason=busy\|heap` | The infrared receiver did not start |
| `irkey proto=… addr=… cmd=… sent=1` | The app received a remote key and sent it to the computer |
| `irkey drop reason=echo\|bad-proto\|not-linked` | The app ignored a remote key. `echo` means that the app transmitted a signal less than 300 ms earlier. |
| `irdone ok=0\|1 note=…` | The computer's answer to a remote key |
| `ir send proto=… n=N` | The app transmitted a signal `N` times |
| `ir drop reason=…` | The app did not transmit a signal |

The reasons for `ir drop` are:

| Reason | Cause |
|---|---|
| `no-proto`, `bad-proto`, `bad-addr`, `bad-cmd`, `bad-n` | A value in the message is missing or not valid |
| `unknown-proto` | The firmware does not know the protocol |
| `range` | The address or the command is too large for the protocol |
| `superseded` | A newer signal replaced this one |
| `busy` | The infrared port is in use |
| `heap` | There is too little free memory |

## Settings lines

These lines record how the app loads, opens and saves its settings.

| Line | Meaning |
|---|---|
| `settings load ok keys=N …` | The app applied `N` lines of the settings file (a file that the app wrote has 27). The log line also lists every setting as `key=value`. |
| `settings load defaults reason=no-file\|open-failed\|read-failed err=N` | The app uses the default settings. `err` is the firmware storage code (`3` means that the file does not exist). |
| `settings open` | The app opened the Settings screen |
| `settings save ok`, `settings save failed step=format\|open\|write\|close\|rename err=N` | The result when the app saves the settings file |

## Exit reasons

The last line of each run is `exit reason=… free=N`. `free` is the free memory in bytes.

:::warning
If the `free` value decreases from one exit to the next, **restart the Flipper**.
:::

| Reason | Cause |
|---|---|
| `app-exit-from-computer` | The computer closed the app |
| `long-back`, `held-back` | You held Back. `held-back` also means that the app was too busy to read a press of Back. |
| `back-on-home` | You pressed Back on the home screen |
| `back-on-disconnected` | You pressed Back on the Disconnected screen |
| `link-lost-timeout` | The link was down for longer than the Link lost setting allows |
| `not-linked-timeout` | You opened the app from the Flipper menu and pressed no button for 8 seconds, and there was no link |
| `disconnect` | You sent Disconnect from the Flipper. The link stays off until you run `flipper-bridge connect`. |
