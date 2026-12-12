# Questions and input guard

An agent or CLI caller can ask a multiple-choice question on the Flipper and receive the physical button pick as JSON; while that question is open, injected button presses and app switches are refused.

## Sub-features

- `ask-show` pushes a question with options and a `req_*` ID to the Flipper.
- `ask-guard` refuses `press` / `open_app` / `close_app` while the question waits.
- `ask-answer` resolves `flipper-bridge ask` with the picked index and label when the Flipper sends its reply frame.

## How to get to it (user POV)

- Run `flipper-bridge ask "<title>" --opts "Yes|No" --agent claude --project demo`.
- Pick an option on the Flipper (`OK` / `Back`).
- Attempt to inject a button press via MCP `flipper_press` or socket op `press` while a question is open.

## Driving it with harness.py

Preconditions:

- `harness.py start` succeeded and `harness.py doctor "$RUN_DIR"` exited `0`.

- **Start ask in background.** Run `harness.py cli "$RUN_DIR" -- ask "Deploy?" --opts "Ship|Hold" --agent claude --project demo > "$EVIDENCE_DIR/ask-result.json" & ASK_PID=$!`.
- **Wait for question frame.** Poll `harness.py frames "$RUN_DIR"` until an `app_data_exchange` frame has `opts == "Ship|Hold"` and capture its `id` (`REQ_ID`).
- **Verify input guard.** Send socket op `{"op": "press", "key": "ok"}` to `"$RUN_DIR/home/bridge.sock"` and save the reply to `"$EVIDENCE_DIR/press-refused.json"`. Response has `"ok": false` and error mentioning an open question; `frames` records zero `press` calls.
- **Simulate physical button pick.** Run `harness.py device "$RUN_DIR" reply --field "id=$REQ_ID" --field index=0 --field label=Ship`.
- **Confirm answer returned.** Wait on `$ASK_PID`; exit code `0`, and `"$EVIDENCE_DIR/ask-result.json"` contains `"index": 0`, `"label": "Ship"`, `"timed_out": false`.

## Gotchas

- Always poll `frames` for the `req_*` ID before sending `device reply` — replying before the question is pushed is logged as an unmatched reply.
- If the test aborts early, kill `$ASK_PID` before calling `harness.py stop`.
