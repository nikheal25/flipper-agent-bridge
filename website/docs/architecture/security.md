---
title: Security model
sidebar_label: Security
description: What other programs and devices can do through the bridge, on the computer, over Bluetooth, and on the Flipper.
---

# Security model

The bridge is for one person on one computer. A local process can put a row on the screen, but it cannot answer a question on the Flipper.

```mermaid
flowchart TB
  proc["Local process or your user"] --> http["MCP, 127.0.0.1, no auth"]
  proc --> sock["bridge.sock, 0600"]
  http --> screen["Flipper screen"]
  sock --> screen
  keys["Flipper buttons, mapped remote key, badge tap"] --> answer["Answer on the Flipper"]
  answer --> asker["The agent or command that asked"]
  term["Claude Code terminal"] -->|"permission prompts only"| asker
```

You can answer a Claude Code permission prompt on the Flipper or in the terminal. See [Permissions](agent-hooks.md#permissions).

## Local MCP endpoint

AI agents use this endpoint to reach the Flipper.

:::warning No authentication
The daemon serves `http://127.0.0.1:8420/mcp` with **no authentication**. Any process on your computer can use it.
:::

| A local process can | A local process cannot |
|---|---|
| Add rows, buzz the Flipper, take a screenshot and ask a question | Answer a question. The daemon refuses button presses while a question is open. |
| Open another Flipper app and press its buttons. This can make the Flipper transmit. | Approve a permission question on the Flipper |
| List, read and write SD card files under `/ext`, except the protected paths | Reach the Flipper's internal storage and its pairing keys |
| Send an infrared signal named in `ir.json`, start a launch template by name, wait for an NFC tap | |

The daemon refuses writes under `/ext/apps`, `/ext/apps_data/agent_bridge` and `/ext/update`. A web page cannot use the endpoint. The daemon accepts only the `Host` values `127.0.0.1:8420` and `localhost:8420` (your port when `FZ_MCP_PORT` changes it) and refuses any browser `Origin` other than itself.

## Unix socket

`bridge.sock` has mode `0600` in a folder with mode `0700`, so only your user can connect. The socket accepts operations that MCP does not have. Examples are app installation and app settings. Hooks run with `-P`, so a `bridge` folder in your project cannot replace the package.

## Launch, infrared, NFC

Each of these features has its own limits.

| Feature | Limit |
|---|---|
| Launch | A caller sends only a template name. |
| Infrared | The daemon transmits only signals that `ir.json` maps or lists in `allow`. |
| NFC | The reader is off until you turn on NFC. |
| UIDs | The bridge does not write UIDs to the log. The log shows a tag name or a short hash. Only `flipper-bridge nfc learn` prints a UID. |

Launch has these other limits:

- The prompt, folder and command come from `launch.json`.
- `"enabled": false` stops all starts.
- `max_running` (default 4, at most 16) and the limit of each template (default 1, at most 8) restrict the number of runs.
- Write templates that are safe to run more than one time.

Infrared has these other limits:

- The receiver is off until you turn on IR remote.
- A remote key never answers a badge question.
- The bridge cannot verify which remote sent a signal.

NFC has these other limits:

- A person can copy a tag UID, so a tag does not give strong security.
- If a Claude Code permission question matches a `badge_rules` entry, only a badge tap can approve it on the Flipper. A button cannot approve it.
- You can still answer in the terminal.
- Rules match the full command.
- A `flipper_ask` over HTTP does not use the rules.
- An agent that can edit `tags.json` can change the rules.

## Data that reaches the Flipper and disk

The Claude Code hooks and the status line send this data through the socket and Bluetooth:

- the first 120 characters of each prompt
- one line for each tool call, for example the description, the command, the file name or the pattern
- the error text of a failed tool call
- the last reply of the agent (600 characters) and of each subagent (120 characters)
- each permission request
- the path of the project folder, the model, the token counts, the cost and the plan usage

The Cursor hooks and the pi extension send the same kind of text, but no permission requests. For each event, see [Agent hooks](agent-hooks.md).

When you open the Files or Diff tab, the daemon sends file names. When you select a file, it sends the first part of the file or its diff (at most 600 characters). It does not open files outside the project folder.

:::warning
If you type a secret into the agent, it can appear on the Flipper screen.
:::

To send data about fewer tools, add a `matcher` to the `PreToolUse` entry in `~/.claude/settings.json`. To stop the prompt excerpts, remove the `UserPromptSubmit` entry.

| On disk | Content |
|---|---|
| `sessions.json` | Rows: title, body, state, folder, stats. The daemon removes a row when the session ends, or after `session_ttl_s` without an update. |
| `daemon.log` | Question titles, saved messages that you send from the Flipper, failed requests, launch, infrared and NFC events |
| `runs/` | Output of each headless launch run. Only the owner can read these files. |
| `cursor-replies/` | The last answer of each Cursor conversation, until the turn ends. Only the owner can read these files. |
| `launch.json`, `ir.json`, `tags.json` | Templates with their prompts, remote keys, tag UIDs and badge rules. If `flipper-bridge` writes them, only the owner can read them. |

The bridge sends data off your computer only over Bluetooth. An agent that a launch template starts connects to the internet as usual.

## Bluetooth

The daemon uses the stock RPC of the Flipper over the stock BLE serial profile. The firmware and the operating system set up the pairing.

:::warning
The bridge **adds no encryption**. Anyone who can pair with the Flipper can run the same RPC. When you do not use the bridge, turn Bluetooth off on the Flipper or run `flipper-bridge disconnect`. The address in `config.json` identifies your Flipper. Do not share it.
:::

Each time the app copies data from the computer, it checks the size. It also confirms each data exchange. The tests in `fap/tests/` fuzz the parser with ASan and UBSan.

## Out of scope

The bridge does not protect against these risks.

| Not covered |
|---|
| An attacker who already runs code as your user |
| The Flipper firmware, its Bluetooth stack, the stock RPC protocol |
| Bleak, the MCP Python SDK, protobuf, the operating system's Bluetooth stack |
| A person who holds the Flipper |
| A shared or multi-user computer |

## Reporting

Report a vulnerability with GitHub Security Advisories. Open the Security tab of the repository and select Report a vulnerability. If that is not available, open an issue titled `[security]` without the exploit details. Include the project version, the operating system, the Flipper firmware version and the steps to reproduce.
