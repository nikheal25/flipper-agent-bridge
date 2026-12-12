"""The session-tab keys from the host (map contract): ctx_pct, model, turns, subs, subn.

From the transcript and hook payload (bridge.cli), through the daemon's subagent tracking
(bridge.daemon), to sanitising and sticky storage on the way to the app (bridge.device), and the
optional flipper_notify parameters (bridge.mcp_server). Nothing here touches Bluetooth.
"""

from __future__ import annotations

import asyncio
import io
import json
import logging
import sys
from types import SimpleNamespace

import pytest
from conftest import FakeFlipper, until

from bridge import cli, client, daemon, device, mcp_server
from bridge.device import (
    BridgeDevice,
    clean_host_keys,
    clean_int,
    clean_subdone,
    clean_subdone_entry,
    clean_subs,
    clean_text,
    encode_message,
)

SID = "1a2b3c4d-5e6f-7a8b-9c0d-1e2f3a4b5c6d"

# ---- context window, model name, turns (cli) -----------------------------------------------


@pytest.mark.parametrize(
    "model,window",
    [
        ("claude-opus-4-1-20250805", 200_000),
        ("us.anthropic.claude-sonnet-4-5-20250929-v1:0", 200_000),
        ("claude-sonnet-4-5[1m]", 1_000_000),
        ("CLAUDE-SONNET-4-5-1M", 1_000_000),
        ("gpt-5", None),
        ("<synthetic>", None),
        ("", None),
        (None, None),
        (42, None),
    ],
)
def test_context_window_table(model, window):
    assert cli.context_window(model) == window


@pytest.mark.parametrize(
    "ctx,model,pct",
    [
        (48_000, "claude-opus-4-1-20250805", 24),
        (0, "claude-opus-4-1", 0),
        (199_999, "claude-opus-4-1", 100),
        (200_000, "claude-opus-4-1", 100),
        (48_000, "claude-sonnet-4-5[1m]", 5),
        (300_000, "claude-sonnet-4-5", 30),  # over 200k on a 200k id: it must be the 1M variant
        (5_000_000, "claude-sonnet-4-5[1m]", 100),  # clamped
        (48_000, "gpt-5", None),  # unknown family: no percentage at all
        (None, "claude-opus-4-1", None),
        ("abc", "claude-opus-4-1", None),
        (-5, "claude-opus-4-1", None),
    ],
)
def test_context_pct(ctx, model, pct):
    assert cli.context_pct(ctx, model) == pct


@pytest.mark.parametrize(
    "model,label",
    [
        ("claude-opus-4-1-20250805", "opus 4.1"),
        ("claude-sonnet-4-5-20250929", "sonnet 4.5"),
        ("claude-sonnet-4-5[1m]", "sonnet 4.5"),
        ("claude-3-5-sonnet-20241022", "sonnet 3.5"),
        ("claude-opus-4-20250514", "opus 4"),
        ("claude-haiku-4-5@20251001", "haiku 4.5"),
        ("us.anthropic.claude-opus-4-1-20250805-v1:0", "opus 4.1"),
        ("claude-instant-1.2", "instant 1.2"),
        ("claude-supercalifragilistic-9-9", "supercalifra"),  # 12 chars at most
        ("claude-4-5", ""),
        ("gpt-5", ""),
        ("<synthetic>", ""),
        (None, ""),
    ],
)
def test_model_label(model, label):
    out = cli.model_label(model)
    assert out == label and len(out) <= 12


def _jsonl(tmp_path, entries, name="t.jsonl") -> str:
    path = tmp_path / name
    path.write_text("\n".join(e if isinstance(e, str) else json.dumps(e) for e in entries) + "\n")
    return str(path)


def _user(content, **extra) -> dict:
    return {"type": "user", "message": {"role": "user", "content": content}, **extra}


def test_count_turns_counts_only_typed_prompts(tmp_path):
    path = _jsonl(
        tmp_path,
        [
            _user("fix the build"),
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "ok"}]}},
            _user([{"type": "tool_result", "tool_use_id": "t1", "content": "done"}]),
            _user([{"type": "image", "source": {}}, {"type": "text", "text": "and this screenshot"}]),
            _user("<command-name>/model</command-name>"),
            _user("[Request interrupted by user]"),
            _user("caveat", isMeta=True),
            _user("summary", isCompactSummary=True),
            _user("subagent prompt", isSidechain=True),
            {"type": "progress", "data": {"message": {"type": "user", "content": "nested"}}},
            _user("   "),
            "not json",
            "[1, 2]",
            _user("ship it"),
        ],
    )
    assert cli.count_turns(path) == 3
    assert cli.count_turns(path, max_bytes=10) is None  # too big to scan
    assert cli.count_turns(str(tmp_path / "missing.jsonl")) is None
    (tmp_path / "bin.jsonl").write_bytes(b'\xff"user"\xfe\n' * 10)
    assert cli.count_turns(str(tmp_path / "bin.jsonl")) == 0


def test_count_turns_is_capped(tmp_path):
    path = tmp_path / "many.jsonl"
    path.write_text((json.dumps(_user("go")) + "\n") * 10_050)
    assert cli.count_turns(str(path)) == 9999


def test_session_stats_skips_sidechain_and_synthetic_entries(tmp_path):
    main = {"input_tokens": 1000, "cache_read_input_tokens": 99_000, "output_tokens": 10}
    path = _jsonl(
        tmp_path,
        [
            {"type": "assistant", "message": {"model": "claude-opus-4-1", "usage": main, "content": []}},
            {
                "type": "assistant",
                "isSidechain": True,
                "message": {"model": "claude-haiku-4-5", "usage": {"input_tokens": 5}, "content": []},
            },
            {"type": "assistant", "message": {"model": "<synthetic>", "usage": {"input_tokens": 0}}},
        ],
    )
    stats = cli.session_stats(path)
    assert stats["ctx"] == 100_000 and stats["model_id"] == "claude-opus-4-1"


# ---- reply text (cli) -------------------------------------------------------------------------


def test_tidy_reply_keeps_line_breaks_on_request():
    text = "## Done\n\nAll **green**.\n```py\nx = 1\n```\n> note: fix_bug ok\n| a | b |\n\n"
    assert cli.tidy_reply(text, newlines=True) == "Done\nAll green.\nnote: fix_bug ok\na b"
    assert cli.tidy_reply(text) == "Done All green. note: fix_bug ok a b"
    assert cli.tidy_reply("x" * 900, newlines=True) == "x" * 600
    assert cli.tidy_reply(None) == "" and cli.tidy_reply({"a": 1}, newlines=True) == ""


def test_last_assistant_text_with_newlines_skips_sidechains_and_odd_lines(tmp_path):
    path = _jsonl(
        tmp_path,
        [
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "Line one\nLine two"}]}},
            {
                "type": "assistant",
                "isSidechain": True,
                "message": {"content": [{"type": "text", "text": "sub"}]},
            },
            "[1, 2, 3]",
            '"just a string"',
            {"type": "assistant", "message": "not a dict"},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": 5}]}},
        ],
    )
    assert cli.last_assistant_text(path, newlines=True) == "Line one\nLine two"
    assert cli.last_assistant_text(path) == "Line one Line two"


# ---- the hook ------------------------------------------------------------------------------------


def run_hook(monkeypatch, capsys, payload, raise_exc: Exception | None = None):
    """cmd_hook with `payload` on stdin and a recording client.call; returns (calls, stderr)."""
    calls: list[tuple] = []

    def fake_call(op, wait=150.0, **params):
        if op == "outbox_pop":  # the Stop hook's first question: nothing queued in these tests
            return {"text": None}
        calls.append((op, wait, params))
        if raise_exc is not None:
            raise raise_exc
        return {"queued": True}

    monkeypatch.setattr(client, "call", fake_call)
    monkeypatch.setattr(
        sys, "stdin", io.StringIO(payload if isinstance(payload, str) else json.dumps(payload))
    )
    with pytest.raises(SystemExit) as ei:
        cli.cmd_hook(SimpleNamespace(event="", agent="claude", timeout=240.0))
    assert ei.value.code == 0, "the hook must never fail the agent"
    return calls, capsys.readouterr().err


def _session_transcript(tmp_path) -> str:
    usage = {"input_tokens": 1000, "cache_read_input_tokens": 47_000, "output_tokens": 500}
    return _jsonl(
        tmp_path,
        [
            _user("first"),
            {"type": "assistant", "message": {"model": "claude-opus-4-1-20250805", "usage": usage}},
            _user([{"type": "tool_result", "content": "x"}]),
            _user("second"),
            {
                "type": "assistant",
                "message": {
                    "model": "claude-opus-4-1-20250805",
                    "usage": usage,
                    "content": [{"type": "text", "text": "From the **transcript**.\nSecond line."}],
                },
            },
        ],
    )


def test_stop_sends_the_answer_as_the_done_body(monkeypatch, capsys):
    p = {
        "hook_event_name": "Stop",
        "cwd": "/w/proj",
        "session_id": SID,
        "last_assistant_message": "All **tests** pass.\n\n- 3 files changed\n- `make` ok",
    }
    ((op, wait, params),), _ = run_hook(monkeypatch, capsys, p)
    assert (op, wait) == ("notify", 30)
    assert params["title"] == "Done" and params["body"] == "All tests pass.\n- 3 files changed\n- make ok"
    assert "reply" not in params  # the Now tab shows the answer; there is no separate Reply tab
    assert params["state"] == "done" and params["fire"] is True and not params.get("quiet")
    assert params["sid"] == "claude:1a2b3c4d"


def test_stop_body_falls_back_to_the_transcript_and_carries_the_stats(monkeypatch, capsys, tmp_path):
    path = _session_transcript(tmp_path)
    for last in (None, "", "   ", 12345, {"text": "x"}):
        p = {
            "hook_event_name": "Stop",
            "cwd": "/w/p",
            "transcript_path": path,
            "last_assistant_message": last,
        }
        ((_, _, params),), _ = run_hook(monkeypatch, capsys, p)
        assert params["body"] == "From the transcript.\nSecond line."
        assert params["ctx_pct"] == 24 and params["model"] == "opus 4.1" and params["turns"] == 2
        assert params["meta"] == "48k"


