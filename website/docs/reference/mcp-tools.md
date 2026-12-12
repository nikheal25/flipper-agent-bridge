---
title: MCP tools
sidebar_label: MCP tools
description: Tools served at http://127.0.0.1:8420/mcp and over stdio.
---

# MCP tools

Served by the daemon at `http://127.0.0.1:8420/mcp`, or over stdio by `python -m bridge.mcp_server`, which proxies to the daemon. Both serve the same 20 tools. The environment variable `FZ_MCP_PORT` changes the port. Setup: [MCP](../usage/mcp.md).

The HTTP endpoint is stateless, JSON responses, loopback only, no authentication.

| Tool | Arguments | Returns |
|---|---|---|
| `flipper_status` | none | The result of [the `status` op](daemon-socket.md#operations): `{connected, flipper, address, app_running, open_questions, sessions}`, the link fields (`link`, `down_for_s`, `attempts`, `last_error`, `hint`, ...), and, over stdio only, `mcp_url`, `pid`, `settings`, and `inputs`. `link` is `up`, `idle`, `down` or `paused`; `paused` means the owner turned the link off and only `flipper-bridge connect` turns it on |
| `flipper_ping` | none | `{ms}` |
| `flipper_notify` | `title`, `body=""`, `state="running"`, `agent="agent"`, `project=""`, `meta=""` (32 ASCII characters, sticky), optional `ctx_pct` (0–100), `model=""` (12 characters). `state` is `idle`, `running`, `done`, or `failed`. | `{shown: true, sid}`, or `{shown: false, sid, deferred: true}` while this session has a question open (the message is held and shown when the question ends without a button) |
| `flipper_ask` | `title`, `options` (1 to 4 strings; the daemon keeps the first 4 and cuts each to 24 characters; none gives one `OK`), `body=""`, `agent="agent"`, `project=""`, `timeout_s=120` | `{id, index, label, elapsed_ms, timed_out}`. While an agent drives another app on the Flipper: `{id, index: -1, label: null, timed_out: true, busy: true}` at once. While the link is off: the same with `paused: true`. `timed_out` with `paused` or `busy` means the question was not shown: ask in the conversation instead |
| `flipper_end_session` | `agent="agent"`, `project=""` | `{removed: sid}` |
| `flipper_alert` | none | `{alerted: true}` |
| `flipper_screenshot` | `wait_s=0` (0 to 30: wait first, so an open app can listen without a key press) | PNG image, 4× scale |
| `flipper_open_app` | `name` (`Sub-GHz`, `NFC`, `125 kHz RFID`, `Infrared`, `iButton`, `GPIO`, `Bad USB`, or a `.fap` path), `args=""` (a file on the SD card to load), `minutes=5` (1 to 30) | PNG of the app's screen. The agent list leaves the screen until `flipper_close_app` or `minutes` pass. Refused while a question is open on the Flipper. |
| `flipper_press` | `key` (`up`, `down`, `left`, `right`, `ok`, `back`), `long=false`, `count=1` (1 to 20), `wait_s=0.6` (0 to 30) | PNG of the screen after the press. Refused while a question is open on the Flipper. |
| `flipper_close_app` | none | `{closed: true}`. Refused while a question is open on the Flipper. |
| `flipper_ls` | `path="/ext"` | List of `{name, size, dir}`. Only paths under `/ext`. |
| `flipper_read_file` | `path`, `max_kb=64` (1 to 512) | Text, or base64 with a `base64:` prefix for binary content |
| `flipper_write_file` | `path`, `text` | `{written, bytes, md5}`. The folder must exist. Paths must be under `/ext`. Writes under `/ext/apps`, `/ext/apps_data/agent_bridge` and `/ext/update` are refused, so a client cannot replace the app, its settings or a firmware update. |
| `flipper_device_log` | `max_kb=8` (1 to 32) | Text: the end of the app log on the SD card |
| `flipper_launch_list` | none | `{enabled, templates, problems}`: the owner's launch templates, each `{name, description, cwd, agent, mode, schedule, enabled, next_run, next, running}`. `description` is the owner's short line about the template, `""` when there is none. The prompt is not returned. |
| `flipper_launch_run` | `name` | `{name, ok, note}`, plus `pid` and `log` when it started. Starts a new agent session from that template. |
| `flipper_ir_send` | `signal` | `{ok, signal, note}`: sends one infrared signal, an event mapped in `ir.json` or a `Remote:Button` it names. A signal the owner did not map is refused. While the link is off: `ok: false` with the note `the link is off: run flipper-bridge connect`. |
| `flipper_ir_remotes` | none | `{remotes, problems, more}`: the infrared remotes saved on the Flipper and their buttons. Sends nothing. |
| `flipper_nfc_wait_tap` | `timeout_s` (1 to 120, default 30) | `{tag, action, kind, timed_out}`: `tag` is the name of a known tag or `unknown`. Never a UID. While the link is off it returns at once `{tag: null, timed_out: true, paused: true, note: "the link is off: ..."}`. |
| `flipper_tags` | none | `{tags: [{name, action}], badge_rules, problems}`. No UIDs. |

A tool that fails returns an MCP tool error whose text is the reason, for example `a question is open on the Flipper: only the person holding it can answer`. While the link is off (`flipper-bridge disconnect`), the tools that need the Flipper fail with `the link is off: run flipper-bridge connect`. `flipper_status` shows `link: "paused"`, `flipper_notify` returns `shown: false` with `paused: true`, and `flipper_ask` returns `index -1`, `timed_out` true and `paused: true` at once.

`flipper_ask` blocks until OK (`index` 0–3, `label` the option text), Back (`index` -1, `label` null), or `timeout_s` (`index` -1, `timed_out` true).

The launch tools take a template's name only. The prompt, folder and command come from `launch.json` on the computer: [Launch and schedule](../usage/launch-and-schedule.md).

The infrared and NFC tools: [Infrared](../usage/infrared.md), [NFC](../usage/nfc.md). `flipper_ir_send` sends only a signal the owner named in `ir.json`.

Limits: agent 12 characters, project 24, title 60, body 600, each option 24.

`meta`, `ctx_pct`, and `model` are sticky per session. A call that omits them leaves the previous value. MCP `flipper_notify` is never quiet: it opens the screen and signals.

Pass `agent` and `project` on every call so the row stays yours. The tools send no `sid`. The daemon picks the newest row with that pair, or creates `agent:project`.
