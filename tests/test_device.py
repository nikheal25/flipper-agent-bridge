"""device.BridgeDevice over a FakeFlipper: message encoding, sessions, ask/answer matching, recovery."""

from __future__ import annotations

import asyncio
import logging

import pytest
from conftest import FakeFlipper, until_pushed

from bridge import device, rpc
from bridge.device import BridgeDevice, decode_reply, encode_message
from bridge.proto import flipper_pb2 as pb

# ---- wire format ---------------------------------------------------------------------------


def test_encode_message_escapes_newlines_and_pipes_and_skips_empty():
    out = encode_message(
        {"op": "show", "title": "a\nb", "opts": ["x|y", "z", 3], "body": "", "sid": None, "n": 0}
    )
    assert out == b"op=show\ntitle=a\\nb\nopts=x/y|z|3\nn=0\n"


def test_decode_reply_round_trip_and_tolerance():
    fields = {"id": "req_abc123", "index": "1", "label": "Deny", "note": "a=b=c"}
    assert decode_reply(encode_message(fields)) == fields
    assert decode_reply(b"garbage line\nindex=0\n\n") == {"index": "0"}
    assert decode_reply(b"") == {}
    assert decode_reply(b"\xff\xfe=x\n")["��"] == "x"  # bad bytes replaced, never raised


def test_make_sid_truncates():
    assert BridgeDevice.make_sid("claude", "flipper-agent-bridge") == "claude:flipper-agent-bridge"
    assert BridgeDevice.make_sid("a" * 20, "p" * 30) == "a" * 12 + ":" + "p" * 24


# ---- notify / sessions ---------------------------------------------------------------------


async def test_notify_starts_app_stores_session_and_pushes_show(dev: BridgeDevice, fake_fz: FakeFlipper):
    r = await dev.notify("Build done", "all green", state="done", agent="claude", project="api")
    assert r == {"shown": True, "sid": "claude:api"}
    assert fake_fz.app_starts() == [("app_start", device.FAP_REMOTE, "RPC")]
    assert fake_fz.pushed == [
        {
            "op": "show",
            "sid": "claude:api",
            "agent": "claude",
            "project": "api",
            "state": "done",
            "title": "Build done",
            "body": "all green",
        }
    ]
    assert dev.sessions == {
        "claude:api": {
            "agent": "claude",
            "project": "api",
            "state": "done",
            "title": "Build done",
            "body": "all green",
        }
    }
    assert dev.app_running and dev.connected and dev._synced
    assert dev.list_sessions() == [{"sid": "claude:api", **dev.sessions["claude:api"]}]


@pytest.mark.parametrize("state", ["ask", "bogus", ""])
async def test_notify_normalizes_invalid_states_to_running(dev: BridgeDevice, fake_fz: FakeFlipper, state):
    await dev.notify("t", state=state, agent="a", project="p")
    assert fake_fz.pushed[-1]["state"] == "running"