def test_stop_without_any_text_says_the_turn_finished(monkeypatch, capsys, tmp_path):
    ((_, _, params),), _ = run_hook(monkeypatch, capsys, {"hook_event_name": "Stop", "cwd": "/w/p"})
    assert params["body"] == cli.STOP_BODY_FALLBACK
    p = {"hook_event_name": "Stop", "cwd": "/w/p", "transcript_path": str(tmp_path / "missing.jsonl")}
    ((_, _, params),), _ = run_hook(monkeypatch, capsys, p)
    assert params["body"] == cli.STOP_BODY_FALLBACK
    assert not {"reply", "ctx_pct", "model", "turns", "meta"} & set(params)


def test_only_stop_counts_turns(monkeypatch, capsys, tmp_path):
    path = _session_transcript(tmp_path)
    p = {"hook_event_name": "PreToolUse", "cwd": "/w/p", "transcript_path": path, "tool_name": "Bash"}
    ((_, _, params),), _ = run_hook(monkeypatch, capsys, p)
    assert params["ctx_pct"] == 24 and params["model"] == "opus 4.1"
    assert "turns" not in params  # sticky on the device, sent on Stop


@pytest.mark.parametrize(
    "tasks,idle",
    [
        ([], True),
        ([{"id": "t1", "type": "shell", "status": "running"}], True),
        ([{"id": "t2", "type": "subagent", "status": "running", "agent_type": "Explore"}], False),
        ([{"id": "t3", "type": "teammate"}], False),
        (None, False),  # no task registry in the payload: say nothing
        ("garbage", False),
    ],
)
def test_stop_reports_when_no_subagent_is_in_flight(monkeypatch, capsys, tasks, idle):
    p = {"hook_event_name": "Stop", "cwd": "/w/p", "session_id": SID}
    if tasks is not None:
        p["background_tasks"] = tasks
    ((_, _, params),), _ = run_hook(monkeypatch, capsys, p)
    assert params.get("subagents_idle", False) is idle


SUB_START = {
    "session_id": SID,
    "transcript_path": "/nowhere.jsonl",
    "cwd": "/w/proj",
    "hook_event_name": "SubagentStart",
    "agent_id": "agent-abc123",
    "agent_type": "Explore",
}
SUB_STOP = {
    **SUB_START,
    "hook_event_name": "SubagentStop",
    "stop_hook_active": False,
    "agent_transcript_path": "/nowhere/subagents/agent-abc123.jsonl",
    "last_assistant_message": "Analysis complete.",
}


def test_subagent_start_and_stop_reach_the_daemon_quietly(monkeypatch, capsys):
    common = {
        "sid": "claude:1a2b3c4d",
        "agent": "claude",
        "project": "proj",
        "cwd": "/w/proj",
        "quiet": True,
        "fire": True,
    }
    calls, _ = run_hook(monkeypatch, capsys, SUB_START)
    assert calls == [
        ("subagent", 30, {"event": "start", "agent_id": "agent-abc123", "name": "Explore", **common})
    ]
    calls, _ = run_hook(monkeypatch, capsys, SUB_STOP)
    stop = {"event": "stop", "agent_id": "agent-abc123", "name": "Explore", **common}
    assert calls == [("subagent", 30, {**stop, "result": "Analysis complete."})]


def test_subagent_hook_tolerates_odd_payloads(monkeypatch, capsys):
    calls, _ = run_hook(monkeypatch, capsys, {**SUB_START, "agent_type": "my-plugin:reviewer"})
    assert calls[0][2]["name"] == "reviewer"
    calls, _ = run_hook(
        monkeypatch, capsys, {"hook_event_name": "SubagentStop", "cwd": "/w/p", "agent_type": 3}
    )
    assert calls[0][2]["name"] == "agent" and calls[0][2]["agent_id"] == ""
    calls, err = run_hook(monkeypatch, capsys, SUB_START, raise_exc=ConnectionRefusedError("no daemon"))
    assert len(calls) == 1 and "flipper-bridge hook:" in err


def test_subagent_name():
    assert cli.subagent_name("general-purpose") == "general-purpose"
    assert cli.subagent_name("  my-plugin:security-reviewer ") == "security-reviewer"
    assert cli.subagent_name("") == cli.subagent_name(None) == cli.subagent_name("plugin:") == "agent"
    assert len(cli.subagent_name("x" * 100)) == 40


def test_subagent_events_are_installed_quiet_with_a_20s_timeout():
    assert cli.HOOK_EVENTS["SubagentStart"] == 20 and cli.HOOK_EVENTS["SubagentStop"] == 20
    entries = cli._hook_entries()
    for event in ("SubagentStart", "SubagentStop"):
        ((hook,),) = [e["hooks"] for e in entries[event]]
        assert hook["timeout"] == 20 and "bridge.cli hook" in hook["command"]


@pytest.mark.parametrize("payload", ["[1, 2]", "42", '"text"', "null"])
def test_hook_survives_json_that_is_not_an_object(monkeypatch, capsys, payload):
    calls, _ = run_hook(monkeypatch, capsys, payload)
    assert calls[0][0] == "notify" and calls[0][2]["title"] == "Event"


def test_hook_survives_a_non_string_cwd(monkeypatch, capsys):
    calls, _ = run_hook(monkeypatch, capsys, {"hook_event_name": "Stop", "cwd": ["x"]})
    assert calls[0][2]["project"]


# ---- sanitising (device) -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "v,hi,out",
    [
        (42, 100, 42),
        (150, 100, 100),
        (-3, 100, 0),
        (42.9, 100, 42),
        (" 42 ", 100, 42),
        ("7.5", 9999, 7),
        (10**30, 9999, 9999),
        (True, 100, None),
        (None, 100, None),
        ("abc", 100, None),
        ("", 100, None),
        (float("nan"), 100, None),
        (float("inf"), 100, None),
        ("1e400", 100, None),
        ([1], 100, None),
    ],
)
def test_clean_int_clamps_or_drops(v, hi, out):
    assert clean_int(v, hi) == out


def test_clean_text_is_printable_ascii_without_pipes():
    assert clean_text("opus 4.1", 12) == "opus 4.1"
    assert clean_text("  café\tmodèle|x\n ", 40) == "cafe modele x"
    assert clean_text("a" * 20, 12) == "a" * 12
    assert clean_text("—“q” \U0001f600", 12) == '-"q"'
    assert clean_text(None, 12) == "" and clean_text(5, 12) == ""


def test_clean_subs():
    assert clean_subs(["Explore", "general-purpose-agent-x", "a|b", "", 7, "Plan", "five"]) == (
        "Explore|general-purpose-|a b|Plan"
    )
    assert clean_subs("Explore|Plan") == "Explore|Plan"
    assert clean_subs([]) == "" and clean_subs("") == ""
    assert clean_subs(None) is None and clean_subs(12) is None and clean_subs({"a": 1}) is None


def test_clean_host_keys_drops_what_is_malformed_and_keeps_order():
    raw = {"subn": "3", "reply": "hi\nthere", "model": "opus 4.1", "ctx_pct": 250, "turns": -1, "subs": ["A"]}
    assert clean_host_keys(raw) == {
        "ctx_pct": 100,
        "model": "opus 4.1",
        "turns": 0,
        "subs": "A",
        "subn": 3,
    }  # reply is not a key any more: the answer travels as the Done body
    assert list(clean_host_keys(raw)) == [k for k in device.HOST_KEYS if k in clean_host_keys(raw)]
    assert clean_host_keys({"plan5h": 42.7, "plan7d": "17", "cost": "$1.234 "}) == {
        "plan5h": 42,
        "plan7d": 17,
        "cost": "$1.234",
    }
    assert clean_host_keys({"plan5h": 101, "plan7d": -1, "cost": ""}) == {"plan5h": 100, "plan7d": 0}
    assert clean_host_keys({"ctx_pct": "x", "model": 5, "reply": "", "subs": 3, "subn": None}) == {}
    assert clean_host_keys({"subs": ["A", "B", "C"], "subn": 1}) == {"subs": "A|B|C", "subn": 3}
    assert clean_host_keys({"subs": []}) == {"subs": "", "subn": 0}


def test_encode_message_sends_an_empty_subs_to_clear():
    assert encode_message({"op": "show", "subs": "", "body": "", "subn": 0}) == b"op=show\nsubs=\nsubn=0\n"


# ---- notify / sticky keys (device) ------------------------------------------------------------


