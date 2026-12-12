---
title: Daemon socket
sidebar_label: Daemon socket
description: JSON lines on bridge.sock, one op per request.
---

# Daemon socket

The daemon takes one JSON object per line on `~/.config/flipper-agent-bridge/bridge.sock` and answers one per line.

| Item | Value |
|---|---|
| Path | `bridge.sock` in the bridge folder (`FZ_HOME` moves the folder) |
| Mode | `0600` |
| Request | `{"op": "...", ...}` |
| Success | `{"ok": true, "result": ...}` |
| Failure | `{"ok": false, "error": "..."}` |
| Line limit | 4 MiB |

A client may send several requests on one connection.

## Common parameters

| Parameter | Meaning |
|---|---|
| `sid` | Session id. Without it, the daemon uses the newest row with the same `agent` (12 characters) and `project` (24), or builds `agent:project`. |
| `state` | `idle`, `running`, `done` or `failed`. Anything else becomes `running`. |
| `quiet` | Sent to the app as `quiet=1`. |
| `fire` | `true` answers `{queued: true}` at once and pushes in the background. Failures go to the log. |

## Session operations

| `op` | Parameters | Result |
|---|---|---|
| `notify` | `title`, `body`, `state`, `agent`, `project`; optional `sid`, `quiet`, `ev`, `fire`, `activity`, `meta`, `cwd`, tab keys `ctx_pct`, `model`, `turns`, `tok`, `plan5h`, `plan7d`, `reset5h`, `reset7d`, `cost`, `subs`, `subn`, `subagents_idle` | `{shown: true, sid}`. `fire`: `{queued: true}`. Question open: `{shown: false, sid, deferred: true}`. Link off: `{shown: false, sid, paused: true}`. |
| `ask` | `title`, `options` (default `["OK"]`, first 4 kept, 24 characters each), `body`, `agent`, `project`, `timeout` (default 120); optional `sid` | `{id, index, label, elapsed_ms, timed_out}`. Another app open: `index: -1`, `timed_out: true`, `busy: true`. Link off: the same with `paused: true`. Badge question answered by a button: `badge_needed: true`. |
| `remove` | `agent`, `project`; optional `sid` | `{removed: sid}`. Forgets the session even when the Flipper is unreachable. |
| `reset` | none | `{removed: n, flipper}`. `flipper` is `cleared`, `paused`, `not_reached` or `""`. Drops every row, feed, subagent list and outbox. |
| `subagent` | `event` (`start` or `stop`), `agent_id`, `name`, `sid`, `agent`, `project`; optional `result`, `fire` | `{shown, sid, subn}`, `{queued: true, subn}`, or `{ignored: true}` |
| `stats` | `sid`; any of `plan5h`, `plan7d`, `reset5h`, `reset7d`, `cost`, `tok`, `cwd`, `ctx_pct`, `model`, `turns`, `subs`, `subn`; optional `fire` | `{shown, sid}`. An unknown `sid` is ignored. |
| `sessions` | none | List of `{sid, agent, project, state, title, body}` plus `meta` and tab keys when known |
| `outbox` | none | `{sid: [messages, oldest first]}`. Newest 8 per session. |
| `outbox_pop` | `sid` | `{text, left}`, or `{text: null}` |

`activity: true` on `notify` appends `body` to the feed (last 4 entries, 80 characters each). A `notify` without it replaces the feed.

## Link and daemon operations

| `op` | Parameters | Result |
|---|---|---|
| `status` | none | `{connected, flipper, address, app_running, open_questions, sessions, link, up_for_s, down_for_s, down_since, last_connected, attempts, next_try_in_s, last_error, hint, mcp_url, pid, settings, inputs}`. Does not connect. |
| `ping` | none | `{ms}`. Connects if needed. |
| `alert` | none | `{alerted: true}`. Firmware alert, bypasses the app. |
| `disconnect` | none | `{disconnected: true}`. The next message reconnects. |
| `pause` | none | `{paused: true}`. Writes the `paused` marker, closes the app and the link. |
| `resume` | none | The `status` result. Deletes the marker and connects now. |
| `stop` | none | `{stopping: true}`. The daemon exits. |
| `install` | optional `path` | `{installed, bytes, md5}`, or `{installed, bytes, unchanged: true}` when the md5 matches. `installed` is `/ext/apps/Tools/agent_bridge.fap`. |
| `remove_app` | optional `purge` | `{deleted}`: the paths deleted on the Flipper. The link is off afterwards. |
| `device_settings` | optional `text` | Without `text`: `{path, text}`. With it: writes (cut to 1024 bytes), stops the app, returns `{path, bytes, restarted: true}`. |
| `device_file` | `name` (`settings` or `messages`); optional `text` | As `device_settings`. `messages` is cut to 768 bytes. An unknown `name` is an error. |
| `device_log` | `max_bytes` (default 8192, `0` = all); optional `rotated` | `{text}`. `rotated` puts `log.1.txt` first when `log.txt` is short. |

