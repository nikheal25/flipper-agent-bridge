---
title: Security model
sidebar_label: Security
description: What the bridge exposes on the computer, over Bluetooth, and on the Flipper.
---

# Security model

The bridge is built for one person on one machine.

```mermaid
flowchart TB
  subgraph mac [This computer]
    other["Any local process"]
    owner["Your user"]
    http["MCP on 127.0.0.1, no auth"]
    sock["bridge.sock mode 0600"]
  end
  screen["Flipper screen"]
  buttons["Flipper buttons, mapped remote keys, badge"]

  other --> http
  owner --> http
  owner --> sock
  http --> screen
  sock --> screen
  buttons --> answer["The only answer path"]
```

A local process can put a row or a question on the screen. The answer is a button on the Flipper, and it goes back to the client that asked.

## Loopback MCP, no authentication

The daemon serves MCP at `http://127.0.0.1:8420/mcp`. The environment variable `FZ_MCP_PORT` changes the port. The daemon binds to loopback, so a host off this computer cannot open it. Any process on this computer can. That process can:

- read the session list, push rows, buzz the Flipper, take a screenshot, and put a question on the screen
- open another Flipper app and press the Flipper's buttons in it, which can make the Flipper transmit
- list, read and write files on the Flipper's SD card, with the limits below
- send an infrared signal that `ir.json` names, start a launch template by name, and wait for an NFC tap

It cannot answer a question. A button press from the computer is refused while a question is open. Only the Flipper's buttons, a remote key you mapped, or a badge tap answers a question. The answer goes back to the client that asked. A hostile local process can nag or spoof the display. It cannot approve a permission on your behalf.

A web page in your browser cannot use the endpoint. The daemon accepts a request only when its `Host` header is `127.0.0.1:8420` or `localhost:8420` (with your port, when `FZ_MCP_PORT` changes it). It refuses any browser `Origin` other than itself. That stops DNS rebinding and cross-site requests.

The SD card is partly closed. Reads and listings work only under `/ext`. The Flipper's internal storage, which holds the Bluetooth pairing keys, is out of reach. Writes are refused under `/ext/apps`, `/ext/apps_data/agent_bridge` and `/ext/update`, so a client cannot replace the app, its settings or a firmware update.

## The Unix socket is mode 0600

`~/.config/flipper-agent-bridge/bridge.sock` is readable and writable by your user only. The folder that holds it is mode `0700`. The daemon sets that mode at every start, and sets `config.json`, `sessions.json` and `daemon.log` to `0600`. The environment variable `FZ_HOME` moves the folder. The CLI, the hooks, the pi extension and the stdio MCP proxy use it. The hooks run `<python> -P -m bridge.cli hook`: `-P` keeps the agent's working directory off the import path, so a project with its own `bridge` folder cannot shadow the package and run code in its place. The same capabilities and the same limit apply: push to the device, yes; answer for you, no. The socket also accepts operations that MCP does not have, for example installing the app on the Flipper and changing its settings.

## Launch: names only

A caller of `flipper_launch_run`, `flipper-bridge launch run`, the Flipper's Launch screen, a mapped NFC tag or a mapped remote key sends only a template name. The prompt, folder, and command come from `launch.json`, which only your user can edit. A caller cannot start anything that file does not define. `"enabled": false` at the top of the file stops every start. Runs are capped by `max_running` (default 4, at most 16) and by each template's own limit. Templates add no flag that skips permission prompts unless you put one in `args`. Any local process on the loopback port can start a template you defined, so keep the templates harmless to repeat.

## Infrared: only what `ir.json` names

The daemon transmits only signals that `ir.json` maps to an event or lists in `allow`. With no file, it sends none. An IR remote key can answer or dismiss a question, or start a launch template, only if `ir.json` maps that key, and the receiver is off until you turn on IR remote in Settings. A key never answers a badge question. A TV remote is not authenticated: anyone in line of sight with the same remote can press the same key. Leave the IR remote off for questions that matter.

