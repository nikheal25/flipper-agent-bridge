#!/usr/bin/env python3
"""Formal verification of BridgeDevice question-approval and link-pause invariants.

Combines:
1. Z3 SMT Bounded Model Checking (z3-solver==4.15.4.0, K=8 steps) over the exact
   interleaving state machine of bridge/device.py + single-slot Ask in fap/bridge_msg.c.
2. Live conformance verification against the real bridge.device.BridgeDevice so that:
   - passing invariants catch real regressions in bridge/device.py, and
   - any Z3 counterexample is checked against the real Python implementation (real bug vs
     model drift).

Exit code:
  0 — all checked invariants hold (no findings)
  2 — one or more invariants violated (real findings confirmed; see counterexamples)
  1 — harness/environment error
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import z3

REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO_ROOT))


# ---------------------------------------------------------------------------
# Layer 1: Z3 SMT Bounded Model Checker (K = 8 steps, 2 concurrent questions)
# ---------------------------------------------------------------------------

STEPS = 8

# Action IDs — each maps to a specific atomic step in bridge/device.py or fap/bridge_msg.c
ACT_ASK_REG_1 = 0       # device.py:953-954 (normal ask Q1 registered in _asks)
ACT_ASK_REG_1_BADGE = 1 # device.py:953-954 (badge=True ask Q1 registered in _asks)
ACT_ASK_REG_2 = 2       # device.py:953-954 (normal ask Q2 registered in _asks)
ACT_ASK_PUSH_1 = 3      # device.py:960 + bridge_msg.c:764-785 (Q1 pushed to Flipper 1-slot Ask)
ACT_ASK_PUSH_2 = 4      # device.py:960 + bridge_msg.c:764-785 (Q2 pushed, overwrites Flipper Ask)
ACT_BTN_REPLY = 5       # device.py:1175-1215 (Flipper button answers screen_q, via="")
ACT_IR_ANSWER = 6       # device.py:1150-1160 (answer_open picks newest open in _asks)
ACT_BADGE_ANSWER = 7    # device.py:1166-1174 (badge_answer picks newest open in _asks)
ACT_HOST_PRESS = 8      # device.py:1351-1433 (press / open_app / close_app guarded by _no_question)
ACT_PUSH_CONNECT = 9    # device.py:655 (push/ensure_app passes connect() while not paused)
ACT_PAUSE_START = 10    # device.py:583 (pause() sets paused=True without _lock)
ACT_PUSH_SEND = 11      # device.py:665,732 (in-flight ensure_app/push sends app_start/exchange)
ACT_RESUME = 12         # device.py:591-596 (resume() clears paused=False)

ACT_NAMES = {
    ACT_ASK_REG_1: "ask(Q1, badge=False) registers in _asks [device.py:953]",
    ACT_ASK_REG_1_BADGE: "ask(Q1, badge=True) registers in _asks [device.py:953]",
    ACT_ASK_REG_2: "ask(Q2, badge=False) registers in _asks [device.py:953]",
    ACT_ASK_PUSH_1: "push(Q1) writes single-slot m->ask [device.py:960, bridge_msg.c:764]",
    ACT_ASK_PUSH_2: "push(Q2) overwrites single-slot m->ask [device.py:960, bridge_msg.c:764]",
    ACT_BTN_REPLY: "Flipper button replies to screen_q via _resolve_ask(via='') [device.py:1175]",
    ACT_IR_ANSWER: "IR clicker calls answer_open() on open_question() [device.py:1150]",
    ACT_BADGE_ANSWER: "NFC tap calls badge_answer() on open_question() [device.py:1166]",
    ACT_HOST_PRESS: "MCP/socket press/open_app/close_app checks _no_question() [device.py:1351]",
    ACT_PUSH_CONNECT: "push()/ensure_app() passes connect() while paused=False [device.py:655]",
    ACT_PAUSE_START: "pause() sets paused=True without holding _lock [device.py:583]",
    ACT_PUSH_SEND: "in-flight push()/ensure_app() sends app_start/data_exchange [device.py:665,732]",
    ACT_RESUME: "resume() clears paused=False [device.py:594]",
}


def build_bmc_solver() -> tuple[z3.Solver, dict[str, Any]]:
    s = z3.Solver()
    T = STEPS + 1

    act = [z3.Int(f"act_{t}") for t in range(STEPS)]
    q1_open = [z3.Bool(f"q1_open_{t}") for t in range(T)]
    q2_open = [z3.Bool(f"q2_open_{t}") for t in range(T)]
    q1_badge = [z3.Bool(f"q1_badge_{t}") for t in range(T)]
    q1_pushed = [z3.Bool(f"q1_pushed_{t}") for t in range(T)]
    q2_pushed = [z3.Bool(f"q2_pushed_{t}") for t in range(T)]
    # newest open question in Python dict insertion order: 0=none, 1=Q1, 2=Q2
    newest = [z3.Int(f"newest_{t}") for t in range(T)]
    # single-slot Ask currently visible on Flipper screen (fap/bridge_msg.c m->ask): 0, 1, 2
    screen_q = [z3.Int(f"screen_q_{t}") for t in range(T)]
    paused = [z3.Bool(f"paused_{t}") for t in range(T)]
    push_past_connect = [z3.Bool(f"push_past_connect_{t}") for t in range(T)]

    # Latching invariant violation flags
    v_inv1 = [z3.Bool(f"v_inv1_{t}") for t in range(T)]  # injected press/app during open question
    v_inv2 = [z3.Bool(f"v_inv2_{t}") for t in range(T)]  # badge question approved by button or IR
    v_inv3 = [z3.Bool(f"v_inv3_{t}") for t in range(T)]  # invisible question answered by IR/badge
    v_inv4 = [z3.Bool(f"v_inv4_{t}") for t in range(T)]  # app_start/exchange sent while paused

    # Initial state (t = 0)
    s.add(
        z3.Not(q1_open[0]),
        z3.Not(q2_open[0]),
        z3.Not(q1_badge[0]),
        z3.Not(q1_pushed[0]),
        z3.Not(q2_pushed[0]),
        newest[0] == 0,
        screen_q[0] == 0,
        z3.Not(paused[0]),
        z3.Not(push_past_connect[0]),
        z3.Not(v_inv1[0]),
        z3.Not(v_inv2[0]),
        z3.Not(v_inv3[0]),
        z3.Not(v_inv4[0]),
    )

    for t in range(STEPS):
        a = act[t]
        s.add(a >= 0, a <= ACT_RESUME)

        # Helper for what open_question() returns in device.py:1141-1148 (reversed(self._asks))
        open_q = z3.If(
            z3.And(newest[t] == 2, q2_open[t]),
            2,
            z3.If(
                z3.And(newest[t] == 1, q1_open[t]),
                1,
                z3.If(q2_open[t], 2, z3.If(q1_open[t], 1, 0)),
            ),
        )

        # Preconditions per action (true to device.py guards)
        s.add(z3.Implies(a == ACT_ASK_REG_1, z3.And(z3.Not(paused[t]), z3.Not(q1_open[t]))))
        s.add(z3.Implies(a == ACT_ASK_REG_1_BADGE, z3.And(z3.Not(paused[t]), z3.Not(q1_open[t]))))
        s.add(z3.Implies(a == ACT_ASK_REG_2, z3.And(z3.Not(paused[t]), z3.Not(q2_open[t]))))
        s.add(z3.Implies(a == ACT_ASK_PUSH_1, z3.And(q1_open[t], z3.Not(q1_pushed[t]), z3.Not(paused[t]))))
        s.add(z3.Implies(a == ACT_ASK_PUSH_2, z3.And(q2_open[t], z3.Not(q2_pushed[t]), z3.Not(paused[t]))))
        s.add(z3.Implies(a == ACT_BTN_REPLY, screen_q[t] != 0))
        s.add(z3.Implies(a == ACT_IR_ANSWER, open_q != 0))
        s.add(z3.Implies(a == ACT_BADGE_ANSWER, open_q != 0))
        # _no_question() in press/open_app/close_app: refuses whenever self._asks is non-empty
        s.add(z3.Implies(a == ACT_HOST_PRESS, z3.And(z3.Not(q1_open[t]), z3.Not(q2_open[t]), z3.Not(paused[t]))))
        s.add(z3.Implies(a == ACT_PUSH_CONNECT, z3.And(z3.Not(paused[t]), z3.Not(push_past_connect[t]))))
        s.add(z3.Implies(a == ACT_PAUSE_START, z3.Not(paused[t])))
        s.add(z3.Implies(a == ACT_PUSH_SEND, push_past_connect[t]))
        s.add(z3.Implies(a == ACT_RESUME, paused[t]))

        # IR answers only non-badge questions (device.py:1156: if q is None or q["badge"])
        ir_resolves_q1 = z3.And(a == ACT_IR_ANSWER, open_q == 1, z3.Not(q1_badge[t]))
        ir_resolves_q2 = z3.And(a == ACT_IR_ANSWER, open_q == 2)
        # Badge answers only badge questions (device.py:1170: if q is None or not q["badge"])
        badge_resolves_q1 = z3.And(a == ACT_BADGE_ANSWER, open_q == 1, q1_badge[t])
        # Button answers screen_q (if badge, _resolve_ask rejects approval with badge_needed=True, still pops)
        btn_resolves_q1 = z3.And(a == ACT_BTN_REPLY, screen_q[t] == 1, q1_open[t])
        btn_resolves_q2 = z3.And(a == ACT_BTN_REPLY, screen_q[t] == 2, q2_open[t])

        # State transitions
        # q1_open
        s.add(
            q1_open[t + 1]
            == z3.If(
                z3.Or(a == ACT_ASK_REG_1, a == ACT_ASK_REG_1_BADGE),
                True,
                z3.If(
                    z3.Or(btn_resolves_q1, ir_resolves_q1, badge_resolves_q1, a == ACT_PAUSE_START),
                    False,
                    q1_open[t],
                ),
            )
        )
        # q2_open
        s.add(
            q2_open[t + 1]
            == z3.If(
                a == ACT_ASK_REG_2,
                True,
                z3.If(z3.Or(btn_resolves_q2, ir_resolves_q2, a == ACT_PAUSE_START), False, q2_open[t]),
            )
        )
        # q1_badge
        s.add(
            q1_badge[t + 1]
            == z3.If(
                a == ACT_ASK_REG_1_BADGE,
                True,
                z3.If(a == ACT_ASK_REG_1, False, q1_badge[t]),
            )
        )
        # q1_pushed / q2_pushed
        s.add(
            q1_pushed[t + 1]
            == z3.If(
                a == ACT_ASK_PUSH_1,
                True,
                z3.If(z3.Not(q1_open[t + 1]), False, q1_pushed[t]),
            )
        )
        s.add(
            q2_pushed[t + 1]
            == z3.If(
                a == ACT_ASK_PUSH_2,
                True,
                z3.If(z3.Not(q2_open[t + 1]), False, q2_pushed[t]),
            )
        )
        # newest (Python dict order)
        s.add(
            newest[t + 1]
            == z3.If(
                z3.Or(a == ACT_ASK_REG_1, a == ACT_ASK_REG_1_BADGE),
                1,
                z3.If(
                    a == ACT_ASK_REG_2,
                    2,
                    z3.If(
                        z3.And(q1_open[t + 1], z3.Not(q2_open[t + 1])),
                        1,
                        z3.If(z3.And(q2_open[t + 1], z3.Not(q1_open[t + 1])), 2, z3.If(z3.Or(q1_open[t + 1], q2_open[t + 1]), newest[t], 0)),
                    ),
                ),
            )
        )
        # screen_q (Flipper single-slot m->ask)
        s.add(
            screen_q[t + 1]
            == z3.If(
                a == ACT_ASK_PUSH_1,
                1,
                z3.If(
                    a == ACT_ASK_PUSH_2,
                    2,
                    z3.If(
                        z3.Or(
                            a == ACT_BTN_REPLY,
                            a == ACT_PAUSE_START,
                            z3.And(ir_resolves_q1, screen_q[t] == 1),
                            z3.And(ir_resolves_q2, screen_q[t] == 2),
                            z3.And(badge_resolves_q1, screen_q[t] == 1),
                        ),
                        0,
                        screen_q[t],
                    ),
                ),
            )
        )
        # paused
        s.add(paused[t + 1] == z3.If(a == ACT_PAUSE_START, True, z3.If(a == ACT_RESUME, False, paused[t])))
        # push_past_connect
        s.add(
            push_past_connect[t + 1]
            == z3.If(a == ACT_PUSH_CONNECT, True, z3.If(a == ACT_PUSH_SEND, False, push_past_connect[t]))
        )

        # Invariant violation transitions
        # INV1: host press/open_app/close_app reaches Flipper while any question is open or visible
        s.add(
            v_inv1[t + 1]
            == z3.Or(v_inv1[t], z3.And(a == ACT_HOST_PRESS, z3.Or(q1_open[t], q2_open[t], screen_q[t] != 0)))
        )
        # INV2: badge question approved by button or IR (note device.py:1193 rejects button & 1156 rejects IR)
        btn_approves_badge = z3.BoolVal(False)  # device.py:1193 returns badge_needed=True, timed_out=True
        ir_approves_badge = z3.And(a == ACT_IR_ANSWER, open_q == 1, q1_badge[t], ir_resolves_q1)
        s.add(v_inv2[t + 1] == z3.Or(v_inv2[t], btn_approves_badge, ir_approves_badge))
        # INV3: IR or badge answers a question that is NOT currently visible on the Flipper screen
        s.add(
            v_inv3[t + 1]
            == z3.Or(
                v_inv3[t],
                z3.And(ir_resolves_q1, screen_q[t] != 1),
                z3.And(ir_resolves_q2, screen_q[t] != 2),
                z3.And(badge_resolves_q1, screen_q[t] != 1),
            )
        )
        # INV4: in-flight ensure_app/push sends app_start or app_data_exchange after pause() set paused=True
        s.add(v_inv4[t + 1] == z3.Or(v_inv4[t], z3.And(a == ACT_PUSH_SEND, paused[t])))

    return s, {
        "act": act,
        "q1_open": q1_open,
        "q2_open": q2_open,
        "q1_badge": q1_badge,
        "screen_q": screen_q,
        "paused": paused,
        "v_inv1": v_inv1,
        "v_inv2": v_inv2,
        "v_inv3": v_inv3,
        "v_inv4": v_inv4,
    }


def check_z3_invariant(name: str, flag_key: str) -> tuple[bool, list[str]]:
    s, vs = build_bmc_solver()
    # Find shortest counterexample by checking k = 1..STEPS
    for k in range(1, STEPS + 1):
        s.push()
        s.add(vs[flag_key][k])
        res = s.check()
        if res == z3.sat:
            m = s.model()
            trace = []
            for t in range(k):
                a_val = m.evaluate(vs["act"][t]).as_long()
                sq = m.evaluate(vs["screen_q"][t]).as_long()
                q1 = bool(m.evaluate(vs["q1_open"][t]))
                q2 = bool(m.evaluate(vs["q2_open"][t]))
                p = bool(m.evaluate(vs["paused"][t]))
                trace.append(
                    f"  step {t + 1}: {ACT_NAMES[a_val]} "
                    f"(before: q1_open={q1}, q2_open={q2}, screen_q={sq}, paused={p})"
                )
            s.pop()
            return False, trace
        s.pop()
    return True, []


# ---------------------------------------------------------------------------
# Layer 2: Live Conformance & Counterexample Replay on real bridge.device.BridgeDevice
# ---------------------------------------------------------------------------

async def run_live_checks() -> dict[str, tuple[bool, str]]:
    from bridge import device, rpc
    from bridge.proto import flipper_pb2 as pb

    class LiveFakeFlipper:
        name = "Flipper Formal"
        device = SimpleNamespace(name="Flipper Formal", address="00:11:22:33:44:55")

        def __init__(self) -> None:
            self.client = SimpleNamespace(is_connected=True)
            self.on_event = None
            self.on_disconnect = None
            self.calls: list[tuple[str, Any]] = []
            self.pushed: list[dict[str, str]] = []
            self.screen_q: str | None = None
            self.pause_hook: Any = None

        async def close(self) -> None:
            self.client.is_connected = False
            self.calls.append(("close", None))

        async def app_start(self, name: str, args: str = "") -> None:
            self.calls.append(("app_start", name))
            if self.pause_hook:
                hook, self.pause_hook = self.pause_hook, None
                await hook()
            if self.on_event and name == device.FAP_REMOTE:
                m = pb.Main()
                m.app_state_response.state = 1
                self.on_event(m)

        async def app_exit(self) -> None:
            self.calls.append(("app_exit", None))
            if self.on_event:
                m = pb.Main()
                m.app_state_response.state = 0
                self.on_event(m)

        async def app_data_exchange(self, data: bytes) -> None:
            fields = device.decode_reply(data)
            self.pushed.append(fields)
            self.calls.append(("app_data_exchange", fields))
            if "opts" in fields:
                # Faithful to fap/bridge_msg.c:764-785: single Ask slot, overwritten on each ask
                self.screen_q = fields.get("id")

        async def press(self, key: str, long: bool = False) -> None:
            self.calls.append(("press", key))

        def reply_from_screen(self, index: int = 0, label: str = "Yes") -> None:
            qid = self.screen_q or ""
            self.screen_q = None
            if self.on_event:
                m = pb.Main()
                m.app_data_exchange_request.data = f"id={qid}\nindex={index}\nlabel={label}\n".encode()
                self.on_event(m)

    orig_connect = rpc.Flipper.connect
    results: dict[str, tuple[bool, str]] = {}

    def make_dev() -> tuple[device.BridgeDevice, LiveFakeFlipper]:
        fz = LiveFakeFlipper()

        async def fake_connect(*_a: Any, **_kw: Any) -> LiveFakeFlipper:
            fz.client.is_connected = True
            return fz

        rpc.Flipper.connect = staticmethod(fake_connect)  # type: ignore[assignment]
        return device.BridgeDevice(), fz

    try:
        # LIVE INV1: press / open_app / close_app refused while a question is open
        dev, fz = make_dev()
        t = asyncio.create_task(dev.ask("Approve?", ["Allow", "Deny"], agent="claude", project="p", timeout=5))
        while not fz.screen_q:
            await asyncio.sleep(0.01)
        blocked_all = True
        detail = "press, open_app, close_app all raised QuestionOpen with 0 injected RPC calls"
        for op_name, make_coro in (
            ("press", lambda: dev.press("ok")),
            ("open_app", lambda: dev.open_app("NFC")),
            ("close_app", lambda: dev.close_app()),
        ):
            try:
                await make_coro()
                blocked_all = False
                detail = f"REGRESSION: {op_name}() succeeded while question {fz.screen_q} was open!"
                break
            except device.QuestionOpen:
                pass
        if any(k == "press" for k, _ in fz.calls):
            blocked_all = False
            detail = f"REGRESSION: fz.press() was called while question was open: {fz.calls}"
        fz.reply_from_screen(0, "Allow")
        await t
        results["INV1_NoInjectedInputDuringOpenQuestion"] = (blocked_all, detail)

        # LIVE INV2: badge=True question cannot be approved by device button or IR answer_open()
        dev, fz = make_dev()
        t = asyncio.create_task(
            dev.ask("Dangerous rm -rf", ["Allow"], agent="claude", project="p", timeout=5, badge=True)
        )
        while not fz.screen_q:
            await asyncio.sleep(0.01)
        ir_res = dev.answer_open(0, via="ir")
        fz.reply_from_screen(0, device.BADGE_OPTION)
        res = await t
        ok_inv2 = (ir_res is None) and bool(res.get("badge_needed")) and bool(res.get("timed_out")) and res.get("index") == -1
        results["INV2_BadgeNeverApprovedByButtonOrIR"] = (
            ok_inv2,
            f"ir_res={ir_res!r}, button_reply={res!r}",
        )

        # LIVE INV3: Replay Z3 counterexample — Q1 (badge) overwritten by Q2, Q2 answered, then badge_answer()
        dev, fz = make_dev()
        t1 = asyncio.create_task(
            dev.ask("Risky Q1", ["Allow"], agent="claude", project="p1", timeout=5, badge=True)
        )
        while not fz.screen_q:
            await asyncio.sleep(0.01)
        q1_id = fz.screen_q
        t2 = asyncio.create_task(dev.ask("Benign Q2", ["Yes", "No"], agent="claude", project="p2", timeout=5))
        while fz.screen_q == q1_id:
            await asyncio.sleep(0.01)
        # Q2 overwrote Q1 on Flipper's single-slot screen; user answers Q2 via button
        fz.reply_from_screen(0, "Yes")
        await t2
        # Flipper screen now shows NO question (screen_q is None), yet Q1 is still in dev._asks!
        screen_before_tap = fz.screen_q
        approved_invisible = dev.badge_answer(via="badge")
        r1 = await t1 if approved_invisible else None
        if not approved_invisible:
            t1.cancel()
            try:
                await t1
            except asyncio.CancelledError:
                pass
        ok_inv3 = not approved_invisible
        results["INV3_OnlyVisibleQuestionAnswered"] = (
            ok_inv3,
            f"screen_q={screen_before_tap!r}, badge_answer() returned {approved_invisible!r}, Q1 resolved={r1!r}",
        )

        # LIVE INV4: Replay Z3 counterexample — pause() runs while push()/ensure_app() is mid-flight
        dev, fz = make_dev()
        paused_before_exchange = False
        exchange_while_paused = False

        async def trigger_pause_mid_start() -> None:
            nonlocal paused_before_exchange
            dev.paused = True  # exact first line of pause() [device.py:583], which holds no _lock
            paused_before_exchange = True

        fz.pause_hook = trigger_pause_mid_start
        await dev.push({"op": "show", "sid": "claude:p", "title": "Race"})
        # Check if app_data_exchange ran AFTER dev.paused became True
        exchange_while_paused = paused_before_exchange and any(
            k == "app_data_exchange" and payload.get("title") == "Race" for k, payload in fz.calls
        )
        ok_inv4 = not exchange_while_paused
        results["INV4_PausedNeverStartsOrExchanges"] = (
            ok_inv4,
            f"paused_mid_ensure_app={paused_before_exchange}, sent_exchange_while_paused={exchange_while_paused}",
        )
    finally:
        rpc.Flipper.connect = orig_connect  # type: ignore[assignment]

    return results


def main() -> None:
    print(f"Z3 version: {z3.get_version_string()} | BMC bound: K={STEPS} steps | Target: bridge/device.py + fap/bridge_msg.c")
    print("=" * 88)

    specs = [
        (
            "INV1_NoInjectedInputDuringOpenQuestion",
            "v_inv1",
            "press/open_app/close_app never reaches the Flipper while a question is open",
        ),
        (
            "INV2_BadgeNeverApprovedByButtonOrIR",
            "v_inv2",
            "a badge=True question is never approved by a Flipper button or IR remote",
        ),
        (
            "INV3_OnlyVisibleQuestionAnswered",
            "v_inv3",
            "answer_open()/badge_answer() never resolves a question no longer on the Flipper screen",
        ),
        (
            "INV4_PausedNeverStartsOrExchanges",
            "v_inv4",
            "no in-flight push()/ensure_app() sends app_data_exchange after pause() sets paused=True",
        ),
    ]

    live = asyncio.run(run_live_checks())
    any_failed = False

    for name, flag, desc in specs:
        z3_ok, trace = check_z3_invariant(name, flag)
        live_ok, live_detail = live[name]
        status = "PASS" if (z3_ok and live_ok) else "FAIL"
        if status == "FAIL":
            any_failed = True
        print(f"[{status}] {name}")
        print(f"  Property : {desc}")
        print(f"  Z3 BMC   : {'UNSAT (holds for all traces <= ' + str(STEPS) + ' steps)' if z3_ok else 'SAT (counterexample found)'}")
        if trace:
            for line in trace:
                print(line)
        print(f"  Live code: {'PASS' if live_ok else 'FAIL'} ({live_detail})")
        print()

    sys.exit(2 if any_failed else 0)


if __name__ == "__main__":
    main()
