---
title: Daemon socket
sidebar_label: Daemon socket
description: The JSON requests and replies on bridge.sock.
---

# Daemon socket

The daemon listens on `~/.config/flipper-agent-bridge/bridge.sock`. A client sends one JSON object per line. The daemon replies with one JSON object per line.

| Item | Value |
|---|---|
| Path | `bridge.sock` in the bridge folder (`FZ_HOME` moves the folder) |
| Mode | `0600` |
| Request | `{"op": "...", ...}` |
| Success | `{"ok": true, "result": ...}` |
| Failure | `{"ok": false, "error": "ErrorType: message"}` |
| Line limit | 4 MiB |

A client can send several requests on one connection. While `ask`, `nfc_wait`, `nfc_learn` or `ir_learn` waits, send nothing more on that connection. New data or a disconnect cancels the wait.

## Common parameters

Several operations accept these parameters.

| Parameter | Meaning |
|---|---|
| `sid` | Session id. If it is missing, the daemon uses the newest row with the same `agent` (12 characters) and `project` (24). If no row matches, it creates `agent:project`. |
| `state` | `idle`, `running`, `done` or `failed`. Anything else becomes `running`. |
| `quiet` | With `true`, the daemon sends `quiet=1` to the app. |
| `fire` | With `true`, the daemon replies `{queued: true}` at once and sends the message in the background. It writes failures to the log. |

## Session operations

These operations create, update and remove session rows.

| `op` | Parameters | Result |
|---|---|---|
| `notify` | `title`, `body`, `state`, `agent`, `project`, and optional parameters | `{shown: true, sid}` |
| `ask` | `title`, `options`, `body`, `agent`, `project`, `timeout`, and optional `sid` | `{id, index, label, elapsed_ms, timed_out}` |
| `remove` | `agent`, `project`; optional `sid` | `{removed: sid}`. The daemon forgets the session even if it cannot reach the Flipper. |
| `reset` | none | `{removed: n, flipper}` |
| `subagent` | `event` (`start` or `stop`), `agent_id`, `name`, `sid`, `agent`, `project`; optional `result`, `fire` | `{shown, sid, subn}`, `{queued: true, subn}`, or `{ignored: true}`. The reply can add `deferred: true` or `error`. |
| `stats` | `sid`; any of `plan5h`, `plan7d`, `reset5h`, `reset7d`, `cost`, `tok`, `cwd`, `ctx_pct`, `model`, `turns`, `subs`, `subn`; optional `fire` | `{shown, sid}`. The reply can add `ignored: true` (unknown `sid`), `unchanged: true`, `deferred: true` or `error`. |
| `sessions` | none | List of `{sid, agent, project, state, title, body}` plus `meta` and session detail keys when known |
| `outbox` | none | `{sid: [messages, oldest first]}` |
| `outbox_pop` | `sid` | `{text, left}`, or `{text: null}` |

The `notify` operation accepts these optional parameters:

- `sid`, `quiet`, `ev`, `fire`, `activity`, `meta` and `cwd`.
- The session detail keys `ctx_pct`, `model`, `turns`, `tok`, `plan5h`, `plan7d`, `reset5h`, `reset7d`, `cost`, `subs`, `subn` and `subagents_idle`.

The `notify` operation returns a different result in these cases:

| Case | Result |
|---|---|
| With `fire` | `{queued: true}` |
| A question is open | `{shown: false, sid, deferred: true}` |
| The link is off | `{shown: false, sid, paused: true}` |

The `ask` operation has the default `["OK"]` for `options` and 120 for `timeout`. It keeps the first 4 options, with 24 characters each. Its result changes in these cases:

| Case | Result |
|---|---|
| Time ran out | `index: -1`, `timed_out: true`, no `elapsed_ms` |
| Another app is open | `index: -1`, `timed_out: true`, `busy: true` |
| The link is off | `index: -1`, `timed_out: true`, `paused: true` |
| A button answered a badge question | `badge_needed: true` |

In the `reset` result, `flipper` is `cleared`, `paused` (link off, or another app open), `not_reached`, or `""` (there were no rows). The operation deletes every row, feed, subagent list and waiting saved message.

The `outbox` operation lists the saved messages that wait for an agent, at most the newest 8 for each session. `outbox_pop` takes the next one.

`activity: true` on `notify` appends `body` to the feed (last 4 entries, 80 characters each). `activity` and `cwd` need a `sid`. A `notify` without `activity` clears the feed and shows its own `body`.

## Link and daemon operations

These operations control the Bluetooth link, the daemon and the app on the Flipper.