## NFC: a tag is a UID, not a secret

The NFC reader is off until you turn it on in Settings. The app reads a tag's UID and sends it to the daemon, which looks it up in `tags.json`. A UID can be cloned, so a tag that starts a launch template is a convenience, not a lock. When `permission_wait_s` is above 0, a permission question that matches a `badge_rules` entry cannot be approved by a button. Only a tap of a tag registered as `badge` approves it. Any other tag leaves the question open. A rule is matched against the whole command, not only the part the screen shows. The rules are a file on the computer (`tags.json`): an agent that you let edit files or run `flipper-bridge nfc rules remove` can change them. UIDs are kept out of the log: a tag appears by name or a short hash. `flipper-bridge nfc learn` is the one command that prints a UID.

## Text from the agent reaches the Flipper

With the Claude Code hooks installed, these travel over the socket and over Bluetooth:

- the first 120 characters of each prompt
- the command, file path, or pattern of each tool call
- the agent's last reply, cut to 600 characters
- the name and input of each permission request

The Cursor hooks and the pi extension send the same kind of text.

If you type a secret into the agent, it can appear on a 128×64 screen in the room. Skip the hooks on a machine where that is a problem. A `matcher` on `PreToolUse` limits which tools are forwarded. Removing the `UserPromptSubmit` entry stops prompt excerpts.

## What is written to disk

The config folder is `~/.config/flipper-agent-bridge/` (`FZ_HOME` moves it).

- `sessions.json` holds the rows: title, body, state, folder and stats. A restarted daemon reads it, so prompt text, tool arguments and the answer outlive the daemon. A row is removed after `session_ttl_s` (6 hours by default) without an update.
- `daemon.log` holds the title of each question (for example `Allow Bash?`), each canned message you send from the Flipper, the start of a request that fails, and the launch, infrared and NFC events. Clear it when you are done if that is a problem.
- `runs/` holds the output of each headless launch run, in owner-only files.
- `launch.json`, `ir.json` and `tags.json` are owner-only when `flipper-bridge` writes them.
- `paused` is an empty marker file. While it exists the link stays off.

Nothing leaves the machine except over the Bluetooth link to the Flipper. A launch template starts an agent, and that agent goes online as it always does.

## Bluetooth

The daemon uses the Flipper's stock RPC over its stock Bluetooth serial profile, with whatever pairing the firmware and the operating system negotiate. The project adds no encryption of its own. Anyone who can pair with the Flipper can run the same RPC. That is a property of the Flipper. Turn the Flipper's Bluetooth off when you are not using the bridge, or run `flipper-bridge disconnect` to close the link at once and keep it off until `flipper-bridge connect`.

The saved address in `config.json` is not a cryptographic secret. It identifies the device. Do not commit it or share it.

## The app treats host bytes as hostile

The parser bounds every copy, confirms every data exchange, and is fuzzed under ASan and UBSan in `fap/tests/`. A malformed message should be a dropped frame, not a frozen Flipper. A payload that crashes the app is a bug worth reporting.

## Out of scope

- An attacker who already runs code as your user. They can do more than push a message to a Flipper.
- The Flipper firmware, its Bluetooth stack, or the stock RPC protocol. Report those to Flipper Devices.
- Bleak, the MCP Python SDK, protobuf, or the operating system's Bluetooth stack.
- Someone holding the Flipper and pressing its buttons.
- A shared or multi-user machine. The daemon is not designed for that.

## Reporting

Use GitHub Security Advisories on the repository (Security tab, "Report a vulnerability"). If that is unavailable, open an issue titled `[security]` and leave the exploit details out. Include the version, the operating system and its version, the Flipper firmware version, and how to reproduce it.

Supported versions: 1.0.x. Older versions and the design history are unsupported. Fixes ship as a patch release.
