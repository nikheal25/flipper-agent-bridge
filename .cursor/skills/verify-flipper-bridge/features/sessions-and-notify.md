# Sessions and notifications

Sending a notification creates or updates a session row on the Flipper, logs the event to `daemon.log`, and exposes the row through `flipper-bridge status --json` until removed.

## Sub-features

- `notify-create` adds a session row and pushes an `app_start` + `show` wire frame to the Flipper.
- `notify-status` exposes the live row, link state, and daemon PID in `flipper-bridge status --json`.
- `notify-remove` deletes the row from the daemon and pushes a `remove` wire frame.
- `notify-persist` flushes surviving rows to owner-only `sessions.json` (`0600`) on `idle_watch` (every 30s) or clean shutdown.

## How to get to it (user POV)

- Run `flipper-bridge notify "<title>" [<body>] --state <state> --agent <agent> --project <project>`.
- Run `flipper-bridge status` or `flipper-bridge status --json`.
- Run `flipper-bridge remove --agent <agent> --project <project>`.

## Driving it with harness.py

Preconditions:

- `harness.py start` succeeded and `harness.py doctor "$RUN_DIR"` exited `0`.

- **Send notification.** Run `harness.py cli "$RUN_DIR" -- notify "Build green" "All checks passed" --state done --agent claude --project demo > "$EVIDENCE_DIR/notify.json"`. Exit code `0`; JSON contains `"shown": true` and `"sid": "claude:demo"`.
- **Second view via status.** Run `harness.py cli "$RUN_DIR" -- status --json > "$EVIDENCE_DIR/status-after-notify.json"`. Exit code `0`; `link == "up"`, `connected == true`, and `sessions` contains `sid == "claude:demo"` with `state == "done"` and `title == "Build green"`.
- **Verify wire frame.** Run `harness.py frames "$RUN_DIR" > "$EVIDENCE_DIR/frames-after-notify.json"`. Contains `app_start` for `/ext/apps/Tools/agent_bridge.fap` followed by `app_data_exchange` with `sid == "claude:demo"`, `state == "done"`, and `title == "Build green"`.
- **Verify daemon log side effect.** Copy `"$RUN_DIR/home/daemon.log"` to `"$EVIDENCE_DIR/daemon.log"` and confirm mode `0600` on `"$RUN_DIR/home/daemon.log"`.
- **Remove row.** Run `harness.py cli "$RUN_DIR" -- remove --agent claude --project demo > "$EVIDENCE_DIR/remove.json"`. Exit code `0`; `status --json` reports `sessions == []` and `harness.py frames "$RUN_DIR" --tail 1` shows `op == "remove"` for `sid == "claude:demo"`.

## Gotchas

- `sessions.json` is written on the 30s `idle_watch` tick and on clean daemon shutdown (`SIGTERM`), not synchronously during `notify`. To verify `sessions.json` persistence, leave a row present, send `SIGTERM` via `harness.py stop` (or inspect before removing the run dir), and check `sessions.json` mode `0600`.
- Do not assert `connected == true` before the first `notify` or `connect`: a freshly started daemon connects lazily on first message.
