---
title: The Flipper app
sidebar_label: The Flipper app
description: The C app on the SD card, how it talks RPC, and where it stores files.
---

# The Flipper app

The app is a normal Flipper application, id `agent_bridge`, category Tools. You install `fap/dist/agent_bridge.fap` to `/ext/apps/Tools/agent_bridge.fap`. The daemon starts it. You do not have to open it from the Apps menu, though Settings still works if you do.

It is built with [ufbt](https://github.com/flipperdevices/flipperzero-ufbt) against the official SDK (API 88.x). A prebuilt `.fap` is in the repo and is packed inside the Python package (`bridge/assets/agent_bridge.fap` in the wheel), so `flipper-bridge setup` installs it without the SDK.

## Modules

| File | Firmware calls | Job |
|---|---|---|
| `bridge_msg.c` | none | Parse `key=value` text, session table, list order, tab fields, question, text wrap. |
| `bridge_log.c` | none | Log line format, ring buffer, rotation rule, message summary. |
| `bridge_settings.c` | none | Settings file parse and format, the 11 events, levels, colours, patterns, sounds. |
| `bridge_canned.c` | none | Queue messages: parse, format, defaults. 8 lines of 60 characters. |
| `bridge_hw.c` | none | Debounce rules for the NFC reader and the IR receiver: a tag UID is reported once until it has been away 2 s, a held key counts once per 1.5 s, and nothing received within 300 ms of the app's own transmit is a key. |
| `agent_bridge.c` | yes | Screens, buttons, notifications, SD card I/O, RPC callback. |

The five firmware-free files are tested on the host with ASan and UBSan (`fap/tests/run.sh`). `agent_bridge.c` stays the drawing and furi layer so the testable core does not need a Flipper.

## Screens

```mermaid
stateDiagram-v2
  [*] --> Home
  Home --> Detail: OK on a row
  Home --> Settings: Left, or OK on Settings
  Settings --> Home: Back saves
  Home --> Launch: Right, or OK on Launch
  Launch --> Home: Back
  Detail --> Home: Back
  Home --> Ask: a question arrives
  Detail --> Ask: a question arrives
  Ask --> Detail: OK or Back
  Detail --> Confirm: OK on a Queue line
  Confirm --> Notice: Queue
  Confirm --> Detail: Cancel
  Notice --> Detail: a key, or 4 seconds
  Home --> Closed: Back
  Closed --> [*]
```

The names in `agent_bridge.c` are `ScreenHome`, `ScreenDetail`, `ScreenAsk`, `ScreenSettings`, `ScreenLaunch`, `ScreenConfirm`, and `ScreenNotice`. The tab enum is `TabNow`, `TabStats`, `TabAgents`, `TabSend`, `TabFiles`, `TabDiff`, `TabInfo`. The pixels say Feed, Stats, Subs, Queue, Files, Diff, Info. The log uses `feed`, `stats`, `subs`, `queue`, `files`, `diff`, `info`.

When the computer link drops, `draw_offline` paints the Disconnected screen over the list. The rows stay in memory for the replay. That draw is not one of the `Screen` values.

| Screen | How you get there |
|---|---|
| Home list | App start, Back from a session, or about 6 seconds after a message opened a session. |
| Session detail | OK on a row. Tabs: Feed, Stats, Subs, Queue, Files, Diff, Info. |
| Question | A message with options, or with `state=ask`. OK answers, Back dismisses. |
| Launch | OK on the Launch row at the bottom of the home list, or Right on the home list. Lists the launch templates from the computer. |
| Settings | OK on the Settings row at the bottom of the home list, or Left on the home list. |
| Disconnect confirm | OK on **Disconnect**, the last row of Settings > General. Shows "Disconnect?" and "Link stays off. Reconnect: flipper-bridge connect", with Cancel and OK. OK sends `op=pause` to the computer and closes the app; with no link nothing is sent and the app stays open. |
| Disconnected | The computer link drops. |

A long Back closes the app from any screen. A short Back on the home list closes it too. A question also takes the screen from Settings and Launch.

The screen is 128×64. Session detail has no header: a tab bar is the only chrome, with the state badge at the right. Content starts 2 px from the left. A scrollbar uses the rightmost column when the text does not fit.

[The screen](../usage/the-screen.md) describes every tab and button.

## One message on the radio

```mermaid
sequenceDiagram
  participant Dev as BridgeDevice.push
  participant RPC as rpc.Flipper
  participant GATT as BLE serial
  participant App as agent_bridge.c
  participant Msg as bridge_msg.c

  Dev->>RPC: app_start agent_bridge.fap RPC
  RPC->>GATT: App.StartRequest
  App-->>RPC: APP_STARTED
  Dev->>RPC: app_data_exchange
  RPC->>GATT: write, chunks of at most MTU-3, cap 200
  GATT->>App: DataExchange bytes
  App->>Msg: parse key=value
  App-->>GATT: confirm OK
  Note over App,GATT: A button answer is an unsolicited DataExchange the other way
```

`rpc.py` talks to the stock serial service. Host-to-Flipper and Flipper-to-host are two GATT characteristics. Each protobuf `Main` is length-prefixed. Writes are chunked. `BridgeDevice` holds one lock around `push`, so device work is one-at-a-time. An `ask` waits on a future and does not hold that lock, so other calls can use the radio.

The daemon starts the app with the stock application RPC:

| Step | Message |
|---|---|
| Start | `App.StartRequest` with name `/ext/apps/Tools/agent_bridge.fap` and args `"RPC"`. The firmware replaces `"RPC"` with `"RPC <hex>"`, the session's RPC context. The app registers its callback and sends `started`. |
| App is up | Unsolicited `App.AppStateResponse` `APP_STARTED`. The daemon waits up to 3 seconds. |
| Computer to app | `App.DataExchangeRequest` with the text bytes. The app copies them under its mutex, parses, then confirms. The host sees `CommandStatus OK`. |
| App to computer | Unsolicited `App.DataExchangeRequest`: a question answer, a queued message, a Files / Diff request, a Launch request, an NFC tag, or an IR remote key. See [Wire messages](../reference/wire-messages.md). |
| App closed | `App.AppStateResponse` `APP_CLOSED` if the app exits while the RPC session is alive. An open question fails with "app closed on the Flipper". |
| Link gone | Firmware `SessionClose`. The app clears its RPC callback immediately, drops any open question, **keeps the rows**, and shows Disconnected. |
| Disconnect | The app sends `op=pause` and closes. The daemon pauses: it closes the link and starts nothing until `flipper-bridge connect`. |

Statuses the daemon acts on:

| Status | Meaning |
|---|---|
| `ERROR_APP_SYSTEM_LOCKED` (17), `ERROR_BUSY` (4) | Another app is open, or a previous copy is still closing. The daemon tries `App.Start` up to 10 times, about once a second. After 4 tries it closes the open app with a long Back. |
| `ERROR_INVALID_PARAMETERS` (15) on start | The `.fap` is not on the SD card. |
| `ERROR_APP_NOT_RUNNING` (21) on data exchange | The open app has no RPC callback for this session. The daemon marks the app down and starts it once. |

On the wire, each protobuf `Main` is varint-length-prefixed. Writes are chunked to the negotiated MTU minus 3, capped at 200 bytes. Multi-part responses reassemble on `has_next`. Requests match on `command_id`. A corrupt frame drops the receive buffer and fails pending requests.

`flipper-bridge press` and `flipper-bridge screen` use the stock GUI RPC (`Gui.SendInputEvent`, `Gui.StartScreenStream`), the same remote the mobile app uses. They are direct commands, not part of the session protocol.

## Files on the SD card

| Path | Contents |
|---|---|
| `/ext/apps/Tools/agent_bridge.fap` | The app. |
| `/ext/apps_data/agent_bridge/settings.txt` | The four masters, list order, link lost, open alerts, alert banner, Night mode, Silence, per-event levels, question reminder, and the NFC and IR reader switches (both off by default). 27 keys. |
| `/ext/apps_data/agent_bridge/messages.txt` | Queue tab lines. Written with defaults when missing. |
| `/ext/apps_data/agent_bridge/log.txt` | The app's own log. Rotates to `log.1.txt` at 16 KB. |

Settings are written to `settings.tmp` and renamed over `settings.txt`, so a cut-off write does not leave half a file. The app reads settings and messages once at start. `flipper-bridge settings set` and `flipper-bridge messages set` write the file through the daemon and stop the app; the next message starts it again so it reads the new file.

## Notifications

Every signal goes through one function, `fire_notification` in `agent_bridge.c`. The event table lives in `bridge_settings.c`. A level can only remove an effect (LED, vibration, sound, backlight), never add one the event does not have. Four master toggles (Sound, Vibration, LED, Wake screen) apply on top. Silence removes sound and vibration. Night mode removes sound, from the setting or from `night=1` sent by the computer. The Flipper's own notification settings apply after that.

Replays and stats refreshes are quiet and never signal. Tool calls signal at most once a second.

The full event table is in [Alerts](../reference/alerts.md).