async def test_notify_truncates_and_honours_explicit_sid(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("T" * 80, "B" * 900, agent="a" * 20, project="p" * 40, sid="custom:sid")
    m = fake_fz.pushed[-1]
    assert m["sid"] == "custom:sid"
    assert (len(m["title"]), len(m["body"]), len(m["agent"]), len(m["project"])) == (60, 600, 12, 24)


async def test_notify_quiet_flag_reaches_the_app(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("Running", "make test", agent="a", project="p", quiet=True)
    assert fake_fz.pushed[-1]["quiet"] == "1"
    await dev.notify("Done", agent="a", project="p")
    assert "quiet" not in fake_fz.pushed[-1]
    assert dev.sessions["a:p"]["title"] == "Done"  # the session itself never stores the flag
    assert "quiet" not in dev.sessions["a:p"]


async def test_sessions_are_capped_at_eight(dev: BridgeDevice, fake_fz: FakeFlipper):
    for i in range(9):
        await dev.notify("t", agent="a", project=f"p{i}")
    assert len(dev.sessions) == 8
    assert "a:p0" not in dev.sessions and "a:p8" in dev.sessions


async def test_second_push_does_not_restart_app(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("one", agent="a", project="p")
    await dev.notify("two", agent="a", project="p")
    assert len(fake_fz.app_starts()) == 1
    assert [m["title"] for m in fake_fz.pushed] == ["one", "two"]


# ---- ask -----------------------------------------------------------------------------------


async def test_ask_pushes_opts_and_resolves_on_matching_id(dev: BridgeDevice, fake_fz: FakeFlipper):
    task = asyncio.create_task(
        dev.ask("Deploy?", ["Yes", "No"], body="to prod", agent="claude", project="api")
    )
    msg = await until_pushed(fake_fz, lambda m: "opts" in m)
    assert msg["op"] == "show" and msg["sid"] == "claude:api" and msg["state"] == "ask"
    assert msg["title"] == "Deploy?" and msg["body"] == "to prod"
    assert msg["opts"] == "Yes|No"
    assert msg["id"].startswith("req_") and len(msg["id"]) == 10
    assert msg["id"] in dev._asks

    fake_fz.emit_reply(id=msg["id"], index=1, label="No")
    r = await asyncio.wait_for(task, 1)
    assert r["id"] == msg["id"] and r["index"] == 1 and r["label"] == "No" and r["timed_out"] is False
    assert isinstance(r["elapsed_ms"], int)
    assert dev._asks == {}
    assert dev.sessions["claude:api"] == {
        "agent": "claude",
        "project": "api",
        "state": "running",
        "title": "Answered",
        "body": "No",
    }


async def test_ask_dismissed_with_back(dev: BridgeDevice, fake_fz: FakeFlipper):
    task = asyncio.create_task(dev.ask("Q", ["A"], agent="a", project="p"))
    msg = await until_pushed(fake_fz, lambda m: "opts" in m)
    fake_fz.emit_reply(id=msg["id"], index=-1)
    r = await asyncio.wait_for(task, 1)
    assert r["index"] == -1 and r["label"] is None and r["timed_out"] is False
    assert dev.sessions["a:p"]["title"] == "Dismissed" and dev.sessions["a:p"]["body"] == "Back pressed"


async def test_ask_option_limits(dev: BridgeDevice, fake_fz: FakeFlipper):
    task = asyncio.create_task(dev.ask("Q", ["x" * 30, "b", "c", "d", "e"], agent="a", project="p"))
    msg = await until_pushed(fake_fz, lambda m: "opts" in m)
    assert msg["opts"] == "x" * 24 + "|b|c|d"
    fake_fz.emit_reply(id=msg["id"], index=0, label="x" * 24)
    await asyncio.wait_for(task, 1)

    task = asyncio.create_task(dev.ask("Q", [], agent="a", project="p"))
    msg = await until_pushed(fake_fz, lambda m: m.get("opts") == "OK")
    fake_fz.emit_reply(id=msg["id"], index=0, label="OK")
    await asyncio.wait_for(task, 1)


async def test_reply_with_unknown_id_is_never_attributed(dev: BridgeDevice, fake_fz: FakeFlipper):
    t1 = asyncio.create_task(dev.ask("Q1", ["A", "B"], agent="a", project="one"))
    m1 = await until_pushed(fake_fz, lambda m: m.get("title") == "Q1")
    t2 = asyncio.create_task(dev.ask("Q2", ["C", "D"], agent="a", project="two"))
    m2 = await until_pushed(fake_fz, lambda m: m.get("title") == "Q2")
    assert set(dev._asks) == {m1["id"], m2["id"]}

    fake_fz.emit_reply(id="req_000000", index=0, label="A")  # stale id from an earlier question
    fake_fz.emit_reply(index=0, label="A")  # no id while two questions are open: ambiguous
    await asyncio.sleep(0.01)
    assert not t1.done() and not t2.done()
    assert set(dev._asks) == {m1["id"], m2["id"]}

    fake_fz.emit_reply(id=m2["id"], index=1, label="D")
    r2 = await asyncio.wait_for(t2, 1)
    assert (r2["index"], r2["label"]) == (1, "D")
    assert not t1.done()
    fake_fz.emit_reply(id=m1["id"], index=0, label="A")
    r1 = await asyncio.wait_for(t1, 1)
    assert (r1["index"], r1["label"]) == (0, "A")


async def test_reply_without_id_resolves_the_only_open_question(dev: BridgeDevice, fake_fz: FakeFlipper):
    task = asyncio.create_task(dev.ask("Q", ["A", "B"], agent="a", project="p"))
    msg = await until_pushed(fake_fz, lambda m: "opts" in m)
    fake_fz.emit_reply(index=1, label="B")
    r = await asyncio.wait_for(task, 1)
    assert r["id"] == msg["id"] and r["index"] == 1


async def test_ask_timeout_puts_the_row_back_quietly(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("Working", "cd api", "running", "claude", "api", ctx_pct="12")
    r = await dev.ask("Merge?", ["Yes", "No"], agent="claude", project="api", timeout=0.05)
    assert r == {"id": r["id"], "index": -1, "label": None, "timed_out": True}
    assert r["id"].startswith("req_")
    last = fake_fz.pushed[-1]
    assert last["op"] == "show" and last["sid"] == "claude:api" and last["quiet"] == "1"
    assert (last["title"], last["body"], last["state"], last["ctx_pct"]) == (
        "Working",
        "cd api",
        "running",
        "12",
    )
    assert "opts" not in last and "id" not in last
    assert dev._asks == {}
    assert dev.sessions["claude:api"]["state"] == "running"


async def test_ask_timeout_on_a_new_row_pushes_nothing_more(dev: BridgeDevice, fake_fz: FakeFlipper):
    r = await dev.ask("Merge?", ["Yes", "No"], agent="claude", project="api", timeout=0.05)
    assert r["timed_out"] is True
    assert fake_fz.pushed[-1]["opts"] == "Yes|No"  # the question was the last thing sent
    assert dev.sessions["claude:api"]["state"] == "ask"  # until the next message replaces it


async def test_show_during_a_question_waits_until_it_is_over(dev: BridgeDevice, fake_fz: FakeFlipper):
    """The terminal's own prompt (Notification permission_prompt) arrives while the Flipper asks:
    pushing it would take the buttons off the screen, so it is held and shown after the timeout."""
    task = asyncio.ensure_future(
        dev.ask("Allow Bash?", ["Allow", "Deny"], agent="claude", project="api", timeout=0.2)
    )
    await asyncio.sleep(0.02)
    r = await dev.notify("Needs you", "Allow Bash?", "idle", "claude", "api")
    assert r == {"shown": False, "sid": "claude:api", "deferred": True}
    assert fake_fz.pushed[-1]["opts"] == "Allow|Deny"  # nothing pushed over the question
    assert dev.ask_open("claude:api")
    r = await task
    assert r["timed_out"] is True
    last = fake_fz.pushed[-1]
    assert (last["title"], last["state"]) == ("Needs you", "idle") and "opts" not in last
    assert not dev.ask_open("claude:api") and dev._after_ask == {}


async def test_answer_drops_what_arrived_during_the_question(dev: BridgeDevice, fake_fz: FakeFlipper):
    task = asyncio.ensure_future(
        dev.ask("Allow Bash?", ["Allow", "Deny"], agent="claude", project="api", timeout=1)
    )
    await asyncio.sleep(0.02)
    await dev.notify("Needs you", "Allow Bash?", "idle", "claude", "api")
    req_id = fake_fz.pushed[-1]["id"]
    fake_fz.emit_reply(id=req_id, index="0", label="Allow")
    r = await task
    assert r["label"] == "Allow" and dev._after_ask == {}
    assert fake_fz.pushed[-1]["id"] == req_id  # the held show was never sent
    assert dev.sessions["claude:api"]["title"] == "Answered"


async def test_cancelled_ask_takes_the_question_off_the_screen(dev: BridgeDevice, fake_fz: FakeFlipper):
    """The hook that asked is killed (the question was answered on the computer): the row goes
    back to what it showed, quietly, and the buttons go with the show message."""
    await dev.notify("Working", "cd api", "running", "claude", "api")
    task = asyncio.ensure_future(
        dev.ask("Allow Bash?", ["Allow", "Deny"], agent="claude", project="api", timeout=5)
    )
    await asyncio.sleep(0.02)
    await dev.notify("Needs you", "Allow Bash?", "idle", "claude", "api")  # held
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    last = fake_fz.pushed[-1]
    assert (last["title"], last["state"], last["quiet"]) == ("Working", "running", "1") and "opts" not in last
    assert dev._asks == {} and dev._after_ask == {} and not dev.ask_open("claude:api")


# ---- remove --------------------------------------------------------------------------------


async def test_remove_pushes_remove_and_forgets_session(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("t", agent="a", project="p")
    r = await dev.remove(agent="a", project="p")
    assert r == {"removed": "a:p"}
    assert fake_fz.pushed[-1] == {"op": "remove", "sid": "a:p"}
    assert dev.sessions == {}


async def test_remove_fails_open_when_device_is_gone(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("t", agent="a", project="p")
    fake_fz.exchange_outcomes = [rpc.Disconnected("gone"), rpc.Disconnected("still gone")]
    assert await dev.remove(agent="a", project="p") == {"removed": "a:p"}
    assert dev.sessions == {}


# ---- session identity (opaque sid, first project wins) -------------------------------------


async def test_a_session_keeps_its_first_project_when_cwd_changes(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("Session open", agent="claude", project="flipper-agent-bridge", sid="claude:1a2b3c4d")
    await dev.notify("Running", "make", agent="claude", project="fap", sid="claude:1a2b3c4d", quiet=True)
    await dev.notify("Done", state="done", agent="claude", project="fap", sid="claude:1a2b3c4d")
    assert list(dev.sessions) == ["claude:1a2b3c4d"], "one row, no phantom 'claude:fap'"
    assert dev.sessions["claude:1a2b3c4d"]["project"] == "flipper-agent-bridge"
    assert dev.sessions["claude:1a2b3c4d"]["state"] == "done"
    assert {m["project"] for m in fake_fz.pushed} == {"flipper-agent-bridge"}
    r = await dev.remove(agent="claude", project="fap", sid="claude:1a2b3c4d")
    assert r == {"removed": "claude:1a2b3c4d"} and dev.sessions == {}
    assert fake_fz.pushed[-1] == {"op": "remove", "sid": "claude:1a2b3c4d"}


async def test_an_empty_first_project_is_filled_in_later(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("t", agent="claude", project="", sid="claude:x")
    await dev.notify("t", agent="claude", project="api", sid="claude:x")
    await dev.notify("t", agent="claude", project="sub", sid="claude:x")
    assert dev.sessions["claude:x"]["project"] == "api"


async def test_the_first_agent_is_kept_too(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("t", agent="cursor", project="p", sid="cursor:abc")
    await dev.notify("t", agent="agent", project="p", sid="cursor:abc")
    assert dev.sessions["cursor:abc"]["agent"] == "cursor" and fake_fz.pushed[-1]["agent"] == "cursor"


async def test_ask_on_a_session_row_keeps_its_project(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("open", agent="claude", project="api", sid="claude:s1")
    r = await dev.ask(
        "Allow?", ["Allow", "Deny"], agent="claude", project="sub", sid="claude:s1", timeout=0.05
    )
    assert r["timed_out"] and list(dev.sessions) == ["claude:s1"]
    assert {m["project"] for m in fake_fz.pushed} == {"api"}


async def test_a_call_without_sid_lands_on_the_matching_session_row(dev: BridgeDevice, fake_fz: FakeFlipper):
    """MCP tools know agent + project, not the session: they reuse the hook's row, not a new one."""
    await dev.notify("open", agent="claude", project="api", sid="claude:s1")
    r = await dev.notify("From MCP", agent="claude", project="api")
    assert r["sid"] == "claude:s1" and list(dev.sessions) == ["claude:s1"]
    r = await dev.notify("other", agent="codex", project="api")
    assert r["sid"] == "codex:api"
    assert await dev.remove(agent="claude", project="api") == {"removed": "claude:s1"}


# ---- replay after app restart --------------------------------------------------------------


async def test_app_restart_replays_other_sessions_first(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("A title", "a body", agent="claude", project="alpha")
    await dev.notify("B title", agent="codex", project="beta")
    fake_fz.pushed.clear()

    fake_fz.emit_app_state(False)  # user closed the app on the Flipper
    assert dev.app_running is False

    await dev.notify("B again", agent="codex", project="beta")
    assert len(fake_fz.app_starts()) == 2
    assert [m["sid"] for m in fake_fz.pushed] == ["claude:alpha", "codex:beta"]
    assert fake_fz.pushed[0] == {  # a sync, not news: quiet, so no buzz and no screen change
        "op": "show",
        "sid": "claude:alpha",
        "agent": "claude",
        "project": "alpha",
        "state": "running",
        "title": "A title",
        "body": "a body",
        "quiet": "1",
    }
    assert fake_fz.pushed[1]["title"] == "B again" and "quiet" not in fake_fz.pushed[1]

    fake_fz.pushed.clear()
    await dev.notify("B third", agent="codex", project="beta")  # synced again: no replay
    assert [m["title"] for m in fake_fz.pushed] == ["B third"]


async def test_synced_reset_replays_on_next_push(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("one", agent="a", project="p1")
    await dev.notify("two", agent="a", project="p2")
    await dev.notify("three", agent="a", project="p3")
    fake_fz.pushed.clear()
    dev._synced = False
    await dev.push({"op": "show", "sid": "a:p2", "title": "two again"})
    assert [m["sid"] for m in fake_fz.pushed] == ["a:p1", "a:p3", "a:p2"]
    assert [m.get("quiet") for m in fake_fz.pushed] == ["1", "1", None]
    assert fake_fz.pushed[-1]["title"] == "two again"
    assert dev._synced


# ---- ensure_app ----------------------------------------------------------------------------


async def test_ensure_app_retries_while_system_locked(dev: BridgeDevice, fake_fz: FakeFlipper):
    fake_fz.app_start_outcomes = [
        rpc.RpcError(pb.ERROR_APP_SYSTEM_LOCKED, 1),
        rpc.RpcError(pb.ERROR_BUSY, 2),
        None,
    ]
    await dev.ensure_app()
    assert fake_fz.app_starts() == [("app_start", device.FAP_REMOTE, "RPC")] * 3
    assert dev.app_running is True and dev._synced is False


async def test_ensure_app_gives_up_after_ten_locked(dev: BridgeDevice, fake_fz: FakeFlipper):
    fake_fz.app_start_outcomes = [rpc.RpcError(pb.ERROR_APP_SYSTEM_LOCKED, i) for i in range(10)]
    with pytest.raises(RuntimeError, match="another app is open"):
        await dev.ensure_app()
    assert len(fake_fz.app_starts()) == 10
    assert dev.app_running is False


async def test_ensure_app_closes_a_ghost_app_with_long_back(dev: BridgeDevice, fake_fz: FakeFlipper):
    # five lock errors, then the start succeeds: the daemon must have tried AppExit and a long Back
    fake_fz.app_start_outcomes = [rpc.RpcError(pb.ERROR_APP_SYSTEM_LOCKED, i) for i in range(5)]
    await dev.ensure_app()
    assert len(fake_fz.app_starts()) == 6
    assert ("press", "back", True) in fake_fz.calls
    assert ("app_exit",) in fake_fz.calls
    assert dev.app_running is True


async def test_ensure_app_walks_out_only_an_agents_app(dev: BridgeDevice, fake_fz: FakeFlipper, monkeypatch):
    """After the long Back, short Backs follow only when an agent's app was left open past its
    time (busy_until set). An app the owner opened by hand gets the long Back and nothing more."""
    real_sleep = asyncio.sleep
    monkeypatch.setattr(device.asyncio, "sleep", lambda s: real_sleep(0))
    fake_fz.locked = True
    fake_fz.app_start_outcomes = [rpc.RpcError(pb.ERROR_APP_SYSTEM_LOCKED, i) for i in range(5)]
    await dev.ensure_app()  # the owner's app: no walk
    assert [c for c in fake_fz.calls if c[0] == "press"] == [("press", "back", True)]

    dev.app_running = False
    fake_fz.calls.clear()
    dev.busy_until = 1.0  # an agent's time ran out long ago
    fake_fz.app_start_outcomes = [rpc.RpcError(pb.ERROR_APP_SYSTEM_LOCKED, i) for i in range(5)]
    await dev.ensure_app()
    presses = [c for c in fake_fz.calls if c[0] == "press"]
    assert presses[0] == ("press", "back", True) and ("press", "left", False) in presses
    assert ("press", "ok", False) not in presses and dev.busy_until == 0.0


async def test_ensure_app_invalid_parameters_means_not_installed(dev: BridgeDevice, fake_fz: FakeFlipper):
    fake_fz.app_start_outcomes = [rpc.RpcError(pb.ERROR_INVALID_PARAMETERS, 1)]
    with pytest.raises(RuntimeError, match="install"):
        await dev.ensure_app()
    assert len(fake_fz.app_starts()) == 1


async def test_ensure_app_propagates_other_errors(dev: BridgeDevice, fake_fz: FakeFlipper):
    fake_fz.app_start_outcomes = [rpc.RpcError(pb.ERROR_APP_CANT_START, 1)]
    with pytest.raises(rpc.RpcError) as ei:
        await dev.ensure_app()
    assert ei.value.name == "ERROR_APP_CANT_START"


# ---- push recovery -------------------------------------------------------------------------


async def test_push_restarts_app_on_app_not_running(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("one", agent="a", project="p")
    fake_fz.exchange_outcomes = [rpc.RpcError(pb.ERROR_APP_NOT_RUNNING, 5)]
    await dev.notify("two", agent="a", project="p")
    assert len(fake_fz.app_starts()) == 2
    assert fake_fz.pushed[-1]["title"] == "two"


async def test_push_reconnects_after_link_drop(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("one", agent="a", project="p")
    fake_fz.exchange_outcomes = [rpc.Disconnected("link dropped")]
    await dev.notify("two", agent="a", project="p")
    assert fake_fz.close_calls == 1 and fake_fz.connect_calls == 2
    assert len(fake_fz.app_starts()) == 2
    assert fake_fz.on_event == dev._on_event  # re-wired on the new link
    assert fake_fz.pushed[-1]["title"] == "two" and dev.connected


async def test_push_gives_up_after_second_timeout(dev: BridgeDevice, fake_fz: FakeFlipper):
    fake_fz.exchange_outcomes = [rpc.Timeout(1, 5.0), rpc.Timeout(2, 5.0)]
    with pytest.raises(rpc.Timeout):
        await dev.notify("t", agent="a", project="p")


# ---- disconnect / app closed fail open questions ------------------------------------------


async def test_disconnect_fails_open_asks(dev: BridgeDevice, fake_fz: FakeFlipper):
    task = asyncio.create_task(dev.ask("Q", ["A", "B"], agent="a", project="p"))
    await until_pushed(fake_fz, lambda m: "opts" in m)
    await dev.disconnect()
    with pytest.raises(RuntimeError, match="link dropped"):
        await asyncio.wait_for(task, 1)
    assert fake_fz.close_calls == 1
    assert dev.fz is None and not dev.connected and not dev.app_running and not dev._synced
    assert dev._asks == {}


async def test_app_closed_event_fails_open_asks(dev: BridgeDevice, fake_fz: FakeFlipper):
    task = asyncio.create_task(dev.ask("Q", ["A", "B"], agent="a", project="p"))
    await until_pushed(fake_fz, lambda m: "opts" in m)
    fake_fz.emit_app_state(False)
    with pytest.raises(RuntimeError, match="app closed"):
        await asyncio.wait_for(task, 1)
    assert dev.app_running is False and dev._asks == {}


# ---- the rest of the surface ----------------------------------------------------------------


async def test_status_before_and_after_connect(dev: BridgeDevice, fake_fz: FakeFlipper):
    assert await dev.status() == {
        "connected": False,
        "flipper": None,
        "address": None,
        "app_running": False,
        "open_questions": 0,
        "sessions": [],
        "link": "idle",  # not needed yet: nothing is wrong
        "up_for_s": None,
        "down_for_s": None,
        "down_since": None,
        "last_connected": None,
        "attempts": 0,
        "next_try_in_s": None,
        "last_error": None,
        "hint": None,
    }
    await dev.notify("t", agent="a", project="p")
    s = await dev.status()
    assert s["link"] == "up" and s["up_for_s"] == 0 and s["last_connected"] and s["hint"] is None
    assert s["connected"] and s["flipper"] == "Flipper Test" and s["address"] == "00:11:22:33:44:55"
    assert s["app_running"] and s["open_questions"] == 0 and [x["sid"] for x in s["sessions"]] == ["a:p"]


async def test_ping_and_alert_connect_but_do_not_start_app(dev: BridgeDevice, fake_fz: FakeFlipper):
    assert await dev.ping() == 1.5
    await dev.alert()
    assert fake_fz.calls == [("ping",), ("alert",)]
    assert dev.connected and not dev.app_running


async def test_screenshot_streams_one_frame_then_stops(dev: BridgeDevice, fake_fz: FakeFlipper):
    fake_fz.frame = bytes(range(256)) * 4
    assert await dev.screenshot() == fake_fz.frame
    kinds = [c[1] for c in fake_fz.calls if c[0] == "request"]
    assert kinds == ["gui_start_screen_stream_request", "gui_stop_screen_stream_request"]
    assert dev._frames.empty()


async def test_install_exits_running_app_then_uploads(dev: BridgeDevice, fake_fz: FakeFlipper, tmp_path):
    await dev.notify("t", agent="a", project="p")
    fap = tmp_path / "agent_bridge.fap"
    fap.write_bytes(b"FAP!" * 10)
    r = await dev.install(str(fap))
    assert r == {"installed": device.FAP_REMOTE, "bytes": 40, "md5": fake_fz.md5}
    kinds = [c[0] for c in fake_fz.calls]
    assert (
        kinds.index("storage_md5")  # the device's copy is checked first
        < kinds.index("app_exit")
        < kinds.index("storage_mkdir")
        < kinds.index("storage_write")
        < len(kinds) - 1 - kinds[::-1].index("storage_md5")  # and verified after the write
    )
    assert ("storage_mkdir", "/ext/apps/Tools") in fake_fz.calls
    assert ("storage_write", device.FAP_REMOTE, b"FAP!" * 10) in fake_fz.calls
    assert dev.app_running is False  # the next push starts the new copy


async def test_install_without_running_app_does_not_exit(dev: BridgeDevice, fake_fz: FakeFlipper, tmp_path):
    fap = tmp_path / "x.fap"
    fap.write_bytes(b"\x00")
    r = await dev.install(str(fap))
    assert r["bytes"] == 1
    assert ("app_exit",) not in fake_fz.calls
    assert ("storage_write", device.FAP_REMOTE, b"\x00") in fake_fz.calls


async def test_install_tolerates_app_exit_error(dev: BridgeDevice, fake_fz: FakeFlipper, tmp_path):
    await dev.notify("t", agent="a", project="p")
    fake_fz.app_exit_outcomes = [rpc.RpcError(pb.ERROR_APP_NOT_RUNNING, 9)]
    fap = tmp_path / "x.fap"
    fap.write_bytes(b"\x01\x02")
    assert (await dev.install(str(fap)))["bytes"] == 2
    assert ("app_exit",) in fake_fz.calls and (
        "storage_write",
        device.FAP_REMOTE,
        b"\x01\x02",
    ) in fake_fz.calls
    assert dev.app_running is False


async def test_press_goes_through_the_link(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.press("down")
    assert fake_fz.calls[-1] == ("press", "down", False)


# ---- meta (stats line) ------------------------------------------------------------------------


async def test_notify_meta_is_sanitised_sticky_and_omitted_when_empty(
    dev: BridgeDevice, fake_fz: FakeFlipper
):
    await dev.notify("Working", agent="claude", project="api")
    assert "meta" not in fake_fz.pushed[-1] and "meta" not in dev.sessions["claude:api"]
    await dev.notify("Working", agent="claude", project="api", meta="ctx 48k | opus")
    assert fake_fz.pushed[-1]["meta"] == "ctx 48k opus"  # pipes become spaces, runs collapse
    await dev.notify("Reading", agent="claude", project="api")  # no meta: the last one sticks
    assert fake_fz.pushed[-1]["meta"] == "ctx 48k opus"
    assert dev.list_sessions()[0]["meta"] == "ctx 48k opus"
    await dev.notify("x", agent="claude", project="api", meta="a\nb\tc" + "é" * 3 + "z" * 60)
    m = fake_fz.pushed[-1]["meta"]
    assert len(m) <= 32 and "\n" not in m and "é" not in m and m.startswith("a b c")
    await dev.notify("x", agent="claude", project="api", meta=12345)  # type: ignore[arg-type]
    assert fake_fz.pushed[-1]["meta"].startswith("a b c")  # garbage ignored, previous kept
    await dev.ask("Q?", ["Yes"], agent="claude", project="api", timeout=0.2)
    assert fake_fz.pushed[-1]["meta"].startswith("a b c")  # questions keep the session meta


async def test_install_skips_an_identical_build(dev: BridgeDevice, fake_fz: FakeFlipper, tmp_path):
    """The device's md5 is asked first: the same build is not written again (a `flipper-bridge setup` rerun)."""
    import hashlib

    await dev.notify("t", agent="a", project="p")
    fap = tmp_path / "agent_bridge.fap"
    fap.write_bytes(b"FAP!" * 10)
    fake_fz.md5 = hashlib.md5(b"FAP!" * 10).hexdigest()
    r = await dev.install(str(fap))
    assert r == {"installed": device.FAP_REMOTE, "bytes": 40, "unchanged": True}
    kinds = [c[0] for c in fake_fz.calls]
    assert "storage_write" not in kinds and "app_exit" not in kinds and dev.app_running


async def test_open_app_hands_the_flipper_to_the_agent(dev: BridgeDevice, fake_fz: FakeFlipper):
    """open_app closes ours and starts the named app; while in use nothing is pushed (rows are kept
    and replayed later), a question is not shown, and ensure_app refuses to take the screen back."""
    await dev.notify("Working", "x", "running", "claude", "api")
    await dev.open_app("Infrared", "", 5)
    assert ("app_exit",) in fake_fz.calls and ("app_start", "Infrared", "") in fake_fz.calls
    assert dev.in_use and not dev.app_running
    n = len(fake_fz.pushed)
    await dev.notify("Bash", "> ls", "running", "claude", "api")  # remembered, not sent
    assert len(fake_fz.pushed) == n and dev.sessions["claude:api"]["title"] == "Bash"
    r = await dev.ask("Allow?", ["Yes", "No"], agent="claude", project="api", timeout=0.05)
    assert r["timed_out"] is True and r.get("busy") is True and len(fake_fz.pushed) == n
    with pytest.raises(RuntimeError, match="in use"):
        await dev.ensure_app()
    await dev.open_app("NFC", "", 0)  # a second app while in use: fine, minutes clamp to 1
    assert ("app_start", "NFC", "") in fake_fz.calls
    await dev.close_app()
    assert not dev.in_use and dev.app_running
    assert fake_fz.pushed[-1]["title"] == "Bash" and fake_fz.pushed[-1]["quiet"] == "1"  # replayed


async def test_close_app_walks_out_with_short_backs(dev: BridgeDevice, fake_fz: FakeFlipper, monkeypatch):
    """A screen that ignores AppExit and a long Back (the Sub-GHz scan) is left with short Backs:
    close_app presses Back until the Flipper says no app is open, then brings ours back."""
    real_sleep = asyncio.sleep
    monkeypatch.setattr(device.asyncio, "sleep", lambda s: real_sleep(0))
    await dev.open_app("Sub-GHz", "", 5)
    fake_fz.locked = True
    presses: list[tuple[str, bool]] = []

    async def press(key: str, long: bool = False) -> None:
        presses.append((key, long))
        if presses.count(("back", False)) == 2:  # scan -> menu -> desktop; Left does nothing there
            fake_fz.locked = False

    monkeypatch.setattr(fake_fz, "press", press)
    await dev.close_app()
    assert presses == [("back", False), ("left", False), ("back", False)]
    assert not dev.in_use and dev.app_running


async def test_close_app_answers_an_exit_dialog_with_left(
    dev: BridgeDevice, fake_fz: FakeFlipper, monkeypatch
):
    """A screen with unsaved results answers Back with an "Exit?" dialog (Left = Exit, Back = Stay):
    close_app presses Left after Back, so it gets out, and it never presses OK."""
    real_sleep = asyncio.sleep
    monkeypatch.setattr(device.asyncio, "sleep", lambda s: real_sleep(0))
    await dev.open_app("Sub-GHz", "", 5)
    fake_fz.locked = True
    screen = ["results"]  # results -> dialog -> menu -> desktop
    presses: list[str] = []

    async def press(key: str, long: bool = False) -> None:
        presses.append(key)
        if screen[0] == "results" and key == "back":
            screen[0] = "dialog"
        elif screen[0] == "dialog":
            screen[0] = "menu" if key == "left" else "results"
        elif screen[0] == "menu" and key == "back":
            fake_fz.locked = False

    monkeypatch.setattr(fake_fz, "press", press)
    await dev.close_app()
    assert not fake_fz.locked and dev.app_running and "ok" not in presses
    assert presses == ["back", "left", "back"]
    assert ("back", True) in device.CLOSE_KEYS and all(k != "ok" for k, _ in device.CLOSE_KEYS)


async def test_open_app_unknown_name_and_busy_screen(dev: BridgeDevice, fake_fz: FakeFlipper):
    fake_fz.app_start_outcomes = [rpc.RpcError(pb.ERROR_INVALID_PARAMETERS, 1)]
    with pytest.raises(RuntimeError, match="no Flipper app called"):
        await dev.open_app("Nope")
    assert not dev.in_use
    fake_fz.app_start_outcomes = [rpc.RpcError(pb.ERROR_APP_SYSTEM_LOCKED, 1)] * 3 + [None]
    await dev.open_app("Infrared")
    assert ("press", "back", True) in fake_fz.calls or ("press", "back") in [c[:2] for c in fake_fz.calls]
    assert dev.in_use


async def test_storage_tools_go_through_the_link(dev: BridgeDevice, fake_fz: FakeFlipper):
    assert (await dev.storage_list("/ext/infrared"))[0]["name"] == "TV.ir"
    fake_fz.files["/ext/infrared/TV.ir"] = b"Filetype: IR signals file"
    assert await dev.storage_read("/ext/infrared/TV.ir", 4) == b"File"
    r = await dev.storage_write("/ext/infrared/New.ir", b"Filetype: IR")
    assert (
        r["written"] == "/ext/infrared/New.ir"
        and r["bytes"] == 12
        and ("storage_write", "/ext/infrared/New.ir", b"Filetype: IR") in fake_fz.calls
    )


# ---- the link: one connect at a time, drops, a Flipper that is away ---------------------------


async def test_concurrent_callers_share_one_connect(dev: BridgeDevice, fake_fz: FakeFlipper, monkeypatch):
    """The watcher (no device lock), a push and a stats push arrive together: one scan, one client."""
    gate = asyncio.Event()
    made: list[FakeFlipper] = []

    async def slow_connect(cls, address=None, scan_timeout=10.0):
        made.append(fake_fz)
        await gate.wait()
        fake_fz.client.is_connected = True
        return fake_fz

    monkeypatch.setattr(rpc.Flipper, "connect", classmethod(slow_connect))
    tasks = [
        asyncio.create_task(dev.ensure_app()),
        asyncio.create_task(dev.notify("one", agent="a", project="p")),
        asyncio.create_task(dev.connect()),
    ]
    await asyncio.sleep(0.01)
    assert len(made) == 1  # the others wait for that attempt
    gate.set()
    await asyncio.gather(*tasks)
    assert len(made) == 1 and len(fake_fz.app_starts()) == 1
    assert fake_fz.pushed[-1]["title"] == "one"


async def test_a_superseded_client_is_closed(dev: BridgeDevice, fake_fz: FakeFlipper):
    old = FakeFlipper()
    old.client.is_connected = False  # went stale without a callback
    dev.fz = old  # type: ignore[assignment]
    assert await dev.connect() is fake_fz
    assert old.close_calls == 1 and fake_fz.close_calls == 0
    old.drop_link()  # a late callback of the old client is not a drop of the new link
    assert dev.connected and not dev.link_lost.is_set()


async def test_a_drop_is_logged_when_it_happens(dev: BridgeDevice, fake_fz: FakeFlipper, caplog):
    await dev.notify("one", agent="a", project="p")
    task = asyncio.create_task(dev.ask("Q", ["A"], agent="a", project="p"))
    await until_pushed(fake_fz, lambda m: "opts" in m)
    with caplog.at_level(logging.INFO, logger="bridge.device"):
        fake_fz.drop_link()
    assert "link dropped after 0s up: Bluetooth link dropped" in caplog.text
    assert dev.link_lost.is_set() and not dev.app_running and not dev._synced
    s = await dev.status()
    assert s["link"] == "down" and s["down_for_s"] == 0 and s["down_since"] and s["last_connected"]
    assert s["last_error"] == "Bluetooth link dropped" and s["attempts"] == 0
    assert s["hint"] is None  # nothing was scanned for yet
    with pytest.raises(RuntimeError, match="link dropped"):  # the asker falls back to its own prompt
        await asyncio.wait_for(task, 1)
    assert dev.sessions["a:p"]["state"] == "running" and dev.sessions["a:p"]["title"] == "one"
    with caplog.at_level(logging.INFO, logger="bridge.device"):
        await dev.notify("two", agent="a", project="p")  # the next push reconnects and replays
    assert "link restored after 0s (0 failed attempts)" in caplog.text
    assert fake_fz.connect_calls == 2 and fake_fz.pushed[-1]["title"] == "two"
    assert (await dev.status())["link"] == "up" and not dev.link_lost.is_set()


async def test_a_drop_without_a_callback_is_still_logged(dev: BridgeDevice, fake_fz: FakeFlipper, caplog):
    await dev.notify("one", agent="a", project="p")
    fake_fz.client.is_connected = False
    with caplog.at_level(logging.INFO, logger="bridge.device"):
        assert (await dev.status())["link"] == "down"
        await dev.status()
    assert caplog.text.count("link dropped after") == 1


async def test_closing_the_link_on_purpose_is_idle_not_down(dev: BridgeDevice, fake_fz: FakeFlipper, caplog):
    """idle_disconnect_s > 0: the daemon closes the link; the next push brings it up, and waits
    for a Flipper that is slow to advertise again (a patient first attempt)."""
    await dev.notify("one", agent="a", project="p")
    with caplog.at_level(logging.INFO, logger="bridge.device"):
        await dev.disconnect()
        fake_fz.drop_link()  # bleak's callback for our own close
    assert "link dropped" not in caplog.text
    s = await dev.status()
    assert s["link"] == "idle" and s["down_for_s"] == 0 and s["last_error"] is None and s["hint"] is None
    fake_fz.connect_outcomes = [rpc.NotFound("no Flipper found")]
    await dev.notify("two", agent="a", project="p")
    assert fake_fz.connect_calls == 3 and fake_fz.pushed[-1]["title"] == "two"
    assert (await dev.status())["link"] == "up"


async def test_push_fails_fast_while_the_flipper_is_away(dev: BridgeDevice, fake_fz: FakeFlipper):
    """After a failed attempt nothing scans again before the retry delay: every push fails at
    once, its row is remembered, and one scan runs when the delay is over."""
    fake_fz.connect_outcomes = [rpc.NotFound("no Flipper found")] * 3
    with pytest.raises(rpc.NotFound):
        await dev.notify("one", agent="a", project="p")
    assert fake_fz.connect_calls == device.FIRST_TRIES == 2 and dev.away
    assert 3 < dev.retry_in() <= 4  # RETRY_DELAYS_S[1]
    for title in ("two", "three"):
        with pytest.raises(rpc.NotFound, match="Flipper away for 0s .2 failed attempts.*not advertising"):
            await dev.notify(title, agent="a", project="p")
    assert (await dev.stats("a:p", ctx_pct=50))["error"].startswith("NotFound")
    with pytest.raises(rpc.NotFound):
        await dev.ping()
    assert fake_fz.connect_calls == 2  # no scan: the callers did not wait
    s = await dev.status()
    assert s["link"] == "down" and s["attempts"] == 2 and s["last_error"] == "no Flipper found"
    assert s["next_try_in_s"] == 4 and s["hint"] == rpc.NOT_ADVERTISING_HINT
    assert "phone" in s["hint"] and "qFlipper" in s["hint"]
    dev._retry_at = 0.0  # the delay is over: one scan, not a loop of them
    with pytest.raises(rpc.NotFound):
        await dev.notify("four", agent="a", project="p")
    assert fake_fz.connect_calls == 3 and dev.attempts == 3 and 7 < dev.retry_in() <= 8
    dev._retry_at = 0.0  # the Flipper is back: the rows remembered meanwhile are replayed
    await dev.notify("five", agent="b", project="q")
    assert [m["sid"] for m in fake_fz.pushed] == ["a:p", "b:q"]
    assert fake_fz.pushed[0]["title"] == "four" and fake_fz.pushed[0]["ctx_pct"] == "50"
    s = await dev.status()
    assert s["link"] == "up" and s["attempts"] == 0 and s["hint"] is None and s["last_error"] is None


async def test_callers_fail_fast_while_the_retry_scan_runs(
    dev: BridgeDevice, fake_fz: FakeFlipper, monkeypatch
):
    fake_fz.connect_outcomes = [rpc.NotFound("no Flipper found")] * 2
    with pytest.raises(rpc.NotFound):
        await dev.push(None)
    dev._retry_at = 0.0
    gate = asyncio.Event()

    async def slow_connect(cls, address=None, scan_timeout=10.0):
        await gate.wait()
        fake_fz.client.is_connected = True
        return fake_fz

    monkeypatch.setattr(rpc.Flipper, "connect", classmethod(slow_connect))
    retry = asyncio.create_task(dev.push(None))  # the watcher's attempt
    await asyncio.sleep(0.01)
    with pytest.raises(rpc.NotFound):  # a hook's push does not queue behind the scan
        await asyncio.wait_for(dev.notify("one", agent="a", project="p"), 0.5)
    gate.set()
    await retry
    assert dev.connected and fake_fz.pushed[-1]["title"] == "one"  # replayed by the reconnect


async def test_retry_delay_grows_to_a_cap_and_the_log_thins_out(
    dev: BridgeDevice, fake_fz: FakeFlipper, caplog
):
    fake_fz.connect_outcomes = [rpc.NotFound("no Flipper found")] * 17
    delays = []
    with caplog.at_level(logging.INFO, logger="bridge.device"):
        for _ in range(16):
            dev._retry_at = 0.0
            with pytest.raises(rpc.NotFound):
                await dev.connect()
            delays.append(round(dev.retry_in()))
        assert dev.attempts == 17  # the first call made FIRST_TRIES attempts
        logged = [r.getMessage() for r in caplog.records if "attempt" in r.getMessage()]
        assert [m.split("(attempt ")[1].split(",")[0] for m in logged] == ["1", "2", "4", "8", "16"]
        assert "not advertising" in logged[0] and "not advertising" not in logged[1]
        assert delays[:4] == [4, 8, 16, 30] and set(delays[4:]) == {30}
        dev._retry_at = 0.0
        await dev.connect()
    assert "link restored after 0s (17 failed attempts)" in caplog.text


async def test_a_connect_error_that_is_not_not_found_counts_too(dev: BridgeDevice, fake_fz: FakeFlipper):
    fake_fz.connect_outcomes = [TimeoutError("connect timed out")] * 2
    with pytest.raises(TimeoutError):
        await dev.connect()
    s = await dev.status()
    assert s["link"] == "down" and s["last_error"] == "TimeoutError: connect timed out"
    assert s["hint"] is None  # the Flipper was seen: the advertising hint does not apply
    with pytest.raises(rpc.NotFound, match="TimeoutError"):
        await dev.push(None)


async def test_ask_while_away_fails_at_once_and_leaves_the_row_as_it_was(
    dev: BridgeDevice, fake_fz: FakeFlipper
):
    await dev.notify("working", agent="a", project="p")
    fake_fz.drop_link()
    fake_fz.connect_outcomes = [rpc.NotFound("no Flipper found")] * 2
    with pytest.raises(rpc.NotFound):
        await dev.push(None)
    with pytest.raises(rpc.NotFound):
        await asyncio.wait_for(dev.ask("Allow?", ["Yes", "No"], agent="a", project="p"), 0.5)
    assert dev._asks == {} and not dev.ask_open("a:p")
    assert dev.sessions["a:p"]["state"] == "running" and dev.sessions["a:p"]["title"] == "working"
    assert fake_fz.connect_calls == 3  # the question did not scan


async def test_a_message_held_during_a_question_survives_a_drop(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("working", agent="a", project="p")
    task = asyncio.create_task(dev.ask("Allow?", ["Yes"], agent="a", project="p"))
    await until_pushed(fake_fz, lambda m: "opts" in m)
    assert (await dev.notify("Bash", "ls", agent="a", project="p", ctx_pct=40))["deferred"]
    fake_fz.drop_link()
    with pytest.raises(RuntimeError, match="link dropped"):
        await asyncio.wait_for(task, 1)
    assert dev.sessions["a:p"]["title"] == "Bash" and dev.sessions["a:p"]["ctx_pct"] == 40
    await dev.push(None)
    assert fake_fz.pushed[-1]["title"] == "Bash" and "opts" not in fake_fz.pushed[-1]


# ---- night mode ----------------------------------------------------------------------------


async def test_night_key_goes_out_only_when_it_changes(dev: BridgeDevice, fake_fz: FakeFlipper):
    state = {"night": True}
    dev.night = lambda: state["night"]
    await dev.notify("A", agent="claude", project="p")
    assert fake_fz.pushed[-1]["night"] == "1"
    await dev.notify("A2", agent="claude", project="p")
    assert "night" not in fake_fz.pushed[-1]  # the app already has it
    state["night"] = False
    await dev.notify("B", agent="claude", project="p")
    assert fake_fz.pushed[-1]["night"] == "0"


async def test_no_night_key_when_not_wired(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("A", agent="claude", project="p")
    assert "night" not in fake_fz.pushed[-1]


async def test_a_failing_night_check_never_costs_the_message(dev: BridgeDevice, fake_fz: FakeFlipper):
    def boom() -> bool:
        raise RuntimeError("clock")

    dev.night = boom
    await dev.notify("A", agent="claude", project="p")
    assert fake_fz.pushed[-1]["title"] == "A"
    assert "night" not in fake_fz.pushed[-1]


# ---- an injected key or another app never answers a question -------------------------------


async def _open_question(dev: BridgeDevice, fake_fz: FakeFlipper) -> tuple[asyncio.Task, str]:
    task = asyncio.create_task(dev.ask("Run rm?", ["Allow", "Deny"], agent="claude", project="api"))
    msg = await until_pushed(fake_fz, lambda m: "opts" in m)
    return task, msg["id"]


def _presses(fake_fz: FakeFlipper) -> list[tuple]:
    return [c for c in fake_fz.calls if c[0] == "press"]


async def test_press_is_refused_while_a_question_is_open(dev: BridgeDevice, fake_fz: FakeFlipper):
    task, req_id = await _open_question(dev, fake_fz)
    for call in (dev.press("ok"), dev.open_app("Infrared"), dev.close_app()):
        with pytest.raises(device.QuestionOpen, match="only the person holding it can answer"):
            await call
    assert _presses(fake_fz) == [] and not fake_fz.app_starts()[1:]
    assert ("app_exit",) not in fake_fz.calls and req_id in dev._asks
    fake_fz.emit_reply(id=req_id, index=1, label="Deny")  # the person answers with a button
    assert (await asyncio.wait_for(task, 1))["label"] == "Deny"
    await dev.press("ok")  # no question: the agent's hand works again
    assert _presses(fake_fz) == [("press", "ok", False)]


async def test_press_waiting_for_the_lock_checks_again(dev: BridgeDevice, fake_fz: FakeFlipper):
    """A press queued behind another call must not land on a question that opened meanwhile."""
    await dev._lock.acquire()
    press = asyncio.create_task(dev.press("ok"))
    await asyncio.sleep(0)
    dev._asks["req_x"] = (asyncio.get_running_loop().create_future(), 0.0, "claude:api")
    dev._lock.release()
    with pytest.raises(device.QuestionOpen):
        await press
    assert _presses(fake_fz) == []


async def test_a_question_stops_the_rest_of_a_multi_press(dev: BridgeDevice, fake_fz: FakeFlipper):
    pressed = fake_fz.press

    async def press_then_question(key: str, long: bool = False) -> None:
        await pressed(key, long)
        dev._asks["req_x"] = (asyncio.get_running_loop().create_future(), 0.0, "claude:api")

    fake_fz.press = press_then_question  # type: ignore[method-assign]
    with pytest.raises(device.QuestionOpen):
        await dev.press("down", count=5)
    assert _presses(fake_fz) == [("press", "down", False)]


@pytest.mark.parametrize(
    "path",
    [
        "/ext/apps/Tools/agent_bridge.fap",
        "/EXT/Apps/Tools/agent_bridge.fap",
        "/ext/apps./Tools/agent_bridge.fap",
        "/ext/apps /Tools/x.fap",
        "/ext/apps_data/agent_bridge/settings.txt",
        "/ext/Apps_Data/Agent_Bridge/messages.txt",
        "/ext/apps_data/agent_bridge",
        "/ext/update/f7-update/update.fuf",
        "/ext/infrared/../apps/Tools/agent_bridge.fap",
        "/ext//apps/Tools/x.fap",
        "/int/.bt.keys",
        "/any/apps/Tools/x.fap",
        "ext/infrared/TV.ir",
        "/ext/infrared\\..\\apps\\x",
        "/ext/infrared/T\nV.ir",
        "/ext/infrared/café.ir",
        "",
    ],
)
async def test_storage_write_refuses_paths_outside_the_open_sd_card(
    dev: BridgeDevice, fake_fz: FakeFlipper, path: str
):
    with pytest.raises(device.BadPath):
        await dev.storage_write(path, b"x")
    assert not [c for c in fake_fz.calls if c[0] == "storage_write"]


async def test_storage_calls_stay_on_the_sd_card(dev: BridgeDevice, fake_fz: FakeFlipper):
    r = await dev.storage_write("/ext/infrared/New.ir", b"Filetype: IR")
    assert r["written"] == "/ext/infrared/New.ir"
    assert await dev.storage_read("/ext/infrared/New.ir/") == b"Filetype: IR"  # trailing slash dropped
    fake_fz.files[device.DEVICE_LOG] = b"1.0 start\n"
    assert await dev.storage_read(device.DEVICE_LOG, 3) == b"1.0"  # reading the app's files is fine
    for path in ("/int/.bt.keys", "/", "/ext/../int/.bt.keys", 5):
        with pytest.raises(device.BadPath):
            await dev.storage_read(path)  # type: ignore[arg-type]
        with pytest.raises(device.BadPath):
            await dev.storage_list(path)  # type: ignore[arg-type]
    assert await dev.storage_list("/ext") and await dev.storage_list("/ext/apps_data/agent_bridge")
    assert ("storage_list", "/ext") in fake_fz.calls


# ---- recovery paths ----------------------------------------------------------------------------


def _locked() -> rpc.RpcError:
    return rpc.RpcError(pb.ERROR_APP_SYSTEM_LOCKED, 1)


async def test_a_stuck_foreign_app_gives_a_clear_error(dev: BridgeDevice, fake_fz: FakeFlipper):
    """An app the owner opened by hand is never walked back (that could drop their work): after
    the long Back the push gives up with a line saying what to do."""
    fake_fz.app_start_outcomes = [_locked()] * 10
    with pytest.raises(RuntimeError, match="press Back to the desktop"):
        await dev.push({"op": "show", "sid": "s"})
    assert ("press", "back", True) in fake_fz.calls
    assert ("press", "back", False) not in fake_fz.calls and ("app_lock_status",) not in fake_fz.calls


async def test_an_agents_app_whose_time_ran_out_is_walked_back(dev: BridgeDevice, fake_fz: FakeFlipper):
    dev.busy_until = 1.0  # set by open_app, long past
    fake_fz.locked = True
    fake_fz.app_start_outcomes = [_locked()] * 5

    async def press(key: str, long: bool = False) -> None:
        fake_fz.calls.append(("press", key, long))
        if not long:
            fake_fz.locked = False  # the long Back does not close it; the first short Back does

    fake_fz.press = press  # type: ignore[method-assign]
    await dev.push({"op": "show", "sid": "s"})
    assert ("press", "back", False) in fake_fz.calls and dev.app_running and dev.busy_until == 0.0


async def test_push_restarts_an_app_that_stopped_and_sends_again(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("one", agent="claude", project="api")
    fake_fz.exchange_outcomes = [rpc.RpcError(pb.ERROR_APP_NOT_RUNNING, 1)]
    await dev.notify("two", agent="claude", project="api")
    assert len(fake_fz.app_starts()) == 2 and fake_fz.pushed[-1]["title"] == "two"


async def test_open_app_names_an_unknown_app(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.push(None)
    fake_fz.app_start_outcomes = [rpc.RpcError(pb.ERROR_INVALID_PARAMETERS, 1)]
    with pytest.raises(RuntimeError, match="no Flipper app called 'Nope'"):
        await dev.open_app("Nope")
    assert not dev.in_use  # a failed open does not hold the rows back


async def test_failing_input_and_state_callbacks_cost_nothing(
    dev: BridgeDevice, fake_fz: FakeFlipper, caplog
):
    def boom(*_a) -> None:
        raise ValueError("bad table")

    dev.on_tag = dev.on_irkey = dev.on_state = boom  # type: ignore[assignment]
    await dev.notify("row", agent="claude", project="api")
    fake_fz.emit_reply(op="tag", uid="04AABB", kind="NTAG")
    fake_fz.emit_reply(op="irkey", proto="NEC", addr="0x01", cmd="0x02")
    assert dev.sessions["claude:api"]["title"] == "row"
    assert caplog.text.count("bad table") == 3


async def test_writing_a_device_file_stops_the_app_first(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.push(None)
    r = await dev.device_file("messages", "Run the tests\n" * 100)
    assert r == {"path": device.DEVICE_MESSAGES, "bytes": 768, "restarted": True}
    assert fake_fz.calls.index(("app_exit",)) < fake_fz.calls.index(
        ("storage_write", device.DEVICE_MESSAGES, ("Run the tests\n" * 100).encode()[:768])
    )
    assert (await dev.device_file("messages"))["text"].startswith("Run the tests\n")
    with pytest.raises(ValueError, match="unknown device file"):
        await dev.device_file("../../apps/x")


async def test_title_and_body_are_cut_by_bytes_like_the_app(dev: BridgeDevice, fake_fz: FakeFlipper):
    """The app keeps BODY_LEN bytes and TITLE_LEN bytes; a cut by characters lost the tail of a
    non-ASCII text on the device, and could end inside a character."""
    await dev.notify("\u00e9" * 50, "\u00fc" * 600 + "tail", agent="claude", project="api")
    m = fake_fz.pushed[-1]
    assert len(m["body"].encode()) == device.BODY_MAX and m["body"] == "\u00fc" * 300
    assert len(m["title"].encode()) == device.TITLE_MAX
    await dev.notify("t", "a\nb" * 200, agent="claude", project="api")  # 600 bytes: kept whole
    assert fake_fz.pushed[-1]["body"] == "a\\nb" * 200  # escaped on the wire, 600 bytes unescaped
    assert device.cut_utf8("ab\u00e9", 3) == "ab" and device.cut_utf8("abc", 3) == "abc"


def test_a_lone_surrogate_does_not_cost_the_message():
    assert encode_message({"op": "show", "body": "x\udcffy"}) == b"op=show\nbody=x?y\n"
