---
title: Daemon socket
sidebar_label: Daemon socket
description: JSON lines on bridge.sock, one op per request.
---

# Daemon socket

The daemon listens on `~/.config/flipper-agent-bridge/bridge.sock` (override the directory with `FZ_HOME`), mode `0600`. One JSON object per line in, one per line out. A client may send several requests on one connection.

```json
{"op": "ask", "title": "Deploy to prod?", "options": ["Ship it", "Hold"], "body": "", "agent": "claude", "project": "my-app", "timeout": 120}
```

```json
{"ok": true, "result": {"id": "req_20e55c", "index": 0, "label": "Ship it", "elapsed_ms": 3018, "timed_out": false}}
```

```json
{"ok": false, "error": "RuntimeError: another app is open on the Flipper; press Back to the desktop"}
```

Without `sid`, the daemon uses the newest session row with the same `agent` (cut to 12) and `project` (cut to 24). With no such row it builds `agent:project`. `state` on `notify` is `idle`, `running`, `done`, or `failed`. Anything else becomes `running`.

`quiet` is passed to the app as `quiet=1`. `fire: true` makes the daemon answer `{queued: true}` at once and push in the background. Failures of a fired request go to the log only. The session list is updated immediately either way.

Device operations are serialised with a lock. An `ask` does not hold the lock while it waits, so other requests go through.

The daemon connects on the first request that needs the Flipper, and starts the app on the first `notify`, `ask`, or `remove`.

## Operations