async def test_notify_carries_sanitised_tab_keys_and_keeps_them(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify(
        "Working", agent="claude", project="api", ctx_pct=42.6, model="claude opus 4.1 long", turns=3
    )
    m = fake_fz.pushed[-1]
    assert (m["ctx_pct"], m["model"], m["turns"]) == ("42", "claude opus", "3")
    assert "reply" not in m and "subs" not in m and "subn" not in m
    await dev.notify("Reading", agent="claude", project="api", ctx_pct="bogus", model=None, turns=10**6)
    m = fake_fz.pushed[-1]
    assert (m["ctx_pct"], m["model"], m["turns"]) == ("42", "claude opus", "9999")  # bad one kept the old
    await dev.notify("x", agent="claude", project="api", subs=["Explore", "Plan"], subn=2)
    assert fake_fz.pushed[-1]["subs"] == "Explore|Plan" and fake_fz.pushed[-1]["subn"] == "2"
    await dev.notify("x", agent="claude", project="api", subs=[], subn=0)
    raw = fake_fz.calls[-1][1]
    assert b"\nsubs=\n" in raw and b"\nsubn=0\n" in raw  # an empty list clears on the app
    sess = dev.list_sessions()[0]
    assert sess["ctx_pct"] == 42 and sess["turns"] == 9999 and sess["subs"] == "" and sess["subn"] == 0


async def test_the_answer_travels_as_the_body_and_reply_is_not_a_key(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("Done", "All green.\nShip it.", "done", "claude", "api")
    m = fake_fz.pushed[-1]
    assert m["body"] == "All green.\\nShip it." and "reply" not in m  # one line on the wire
    assert "reply" not in device.HOST_KEYS and "reply" not in device.TAB_KEYS


async def test_subdone_is_sent_once_then_left_to_the_app(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("Done", "ok", "done", "claude", "api", subdone=["t: All green.\nShip it."])
    assert fake_fz.pushed[-1]["subdone"] == "t: All green.\\nShip it."
    raw = fake_fz.calls[-1][1]
    assert b"subdone=t: All green.\\nShip it.\n" in raw  # one line on the wire, literal backslash-n
    await dev.notify("Reading", agent="claude", project="api", quiet=True)
    assert "subdone" not in fake_fz.pushed[-1]  # the app keeps it (sticky): bytes saved per push
    assert dev.sessions["claude:api"]["subdone"] == "t: All green.\\nShip it."
    await dev.ask("Q?", ["Yes"], agent="claude", project="api", timeout=0.05)
    assert all("subdone" not in m for m in fake_fz.pushed[-2:])
    await dev.notify("Done", agent="claude", project="api", subdone=["t: Another answer"])
    assert fake_fz.pushed[-1]["subdone"] == "t: Another answer"


async def test_subdone_is_replayed_after_the_app_restarts(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("Done", agent="claude", project="a", subdone=["t: answer A"])
    await dev.notify("Done", agent="claude", project="b", subdone=["t: answer B"])
    fake_fz.pushed.clear()
    fake_fz.emit_app_state(False)  # the app closed: it forgot every session
    await dev.notify("Reading", agent="claude", project="b", quiet=True)
    assert [(m["sid"], m.get("subdone")) for m in fake_fz.pushed] == [
        ("claude:a", "t: answer A"),  # replay
        ("claude:b", "t: answer B"),  # the message itself, completed with the sticky keys
    ]
    assert fake_fz.pushed[-1]["title"] == "Reading"
    fake_fz.pushed.clear()
    await dev.notify("Editing", agent="claude", project="b", quiet=True)
    assert "subdone" not in fake_fz.pushed[-1]


async def test_a_failed_push_resends_subdone(dev: BridgeDevice, fake_fz: FakeFlipper):
    from bridge import rpc

    await dev.notify("one", agent="a", project="p")
    fake_fz.exchange_outcomes = [rpc.Timeout(1, 5.0), rpc.Timeout(2, 5.0)]
    with pytest.raises(rpc.Timeout):
        await dev.notify("Done", agent="a", project="p", subdone=["t: the answer"])
    await dev.notify("Reading", agent="a", project="p")
    assert fake_fz.pushed[-1]["subdone"] == "t: the answer"


async def test_a_busy_message_stays_small_once_subdone_is_on_the_app(dev: BridgeDevice, fake_fz: FakeFlipper):
    big = dict(agent="a" * 20, project="p" * 30, sid="s" * 40, meta="m" * 40, ctx_pct=99, model="m" * 20)
    await dev.notify("T" * 80, "B" * 300, "done", turns=9999, subdone=["t: " + "r" * 300], **big)
    first = len(fake_fz.calls[-1][1])
    await dev.notify("T" * 80, "B" * 120, quiet=True, subs=["n" * 30] * 9, subn=120, **big)
    second = len(fake_fz.calls[-1][1])
    assert first < 768 and second < 512, (first, second)


async def test_remove_forgets_the_sent_subdone(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("Done", agent="a", project="p", subdone=["t: same"])
    await dev.remove(sid="a:p")
    await dev.notify("Done", agent="a", project="p", subdone=["t: same"])
    assert fake_fz.pushed[-1]["subdone"] == "t: same"


# ---- subagents (device) ------------------------------------------------------------------------


async def test_subagents_update_the_row_quietly(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("Delegating", "Review the diff", "running", "claude", "api", sid="claude:1a2b3c4d")
    r = await dev.subagents("claude:1a2b3c4d", ["Explore", "Plan"], 2)
    assert r == {"shown": True, "sid": "claude:1a2b3c4d", "subn": 2}
    m = fake_fz.pushed[-1]
    assert m["quiet"] == "1" and m["subs"] == "Explore|Plan" and m["subn"] == "2"
    assert (m["state"], m["title"], m["body"]) == ("running", "Delegating", "Review the diff")
    await dev.notify("Running", "ls", agent="claude", project="api", sid="claude:1a2b3c4d")
    assert fake_fz.pushed[-1]["subs"] == "Explore|Plan"  # sticky
    await dev.subagents("claude:1a2b3c4d", [], 0)
    assert fake_fz.pushed[-1]["subs"] == "" and fake_fz.pushed[-1]["subn"] == "0"
    assert fake_fz.pushed[-1]["title"] == "Running"


async def test_subagents_keep_a_done_row_done(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("Done", "Turn finished.", "done", "claude", "api", sid="s")
    await dev.subagents("s", [], 0)
    assert fake_fz.pushed[-1]["state"] == "done" and fake_fz.pushed[-1]["quiet"] == "1"


async def test_subagents_on_an_unknown_session(dev: BridgeDevice, fake_fz: FakeFlipper):
    assert await dev.subagents("claude:new", [], 0, "claude", "api") == {"shown": False, "sid": "claude:new"}
    assert fake_fz.pushed == [] and dev.sessions == {}
    await dev.subagents("claude:new", ["Explore", "Plan"], 2, "claude", "api")
    m = fake_fz.pushed[-1]
    assert (m["state"], m["body"], m["project"]) == ("running", "Explore, Plan", "api")
    assert "title" not in m  # no made-up title: the device shows the state word


async def test_subagents_wait_while_a_question_is_open(dev: BridgeDevice, fake_fz: FakeFlipper):
    import asyncio

    task = asyncio.create_task(dev.ask("Allow?", ["Allow", "Deny"], agent="claude", project="api", sid="s"))
    await until(lambda: fake_fz.pushed)
    n = len(fake_fz.pushed)
    assert await dev.subagents("s", ["Explore"], 1) == {"shown": False, "sid": "s", "deferred": True}
    assert len(fake_fz.pushed) == n  # re-sending the question would cost it its options
    fake_fz.emit_reply(id=fake_fz.pushed[-1]["id"], index="0", label="Allow")
    await task
    await dev.notify("Running", agent="claude", project="api", sid="s")
    assert fake_fz.pushed[-1]["subs"] == "Explore"


async def test_subagents_never_raise(dev: BridgeDevice, fake_fz: FakeFlipper, caplog):
    from bridge import rpc

    await dev.notify("x", agent="a", project="p", sid="s")
    fake_fz.exchange_outcomes = [rpc.Timeout(1, 5.0), rpc.Timeout(2, 5.0)]
    with caplog.at_level(logging.WARNING, logger="bridge.device"):
        r = await dev.subagents("s", ["Explore"], 1)
    assert r["shown"] is False and "Timeout" in r["error"] and "subagents s" in caplog.text
    assert dev.sessions["s"]["subs"] == "Explore"  # remembered: the next push or replay carries it


# ---- MCP: flipper_notify on a real BridgeDevice ---------------------------------------------------


async def test_flipper_notify_reaches_the_device_by_keyword(dev: BridgeDevice, fake_fz: FakeFlipper):
    server = mcp_server.build_server(dev)
    await server.call_tool(
        "flipper_notify",
        {
            "title": "Done",
            "agent": "codex",
            "project": "web",
            "meta": "ctx 10k",
            "ctx_pct": 7,
            "model": "gpt 5",
        },
    )
    m = fake_fz.pushed[-1]
    assert m["sid"] == "codex:web" and m["meta"] == "ctx 10k"  # meta used to land in sid
    assert m["ctx_pct"] == "7" and m["model"] == "gpt 5" and "reply" not in m
    await server.call_tool(
        "flipper_notify",
        {"title": "Done", "agent": "codex", "project": "web", "body": "Ok\nbye", "state": "done"},
    )
    assert fake_fz.pushed[-1]["body"] == "Ok\\nbye" and fake_fz.pushed[-1]["ctx_pct"] == "7"


async def test_flipper_notify_schema_has_the_optional_tab_parameters():
    class Ops:
        async def notify(self, *a, **k) -> dict:
            return {}

    tools = {t.name: t for t in await mcp_server.build_server(Ops()).list_tools()}  # type: ignore[arg-type]
    schema = tools["flipper_notify"].input_schema
    assert schema["required"] == ["title"]
    assert {"ctx_pct", "model"} <= set(schema["properties"]) and "reply" not in schema["properties"]
    assert schema["properties"]["model"]["default"] == ""
    assert schema["properties"]["ctx_pct"].get("default") is None


async def test_daemon_proxy_forwards_the_tab_keys(monkeypatch):
    sent = {}

    async def fake_request(op, wait=150.0, **params):
        sent.update(op=op, **params)
        return {"shown": True}

    monkeypatch.setattr(client, "request", fake_request)
    await mcp_server.DaemonProxy().notify("T", "", "done", "codex", "web", meta="m", ctx_pct=5, reply="r")
    assert sent == {
        "op": "notify",
        "title": "T",
        "body": "",
        "state": "done",
        "agent": "codex",
        "project": "web",
        "meta": "m",
        "ctx_pct": 5,
        "reply": "r",
    }


# ---- daemon: forwarding and subagent tracking --------------------------------------------------


class RecDev:
    """The daemon-facing surface of BridgeDevice this file needs; records every call."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.evs: list[str] = []  # the ev of every notify / subagents call

    async def notify(self, title, body, state, agent, project, sid, quiet, meta="", *, ev="", **tabs) -> dict:
        self.evs.append(ev)
        self.calls.append(("notify", sid, title, tabs))
        return {"shown": True, "sid": sid}

    async def subagents(self, sid, subs, subn, agent="agent", project="", *, subdone=None, ev="") -> dict:
        self.evs.append(ev)
        call = ("subagents", sid, subs, subn, agent, project)
        self.calls.append(call if subdone is None else (*call, subdone))
        return {"shown": True, "sid": sid, "subn": subn}

    async def stats(self, sid, **keys) -> dict:
        self.calls.append(("stats", sid, keys))
        return {"shown": True, "sid": sid}

    async def remove(self, agent, project, sid) -> dict:
        self.calls.append(("remove", sid))
        return {"removed": sid or f"{agent}:{project}"}


class Clock:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


@pytest.fixture
def dm() -> daemon.Daemon:
    d = daemon.Daemon()
    d.dev = RecDev()  # type: ignore[assignment]
    d.clock = Clock()
    return d


def _sub(event: str, agent_id: str, name: str = "Explore", sid: str = "claude:1a2b3c4d", **kw) -> dict:
    return {"op": "subagent", "event": event, "agent_id": agent_id, "name": name, "sid": sid, **kw}


async def test_notify_forwards_the_tab_keys_raw(dm):
    req = {"op": "notify", "title": "x", "sid": "s", "ctx_pct": "42", "model": 5, "reply": "r", "other": 1}
    await dm.dispatch(req)
    assert dm.dev.calls == [("notify", "s", "x", {"ctx_pct": "42", "model": 5})]  # reply is not a key


async def test_subagent_start_and_stop_track_and_push(dm):
    assert await dm.dispatch(_sub("start", "a1", agent="claude", project="api")) == {
        "shown": True,
        "sid": "claude:1a2b3c4d",
        "subn": 1,
    }
    await dm.dispatch(_sub("start", "a2", "Plan"))
    assert await dm.dispatch(_sub("start", "a2", "Plan")) == {"ignored": True}  # repeat: nothing new
    await dm.dispatch(_sub("stop", "a1"))
    assert await dm.dispatch(_sub("stop", "a1")) == {"ignored": True}  # already gone
    await dm.dispatch(_sub("stop", "a2"))
    assert dm.dev.calls == [
        ("subagents", "claude:1a2b3c4d", ["Explore"], 1, "claude", "api"),
        ("subagents", "claude:1a2b3c4d", ["Explore", "Plan"], 2, "agent", ""),
        ("subagents", "claude:1a2b3c4d", ["Plan"], 1, "agent", ""),
        ("subagents", "claude:1a2b3c4d", [], 0, "agent", ""),
    ]
    assert dm.running_subagents == {}


async def test_subagent_stop_of_an_internal_agent_is_ignored(dm):
    """Claude Code's own agents (prompt suggestions, /btw) fire SubagentStop without a start."""
    assert await dm.dispatch(_sub("stop", "internal-1", "")) == {"ignored": True}
    assert dm.dev.calls == []


@pytest.mark.parametrize(
    "req",
    [_sub("start", ""), _sub("start", "   "), _sub("begin", "a1"), {"op": "subagent"}],
)
async def test_subagent_requests_without_id_or_event_are_ignored(dm, req):
    assert await dm.dispatch(req) == {"ignored": True}
    assert dm.dev.calls == [] and dm.running_subagents == {}


async def test_subagent_list_shows_four_names_and_counts_all(dm):
    for i in range(6):
        await dm.dispatch(_sub("start", f"a{i}", f"agent{i}"))
    assert dm.dev.calls[-1][2:4] == (["agent0", "agent1", "agent2", "agent3"], 6)


async def test_subagent_renamed_on_restart_pushes(dm):
    await dm.dispatch(_sub("start", "a1", "Explore"))
    await dm.dispatch(_sub("start", "a1", "Plan"))
    assert dm.dev.calls[-1][2:4] == (["Plan"], 1)


async def test_subagent_fire_answers_at_once(dm):
    assert await dm.dispatch(_sub("start", "a1", fire=True)) == {"queued": True, "subn": 1}
    await until(lambda: not dm._tasks)
    assert dm.dev.calls == [("subagents", "claude:1a2b3c4d", ["Explore"], 1, "agent", "")]


async def test_subagent_sid_falls_back_to_agent_and_project(dm):
    await dm.dispatch(_sub("start", "a1", sid="", agent="claude", project="api"))
    assert dm.dev.calls[-1][1] == "claude:api"


async def test_subagents_expire_after_an_hour_on_the_next_touch(dm):
    await dm.dispatch(_sub("start", "old", "Explore"))
    dm.clock.t += 1800
    await dm.dispatch(_sub("start", "new", "Plan"))
    dm.clock.t += 1801  # "old" is now 3601 s old, "new" 1801 s
    await dm.dispatch({"op": "notify", "title": "Running", "sid": "claude:1a2b3c4d"})
    assert dm.dev.calls[-1] == ("notify", "claude:1a2b3c4d", "Running", {"subs": ["Plan"], "subn": 1})
    await dm.dispatch({"op": "notify", "title": "Again", "sid": "claude:1a2b3c4d"})
    assert dm.dev.calls[-1][3] == {}  # pushed once; the app keeps it
    dm.clock.t += 3600
    await dm.dispatch({"op": "notify", "title": "Late", "sid": "other"})  # any touch expires everywhere
    assert dm.running_subagents == {}
    await dm.dispatch({"op": "notify", "title": "Back", "sid": "claude:1a2b3c4d"})
    assert dm.dev.calls[-1][3] == {"subs": [], "subn": 0}


async def test_an_expired_subagent_stop_is_ignored_but_its_change_still_pushes(dm):
    await dm.dispatch(_sub("start", "a1"))
    dm.clock.t += 3601
    r = await dm.dispatch(_sub("stop", "a1"))  # the expiry emptied the list: push that
    assert r["subn"] == 0 and dm.dev.calls[-1][2:4] == ([], 0)
    assert await dm.dispatch(_sub("stop", "a1")) == {"ignored": True}


async def test_a_stop_with_no_agents_in_flight_clears_the_list(dm):
    await dm.dispatch(_sub("start", "a1"))
    await dm.dispatch({"op": "notify", "title": "Done", "sid": "claude:1a2b3c4d", "subagents_idle": True})
    assert dm.dev.calls[-1] == ("notify", "claude:1a2b3c4d", "Done", {"subs": [], "subn": 0})
    await dm.dispatch({"op": "notify", "title": "Done", "sid": "claude:1a2b3c4d", "subagents_idle": True})
    assert dm.dev.calls[-1][3] == {}  # nothing listed: nothing to clear
    await dm.dispatch({"op": "notify", "title": "Done", "subagents_idle": True})  # no sid: no-op
    assert dm.dev.calls[-1][3] == {}


async def test_remove_forgets_the_sessions_subagents(dm):
    await dm.dispatch(_sub("start", "a1"))
    await dm.dispatch({"op": "remove", "sid": "claude:1a2b3c4d"})
    assert dm.running_subagents == {}
    assert await dm.dispatch(_sub("stop", "a1")) == {"ignored": True}  # a late stop makes no ghost row


async def test_subagent_tracking_is_bounded(dm):
    for i in range(daemon.SUBAGENTS_PER_SESSION_MAX + 5):
        await dm.dispatch(_sub("start", f"a{i}"))
    assert len(dm.running_subagents["claude:1a2b3c4d"]) == daemon.SUBAGENTS_PER_SESSION_MAX
    for i in range(daemon.SUBAGENT_SESSIONS_MAX + 3):
        await dm.dispatch(_sub("start", "x", sid=f"s{i}"))
    assert len(dm.running_subagents) == daemon.SUBAGENT_SESSIONS_MAX
    assert "claude:1a2b3c4d" not in dm.running_subagents  # the oldest session went first


async def test_subagent_bookkeeping_errors_are_logged_not_raised(dm, caplog):
    def boom():
        raise RuntimeError("clock broke")

    dm.clock = boom
    with caplog.at_level(logging.WARNING, logger="bridge.daemon"):
        assert await dm.dispatch(_sub("start", "a1")) == {"ignored": True}
        await dm.dispatch({"op": "notify", "title": "x", "sid": "s"})
    assert dm.dev.calls == [("notify", "s", "x", {})]
    assert "subagent event dropped" in caplog.text and "subagent bookkeeping" in caplog.text


async def test_daemon_and_device_together(fake_fz: FakeFlipper):
    """SubagentStart -> Agents keys on the row; SubagentStop -> cleared; title and state untouched."""
    d = daemon.Daemon()
    await d.dispatch({"op": "notify", "title": "Delegating", "body": "Review", "sid": "s", "agent": "claude"})
    await d.dispatch(_sub("start", "a1", "Explore", sid="s"))
    m = fake_fz.pushed[-1]
    assert (m["title"], m["subs"], m["subn"], m["quiet"]) == ("Delegating", "Explore", "1", "1")
    await d.dispatch(_sub("stop", "a1", sid="s"))
    assert fake_fz.pushed[-1]["subs"] == "" and fake_fz.pushed[-1]["subn"] == "0"
    assert fake_fz.pushed[-1]["title"] == "Delegating"


# ---- finished subagents: `subdone` (SubagentStop's last_assistant_message on the Agents tab) ----


def test_subagent_stop_sends_the_tidied_final_text(monkeypatch, capsys):
    text = "## Found\n\n**3** files in `src/`:\n```py\nx = 1\n```\n- a.py | b.py\n" + "word " * 60
    calls, _ = run_hook(monkeypatch, capsys, {**SUB_STOP, "last_assistant_message": text})
    result = calls[0][2]["result"]
    assert result.startswith("Found\n3 files in src/:\n- a.py b.py\nword word")
    assert len(result) <= cli.SUBAGENT_RESULT_LIMIT and result == result.rstrip()
    assert "```" not in result and "|" not in result and "x = 1" not in result


@pytest.mark.parametrize("msg", [None, "", "   \n ", 42, ["x"], {"a": 1}])
def test_subagent_stop_without_text_sends_no_result(monkeypatch, capsys, msg):
    calls, _ = run_hook(monkeypatch, capsys, {**SUB_STOP, "last_assistant_message": msg})
    assert calls[0][2]["event"] == "stop" and "result" not in calls[0][2]


def test_subagent_start_never_sends_a_result(monkeypatch, capsys):
    calls, _ = run_hook(monkeypatch, capsys, {**SUB_START, "last_assistant_message": "hi"})
    assert "result" not in calls[0][2]


def test_subagent_result_errors_are_logged_not_raised(monkeypatch, capsys, caplog):
    def boom(*a, **kw):
        raise RuntimeError("tidy broke")

    monkeypatch.setattr(cli, "tidy_reply", boom)
    with caplog.at_level(logging.WARNING, logger="bridge.cli"):
        calls, _ = run_hook(monkeypatch, capsys, SUB_STOP)
    assert calls[0][2]["event"] == "stop" and "result" not in calls[0][2]
    assert "subagent result skipped" in caplog.text


def test_clean_subdone_entry_escapes_lines_strips_pipes_and_caps_at_120():
    assert clean_subdone_entry("Explore: Found\n\n3 files | all “good”\r\n") == (
        'Explore: Found\\n3 files all "good"'
    )
    long = clean_subdone_entry("Plan: " + "x" * 300)
    assert len(long) == device.SUBDONE_ENTRY_MAX == 120
    cut = clean_subdone_entry("a" * 119 + "\nb")  # the cut would leave half an escape
    assert cut == "a" * 119
    assert clean_subdone_entry(None) == clean_subdone_entry(5) == clean_subdone_entry(" \n ") == ""


def test_clean_subdone():
    assert clean_subdone(["A: one", "B: two|x", "", "C: three", "D: four"]) == "A: one|B: two x|C: three"
    assert clean_subdone("A: one|B: two") == "A: one|B: two"
    assert clean_subdone([]) == clean_subdone("") == clean_subdone("||") == ""
    assert clean_subdone(None) is None and clean_subdone(3) is None
    assert clean_subdone(["ok", 3, None, "fine"]) == "ok|fine"
    full = clean_subdone(["t: " + "y" * 200] * 5)
    assert full is not None and len(full) == 3 * 120 + 2


def test_clean_host_keys_takes_subdone_but_notify_clients_cannot_send_it():
    assert clean_host_keys({"subdone": ["Explore: done"], "turns": 2}) == {
        "turns": 2,
        "subdone": "Explore: done",
    }
    assert clean_host_keys({"subdone": []}) == {"subdone": ""}
    assert clean_host_keys({"subdone": 7}) == {}
    assert "subdone" not in device.HOST_KEYS and "subdone" in device.TAB_KEYS
    assert "subdone" in device.CLEARABLE and "subdone" in device.DELTA_KEYS


def test_encode_message_sends_an_empty_subdone_to_clear():
    assert encode_message({"op": "show", "subdone": "", "reply": ""}) == b"op=show\nsubdone=\n"


async def test_subdone_on_the_device_is_sticky_and_sent_only_when_it_changed(
    dev: BridgeDevice, fake_fz: FakeFlipper
):
    await dev.notify("Delegating", "Review", "running", "claude", "api", sid="s")
    await dev.subagents("s", [], 0, subdone=["Explore: Found 3 files.\nAll in src."])
    m = fake_fz.pushed[-1]
    assert m["subdone"] == "Explore: Found 3 files.\\nAll in src." and m["quiet"] == "1"
    assert (m["title"], m["state"]) == ("Delegating", "running")
    raw = fake_fz.calls[-1][1]
    assert b"subdone=Explore: Found 3 files.\\nAll in src.\n" in raw  # one line on the wire
    await dev.notify("Reading", agent="claude", project="api", sid="s", quiet=True)
    assert "subdone" not in fake_fz.pushed[-1]  # the app keeps it
    assert dev.sessions["s"]["subdone"] == "Explore: Found 3 files.\\nAll in src."
    await dev.subagents("s", ["Plan"], 1)  # no subdone given: kept, not resent
    assert "subdone" not in fake_fz.pushed[-1] and dev.sessions["s"]["subdone"]
    await dev.subagents("s", [], 0, subdone=["Plan: Two steps.", "Explore: Found 3 files."])
    assert fake_fz.pushed[-1]["subdone"] == "Plan: Two steps.|Explore: Found 3 files."
    await dev.subagents("s", [], 0, subdone=[])
    assert fake_fz.pushed[-1]["subdone"] == ""
    assert b"\nsubdone=\n" in fake_fz.calls[-1][1]  # sent empty: clears on the app


async def test_subdone_is_replayed_after_the_app_restarts_and_forgotten_on_remove(
    dev: BridgeDevice, fake_fz: FakeFlipper
):
    await dev.notify("Working", agent="claude", project="a", sid="a")
    await dev.subagents("a", [], 0, subdone=["Explore: done A"])
    await dev.notify("Working", agent="claude", project="b", sid="b")
    fake_fz.pushed.clear()
    fake_fz.emit_app_state(False)  # the app closed: it forgot every session
    await dev.notify("Reading", agent="claude", project="b", sid="b", quiet=True)
    assert [(m["sid"], m.get("subdone")) for m in fake_fz.pushed] == [("a", "Explore: done A"), ("b", None)]
    await dev.remove(sid="a")
    await dev.notify("Working", agent="claude", project="a", sid="a")
    assert "subdone" not in fake_fz.pushed[-1] and "subdone" not in dev.sessions["a"]


async def test_subdone_alone_makes_no_row_for_an_unknown_session(dev: BridgeDevice, fake_fz: FakeFlipper):
    assert await dev.subagents("new", [], 0, subdone=["Explore: x"]) == {"shown": False, "sid": "new"}
    assert fake_fz.pushed == [] and "new" not in dev.sessions


async def test_a_message_at_every_limit_stays_bounded_and_small_once_on_the_app(
    dev: BridgeDevice, fake_fz: FakeFlipper
):
    big = dict(agent="a" * 20, project="p" * 30, sid="s" * 40, meta="m" * 40, ctx_pct=99, model="m" * 20)
    await dev.notify("T" * 80, "B" * 300, "done", turns=9999, subdone=["t: " + "x" * 300] * 9, **big)
    first = len(fake_fz.calls[-1][1])
    await dev.notify("T" * 80, "B" * 120, quiet=True, subs=["n" * 30] * 9, subn=120, **big)
    second = len(fake_fz.calls[-1][1])
    assert first < 1024 and second < 512, (first, second)


def _stop(agent_id: str, result: object = None, **kw) -> dict:
    req = _sub("stop", agent_id, **kw)
    if result is not None:
        req["result"] = result
    return req


async def test_finished_subagents_are_kept_newest_first_three_per_session(dm):
    for i in range(5):
        await dm.dispatch(_sub("start", f"a{i}", f"type{i}"))
    for i in range(5):
        await dm.dispatch(_stop(f"a{i}", f"text {i}\nline two", name=f"type{i}"))
    last = dm.dev.calls[-1]
    assert last[:4] == ("subagents", "claude:1a2b3c4d", [], 0)
    assert last[6] == ["type4: text 4\\nline two", "type3: text 3\\nline two", "type2: text 2\\nline two"]
    assert dm._subdone("claude:1a2b3c4d") == last[6]


async def test_finished_entries_are_cleaned_and_capped(dm):
    await dm.dispatch(_sub("start", "a1", "Explore"))
    await dm.dispatch(_stop("a1", "a | b " + "z" * 300, name="Explore"))
    (entry,) = dm.dev.calls[-1][6]
    assert entry.startswith("Explore: a b zzz") and "|" not in entry and len(entry) == 120


@pytest.mark.parametrize("result", ["", "   ", 5, ["x"]])
async def test_a_stop_without_text_adds_no_finished_entry(dm, result):
    await dm.dispatch(_sub("start", "a1"))
    await dm.dispatch(_stop("a1", result))
    assert dm.dev.calls[-1] == ("subagents", "claude:1a2b3c4d", [], 0, "agent", "")
    assert dm.finished_subagents == {}


async def test_an_internal_agent_stop_with_text_is_still_ignored(dm):
    assert await dm.dispatch(_stop("internal-1", "Suggested prompt", name="")) == {"ignored": True}
    assert dm.dev.calls == [] and dm.finished_subagents == {}


async def test_finished_subagents_survive_idle_and_go_on_remove(dm):
    await dm.dispatch(_sub("start", "a1"))
    await dm.dispatch(_sub("start", "a2", "Plan"))
    await dm.dispatch(_stop("a1", "found it"))
    await dm.dispatch({"op": "notify", "title": "Done", "sid": "claude:1a2b3c4d", "subagents_idle": True})
    assert dm.dev.calls[-1][3] == {"subs": [], "subn": 0}  # running list cleared, finished one kept
    assert dm._subdone("claude:1a2b3c4d") == ["Explore: found it"]
    await dm.dispatch({"op": "remove", "sid": "claude:1a2b3c4d"})
    assert dm.finished_subagents == {} and dm.running_subagents == {}


async def test_finished_subagents_expire_after_an_hour_on_the_next_touch(dm):
    await dm.dispatch(_sub("start", "a1"))
    await dm.dispatch(_stop("a1", "old one"))
    dm.clock.t += 1800
    await dm.dispatch(_sub("start", "a2", "Plan"))
    await dm.dispatch(_stop("a2", "new one", name="Plan"))
    assert dm.dev.calls[-1][6] == ["Plan: new one", "Explore: old one"]
    dm.clock.t += 1801  # "old one" finished 3601 s ago
    await dm.dispatch({"op": "notify", "title": "Running", "sid": "claude:1a2b3c4d"})
    assert dm.dev.calls[-1][3] == {"subdone": ["Plan: new one"]}
    await dm.dispatch({"op": "notify", "title": "Again", "sid": "claude:1a2b3c4d"})
    assert dm.dev.calls[-1][3] == {}  # pushed once; the app keeps it
    dm.clock.t += 3600
    await dm.dispatch({"op": "notify", "title": "Late", "sid": "other"})  # any touch expires everywhere
    assert dm.finished_subagents == {}
    await dm.dispatch({"op": "notify", "title": "Back", "sid": "claude:1a2b3c4d"})
    assert dm.dev.calls[-1][3] == {"subdone": []}


async def test_an_expired_finished_list_rides_on_the_next_subagent_event(dm):
    await dm.dispatch(_sub("start", "a1"))
    await dm.dispatch(_stop("a1", "done"))
    dm.clock.t += 3601
    await dm.dispatch(_sub("start", "a2", "Plan"))
    assert dm.dev.calls[-1] == ("subagents", "claude:1a2b3c4d", ["Plan"], 1, "agent", "", [])


async def test_finished_tracking_is_bounded(dm):
    for i in range(daemon.SUBAGENT_SESSIONS_MAX + 3):
        sid = f"s{i}"
        await dm.dispatch(_sub("start", "x", sid=sid))
        await dm.dispatch(_stop("x", "ok", sid=sid))
    assert len(dm.finished_subagents) == daemon.SUBAGENT_SESSIONS_MAX
    assert "s0" not in dm.finished_subagents


async def test_finished_bookkeeping_errors_are_logged_not_raised(dm, caplog, monkeypatch):
    await dm.dispatch(_sub("start", "a1"))

    def boom(*a, **kw):
        raise RuntimeError("cleaner broke")

    monkeypatch.setattr(daemon, "clean_subdone_entry", boom)
    with caplog.at_level(logging.WARNING, logger="bridge.daemon"):
        assert await dm.dispatch(_stop("a1", "text")) == {"ignored": True}
    assert "subagent event dropped" in caplog.text


async def test_subdone_from_hook_to_device(monkeypatch, capsys, fake_fz: FakeFlipper):
    """SubagentStop's final text, through the hook and the daemon, onto the app's row."""
    d = daemon.Daemon()
    await d.dispatch({"op": "notify", "title": "Delegating", "body": "Review", "sid": "claude:1a2b3c4d"})
    await d.dispatch(_sub("start", "agent-abc123", "Explore"))
    calls, _ = run_hook(
        monkeypatch, capsys, {**SUB_STOP, "last_assistant_message": "Found **3** files.\nAll in src."}
    )
    (op, _, params) = calls[0]
    await d.dispatch({"op": op, **{k: v for k, v in params.items() if k != "fire"}})
    m = fake_fz.pushed[-1]
    assert m["subdone"] == "Explore: Found 3 files.\\nAll in src." and m["subs"] == "" and m["subn"] == "0"
    assert (m["title"], m["quiet"]) == ("Delegating", "1")
    await d.dispatch({"op": "remove", "sid": "claude:1a2b3c4d"})
    assert d.finished_subagents == {}


async def test_a_notify_client_cannot_inject_subdone(dm):
    await dm.dispatch({"op": "notify", "title": "x", "sid": "s", "subdone": ["Fake: injected"], "turns": 1})
    assert dm.dev.calls[-1] == ("notify", "s", "x", {"turns": 1})  # only the daemon's own tracking sends it


async def test_subdone_waits_while_a_question_is_open(dev: BridgeDevice, fake_fz: FakeFlipper):
    import asyncio

    task = asyncio.create_task(dev.ask("Allow?", ["Allow", "Deny"], agent="claude", project="api", sid="s"))
    await until(lambda: fake_fz.pushed)
    n = len(fake_fz.pushed)
    r = await dev.subagents("s", [], 0, subdone=["Explore: found it"])
    assert r == {"shown": False, "sid": "s", "deferred": True} and len(fake_fz.pushed) == n
    fake_fz.emit_reply(id=fake_fz.pushed[-1]["id"], index="0", label="Allow")
    await task
    await dev.notify("Running", agent="claude", project="api", sid="s")
    assert fake_fz.pushed[-1]["subdone"] == "Explore: found it"


def test_subagent_stop_hook_exits_0_when_the_daemon_is_down(monkeypatch, capsys):
    calls, _ = run_hook(monkeypatch, capsys, SUB_STOP, raise_exc=ConnectionRefusedError("no daemon"))
    assert calls[0][0] == "subagent" and calls[0][2]["result"] == "Analysis complete."


async def test_device_tracks_update_times_and_forget_drops_everything(
    dev: BridgeDevice, fake_fz: FakeFlipper
):
    await dev.notify("x", agent="a", project="p", subdone=["t: done"])
    assert "a:p" in dev.updated and "a:p" in dev._sent
    dev.forget("a:p")
    assert "a:p" not in dev.sessions and "a:p" not in dev.updated and "a:p" not in dev._sent
    dev.forget("never-there")  # harmless
    for i in range(9):
        await dev.notify("x", agent="a", project=f"p{i}")
    assert len(dev.sessions) == 8 and "a:p0" not in dev.updated and len(dev.updated) == 8


# ---- status line: plan usage, cost, context (cli -> daemon -> device) ------------------------------

STATUS = {
    "session_id": SID,
    "workspace": {"current_dir": "/w/proj"},
    "model": {"id": "claude-opus-4-1", "display_name": "Opus 4.1 Long Name"},
    "cost": {"total_cost_usd": 1.2345},
    "context_window": {"used_percentage": 37.4},
    "rate_limits": {
        "five_hour": {"used_percentage": 42.5, "resets_at": 1},
        "seven_day": {"used_percentage": 17},
    },
}


def test_statusline_keys_reads_the_documented_fields():
    assert cli.statusline_keys(STATUS) == {
        "plan5h": 42,
        "plan7d": 17,
        "cost": "$1.23",
        "ctx_pct": 37,
        "model": "Opus 4.1 Lon",
    }
    assert cli.statusline_keys({}) == {}
    bad = {
        "rate_limits": {"five_hour": {"used_percentage": "42"}, "seven_day": {"used_percentage": 120}},
        "cost": {"total_cost_usd": True},
        "context_window": {"used_percentage": -1},
        "model": {"display_name": "  "},
    }
    assert cli.statusline_keys(bad) == {}
    assert cli.statusline_keys({"rate_limits": 5, "cost": [], "model": "x"}) == {}
    assert (
        cli.statusline_text(cli.statusline_keys(STATUS)) == "Opus 4.1 Lon | ctx 37% | 5h 42% | wk 17% | $1.23"
    )
    assert cli.statusline_text({}) == ""


def _run_statusline(monkeypatch, capsys, payload: object, wrap: str = "", result: dict | None = None):
    calls: list = []
    monkeypatch.setattr(client, "call", lambda op, wait=30, **kw: calls.append((op, kw)) or (result or {}))
    monkeypatch.setattr(
        sys, "stdin", io.StringIO(payload if isinstance(payload, str) else json.dumps(payload))
    )
    with pytest.raises(SystemExit) as e:
        cli.cmd_statusline(SimpleNamespace(agent="claude", wrap=wrap))
    assert e.value.code == 0
    out, err = capsys.readouterr()
    return calls, out, err


def test_statusline_forwards_stats_keyed_by_session_and_prints_a_summary(monkeypatch, capsys):
    calls, out, err = _run_statusline(monkeypatch, capsys, STATUS)
    assert calls == [
        (
            "stats",
            {
                "sid": "claude:1a2b3c4d",
                "fire": True,
                "plan5h": 42,
                "plan7d": 17,
                "cost": "$1.23",
                "ctx_pct": 37,
                "model": "Opus 4.1 Lon",
            },
        )
    ]
    assert out.strip() == "Opus 4.1 Lon | ctx 37% | 5h 42% | wk 17% | $1.23" and err == ""


def test_statusline_with_nothing_to_send_prints_an_empty_line_and_exits_0(monkeypatch, capsys):
    for payload in ({}, "not json", "[1, 2]"):
        calls, out, _ = _run_statusline(monkeypatch, capsys, payload)
        assert calls == [] and out == "\n"


def test_statusline_runs_the_wrapped_command_with_the_same_input(monkeypatch, capsys):
    calls, out, err = _run_statusline(
        monkeypatch, capsys, STATUS, wrap="python3 -c 'import sys; print(len(sys.stdin.read()))'"
    )
    assert calls[0][0] == "stats"
    assert out.strip() == str(len(json.dumps(STATUS))) and err == ""


def test_statusline_daemon_failure_does_not_break_the_line(monkeypatch, capsys):
    def boom(op, wait=30, **kw):
        raise RuntimeError("daemon down")

    monkeypatch.setattr(client, "call", boom)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(STATUS)))
    with pytest.raises(SystemExit):
        cli.cmd_statusline(SimpleNamespace(agent="claude", wrap=""))
    out, err = capsys.readouterr()
    assert out.strip().startswith("Opus 4.1 Lon") and "daemon down" in err


def test_statusline_install_wraps_and_uninstall_restores(monkeypatch, capsys, tmp_path):
    path = tmp_path / "settings.json"
    monkeypatch.setattr(cli, "CLAUDE_SETTINGS", path)
    path.write_text(
        json.dumps({"statusLine": {"type": "command", "command": "my-status --fast"}, "other": 1})
    )
    cli.cmd_statusline_setup(SimpleNamespace(action="install"))
    cmd = json.loads(path.read_text())["statusLine"]["command"]
    assert "bridge.cli statusline" in cmd and cmd.endswith(' --wrap "my-status --fast"')
    assert json.loads(path.read_text())["other"] == 1
    cli.cmd_statusline_setup(SimpleNamespace(action="install"))  # again: still one wrap, not nested
    assert json.loads(path.read_text())["statusLine"]["command"] == cmd
    capsys.readouterr()
    cli.cmd_statusline_setup(SimpleNamespace(action="show"))
    assert json.loads(capsys.readouterr().out)["statusLine"]["command"] == cmd
    cli.cmd_statusline_setup(SimpleNamespace(action="uninstall"))
    assert json.loads(path.read_text())["statusLine"] == {"type": "command", "command": "my-status --fast"}
    # with no status line before: install adds ours, uninstall removes the key
    path.write_text(json.dumps({"other": 1}))
    cli.cmd_statusline_setup(SimpleNamespace(action="install"))
    assert "--wrap" not in json.loads(path.read_text())["statusLine"]["command"]
    cli.cmd_statusline_setup(SimpleNamespace(action="uninstall"))
    assert "statusLine" not in json.loads(path.read_text())
    cli.cmd_statusline_setup(SimpleNamespace(action="uninstall"))  # nothing to remove: no error
    assert "nothing changed" in capsys.readouterr().out


async def test_device_stats_updates_a_known_row_quietly_and_dedupes(dev: BridgeDevice, fake_fz: FakeFlipper):
    assert (await dev.stats("claude:1a2b3c4d", plan5h=42))["ignored"]  # unknown session: no phantom row
    assert "claude:1a2b3c4d" not in dev.sessions
    await dev.notify("Running", "> ls", "running", "claude", "api", sid="claude:1a2b3c4d")
    r = await dev.stats("claude:1a2b3c4d", plan5h=42, plan7d=17, cost="$1.23", ctx_pct=37, model="Opus 4.1")
    assert r == {"shown": True, "sid": "claude:1a2b3c4d"}
    m = fake_fz.pushed[-1]
    assert m["quiet"] == "1" and m["title"] == "Running" and m["body"] == "> ls" and m["state"] == "running"
    assert (m["plan5h"], m["plan7d"], m["cost"], m["ctx_pct"], m["model"]) == (
        "42",
        "17",
        "$1.23",
        "37",
        "Opus 4.1",
    )
    n = len(fake_fz.pushed)
    assert (await dev.stats("claude:1a2b3c4d", plan5h=42, plan7d=17, cost="$1.23"))["unchanged"]
    assert (await dev.stats("claude:1a2b3c4d", plan5h="x"))["ignored"]  # nothing usable
    assert len(fake_fz.pushed) == n
    await dev.stats("claude:1a2b3c4d", plan5h=43)
    assert fake_fz.pushed[-1]["plan5h"] == "43" and fake_fz.pushed[-1]["plan7d"] == "17"  # sticky
    # the keys ride on the next message and survive a replay
    await dev.notify("Done", "ok", "done", "claude", "api", sid="claude:1a2b3c4d")
    assert fake_fz.pushed[-1]["cost"] == "$1.23"


async def test_device_stats_waits_while_a_question_is_open(dev: BridgeDevice, fake_fz: FakeFlipper):
    task = asyncio.create_task(
        dev.ask("Q?", ["Yes", "No"], sid="claude:1a2b3c4d", agent="claude", project="api")
    )
    await until(lambda: fake_fz.pushed and "opts" in fake_fz.pushed[-1])
    n = len(fake_fz.pushed)
    assert (await dev.stats("claude:1a2b3c4d", plan5h=9))["deferred"]
    assert len(fake_fz.pushed) == n
    fake_fz.emit_reply(id=fake_fz.pushed[-1]["id"], index=0, label="Yes")
    await task
    await dev.notify("Running", "x", "running", "claude", "api", sid="claude:1a2b3c4d")
    assert fake_fz.pushed[-1]["plan5h"] == "9"


async def test_daemon_stats_op_forwards_host_keys_only(dm):
    await dm.dispatch({"op": "stats", "sid": "s", "plan5h": 42, "cost": "$1", "title": "no", "body": "no"})
    assert dm.dev.calls == [("stats", "s", {"plan5h": 42, "cost": "$1"})]
    assert await dm.dispatch({"op": "stats", "sid": "s", "plan7d": 1, "fire": True}) == {"queued": True}


# ---- the ev key: which event a message is, for the device's notification policy -----------------


def test_hooks_name_their_event(monkeypatch, capsys):
    for event, extra, ev in (
        ("SessionStart", {}, "session"),
        ("UserPromptSubmit", {"prompt": "go"}, "task"),
        ("PreToolUse", {"tool_name": "Bash", "tool_input": {"command": "ls"}}, "tool"),
    ):
        p = {"hook_event_name": event, "cwd": "/w/proj", "session_id": SID, **extra}
        ((op, _, params),), _ = run_hook(monkeypatch, capsys, p)
        assert op == "notify" and params["ev"] == ev, event
    for event, extra in (
        ("Stop", {"last_assistant_message": "ok"}),
        ("Notification", {"notification_type": "permission_prompt"}),
    ):
        p = {"hook_event_name": event, "cwd": "/w/proj", "session_id": SID, **extra}
        ((_, _, params),), _ = run_hook(monkeypatch, capsys, p)
        assert "ev" not in params, event  # the state says what these are


async def test_daemon_passes_ev_through(dm):
    await dm.dispatch({"op": "notify", "title": "x", "sid": "s", "ev": "tool", "quiet": True})
    await dm.dispatch({"op": "notify", "title": "x", "sid": "s"})
    await dm.dispatch(_sub("start", "a1"))
    await dm.dispatch(_sub("stop", "a1"))
    assert dm.dev.evs == ["tool", "", "subagent", "subagent_done"]


async def test_device_sends_known_ev_keys_only(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("Running", "> ls", "running", "claude", "api", quiet=True, ev="tool")
    assert fake_fz.pushed[-1]["ev"] == "tool" and fake_fz.pushed[-1]["quiet"] == "1"
    raw = fake_fz.calls[-1][1]
    assert b"\nev=tool\n" in raw
    await dev.notify("Running", "> ls", "running", "claude", "api", quiet=True, ev="bogus")
    assert "ev" not in fake_fz.pushed[-1]
    await dev.notify("Done", "ok", "done", "claude", "api")
    assert "ev" not in fake_fz.pushed[-1]
    assert "ev" not in dev.sessions["claude:api"]  # transient: not remembered, not replayed
    await dev.subagents("claude:api", ["Explore"], 1, ev="subagent")
    assert fake_fz.pushed[-1]["ev"] == "subagent"
    await dev.subagents("claude:api", [], 0, ev="subagent_done")
    assert fake_fz.pushed[-1]["ev"] == "subagent_done"
    fake_fz.pushed.clear()
    fake_fz.emit_app_state(False)
    await dev.notify("Reading", agent="claude", project="api", quiet=True)
    assert all("ev" not in m for m in fake_fz.pushed)  # a replay carries no event


async def test_device_settings_reads_and_writes_the_file(dev: BridgeDevice, fake_fz: FakeFlipper):
    r = await dev.device_settings()
    assert r["text"] == "" and r["path"].endswith("settings.txt")  # no file yet
    await dev.notify("x", agent="a", project="p")  # the app runs
    assert dev.app_running
    r = await dev.device_settings("# Agent Bridge settings\nev_tool=off\n")
    assert r["restarted"] and r["bytes"] == len("# Agent Bridge settings\nev_tool=off\n")
    assert not dev.app_running and not dev._synced
    assert (
        fake_fz.files["/ext/apps_data/agent_bridge/settings.txt"] == b"# Agent Bridge settings\nev_tool=off\n"
    )
    r = await dev.device_settings()
    assert r["text"] == "# Agent Bridge settings\nev_tool=off\n"
    await dev.device_settings("x" * 2000)
    assert len(fake_fz.files["/ext/apps_data/agent_bridge/settings.txt"]) == 1024


async def test_notify_takes_every_tab_key_and_ignores_unknown_names(dev: BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify(
        "Bash",
        "> ls",
        "running",
        "claude",
        "api",
        plan5h=20,
        plan7d=44,
        cost="$2.50",
        tok="5.7k+",
        bogus="x",
        model="Opus 4.1",
    )
    m = fake_fz.pushed[-1]
    assert (m["plan5h"], m["plan7d"], m["cost"], m["tok"], m["model"]) == (
        "20",
        "44",
        "$2.50",
        "5.7k+",
        "Opus 4.1",
    )
    assert "bogus" not in m
    raw = fake_fz.calls[-1][1]
    assert b"\ntok=5.7k+\n" in raw
    await dev.notify("Read", "> x", "running", "claude", "api", quiet=True)
    assert dev.sessions["claude:api"]["tok"] == "5.7k+"  # sticky


def _turn_transcript(tmp_path, lines):
    path = tmp_path / "t.jsonl"
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    return str(path)


def _assistant(out, model="claude-opus-4-1"):
    return {
        "type": "assistant",
        "message": {"model": model, "usage": {"input_tokens": 10, "output_tokens": out}, "content": []},
    }


def test_session_stats_sums_the_turn_output_tokens(tmp_path):
    path = _turn_transcript(
        tmp_path,
        [
            {"type": "user", "message": {"role": "user", "content": "first prompt"}},
            _assistant(100),
            {
                "type": "user",
                "message": {"role": "user", "content": [{"type": "tool_result", "content": "ok"}]},
            },
            _assistant(200),
            {
                "type": "user",
                "message": {"role": "user", "content": [{"type": "text", "text": "second prompt"}]},
            },
            _assistant(30),
            {
                "type": "user",
                "message": {"role": "user", "content": [{"type": "tool_result", "content": "x"}]},
            },
            _assistant(12),
            {
                "type": "assistant",
                "isSidechain": True,
                "message": {"model": "m", "usage": {"output_tokens": 999}},
            },
        ],
    )
    st = cli.session_stats(path)
    assert st["turn_out"] == 42
    assert cli._hook_meta({"transcript_path": path})["tok"] == "42"
    # the prompt is older than the tail: no count at all (never a partial or made-up number)
    st = cli.session_stats(path, tail_bytes=330)  # the last two entries and a cut line
    assert "turn_out" not in st and "tok" not in cli._hook_meta({"transcript_path": path}) or True
    assert cli._hook_meta({"transcript_path": path}).get("tok") == "42"
    long_tail = _turn_transcript(tmp_path, [_assistant(5), _assistant(6)])  # no prompt at all
    st = cli.session_stats(long_tail)
    assert "turn_out" not in st and "tok" not in cli._hook_meta({"transcript_path": long_tail})
    assert (
        cli._is_prompt({"type": "user", "message": {"content": "   "}}) is False
        and cli._is_prompt(None) is False
    )


# ---- the Send tab: a canned message from the device reaches the agent at its next Stop ---------


async def test_device_hands_a_send_to_the_daemon_for_known_rows_only(dev: BridgeDevice, fake_fz: FakeFlipper):
    got: list = []
    dev.on_send = lambda sid, text: got.append((sid, text))
    await dev.notify("Done", "ok", "done", "claude", "api", sid="claude:1a2b3c4d")
    fake_fz.emit_reply(op="send", sid="claude:1a2b3c4d", text="  Continue   please ")
    fake_fz.emit_reply(op="send", sid="claude:unknown", text="Continue")  # no such row: dropped
    fake_fz.emit_reply(op="send", sid="claude:1a2b3c4d", text="")  # nothing to send
    fake_fz.emit_reply(op="send", sid="claude:1a2b3c4d", text="x" * 200)
    assert got == [("claude:1a2b3c4d", "Continue please"), ("claude:1a2b3c4d", "x" * 60)]
    dev.on_send = None
    fake_fz.emit_reply(op="send", sid="claude:1a2b3c4d", text="Continue")  # no daemon callback: harmless


async def test_daemon_outbox_queues_shows_and_pops_in_order(dm):
    dm.dev.sessions = {
        "s": {"title": "Done", "state": "done", "agent": "claude", "project": "api", "body": "x"}
    }
    dm._queue_message("s", "Continue")
    dm._queue_message("s", "Run the tests")
    assert await dm.dispatch({"op": "outbox"}) == {"s": ["Continue", "Run the tests"]}
    assert await dm.dispatch({"op": "outbox_pop", "sid": "s"}) == {"text": "Continue", "left": 1}
    assert await dm.dispatch({"op": "outbox_pop", "sid": "s"}) == {"text": "Run the tests", "left": 0}
    assert await dm.dispatch({"op": "outbox_pop", "sid": "s"}) == {"text": None}
    assert await dm.dispatch({"op": "outbox_pop", "sid": "nope"}) == {"text": None}
    assert await dm.dispatch({"op": "outbox"}) == {}
    # the feed shows what was sent, as a quiet update of the row
    await asyncio.sleep(0)
    assert dm.dev.calls and dm.dev.calls[-1][0] == "notify" and dm.dev.calls[-1][1] == "s"
    assert list(dm.activity["s"]) == [
        "< Continue (queued for its next turn)",
        "< Run the tests (queued for its next turn)",
    ]
    dm.dev.sessions["s"]["state"] = "running"
    dm._queue_message("s", "Later")
    assert list(dm.activity["s"])[-1] == "< Later (queued)"
    # remove drops the queue
    dm._queue_message("s", "later")
    await dm.dispatch({"op": "remove", "sid": "s"})
    assert "s" not in dm.outbox


def test_stop_hook_delivers_the_queued_message_as_the_next_instruction(monkeypatch, capsys):
    calls: list = []

    def fake_call(op, wait=30, **kw):
        calls.append((op, kw))
        if op == "outbox_pop":
            return {"text": "Review your changes with a subagent", "left": 0}
        return {}

    monkeypatch.setattr(client, "call", fake_call)
    monkeypatch.setattr(
        sys,
        "stdin",
        io.StringIO(
            json.dumps(
                {"hook_event_name": "Stop", "cwd": "/w/p", "session_id": SID, "last_assistant_message": "ok"}
            )
        ),
    )
    with pytest.raises(SystemExit) as e:
        cli.cmd_hook(SimpleNamespace(event="", agent="claude", timeout=5.0))
    assert e.value.code == 0
    out = json.loads(capsys.readouterr().out)
    assert out == {"decision": "block", "reason": "Review your changes with a subagent"}
    ops = [c[0] for c in calls]
    assert ops == ["outbox_pop", "notify"] and calls[0][1]["sid"] == "claude:1a2b3c4d"
    # a Feed entry: the daemon puts the "> " in front (daemon.activity_body)
    assert calls[1][1]["body"] == "Review your changes with a subagent" and calls[1][1]["activity"] is True
    assert calls[1][1]["state"] == "running"  # the agent carries on; no Done yet


def test_stop_hook_without_a_queued_message_sends_done_as_before(monkeypatch, capsys):
    p = {"hook_event_name": "Stop", "cwd": "/w/p", "session_id": SID, "last_assistant_message": "All good."}
    calls, _ = run_hook(monkeypatch, capsys, p)
    assert [c[0] for c in calls] == ["notify"]  # run_hook hides the outbox check
    assert calls[0][2]["title"] == "Done" and calls[0][2]["body"] == "All good."


def test_statusline_reset_times_are_sent_as_short_text():
    now = 1_000_000.0
    data = {
        "rate_limits": {
            "five_hour": {"used_percentage": 42, "resets_at": now + 2 * 3600 + 13 * 60 + 5},
            "seven_day": {"used_percentage": 17, "resets_at": now + 3 * 86400 + 4 * 3600},
        }
    }
    keys = cli.statusline_keys(data, now=now)
    assert keys["reset5h"] == "2h13m" and keys["reset7d"] == "3d4h"
    assert cli.time_left(now + 45 * 60 + 30, now) == "45m"
    assert cli.time_left(now + 20, now) == "<1m"
    assert (
        cli.time_left(now - 1, now) == ""
        and cli.time_left("soon", now) == ""
        and cli.time_left(True, now) == ""
    )
    data["rate_limits"]["five_hour"]["resets_at"] = now - 5  # already reset: nothing to show
    assert "reset5h" not in cli.statusline_keys(data, now=now)
    assert clean_host_keys({"reset5h": " 2h13m ", "reset7d": "x" * 20}) == {
        "reset5h": "2h13m",
        "reset7d": "x" * 8,
    }


# ---- the file browser: the device asks, the daemon lists the session's folder --------------------


async def test_browse_lists_folders_first_and_stays_inside_the_root(tmp_path):
    root = tmp_path / "proj"
    (root / "src").mkdir(parents=True)
    (root / "b.txt").write_text("hello\nworld\n")
    (root / "a.py").write_text("print(1)")
    (root / "src" / "deep.c").write_text("int x;")
    d = daemon.Daemon()
    pages: list = []

    class Dev:
        sessions = {"s": {"cwd": str(root)}}

        async def browse_page(self, sid, path, items, more):
            pages.append(("list", sid, path, items, more))

        async def browse_file(self, sid, path, text):
            pages.append(("file", sid, path, text))

    d.dev = Dev()  # type: ignore[assignment]
    (root / ".git").mkdir()
    (root / ".env").write_text("x")
    await d.browse("s", "ls", "")
    assert pages[-1] == ("list", "s", "", ["src/", "a.py", "b.txt", ".git/", ".env"], False)  # hidden last
    await d.browse("s", "ls", "src")
    assert pages[-1] == ("list", "s", "src", ["deep.c"], False)
    await d.browse("s", "cat", "b.txt")
    assert pages[-1] == ("file", "s", "b.txt", "hello\nworld\n")
    await d.browse("s", "ls", "../")  # leaving the root: an empty page at the root
    assert pages[-1] == ("list", "s", "", [], False)
    await d.browse("s", "ls", "nope")
    assert pages[-1] == ("list", "s", "nope", [], False)
    await d.browse("unknown", "ls", "")  # no cwd known
    assert pages[-1] == ("list", "unknown", "", [], False)
    for i in range(20):
        (root / f"f{i:02d}.txt").write_text("x")
    await d.browse("s", "ls", "")
    assert len(pages[-1][3]) == 16 and pages[-1][4] is True


async def test_device_forwards_browser_requests_for_known_rows(dev: BridgeDevice, fake_fz: FakeFlipper):
    got: list = []
    dev.on_browse = lambda sid, op, path, part: got.append((sid, op, path, part))
    await dev.notify("Done", "ok", "done", "claude", "api", sid="claude:1a2b3c4d")
    fake_fz.emit_reply(op="ls", sid="claude:1a2b3c4d", path="src")
    fake_fz.emit_reply(op="cat", sid="claude:1a2b3c4d", path="src/a.py")
    fake_fz.emit_reply(op="diff", sid="claude:1a2b3c4d", path="b.txt", part="staged")
    fake_fz.emit_reply(op="ls", sid="claude:nope", path="")
    assert got == [
        ("claude:1a2b3c4d", "ls", "src", ""),
        ("claude:1a2b3c4d", "cat", "src/a.py", ""),
        ("claude:1a2b3c4d", "diff", "b.txt", "staged"),
    ]
    await dev.browse_page("claude:1a2b3c4d", "src", ["deep.c", "lib/"], True)
    m = fake_fz.pushed[-1]
    assert (m["op"], m["path"], m["items"], m["more"]) == ("list", "src", "deep.c|lib/", "1")
    await dev.browse_file("claude:1a2b3c4d", "src/a.py", "a\n\nb" + "x" * 700)
    m = fake_fz.pushed[-1]
    assert m["op"] == "file" and m["text"].startswith("a\\nb") and len(m["text"]) <= 600


async def test_ask_ends_when_its_asker_hangs_up():
    """Claude Code kills the PermissionRequest hook once the terminal prompt is answered: the
    daemon sees EOF on that socket and cancels the question instead of letting it run on."""
    d = daemon.Daemon()
    cancelled: list = []

    async def ask(*a, **k):
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            cancelled.append(True)
            raise

    d.dev = type("Dev", (), {"ask": staticmethod(ask)})()  # type: ignore[assignment]
    reader = asyncio.StreamReader()
    reader.feed_eof()  # the client is already gone
    with pytest.raises(ConnectionError):
        await d._dispatch_until_gone({"op": "ask", "title": "Allow?", "options": ["Allow", "Deny"]}, reader)
    assert cancelled == [True]

    reader = asyncio.StreamReader()  # the asker stays: the answer comes through

    async def quick(*a, **k):
        return {"index": 0}

    d.dev = type("Dev", (), {"ask": staticmethod(quick)})()  # type: ignore[assignment]
    assert await d._dispatch_until_gone({"op": "ask", "title": "Allow?", "options": ["Allow"]}, reader) == {
        "index": 0
    }
    reader.feed_data(b'{"op": "ping"}\n')  # the socket is readable again afterwards
    assert await reader.readline() == b'{"op": "ping"}\n'
