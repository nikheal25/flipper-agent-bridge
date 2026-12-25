---
title: The Flipper app
sidebar_label: The Flipper app
description: The C app on the SD card, how it uses RPC, and where it stores files.
---

# The Flipper app

The app is a normal Flipper application, id `agent_bridge`, category Tools, at `/ext/apps/Tools/agent_bridge.fap`. The daemon starts it over Bluetooth. You can also open it from the Flipper menu. [ufbt](https://github.com/flipperdevices/flipperzero-ufbt) builds the app. The Python package includes a built `.fap`, so `flipper-bridge setup` does not need an SDK.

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

The app has one file that calls the firmware and five files that do not.

| File | Firmware calls | Job |
|---|---|---|
| `bridge_msg.c` | none | Parses `key=value` text. Holds the session table, tab fields and question, and wraps text. |
| `bridge_log.c` | none | Formats log lines. Holds the ring buffer and the rotation rule. |
| `bridge_settings.c` | none | Handles the settings file, the 11 events, levels, colors and sounds |
| `bridge_canned.c` | none | Holds the saved messages: at most 8, each at most 60 characters |
| `bridge_hw.c` | none | Filters repeated NFC and IR input |
| `agent_bridge.c` | yes | Handles the screens, buttons, notifications, SD card files and the RPC callback |

The filter in `bridge_hw.c` has these rules:

- It reports a tag UID again only after the tag is away for 2 s.
- It counts a held key one time each 1.5 s.
- It ignores infrared input for 300 ms after the app transmits.

The script `fap/tests/run.sh` tests the five files that have no firmware calls. The tests run on the computer, with ASan and UBSan.

## Screens

The table shows how to open each screen.

| Screen | How you get there |
|---|---|
| Home screen | App start, Back from a session, about 6 s after a message opened a session |
| Session detail | OK on a row. Tabs: Feed, Stats, Subs, Queue, Files, Diff, Info. |
| Question | Opens for a message with options or `state=ask` |
| Confirm a saved message | OK on a message in the Queue tab. OK sends it, and Back cancels. A result screen follows for up to 4 s. |
| Launch | Right on the home screen, or OK on its row |
| Settings | Left on the home screen, or OK on its row |
| Disconnect confirm | Settings > General > Disconnect. OK sends `op=pause` and closes the app. With no link, the app sends nothing and stays open. |
| Disconnected | Appears when the link to the computer drops. The app closes after the time in the Link lost setting (30 s by default). |

On the question screen:

- OK answers, and Back dismisses the question.
- For a badge question, OK does nothing.
- A question also opens over Settings and Launch.

:::tip
A **long Back** closes the app from any screen. On the home screen, a short Back also closes it.
:::

[View sessions on the Flipper](../usage/the-screen.md) describes every tab.

## RPC

`rpc.py` uses the stock BLE serial service and the stock application RPC. A varint length comes before each protobuf `Main`. The daemon splits writes into chunks of MTU minus 3 bytes, at most 200 bytes. `BridgeDevice` holds one lock during `push`. A question does not hold the lock while it waits for the answer.

| Step | Message |
|---|---|
| Start | `App.StartRequest` with `/ext/apps/Tools/agent_bridge.fap` and args `RPC`. The daemon waits up to 3 s for `APP_STARTED`. |
| Computer to app | `App.DataExchangeRequest` with the text. The app locks its mutex, copies the text, parses it and confirms. |
| App to computer | The app sends `App.DataExchangeRequest` without a request from the computer. This message carries an answer, a saved message, a Files or Diff request, a Launch request, a Disconnect request, an NFC tag or an infrared key. See [Wire messages](../reference/wire-messages.md). |
| App closed | `APP_CLOSED`. An open question fails with "app closed on the Flipper". |
| Link gone | `SessionClose`. The app closes any open question and shows Disconnected. When the app starts again, the daemon sends the rows again. |

| Status | Daemon action |
|---|---|
| `ERROR_APP_SYSTEM_LOCKED`, `ERROR_BUSY` | Tries `App.Start` up to 10 times, about one time each second. If the fifth try also fails, it closes the open app with a long Back. |
| `ERROR_INVALID_PARAMETERS` on start | The `.fap` is not on the SD card. |
| `ERROR_APP_NOT_RUNNING` on data exchange | Marks the app as stopped, starts it again and sends the message one more time. |

`flipper-bridge press` and `screen` use the stock GUI RPC (`Gui.SendInputEvent`, `Gui.StartScreenStream`).

## Files on the SD card

The app and its data are in these files.

| Path | Contents |
|---|---|
| `/ext/apps/Tools/agent_bridge.fap` | The app |
| `/ext/apps_data/agent_bridge/settings.txt` | 27 keys: master switches, list order, link lost, open alerts, banner, night, silence, event levels, reminder, NFC and IR switches. See [Settings](../usage/settings.md#set-flipper-settings-from-the-terminal). |
| `/ext/apps_data/agent_bridge/messages.txt` | The saved messages, one on each line. If the file is missing or empty, the app writes the default messages. |
| `/ext/apps_data/agent_bridge/log.txt` | The app log. At 16 KB, the app renames it to `log.1.txt` and starts a new file. See [Device log](../reference/device-log.md). |

The app writes settings to `settings.tmp` and then renames that file. The app reads settings and messages one time, when it starts.

:::warning
`flipper-bridge settings set` and `messages set` write through the daemon and **stop the app**. The next message restarts it.
:::

## Notifications

The function `fire_notification` sends every signal. The event table is in `bridge_settings.c`. Each event has a fixed set of effects, and its alert level can only remove some of them. After the level, the app applies the four master switches, Silence and Night mode. The notification settings of the Flipper apply last. Replays and stats updates give no signal. For the full table, see [Alerts](../reference/alerts.md).
