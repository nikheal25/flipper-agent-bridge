---
title: MCP tools
sidebar_label: MCP tools
description: The 20 MCP tools, their arguments and their results.
---

# MCP tools

The daemon serves 20 tools at `http://127.0.0.1:8420/mcp`. The command `python -m bridge.mcp_server` serves the same tools over stdio. For setup, see [MCP server](../usage/mcp.md).

| Property | Value |
|---|---|
| Transport | Streamable HTTP, stateless, JSON responses |
| Bind | `127.0.0.1`, no authentication |
| Port | `8420`, changed by `FZ_MCP_PORT` |
| Accepted hosts | `127.0.0.1` and `localhost`, with the port. The server refuses a request with another `Host` or `Origin` header. |
| Stdio | The stdio server sends every call to the daemon socket |

## Session tools

Your AI agent uses these tools to show its session, ask questions and check the link. An argument without a default is required. Arguments are strings unless the table gives another type.

| Tool | Arguments | Returns |
|---|---|---|
| `flipper_status` | none | The link state and the sessions |
| `flipper_ping` | none | `{ms}`. Connects first if the link is not up. |
| `flipper_notify` | `title`, `body=""`, `state="running"`, `agent="agent"`, `project=""`, `meta=""`, `ctx_pct` (integer 0-100, optional), `model=""` | `{shown: true, sid}` |
| `flipper_ask` | `title`, `options` (list of 1-4 strings), `body=""`, `agent="agent"`, `project=""`, `timeout_s=120` (integer, seconds) | `{id, index, label, elapsed_ms, timed_out}` |
| `flipper_end_session` | `agent="agent"`, `project=""` | `{removed: sid}` |
| `flipper_alert` | none | `{alerted: true}`. Plays the firmware's own alert. |

The `flipper_status` result is `{connected, flipper, address, app_running, open_questions, sessions}` plus the link fields `link`, `up_for_s`, `down_for_s`, `down_since`, `last_connected`, `attempts`, `next_try_in_s`, `last_error` and `hint`. Over stdio, it also has `mcp_url`, `pid`, `settings` and `inputs`.

The `flipper_notify` result is `{shown: false, sid, deferred: true}` while this session has a question open. While the link is off, it is `{shown: false, sid, paused: true}`.

`link` is `up`, `idle`, `down` or `paused`. `state` is `idle`, `running`, `done` or `failed`. `flipper_ask` has these results:

