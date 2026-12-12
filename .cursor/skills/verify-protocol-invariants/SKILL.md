---
name: verify-protocol-invariants
description: "Formally verify BridgeDevice question-approval, screen-sync, and link-pause concurrency invariants using Z3 SMT bounded model checking plus live conformance replay. Use whenever changing bridge/device.py (ask, _resolve_ask, open_question, answer_open, badge_answer, press, open_app, close_app, pause, resume, push, ensure_app, connect) or fap/bridge_msg.c (Ask slot handling)."
---

# Verify BridgeDevice protocol invariants

Checks four concurrency and security invariants of the Flipper question-approval and link-pause state machine using **Z3 SMT bounded model checking** (`z3-solver==4.15.4.0`, bound `K = 8` steps, up to 2 concurrent questions) paired with **live conformance checks** on the real `bridge.device.BridgeDevice`.

Why Z3 via `uv`? No JVM/TLA+ or CBMC is installed on this host, while `uv` is already the project's toolchain. Pinning `z3-solver==4.15.4.0` gives a sub-second, deterministic SMT check with shortest counterexample traces, and live conformance replay confirms that passing invariants guard the real Python code and that counterexamples are real bugs rather than model drift.

## Coverage record

- **Sync commit:** `7cf792329d6883af3c94e2a24f02fb77ec0ffde5`
- **Covered files and functions:**
  - `bridge/device.py`: `connect`, `pause`, `resume`, `ensure_app`, `push`, `ask`, `open_question`, `answer_open`, `badge_answer`, `_resolve_ask`, `_fail_asks`, `_no_question`, `press`, `open_app`, `close_app`
  - `fap/bridge_msg.c`: `bridge_msg_apply` (`m->ask` single-slot overwrite at lines 764–789)
- **Check whether code drifted since sync commit:**
  ```sh
  git diff 7cf792329d6883af3c94e2a24f02fb77ec0ffde5 -- bridge/device.py fap/bridge_msg.c
  ```
  Only advance the sync commit above after confirming the model in `scripts/check_protocol.py` still faithfully describes every atomic step and guard of the listed functions.

## Properties and harms

1. **`INV1_NoInjectedInputDuringOpenQuestion`** — While a question is open, `press`, `open_app`, and `close_app` never send a button press or app switch to the Flipper.
   - *Harm if broken:* A local MCP or socket caller could click Allow on a Claude Code permission prompt or dismiss it from the Flipper screen.
2. **`INV2_BadgeNeverApprovedByButtonOrIR`** — A `badge=True` question never resolves as approved (`index >= 0, timed_out == False`) from a Flipper button reply (`via == ""`) or an IR remote key (`answer_open`).
   - *Harm if broken:* A risky command gated on an NFC badge could be approved without tapping the badge.
3. **`INV3_OnlyVisibleQuestionAnswered`** — `answer_open()` and `badge_answer()` never resolve a question that is not currently displayed in the Flipper's single-slot `m->ask`.
   - *Harm if broken:* When a second question overwrites an earlier one (or before `push()` completes), tapping a badge or IR key can blindly approve an invisible question.
4. **`INV4_PausedNeverStartsOrExchanges`** — Once `pause()` sets `self.paused = True` (before `resume()`), no in-flight `push()`/`ensure_app()` sends `app_start` or `app_data_exchange` to the Flipper.
   - *Harm if broken:* After the user runs `flipper-bridge disconnect` or Disconnect on the Flipper, a concurrent push can still send frames or touch the app while paused.

## Run the check

```sh
uv run --with z3-solver==4.15.4.0 python .cursor/skills/verify-protocol-invariants/scripts/check_protocol.py
```

Exit codes: `0` = all four invariants pass; `2` = one or more invariants failed (check output for Z3 shortest trace + live replay); `1` = environment error.

## Telling a real bug from a modeling error

Each invariant prints **both** a `Z3 BMC` verdict and a `Live code` verdict:

- **Z3 FAIL + Live FAIL:** Confirmed bug in `bridge/device.py` or `fap/bridge_msg.c`. Fix the product code (or document as an open finding); never weaken the invariant.
- **Z3 PASS + Live FAIL:** Real regression in `bridge/device.py` that the Z3 transition relation does not yet reflect (for example, a removed guard). Fix the code regression; if the code change was intentional, update the Z3 model to match.
- **Z3 FAIL + Live PASS:** Possible modeling error (an infeasible step in `scripts/check_protocol.py`) OR a harder-to-trigger interleaving that the live probe did not schedule. Inspect the exact `bridge/device.py` line cited in each Z3 trace step: if the code actually forbids that step, tighten the model precondition; if the code allows it, strengthen the live replay to trigger it.

## Scope and bounds

- **Verified:** All interleavings of the 13 modeled actions up to `K = 8` steps with up to 2 concurrent questions (`Q1` normal or badge, `Q2` normal).
- **Not covered:** Traces longer than 8 steps, 3+ concurrent questions, Bleak OS Bluetooth callbacks (`_on_link_lost`), protobuf framing (`bridge/rpc.py`), and C memory safety (covered separately by `fap/tests/run.sh` under ASan/UBSan).

## Known findings at sync commit `7cf7923`

- **`INV1_NoInjectedInputDuringOpenQuestion`**: PASS (Z3 UNSAT ≤ 8 steps + live PASS).
- **`INV2_BadgeNeverApprovedByButtonOrIR`**: PASS (Z3 UNSAT ≤ 8 steps + live PASS).
- **`INV3_OnlyVisibleQuestionAnswered`**: **FAIL (confirmed real finding)** — `ask()` inserts into `self._asks` before `push()` completes, and a second `ask()` overwrites the Flipper's single `m->ask` slot without removing or failing the replaced question in `self._asks`. Once `Q2` is answered, `open_question()` falls back to invisible `Q1` and `badge_answer()` / `answer_open()` resolves it while no question is on screen.
- **`INV4_PausedNeverStartsOrExchanges`**: **FAIL (confirmed real finding)** — `pause()` sets `self.paused = True` without holding `self._lock`, and `push()` does not re-check `self.paused` after `ensure_app()` yields before `app_data_exchange()`.