| `op` | Parameters | Result |
|---|---|---|
| `status` | none | `{connected, flipper, address, app_running, open_questions, sessions, link, up_for_s, down_for_s, down_since, last_connected, attempts, next_try_in_s, last_error, hint, mcp_url, pid, settings}`. Does not connect. `settings` is the effective host settings. The link fields: `link` is `up`, `idle` (closed on purpose after `idle_disconnect_s` or not needed yet; the next message connects), `down` (dropped or not found) or `paused` (turned off by `pause`: nothing connects until `resume`; `hint` says so and the retry fields are empty). `up_for_s` and `down_for_s` are seconds, `down_since` and `last_connected` are local times as in `daemon.log`, `attempts` counts failed connect attempts since the link was last up, `next_try_in_s` is the wait before the next scan, `last_error` says why the link is down, and `hint` lists what to check on the Flipper when no Flipper advertises. A field that does not apply is `null`. `inputs` counts what is mapped for the Flipper's hardware: `{tags, badges, badge_rules, ir_events, ir_keys}`, never a UID. |
| `ping` | none | `{ms}`. Connects if needed. |
| `alert` | none | `{alerted: true}`. Firmware audiovisual alert. Bypasses the app. |
| `notify` | `title`, `body`, `state`, `agent`, `project`, optional `sid`, `quiet`, `ev`, `fire`, `activity`, `meta`, tab keys `ctx_pct`, `model`, `turns`, `subs`, `subn`, `subagents_idle` | `{shown: true, sid}`. `fire` returns `{queued: true}`. While paused: `{shown: false, sid, paused: true}`. |
| `ask` | `title`, `options` (default `["OK"]`; the first 4 are kept, each cut to 24 characters), `body`, `agent`, `project`, `timeout` (seconds, default 120), optional `sid` | `{id, index, label, elapsed_ms, timed_out}`. While an agent drives another app on the Flipper: `{id, index: -1, label: null, timed_out: true, busy: true}` at once. A permission question (options exactly `Allow` and `Deny`) that matches a badge rule of `tags.json` is asked as a badge question ([NFC](../usage/nfc.md)): only a badge tap answers it, with `index 0`; a button answer gives `index -1, timed_out true, badge_needed true`. While paused: `{id, index: -1, label: null, timed_out: true, paused: true}` at once, so the asker's own prompt asks. |
| `remove` | `agent`, `project`, optional `sid` | `{removed: sid}`. Forgets the session even if the Flipper is unreachable. |
| `subagent` | `event` (`start` or `stop`), `agent_id`, `name`, `sid`, `agent`, `project`, optional `result`, `fire` | `{shown, sid, subn}`, or `{queued: true, subn}`, or `{ignored: true}`. A session in `ask` returns `{shown: false, deferred: true}`. |
| `stats` | `sid`, any of `plan5h`, `plan7d`, `reset5h`, `reset7d`, `cost`, `ctx_pct`, `model`, `turns`, optional `fire` | `{shown, sid}`. Unknown `sid` is ignored. Unchanged values are skipped. During a question the keys wait. |
| `sessions` | none | List of `{sid, agent, project, state, title, body}` plus `meta` and tab keys when known. |
| `install` | optional `path`; default: a clone's `fap/dist/agent_bridge.fap`, else the copy inside the package | `{installed, bytes, md5}`. `installed` is the path on the Flipper, `/ext/apps/Tools/agent_bridge.fap`. When the Flipper already has the same build (same md5): `{installed, bytes, unchanged: true}`, and nothing is written. |
| `remove_app` | optional `purge` (boolean) | `{deleted}`, the list of paths deleted on the Flipper. Closes the app, deletes `/ext/apps/Tools/agent_bridge.fap` and, with `purge`, the folder `/ext/apps_data/agent_bridge`. The link is off afterwards, as after `pause`. `flipper-bridge uninstall` sends it. |
| `device_settings` | optional `text` | The same as `device_file` with `name` `settings`. Without `text`: `{path, text}`. With `text`: write it (cut to 1024 bytes) and stop the app, which reads the file when it starts again: `{path, bytes, restarted: true}`. |
| `device_file` | `name` (`settings` or `messages`), optional `text` | Same shape as `device_settings`. `settings` is cut to 1024 bytes, `messages` to 768. An unknown `name` is an error. |
| `outbox_pop` | `sid` | Oldest waiting message: `{text, left}`, or `{text: null}`. |
| `outbox` | none | `{sid: [messages, oldest first]}` for sessions that have one. Each keeps the newest 8. |
| `device_log` | `max_bytes` (default 8192, 0 = everything), optional `rotated` | `{text}`. The end of `log.txt`. `rotated` puts `log.1.txt` in front when `log.txt` is shorter than `max_bytes`. |
| `screen` | none | `{frame_b64}`. 1024 bytes, 8 pages of 128 columns. Bit *b* of byte `page*128 + x` is pixel `(x, page*8 + b)`. |
| `press` | `key`: `up`, `down`, `left`, `right`, `ok`, `back` (default `ok`); optional `long` (hold), `count` (1 to 20, default 1) | `{pressed}`. An error while a question is open: `QuestionOpen: a question is open on the Flipper: only the person holding it can answer`. `app_open` and `app_close` refuse the same way. |
| `app_open` | `name` (an app name or a `.fap` path), optional `args`, `minutes` (default 5) | `{opened, in_use: true}`. Starts one of the Flipper's own apps. |
| `app_close` | none | `{closed: true, in_use: false}`. Brings the agent list back. |
| `storage_list` | `path` (default `/ext`) | The entries of that folder: `name`, `size`, `dir`. Only paths under `/ext`. |
| `storage_read` | `path`, `max_bytes` (default 65536) | `{data_b64, bytes}`. Only paths under `/ext`. |
| `storage_write` | `path`, `data_b64` | `{written, bytes, md5}`. The folder must exist. Paths must be under `/ext`. Writes under `/ext/apps`, `/ext/apps_data/agent_bridge` and `/ext/update` are refused, so a client cannot replace the app, its settings or a firmware update. |
| `launch_list` | none | `{enabled, templates, problems}`. `templates` is every template of `launch.json` as `{name, description, cwd, agent, mode, schedule, enabled, next_run, next, running}` (`description` is `""` when there is none, `next_run` is `YYYY-MM-DD HH:MM` or null, `next` the device's short text, `running` the runs alive); `problems` lists what was skipped in the file and why. Reads the file again when it changed. Does not connect. |
| `launch_run` | `name`, `source` (optional, for the log: `cli`, `mcp`; default `cli`) | `{name, ok, note}`, plus `pid` and `log` when it started. Never an error for a template that cannot start: `ok` is false and `note` says why (see [Launch and schedule](../usage/launch-and-schedule.md)). |
| `launch_runs` | none | The runs the daemon started, newest first: `{template, pid, started, source, mode, log, alive, exit_code, ended}` (times in seconds since the epoch). Finished runs are kept up to `keep_runs` of `launch.json` (default 20). |
| `ir_send` | `signal` (an event mapped in `ir.json`, or a `Remote:Button` it names), `n` (optional, 1 to 3), `source` (optional, for the log) | `{ok, signal, note}`, plus `proto`, `addr`, `cmd` when sent. Never an error for a signal that cannot be sent: `ok` is false and `note` says why (not mapped, file or button missing, raw signal, too soon, no link). While the link is off: `ok: false`, `note` `the link is off: run flipper-bridge connect`. |
| `ir_check` | `signal` (`Remote:Button`) | `{ok, signal, note}`, plus `proto`, `addr`, `cmd` when found. Reads the remote file again. Sends nothing. |
| `ir_remotes` | none | `{remotes: {name: {buttons: [{name, proto, addr, cmd}], unsupported: [{name, why}]}}, problems, more}`: the `.ir` files in `/ext/infrared` (the first 24), read again. |
| `ir_reload` | none | `{forgotten}`: drops the remotes read so far; each is read again when next needed. |
| `ir_learn` | `name`, `action` (`approve`, `deny`, `option:N`, `launch:<template>`), `timeout` (optional seconds, 1 to 120, default 30) | Waits for the next `op=irkey` and stores it in `ir.json`: `{ok: true, name, action, replaced, proto, addr, cmd, note}`; `{ok: false, name, note}` when no key came. An error for a bad name or action, a second learn, a key that already has another name, or the link being off (`the link is off: run flipper-bridge connect`). Cancelled when the client hangs up. |
| `nfc_tags` | none | `{tags: [{name, action}], badge_rules, problems}`. No UIDs. Does not connect. |
| `nfc_wait` | `timeout` (optional seconds, 1 to 120, default 30) | Waits for the next tap: `{tag, action, kind, timed_out: false}` with `tag` the name of a known tag or `unknown`; `{tag: null, timed_out: true}`. While the link is off it returns at once `{tag: null, timed_out: true, paused: true, note}`. The tag's action does not run. Cancelled when the client hangs up. |
| `nfc_learn` | `name`, `action` (`badge` or `launch:<template>`), `timeout` (as above) | Waits for the next tap and stores the tag in `tags.json`: `{ok: true, name, action, replaced, uid, kind, note}` (the one answer that carries a UID; it is for `flipper-bridge nfc learn`); `{ok: false, name, note}` when no tap came. Errors as for `ir_learn`, also while the link is off. |
| `disconnect` | none | `{disconnected: true}`. Closes the link once; the next message that needs it connects again. To keep it off, use `pause`. |
| `pause` | none | `{paused: true}`. Writes the marker file `paused` in the bridge folder, closes the Agent Bridge app on the Flipper (unless the app itself sent the pause), closes the link and keeps it off, across a daemon restart and a restart of the computer. While paused: `status` shows `link: "paused"`, `notify` returns `{shown: false, sid, paused: true}` (the row is remembered and shown on reconnect), `ask` returns `{id, index: -1, label: null, timed_out: true, paused: true}` at once, and nothing starts the app. Sent by `flipper-bridge disconnect` and by the app's Disconnect. |
| `resume` | none | Deletes the marker file, connects now (a retry delay left by earlier failures is dropped), starts the app and replays the rows. A `pause` that lands during the connect wins. The reply is the `status` result: `link` is `up` when the Flipper was found. Sent by `flipper-bridge connect`. |
| `stop` | none | `{stopping: true}`. The daemon exits. |

`flipper-bridge daemon status` and `flipper-bridge status --json` add `managed_by`, which the daemon does not send.

## Questions and held messages

On timeout, `ask` returns index `-1`, `timed_out` true. The row goes back to what it showed, quietly, or shows the message that was held.

While a question is open for a `sid`, a `notify` for that `sid` is held: `{"shown": false, "deferred": true}`. The app would close the question if the row changed. The last held message is sent when the question ends without a button. A button answer drops it. If the asker's socket closes (Claude Code kills the permission hook), the daemon cancels the question.

Log lines: `ask req_xxx open for <sid>: 'title'`, then `answered`, `dismissed`, `no answer in 600s`, or `asker gone`, and `ask open for <sid>: held 'Needs you'`.

## Activity, subagents, idle

`notify` with `activity: true` appends `body` to the session feed. The daemon keeps the last 4 entries (`ACTIVITY_KEEP`), each cut to 80 characters, and sends them oldest first, prefixed `> `, joined with the two-character `\n` escape. A `notify` without `activity` is sent as-is and starts the feed over. That deque covers 16 sessions and lives in memory. The row itself (state, title, body, folder, stats, age) is saved to `sessions.json` every 30 seconds when it changed, and again when the daemon stops.

Running subagents: `agent_id` to name and start time. `subs` is the first 4 names in start order. `subn` counts all. Entries older than one hour expire on the next request that touches the list. At most 99 subagents per session and 16 sessions.

Finished subagents: the last 3 `<type>: <text>` entries, newest first, from a `stop` with a non-empty `result` for a subagent that was started. They survive a `Stop` that clears the running list, expire one hour after they finished, and `remove` forgets them.

After `idle_disconnect_s` (default 900, range 0 to 86400) with no requests and no open question, the daemon drops Bluetooth. `0` never drops it for idle: the watch connects at start and brings the link and the app back about every 30 seconds while either is down. Otherwise the next request reconnects and replays.

Every 30 seconds, sessions with no update for `session_ttl_s` (default 21600, range 300 to 604800) are removed.

Clients start a daemon on demand only while `~/Library/LaunchAgents/com.flipper-agent-bridge.daemon.plist` is absent. With the plist present they wait up to 20 seconds for launchd.

While the marker file `uninstalled` exists in the bridge folder, or the folder does not, no client starts a daemon and the daemon refuses to start. The client fails with `the bridge is not set up on this computer: run flipper-bridge setup`. `flipper-bridge setup`, `daemon install` and `connect` delete the marker; `daemon start` does not.