| Result | Fields |
|---|---|
| You pressed an option | `index` 0-3 and its `label` |
| You pressed Back | `index: -1`, `label: null`, `timed_out: false` |
| Time ran out | `index: -1`, `timed_out: true`, no `elapsed_ms` |
| You pressed a button on a [badge question](../usage/nfc.md#approve-commands-with-a-badge) | `index: -1`, `timed_out: true`, `badge_needed: true` |
| Another app is open | `index: -1`, `timed_out: true`, `busy: true` |
| The link is off | `index: -1`, `timed_out: true`, `paused: true` |

`flipper_ask` drops options after the fourth. An empty list becomes one `OK` option. If the link drops or the app closes while the question is open, the tool fails with an error. A question with exactly the options `Allow` and `Deny` can match a [badge rule](../usage/nfc.md#approve-commands-with-a-badge). Then only a badge tap approves it.

## Screen and app tools

Your AI agent uses these tools to read the screen and control Flipper apps.

| Tool | Arguments | Returns |
|---|---|---|
| `flipper_screenshot` | `wait_s=0` (number, 0-30 seconds) | PNG, 4x scale |
| `flipper_open_app` | `name`, `args=""`, `minutes=5` (integer, 1-30) | PNG of the app, taken after 1.5 seconds |
| `flipper_press` | `key`, `long=false` (boolean), `count=1` (integer, 1-20), `wait_s=0.6` (number, 0-30 seconds) | PNG after the press. `key` is `up`, `down`, `left`, `right`, `ok` or `back`. |
| `flipper_close_app` | none | `{closed: true}` |

For `flipper_open_app`, `name` is `Sub-GHz`, `NFC`, `125 kHz RFID`, `Infrared`, `iButton`, `GPIO`, `Bad USB` or a `.fap` path. `args` is a file on the SD card.

:::warning
While a question is open, `flipper_open_app`, `flipper_press` and `flipper_close_app` fail with this error: `a question is open on the Flipper: only the person holding it can answer`.
:::

`flipper_open_app` also fails if the Flipper has no app with that name. After `minutes` pass, the daemon no longer holds the Flipper for the agent. It closes the app and shows the home screen again when the next agent message needs the screen.

## File tools

Your AI agent uses these tools to read and write files on the SD card and to read the app log.

| Tool | Arguments | Returns |
|---|---|---|
| `flipper_ls` | `path="/ext"` | List of `{name, size, dir}` |
| `flipper_read_file` | `path`, `max_kb=64` (integer, 1-512) | Text, or `base64:` plus base64 for a binary file |
| `flipper_write_file` | `path`, `text` | `{written, bytes, md5}` |
| `flipper_device_log` | `max_kb=8` (integer, 1-32) | Text: the end of the app log (with `log.1.txt` if `log.txt` is short). If the log is empty, the text says so. |

:::warning Protected paths
Paths must be absolute and under `/ext`. `flipper_write_file` accepts only an ASCII path, and writes only to a folder that exists. It refuses to write in `/ext/apps`, `/ext/apps_data/agent_bridge` and `/ext/update`.
:::

## Launch, infrared and NFC tools

Your AI agent uses these tools to start agent templates, send infrared signals and read NFC tags.

| Tool | Arguments | Returns |
|---|---|---|
| `flipper_launch_list` | none | `{enabled, templates, problems}`. Each template: `{name, description, cwd, agent, mode, schedule, enabled, next_run, next, running}`. The result does not include the prompt. |
| `flipper_launch_run` | `name` | `{name, ok, note}`, plus `pid` and `log` when it started |
| `flipper_ir_send` | `signal` | `{ok, signal, note}`, plus `proto`, `addr` and `cmd` when sent. `signal` is an event name or a `Remote:Button` name from `ir.json`. |
| `flipper_ir_remotes` | none | `{remotes, problems, more}` for the first 24 remotes. Each remote: `{buttons: [{name, proto, addr, cmd}], unsupported: [{name, why}]}`. Sends nothing. |
| `flipper_nfc_wait_tap` | `timeout_s=30` (integer, 1-120) | `{tag, action, kind, timed_out}`. `tag` is a known name or `unknown`, never a UID. No tap: `{tag: null, timed_out: true}`. Link off: `{tag: null, timed_out: true, paused: true, note}`. |
| `flipper_tags` | none | `{tags: [{name, action}], badge_rules, problems}`. No UIDs. |

`flipper_ir_send` returns `ok: false` with the reason in `note` in these cases:

- `ir.json` does not contain the signal.
- The file or the button is missing, or the button is a raw signal.
- The last signal was less than one second ago.
- Another app is open on the Flipper, or the link is off.

`flipper_nfc_wait_tap` works only if the NFC setting on the Flipper is on and the home screen shows. This tap does not run the action of the tag.

For more information, see [Launch and schedule agents](../usage/launch-and-schedule.md), [Infrared status light and TV remote](../usage/infrared.md) and [NFC tags and badge](../usage/nfc.md).

## Limits and behavior

These limits and rules apply to the tools.

| Item | Value |
|---|---|
| `agent` | 12 characters |
| `project` | 24 characters |
| `title` | 60 bytes of UTF-8 |
| `body` | 600 bytes of UTF-8 |
| `meta` | 32 ASCII characters |
| `model` | 12 characters |
| Option label | 24 characters |
| `meta`, `ctx_pct`, `model` | If you omit one, the session keeps the previous value. |
| Row choice | The tools send no `sid`. The daemon uses the newest row with the same `agent` and `project`, or creates `agent:project`. |
| `flipper_notify` | The [settings on the Flipper](../usage/settings.md#on-the-flipper) decide if the message opens the session and gives a signal. |
| Unknown `state` | Becomes `running` |
| Link off | Tools that need the Flipper fail with ``the link is off: run `flipper-bridge connect` ``. The exceptions are in [The daemon](../usage/daemon.md#turn-the-link-off-and-on). |
| Failure | The tool returns an MCP error. The error text gives the reason. |

With the default settings, a `flipper_notify` message with the state `running` gives no signal, because the Update event is off. While another app is open, the daemon only saves the row, but the result is still `shown: true`.