`status` link fields:

| Field | Meaning |
|---|---|
| `link` | `up`, `idle` (closed on purpose, next message connects), `down`, or `paused` |
| `up_for_s`, `down_for_s` | Seconds in the current state |
| `down_since`, `last_connected` | Local times, as in `daemon.log` |
| `attempts` | Failed connects since the link was last up |
| `next_try_in_s` | Wait before the next scan |
| `last_error`, `hint` | Why the link is down and what to check |
| `inputs` | `{tags, badges, badge_rules, ir_events, ir_keys}`: counts, never a UID |

A field that does not apply is `null`.

## Drive and storage operations

| `op` | Parameters | Result |
|---|---|---|
| `screen` | none | `{frame_b64}`: 1024 bytes, 8 pages of 128 columns. Bit *b* of byte `page*128 + x` is pixel `(x, page*8 + b)`. |
| `press` | `key` (`up`, `down`, `left`, `right`, `ok`, `back`; default `ok`); optional `long`, `count` (1-20) | `{pressed}` |
| `app_open` | `name`, optional `args`, `minutes` (default 5) | `{opened, in_use: true}` |
| `app_close` | none | `{closed: true, in_use: false}` |
| `storage_list` | `path` (default `/ext`) | Entries `{name, size, dir}` |
| `storage_read` | `path`, `max_bytes` (default 65536) | `{data_b64, bytes}` |
| `storage_write` | `path`, `data_b64` | `{written, bytes, md5}` |

`press`, `app_open` and `app_close` fail while a question is open: `QuestionOpen: a question is open on the Flipper: only the person holding it can answer`. Storage paths must be under `/ext`. Writes under `/ext/apps`, `/ext/apps_data/agent_bridge` and `/ext/update` are refused.

## Launch, infrared and NFC operations

| `op` | Parameters | Result |
|---|---|---|
| `launch_list` | none | `{enabled, templates, problems}`. Each template: `{name, description, cwd, agent, mode, schedule, enabled, next_run, next, running}`. Does not connect. |
| `launch_run` | `name`; optional `source` (`cli` or `mcp`) | `{name, ok, note}`, plus `pid` and `log` when it started. A template that cannot start gives `ok: false`, not an error. |
| `launch_runs` | none | Runs, newest first: `{template, pid, started, source, mode, log, alive, exit_code, ended}`. Kept up to `keep_runs`. |
| `ir_send` | `signal`; optional `n` (1-3), `source` | `{ok, signal, note}`, plus `proto`, `addr`, `cmd` when sent |
| `ir_check` | `signal` (`Remote:Button`) | `{ok, signal, note}`, plus `proto`, `addr`, `cmd` when found. Sends nothing. |
| `ir_remotes` | none | `{remotes, problems, more}`: the first 24 `.ir` files in `/ext/infrared` |
| `ir_reload` | none | `{forgotten}` |
| `ir_learn` | `name`, `action` (`approve`, `deny`, `option:N`, `launch:<template>`); optional `timeout` (1-120, default 30) | `{ok: true, name, action, replaced, proto, addr, cmd, note}`, or `{ok: false, name, note}` when no key came |
| `nfc_tags` | none | `{tags: [{name, action}], badge_rules, problems}`. Does not connect. |
| `nfc_wait` | optional `timeout` (1-120, default 30) | `{tag, action, kind, timed_out: false}`, or `{tag: null, timed_out: true}`. Link off: adds `paused: true`, `note`. |
| `nfc_learn` | `name`, `action` (`badge` or `launch:<template>`); optional `timeout` | `{ok: true, name, action, replaced, uid, kind, note}`, or `{ok: false, name, note}`. The only answer with a UID. |

`ir_send` with the link off returns `ok: false`. `ir_learn` and `nfc_learn` fail with ``the link is off: run `flipper-bridge connect` ``. `ir_learn`, `nfc_wait` and `nfc_learn` wait for the owner and cancel when the client hangs up.

## Limits

| Item | Value |
|---|---|
| Session rows | 8 |
| Feed | 4 entries per session, 16 sessions |
| Running subagents | 99 per session, 16 sessions. `subs` carries the first 4 names. |
| Finished subagents | 3 per session. They expire after 1 hour. |
| Outbox | 8 messages per session |
| `idle_disconnect_s` | Default 900, range 0-86400 |
| `session_ttl_s` | Default 21600, range 300-604800 |

An unknown `op` returns `{"ok": false, "error": "ValueError: unknown op ..."}`.
