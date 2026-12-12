---
title: The Flipper app
sidebar_label: The Flipper app
description: The C app on the SD card, how it talks RPC, and where it stores files.
---

# The Flipper app

The app is a normal Flipper application, id `agent_bridge`, category Tools, at `/ext/apps/Tools/agent_bridge.fap`. The daemon starts it. It is built with [ufbt](https://github.com/flipperdevices/flipperzero-ufbt), and a prebuilt `.fap` ships in the Python package, so `flipper-bridge setup` needs no SDK.

```mermaid
sequenceDiagram
  participant D as BridgeDevice.push
  participant R as rpc.py
  participant A as agent_bridge.c
  participant M as bridge_msg.c

  D->>R: App.StartRequest (RPC)
  R->>A: start
  A-->>R: APP_STARTED
  D->>R: App.DataExchangeRequest
  R->>A: key=value bytes
  A->>M: parse
  A-->>R: confirm OK
  A-->>R: button answer, unsolicited
```

## Modules

| File | Firmware calls | Job |
|---|---|---|
| `bridge_msg.c` | none | Parse `key=value` text, session table, tab fields, question, text wrap |
| `bridge_log.c` | none | Log line format, ring buffer, rotation rule |
| `bridge_settings.c` | none | Settings file, the 11 events, levels, colours, sounds |
| `bridge_canned.c` | none | Queue messages: 8 lines of 60 characters |
| `bridge_hw.c` | none | Debounce for NFC and IR: a tag UID reports once until away 2 s, a held key counts once per 1.5 s, input within 300 ms of the app's own transmit is ignored |
| `agent_bridge.c` | yes | Screens, buttons, notifications, SD card I/O, RPC callback |

The five firmware-free files are tested on the host with ASan and UBSan (`fap/tests/run.sh`).

## Screens

| Screen | How you get there |
|---|---|
| Home list | App start, Back from a session, about 6 s after a message opened a session |
| Session detail | OK on a row. Tabs: Feed, Stats, Subs, Queue, Files, Diff, Info. |
| Question | A message with options or `state=ask`. OK answers, Back dismisses. It also takes the screen from Settings and Launch. |
| Launch | Right on the home list, or OK on its row |
| Settings | Left on the home list, or OK on its row |
| Disconnect confirm | Settings > General > Disconnect. OK sends `op=pause` and closes the app. With no link nothing is sent and the app stays open. |
| Disconnected | Painted over the list when the computer link drops. Rows stay in memory. |

A long Back closes the app from any screen. A short Back on the home list closes it. [The screen](../usage/the-screen.md) describes every tab.

## RPC

`rpc.py` uses the stock BLE serial service and the stock application RPC. Each protobuf `Main` is varint-length-prefixed. Writes are chunked to MTU minus 3, capped at 200 bytes. `BridgeDevice` holds one lock around `push`. An `ask` waits on a future without it.

| Step | Message |
|---|---|
| Start | `App.StartRequest` with `/ext/apps/Tools/agent_bridge.fap` and args `RPC`. The daemon waits up to 3 s for `APP_STARTED`. |
| Computer to app | `App.DataExchangeRequest` with the text. The app copies it under its mutex, parses, confirms. |
| App to computer | Unsolicited `App.DataExchangeRequest`: answer, queued message, Files or Diff request, Launch request, NFC tag, IR key. See [Wire messages](../reference/wire-messages.md). |
| App closed | `APP_CLOSED`. An open question fails with "app closed on the Flipper". |
| Link gone | `SessionClose`. The app drops any open question, keeps the rows, shows Disconnected. |

| Status | Daemon action |
|---|---|
| `ERROR_APP_SYSTEM_LOCKED`, `ERROR_BUSY` | Retries `App.Start` up to 10 times about once a second. After 4 tries it closes the open app with a long Back. |
| `ERROR_INVALID_PARAMETERS` on start | The `.fap` is not on the SD card. |
| `ERROR_APP_NOT_RUNNING` on data exchange | Marks the app down and starts it once. |

`flipper-bridge press` and `screen` use the stock GUI RPC (`Gui.SendInputEvent`, `Gui.StartScreenStream`).

## Files on the SD card

| Path | Contents |
|---|---|
| `/ext/apps/Tools/agent_bridge.fap` | The app |
| `/ext/apps_data/agent_bridge/settings.txt` | 27 keys: masters, list order, link lost, open alerts, banner, night, silence, event levels, reminder, NFC and IR switches |
| `/ext/apps_data/agent_bridge/messages.txt` | Queue lines. Written with defaults when missing. |
| `/ext/apps_data/agent_bridge/log.txt` | The app log. Rotates to `log.1.txt` at 16 KB. See [Device log](../reference/device-log.md). |

The app writes settings to `settings.tmp` and renames it. It reads settings and messages once at start. `flipper-bridge settings set` and `messages set` write through the daemon and stop the app. The next message restarts it.

## Notifications

Every signal goes through `fire_notification`. The event table is in `bridge_settings.c`. A level only removes effects. Four masters, Silence and Night mode apply on top, then the Flipper's own notification settings. Replays and stats refreshes are quiet. The full table is in [Alerts](../reference/alerts.md).
