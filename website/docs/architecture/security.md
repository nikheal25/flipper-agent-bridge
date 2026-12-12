---
title: Security model
sidebar_label: Security
description: What the bridge exposes on the computer, over Bluetooth, and on the Flipper.
---

# Security model

The bridge is built for one person on one machine: a local process can put a row on the screen, and only the Flipper can answer.

```mermaid
flowchart TB
  proc["Local process or your user"] --> http["MCP, 127.0.0.1, no auth"]
  proc --> sock["bridge.sock, 0600"]
  http --> screen["Flipper screen"]
  sock --> screen
  keys["Flipper buttons, mapped remote key, badge tap"] --> answer["The only answer path"]
  answer --> asker["The client that asked"]
```

## Local MCP endpoint

The daemon serves `http://127.0.0.1:8420/mcp` with no authentication. Any process on this computer can use it.

| A local process can | A local process cannot |
|---|---|
| Push rows, buzz the Flipper, take a screenshot, ask a question | Answer a question: presses are refused while one is open |
| Open another Flipper app and press its buttons, which can make the Flipper transmit | Approve a permission on your behalf |
| List, read and write SD card files under `/ext`, except the protected paths | Reach the Flipper's internal storage and its pairing keys |
| Send an infrared signal named in `ir.json`, start a launch template by name, wait for an NFC tap | |

Writes are refused under `/ext/apps`, `/ext/apps_data/agent_bridge` and `/ext/update`. A web page cannot use the endpoint: the daemon accepts only the `Host` values `127.0.0.1:8420` and `localhost:8420` (your port when `FZ_MCP_PORT` changes it) and refuses any browser `Origin` other than itself.

## Unix socket

`bridge.sock` is `0600` in a `0700` folder, so only your user connects. The socket accepts ops MCP lacks, such as installing the app and changing its settings. Hooks run `-P` so a project's own `bridge` folder cannot shadow the package.

## Launch, infrared, NFC

| Feature | Limit |
|---|---|
| Launch | A caller sends only a template name. Prompt, folder and command come from `launch.json`. `"enabled": false` stops every start. `max_running` (default 4, at most 16) and each template's limit cap runs. Keep templates harmless to repeat. |
| Infrared | The daemon transmits only signals `ir.json` maps or lists in `allow`. The receiver is off until IR remote is on. A key never answers a badge question. A TV remote is not authenticated. |
| NFC | The reader is off until NFC is on. A UID can be cloned, so a tag is a convenience, not a lock. A permission question that matches a `badge_rules` entry needs a badge tap, never a button. Rules match the whole command. An agent that can edit `tags.json` can change the rules. |
| UIDs | Not written to the log. A tag appears by name or a short hash. `flipper-bridge nfc learn` is the one command that prints a UID. |

## Data that reaches the Flipper and disk

With the Claude Code hooks installed, these cross the socket and Bluetooth: the first 120 characters of each prompt, the command, path or pattern of each tool call, the agent's last reply (600 characters) and each permission request. The Cursor hooks and the pi extension send the same kind of text. A secret typed into the agent can appear on the screen. A `matcher` on `PreToolUse` limits the tools forwarded. Removing the `UserPromptSubmit` entry stops prompt excerpts.

| On disk | Content |
|---|---|
| `sessions.json` | Rows: title, body, state, folder, stats. Removed after `session_ttl_s`. |
| `daemon.log` | Question titles, canned messages sent from the Flipper, failed requests, launch, infrared and NFC events |
| `runs/` | Output of each headless launch run, owner-only |
| `launch.json`, `ir.json`, `tags.json` | Owner-only when `flipper-bridge` writes them |

Nothing leaves the machine except over Bluetooth. A launch template starts an agent that goes online as it always does.

## Bluetooth

The daemon uses the Flipper's stock RPC over its stock BLE serial profile, with the pairing the firmware and the operating system negotiate. The bridge adds no encryption. Anyone who can pair with the Flipper can run the same RPC. Turn Bluetooth off on the Flipper when idle, or run `flipper-bridge disconnect`. The saved address in `config.json` identifies the device. Do not share it.

The app bounds every copy of host bytes and confirms every data exchange. The parser is fuzzed under ASan and UBSan in `fap/tests/`.

## Out of scope

| Item |
|---|
| An attacker who already runs code as your user |
| The Flipper firmware, its Bluetooth stack, the stock RPC protocol |
| Bleak, the MCP Python SDK, protobuf, the operating system's Bluetooth stack |
| Someone holding the Flipper |
| A shared or multi-user machine |

## Reporting

Use GitHub Security Advisories on the repository (Security tab, Report a vulnerability). If that is unavailable, open an issue titled `[security]` without the exploit details. Include the project version, the operating system, the Flipper firmware version and the steps to reproduce.
