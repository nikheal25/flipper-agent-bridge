# Security

## Threat model in plain words

This project puts a small daemon on your computer and a small app on your Flipper Zero. It is built for one person on one machine. Here is what that means.

**The MCP endpoint has no authentication.** The daemon serves MCP over HTTP on `127.0.0.1:8420`. It binds to loopback only, so nothing outside your computer can reach it, but any process running on your computer can. Such a process can read the session list, push rows and messages to the Flipper, buzz it, take a screenshot of its screen, put its own question on it, open the Flipper's own apps and press their buttons, read and write files on the SD card, send a saved infrared signal, and start one of your launch templates by name.

**It cannot answer a question.** While a question is open on the Flipper, injected key presses (`flipper_press`, the socket's `press`) and opening or closing another app (`flipper_open_app`, `flipper_close_app`) are refused. Only the Flipper's own buttons answer, plus a registered NFC badge or a learned infrared remote key if you set those up. So a hostile local process can nag or spoof the display, but it cannot approve a permission request on your behalf. Socket ops that only the command line uses (`device_settings`, `device_file`, `install`) can restart the app, which closes an open question without answering it: the agent that asked falls back to its own prompt.

**A web page cannot reach the endpoint.** The daemon accepts a request only when its `Host` header is `127.0.0.1:8420` or `localhost:8420`, and refuses any browser `Origin` other than itself. That stops DNS rebinding and cross-site requests from a page open in your browser.

**The SD card is partly closed to MCP clients.** `flipper_write_file` refuses paths under `/ext/apps`, `/ext/apps_data/agent_bridge` and `/ext/update`, so a client cannot replace the app, its settings or a firmware update. Reads and listings are limited to `/ext`; the Flipper's internal storage, which holds the Bluetooth pairing keys, is out of reach.

**The Unix socket is mode 0600 in a 0700 folder.** `~/.config/flipper-agent-bridge/` is readable by your user only, and so are the files in it: `bridge.sock`, `config.json`, `sessions.json` and `daemon.log`. Every CLI command, hook and stdio MCP proxy goes through the socket. The same capabilities and the same limit as the HTTP endpoint apply: push to the device, yes; answer for you, no.

**Hooks forward text from your agent to the daemon and the device.** With the hooks installed, the start of each prompt you type, the command, file path or pattern of each tool call, the agent's last reply, and the name and input of each permission request travel over the socket and over Bluetooth LE to the Flipper. Some of it is written to `daemon.log` and `sessions.json` in the config folder, and to the app's own log on the SD card. If you type secrets into your agent, they will appear on a 128x64 screen in your room and in those files. Do not install the hooks on a machine where that is a problem, or clear the files when you are done.

**The Files and Diff tabs show your project on the Flipper.** They list the session's folder and its version-control changes, read-only, and show the start of a file you open. They do not leave the session's folder: a path or a link that points outside it is refused. A file inside the folder is shown whatever it holds, a `.env` file too.

**Launch templates run what you wrote in them.** `launch.json` is your own configuration: a template names a folder, an agent and a prompt, and the daemon starts that agent when you pick the template on the Flipper, on its schedule, from an NFC tag or through `flipper_launch_run`. Anything that arrives from the device, the socket, a tag or an MCP client can only choose a template by name. Read a template before you add it, and treat a template that runs an agent in a permissive mode as you would a cron job.

**Infrared and NFC are off until you map them.** A learned remote key can answer a question, and a tag can start a template or approve a question that a badge rule marks as risky. An NFC tag's ID can be copied by anyone who can read the tag, and an infrared signal can be recorded and replayed by anyone in the room. Use them as convenience, not as proof of who is there. The badge rules are a file on your computer (`tags.json`, `flipper-bridge nfc rules`): an agent you let edit files or run commands can change them, so a badge does not protect against an agent you have already approved for that.

**Bluetooth LE.** The daemon uses the Flipper's stock RPC over its stock Bluetooth serial profile with whatever pairing and bonding the Flipper firmware and your operating system negotiate. The project adds no encryption or authentication of its own on top of the link. Anyone able to pair with your Flipper could run the same RPC; that is a property of the Flipper, not of this project. Keep the Flipper's Bluetooth off when you are not using it. `flipper-bridge disconnect` turns the link off at once and keeps it off, also across a restart, until `flipper-bridge connect`.

**The device address is stored in plain text.** `~/.config/flipper-agent-bridge/config.json` holds your Flipper's Bluetooth address so later connects skip the scan. It is not a secret in the cryptographic sense, but it identifies your device; do not commit or share it.

**The Flipper app treats every byte from the host as hostile.** The parser bounds every copy, confirms every `DataExchange`, and is fuzzed under ASan and UBSan in `fap/tests/`. A malformed message from a local process should produce a dropped frame, not a frozen Flipper. If you find a payload that crashes the app, that is a bug worth reporting.

## Out of scope

- Attacks that already require code execution as your user on your computer. Such an attacker can do far worse than push a message to a Flipper.
- Use on a shared or multi-user machine. Loopback has no user boundary: another account on the same computer can reach port 8420. The daemon is not designed for it.
- Weaknesses in the Flipper Zero firmware, its Bluetooth stack, or the stock RPC protocol. Report those to [flipperdevices](https://github.com/flipperdevices/flipperzero-firmware).
- Weaknesses in Bleak, the `mcp` Python SDK, protobuf, or the operating system's Bluetooth stack. Report those upstream.
- Someone with physical access to the Flipper pressing its buttons.

## Reporting a vulnerability

There is no project email. Please use one of these:

1. **GitHub Security Advisories** (preferred): on the repository page, open the Security tab and choose "Report a vulnerability". This creates a private report that only the maintainers can see.
2. If advisories are not available to you, open an issue with the title prefixed `[security]` and leave out the exploit details; a maintainer will reply with a private channel.

Please include the version (`flipper-bridge --version`), your macOS version, your Flipper firmware version, and the steps to reproduce. You can expect an acknowledgement within a week. Fixes ship as a patch release with a `CHANGELOG.md` entry; credit goes to the reporter unless they ask otherwise.

## Supported versions

| Version | Supported |
|---|---|
| 1.0.x | Yes |

Only the latest minor release receives fixes.