| `op` | Parameters | Result |
|---|---|---|
| `status` | none | The state of the link and the daemon |
| `ping` | none | `{ms}`. Connects first if the link is not up. |
| `alert` | none | `{alerted: true}`. Plays the firmware alert. It does not use the app. |
| `disconnect` | none | `{disconnected: true}`. The next message reconnects. |
| `pause` | none | `{paused: true}`. Writes the `paused` marker file, then closes the app and the link. |
| `resume` | none | The `status` result without `mcp_url`, `pid`, `settings` and `inputs`. Deletes the marker file and connects at once. |
| `stop` | none | `{stopping: true}`. The daemon exits. |
| `install` | optional `path` | `{installed, bytes, md5}`, or `{installed, bytes, unchanged: true}` when the md5 matches. `installed` is `/ext/apps/Tools/agent_bridge.fap`. |
| `remove_app` | optional `purge` | `{deleted}`: the paths deleted on the Flipper (`purge` adds the app's data folder). The link is then off. |
| `device_settings` | optional `text` | Without `text`: `{path, text}`. With `text`: the daemon cuts it to 1024 bytes, writes the file, stops the app and returns `{path, bytes, restarted: true}`. |
| `device_file` | `name` (`settings` or `messages`); optional `text` | Same as `device_settings`, but the daemon cuts `messages` to 768 bytes. An unknown `name` is an error. |
| `device_log` | `max_bytes` (default 8192, `0` = all); optional `rotated` | `{text}`. With `rotated`, if `log.txt` is short, `log.1.txt` comes first in the text. |

The `status` result is `{connected, flipper, address, app_running, open_questions, sessions, link, up_for_s, down_for_s, down_since, last_connected, attempts, next_try_in_s, last_error, hint, mcp_url, pid, settings, inputs}`. The request does not open a connection.

`status` link fields:

| Field | Meaning |
|---|---|
| `link` | `up`, `idle` (the daemon closed the link and the next message connects), `down`, or `paused` |
| `up_for_s`, `down_for_s` | Seconds in the current state |
| `down_since`, `last_connected` | Local times, as in `daemon.log` |
| `attempts` | Number of failed connection attempts since the link was last up |
| `next_try_in_s` | Seconds until the next scan can start |
| `last_error`, `hint` | Why the link is down and what to check |
| `inputs` | `{tags, badges, badge_rules, ir_events, ir_keys}`: counts only, never a UID |

A field that does not apply is `null`.

## Screen, app and file operations

These operations read the screen, press buttons, open apps and use the SD card.

| `op` | Parameters | Result |
|---|---|---|
| `screen` | none | `{frame_b64}`: 1024 bytes, 8 pages of 128 columns. Bit *b* of byte `page*128 + x` is pixel `(x, page*8 + b)`. |
| `press` | `key` (`up`, `down`, `left`, `right`, `ok`, `back`; default `ok`); optional `long`, `count` (1-20) | `{pressed}` |
| `app_open` | `name`, optional `args`, `minutes` (1-30, default 5) | `{opened, in_use: true}` |
| `app_close` | none | `{closed: true, in_use: false}` |
| `storage_list` | `path` (default `/ext`) | Entries `{name, size, dir}` |
| `storage_read` | `path`, `max_bytes` (default 65536) | `{data_b64, bytes}` |
| `storage_write` | `path`, `data_b64` | `{written, bytes, md5}` |

:::warning
While a question is open, `press`, `app_open` and `app_close` fail with this error: `QuestionOpen: a question is open on the Flipper: only the person holding it can answer`. Storage paths must be under `/ext`. The daemon refuses writes under `/ext/apps`, `/ext/apps_data/agent_bridge` and `/ext/update`.
:::

## Launch, infrared and NFC operations

These operations start agent templates, send and learn infrared signals, and read NFC tags.

| `op` | Parameters | Result |
|---|---|---|
| `launch_list` | none | `{enabled, templates, problems}`. Each template: `{name, description, cwd, agent, mode, schedule, enabled, next_run, next, running}`. Does not open a connection. |
| `launch_run` | `name`; optional `source` (`cli` or `mcp`) | `{name, ok, note}`, plus `pid` and `log` when it started. If a template cannot start, the result has `ok: false`, not an error. |
| `launch_runs` | none | Runs, newest first: `{template, pid, started, source, mode, log, alive, exit_code, ended}`. The daemon keeps the newest `keep_runs` finished runs (1-200, default 20). |
| `ir_send` | `signal`; optional `n` (1-3), `source` | `{ok, signal, note}`, plus `proto`, `addr`, `cmd` when sent |
| `ir_check` | `signal` (`Remote:Button`) | `{ok, signal, note}`, plus `proto`, `addr`, `cmd` when found. Sends nothing. |
| `ir_remotes` | none | `{remotes, problems, more}`: the first 24 `.ir` files in `/ext/infrared` |
| `ir_reload` | none | `{forgotten}` |
| `ir_learn` | `name`, `action` (`approve`, `deny`, `option:N`, `launch:<template>`); optional `timeout` (1-120, default 30) | `{ok: true, name, action, replaced, proto, addr, cmd, note}`, or `{ok: false, name, note}` when the daemon received no key |
| `nfc_tags` | none | `{tags: [{name, action}], badge_rules, problems}`. Does not open a connection. |
| `nfc_wait` | optional `timeout` (1-120, default 30) | `{tag, action, kind, timed_out: false}`, or `{tag: null, timed_out: true}`. Link off: adds `paused: true`, `note`. |
| `nfc_learn` | `name`, `action` (`badge` or `launch:<template>`); optional `timeout` | `{ok: true, name, action, replaced, uid, kind, note}`, or `{ok: false, name, note}`. This is the only reply that contains a UID. |

`ir_send` with the link off returns `ok: false`. `ir_learn` and `nfc_learn` fail with ``the link is off: run `flipper-bridge connect` ``. `ir_learn`, `nfc_wait` and `nfc_learn` wait for the person who holds the Flipper. Only one learn request can wait at a time. A second one fails with `another learn is waiting; let it finish first`.

## Limits

The daemon applies these limits.

| Item | Value |
|---|---|
| Session rows | 8 |
| Feed | 4 entries per session, 16 sessions |
| Running subagents | 99 per session, 16 sessions. `subs` carries the first 4 names. |
| Finished subagents | 3 per session. |
| Age of a subagent entry | 1 hour, then the daemon removes it |
| Saved messages that wait | 8 messages per session, 16 sessions |
| `idle_disconnect_s` | Default 900, range 0-86400 |
| `session_ttl_s` | Default 21600, range 300-604800 |

For the other keys of `config.json`, see [Host settings](../usage/daemon.md#host-settings).

An unknown `op` returns `{"ok": false, "error": "ValueError: unknown op ..."}`.
