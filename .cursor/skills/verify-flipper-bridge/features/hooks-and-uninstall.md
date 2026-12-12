# Hooks and uninstall guard

Agent hooks forward Claude Code and Cursor events to the daemon over `bridge.sock`, and once `uninstalled` exists in `$FZ_HOME` no open agent session can respawn a daemon or recreate `cursor-replies`.

## Sub-features

- `cursor-hook-flow` forwards `sessionStart`, `afterAgentResponse`, and `stop` JSON payloads from stdin and updates the Flipper row.
- `cursor-reply-perms` stores kept Cursor replies in `$FZ_HOME/cursor-replies/` with mode `0700` dir and `0600` file.
- `uninstall-no-respawn` blocks daemon respawn and reply-folder creation when `$FZ_HOME/uninstalled` exists.

## How to get to it (user POV)

- Cursor executes `python -P -m bridge.hooks_cursor <event>` with event JSON on stdin.
- Claude Code executes `flipper-bridge hook <event>` with event JSON on stdin.
- User runs `flipper-bridge uninstall`, then an already-open agent session continues firing hooks.

## Driving it with harness.py

Preconditions:

- `harness.py start` succeeded and `harness.py doctor "$RUN_DIR"` exited `0`.

- **Send Cursor sessionStart & afterAgentResponse.** Pipe `{"conversation_id":"conv-1234","workspace_roots":["/tmp/demo"]}` into `FZ_HOME="$RUN_DIR/home" uv run python -P -m bridge.hooks_cursor sessionStart` and `{"conversation_id":"conv-1234","text":"Fixed the bug.","workspace_roots":["/tmp/demo"]}` into `afterAgentResponse`. Save stdout to `"$EVIDENCE_DIR/cursor-hooks.txt"`.
- **Check reply file permissions.** Confirm `"$RUN_DIR/home/cursor-replies"` has mode `0700` and `"$RUN_DIR/home/cursor-replies/conv-1234.txt"` has mode `0600`.
- **Confirm row updated.** Run `harness.py cli "$RUN_DIR" -- status --json > "$EVIDENCE_DIR/status-after-cursor.json"`. Contains row for `cursor:conv-123`.
- **Verify uninstalled guard on a stopped fresh dir.** Create an empty temp dir `$TMP_UNINST`, touch `$TMP_UNINST/uninstalled`, pipe `afterAgentResponse` with `FZ_HOME="$TMP_UNINST"`. Confirm `$TMP_UNINST/cursor-replies` and `$TMP_UNINST/bridge.sock` are NOT created; save check output to `"$EVIDENCE_DIR/uninstall-guard.txt"`.

## Gotchas

- Always pass `FZ_HOME` when invoking `bridge.hooks_cursor` directly so it never writes to `~/.config/flipper-agent-bridge/cursor-replies`.
- Never run `flipper-bridge uninstall` without isolating `HOME` as well, because `uninstall` inspects `~/.claude/settings.json` and `~/.cursor/hooks.json`.
