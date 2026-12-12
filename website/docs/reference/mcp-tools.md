---
title: MCP tools
sidebar_label: MCP tools
description: Tools served at http://127.0.0.1:8420/mcp and over stdio.
---

# MCP tools

The daemon serves 20 tools at `http://127.0.0.1:8420/mcp`. `python -m bridge.mcp_server` serves the same tools over stdio. Setup: [MCP](../usage/mcp.md).

| Property | Value |
|---|---|
| Transport | Streamable HTTP, stateless, JSON responses |
| Bind | `127.0.0.1`, no authentication |
| Port | `8420`, changed by `FZ_MCP_PORT` |
| Stdio | Proxies every call to the daemon socket |

## Session tools

| Tool | Arguments | Returns |
|---|---|---|
| `flipper_status` | none | `{connected, flipper, address, app_running, open_questions, sessions}` plus the link fields `link`, `down_for_s`, `attempts`, `last_error`, `hint`. Over stdio it adds `mcp_url`, `pid`, `settings`, `inputs`. |
| `flipper_ping` | none | `{ms}` |
| `flipper_notify` | `title`, `body=""`, `state="running"`, `agent="agent"`, `project=""`, `meta=""`, `ctx_pct` (0-100, optional), `model=""` | `{shown: true, sid}`, or `{shown: false, sid, deferred: true}` while this session has a question open. While the link is off: `{shown: false, sid, paused: true}`. |
| `flipper_ask` | `title`, `options` (1-4), `body=""`, `agent="agent"`, `project=""`, `timeout_s=120` | `{id, index, label, elapsed_ms, timed_out}`. Not shown: `index: -1`, `timed_out: true` and `busy: true` (another app is open) or `paused: true` (link off). |
| `flipper_end_session` | `agent="agent"`, `project=""` | `{removed: sid}` |
| `flipper_alert` | none | `{alerted: true}` |

`link` is `up`, `idle`, `down` or `paused`. `state` is `idle`, `running`, `done` or `failed`. `flipper_ask` returns `index` 0-3 for a button, and `-1` for Back or a timeout.

## Drive tools

| Tool | Arguments | Returns |
|---|---|---|
| `flipper_screenshot` | `wait_s=0` (0-30) | PNG, 4x scale |
| `flipper_open_app` | `name`, `args=""`, `minutes=5` (1-30) | PNG of the app. `name` is `Sub-GHz`, `NFC`, `125 kHz RFID`, `Infrared`, `iButton`, `GPIO`, `Bad USB` or a `.fap` path. `args` is a file on the SD card. |
| `flipper_press` | `key`, `long=false`, `count=1` (1-20), `wait_s=0.6` (0-30) | PNG after the press. `key` is `up`, `down`, `left`, `right`, `ok` or `back`. |
| `flipper_close_app` | none | `{closed: true}` |

`flipper_open_app`, `flipper_press` and `flipper_close_app` fail while a question is open: `a question is open on the Flipper: only the person holding it can answer`.

## File tools

| Tool | Arguments | Returns |
|---|---|---|
| `flipper_ls` | `path="/ext"` | List of `{name, size, dir}` |
| `flipper_read_file` | `path`, `max_kb=64` (1-512) | Text, or `base64:` plus base64 for binary |
| `flipper_write_file` | `path`, `text` | `{written, bytes, md5}` |
| `flipper_device_log` | `max_kb=8` (1-32) | Text: the end of the app log |

Paths must be under `/ext`. `flipper_write_file` needs an existing folder and refuses `/ext/apps`, `/ext/apps_data/agent_bridge` and `/ext/update`.

## Launch, infrared and NFC tools

| Tool | Arguments | Returns |
|---|---|---|
| `flipper_launch_list` | none | `{enabled, templates, problems}`. Each template: `{name, description, cwd, agent, mode, schedule, enabled, next_run, next, running}`. No prompt. |
| `flipper_launch_run` | `name` | `{name, ok, note}`, plus `pid` and `log` when it started |
| `flipper_ir_send` | `signal` | `{ok, signal, note}`. `signal` is an event or `Remote:Button` named in `ir.json`. |
| `flipper_ir_remotes` | none | `{remotes, problems, more}`. Sends nothing. |
| `flipper_nfc_wait_tap` | `timeout_s=30` (1-120) | `{tag, action, kind, timed_out}`. `tag` is a known name or `unknown`, never a UID. Link off: `{tag: null, timed_out: true, paused: true, note}`. |
| `flipper_tags` | none | `{tags: [{name, action}], badge_rules, problems}`. No UIDs. |

Details: [Launch and schedule](../usage/launch-and-schedule.md), [Infrared](../usage/infrared.md), [NFC](../usage/nfc.md).

## Limits and behaviour

| Item | Value |
|---|---|
| `agent` | 12 characters |
| `project` | 24 characters |
| `title` | 60 characters |
| `body` | 600 characters |
| `meta` | 32 ASCII characters |
| `model` | 12 characters |
| Option label | 24 characters |
| `meta`, `ctx_pct`, `model` | Sticky per session: an omitted value keeps the previous one |
| Row choice | No `sid` is sent. The daemon picks the newest row with the same `agent` and `project`, or creates `agent:project`. |
| `flipper_notify` | Never quiet: it opens the screen and signals |
| Link off | Tools that need the Flipper fail with ``the link is off: run `flipper-bridge connect` `` |
| Failure | An MCP tool error whose text is the reason |
