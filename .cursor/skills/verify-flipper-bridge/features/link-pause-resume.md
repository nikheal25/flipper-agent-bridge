# Link pause and resume

Turning the Bluetooth link off (`disconnect` on the computer or Disconnect in the Flipper app) closes the app, persists the `paused` marker, blocks new pushes/MCP calls with a clear message, and stays off until `connect`.

## Sub-features

- `pause-cli` closes the Flipper app, creates `$FZ_HOME/paused`, and reports `link: off` (`paused: true`).
- `pause-blocks-ask` causes `ask` while paused to return immediately with `"paused": true` instead of waiting.
- `resume-cli` removes `$FZ_HOME/paused`, reconnects, restarts the app, and replays remembered rows.
- `pause-from-device` handles an `op=pause` frame sent by the Flipper settings screen.

## How to get to it (user POV)

- Run `flipper-bridge disconnect` and `flipper-bridge connect`.
- Choose **Settings > General > Disconnect** on the Flipper.
- Check `flipper-bridge status` or `flipper-bridge status --json`.

## Driving it with harness.py

Preconditions:

- `harness.py start` succeeded and `harness.py doctor "$RUN_DIR"` exited `0`.

- **Bring link up with a row.** Run `harness.py cli "$RUN_DIR" -- notify "Working" --state running --agent claude --project demo`.
- **Disconnect from CLI.** Run `harness.py cli "$RUN_DIR" -- disconnect > "$EVIDENCE_DIR/disconnect.txt"`. Exit code `0`; `"$RUN_DIR/home/paused"` exists; `status --json` reports `paused == true` and `connected == false`.
- **Verify ask returns immediately while paused.** Run `harness.py cli "$RUN_DIR" -- ask "Check?" --opts "Yes|No" > "$EVIDENCE_DIR/ask-paused.json"`. Returns immediately with `"paused": true` and `"timed_out": true`.
- **Reconnect.** Run `harness.py cli "$RUN_DIR" -- connect > "$EVIDENCE_DIR/connect.txt"`. Exit code `0`; `"$RUN_DIR/home/paused"` is removed; `status --json` reports `paused == false` and `connected == true`; `frames` shows the remembered `claude:demo` row replayed.
- **Disconnect from Flipper.** Run `harness.py device "$RUN_DIR" pause`. Within 1s, `"$RUN_DIR/home/paused"` exists and `status --json` reports `paused == true`.

## Gotchas

- `connect` re-enables spawn if `uninstalled` was present; do not chain it into a hooks-uninstall check on the same instance.
