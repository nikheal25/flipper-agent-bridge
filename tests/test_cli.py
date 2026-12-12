"""bridge.cli: message building, screen frame decoding, PNG output, and the Claude Code hook."""

from __future__ import annotations

import io
import json
import os
import struct
import sys
import time
import zlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from bridge import cli, client

# ---- build_message ---------------------------------------------------------------------------


def _send_args(**kw):
    base = dict(title="Hi", body="", state="running", agent="claude", opts="", id="")
    base.update(kw)
    return SimpleNamespace(**base)


def test_build_message_minimal():
    assert cli.build_message(_send_args()) == b"state=running\nagent=claude\ntitle=Hi\n"


def test_build_message_escapes_body_newlines():
    assert (
        cli.build_message(_send_args(body="line1\nline2"))
        == b"state=running\nagent=claude\ntitle=Hi\nbody=line1\\nline2\n"
    )


def test_build_message_opts_force_ask_state_and_carry_id():
    out = cli.build_message(_send_args(state="done", opts="Yes|No", id="req_1", body="b"))
    assert out == b"state=ask\nagent=claude\ntitle=Hi\nbody=b\nopts=Yes|No\nid=req_1\n"


# ---- decode_frame ----------------------------------------------------------------------------


def _frame_with_bits() -> bytes:
    data = bytearray(1024)
    data[3 * 128 + 5] = 1 << 6  # page 3, column 5, bit 6  -> pixel (5, 30)
    data[0] = 0b1000_0001  # page 0, column 0, bits 0 and 7 -> (0, 0) and (0, 7)
    data[7 * 128 + 127] = 0x80  # last byte, top bit -> (127, 63)
    return bytes(data)


def test_decode_frame_page_and_bit_mapping():
    px = cli.decode_frame(_frame_with_bits())
    assert len(px) == 64 and all(len(row) == 128 for row in px)
    assert px[30][5] == 1
    assert px[29][5] == 0 and px[31][5] == 0 and px[30][4] == 0 and px[30][6] == 0
    assert px[0][0] == 1 and px[7][0] == 1 and px[1][0] == 0 and px[8][0] == 0
    assert px[63][127] == 1
    assert sum(map(sum, px)) == 4


def test_decode_frame_short_buffer_is_tolerated():
    px = cli.decode_frame(b"\xff")  # one byte: column 0 of page 0 fully lit
    assert [px[y][0] for y in range(8)] == [1] * 8
    assert sum(map(sum, px)) == 8
    assert sum(map(sum, cli.decode_frame(b""))) == 0


def test_decode_frame_custom_size():
    px = cli.decode_frame(bytes([0x01, 0x02]), width=2, height=8)
    assert px[0] == [1, 0] and px[1] == [0, 1]


# ---- frame_png -----------------------------------------------------------------------------------

BLACK = b"\x00\x00\x00"
ORANGE = b"\xff\x82\x00"


def _png_chunks(png: bytes) -> list[tuple[bytes, bytes]]:
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    pos, chunks = 8, []
    while pos < len(png):
        (length,) = struct.unpack(">I", png[pos : pos + 4])
        tag = png[pos + 4 : pos + 8]
        body = png[pos + 8 : pos + 8 + length]
        (crc,) = struct.unpack(">I", png[pos + 8 + length : pos + 12 + length])
        assert crc == zlib.crc32(tag + body) & 0xFFFFFFFF, f"bad CRC on {tag!r}"
        chunks.append((tag, body))
        pos += 12 + length
    return chunks


def test_frame_png_is_a_valid_png_at_4x():
    px = cli.decode_frame(_frame_with_bits())
    png = cli.frame_png(px)
    chunks = _png_chunks(png)
    assert [t for t, _ in chunks] == [b"IHDR", b"IDAT", b"IEND"]
    w, h, depth, ctype, comp, filt, interlace = struct.unpack(">IIBBBBB", chunks[0][1])
    assert (w, h, depth, ctype, comp, filt, interlace) == (512, 256, 8, 2, 0, 0, 0)
    raw = zlib.decompress(chunks[1][1])
    stride = 1 + w * 3
    assert len(raw) == h * stride
    assert all(raw[y * stride] == 0 for y in range(h))  # filter byte 0 on every row

    def pixel(x: int, y: int) -> bytes:
        off = y * stride + 1 + x * 3
        return raw[off : off + 3]

    assert pixel(5 * 4, 30 * 4) == BLACK  # lit pixel is black...
    assert pixel(5 * 4 + 3, 30 * 4 + 3) == BLACK  # ...across the whole 4x4 block
    assert pixel(5 * 4 + 4, 30 * 4) == ORANGE  # unlit is Flipper orange
    assert pixel(0, 0) == BLACK and pixel(0, 3) == BLACK  # pixel row 0 fills PNG rows 0-3
    assert pixel(0, 4) == ORANGE  # pixel row 1 is unlit
    assert pixel(0, 7 * 4) == BLACK  # bit 7 of byte 0 is pixel row 7


def test_frame_png_scale_one():
    png = cli.frame_png([[1, 0], [0, 1]], scale=1)
    chunks = _png_chunks(png)
    w, h = struct.unpack(">II", chunks[0][1][:8])
    assert (w, h) == (2, 2)
    assert zlib.decompress(chunks[1][1]) == b"\x00" + BLACK + ORANGE + b"\x00" + ORANGE + BLACK


# ---- describe_tool ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "tool,ti,expected",
    [
        # the title is the tool's name as the agent sent it; nothing is renamed
        ("Bash", {"command": "  make test\n"}, ("Bash", "make test")),
        (
            "Bash",
            {"command": "make test", "description": "Run the test suite"},
            ("Bash", "Run the test suite"),
        ),
        ("Bash", {"command": 'cd "/tmp/my project/app" && make test'}, ("Bash", "make test")),
        ("Bash", {"command": "cd /tmp; ls -la"}, ("Bash", "ls -la")),
        ("Bash", {"command": "cd /tmp"}, ("Bash", "cd /tmp")),
        ("Edit", {"file_path": "/a/b/c.py"}, ("Edit", "c.py")),
        ("Write", {"file_path": "c.py"}, ("Write", "c.py")),
        ("Read", {"file_path": "/x/y.md"}, ("Read", "y.md")),
        ("Grep", {"pattern": "TODO"}, ("Grep", "TODO")),
        ("WebFetch", {"url": "https://example.com"}, ("WebFetch", "https://example.com")),
        ("WebSearch", {"query": "flipper zero"}, ("WebSearch", "flipper zero")),
        ("Agent", {"description": "Review the diff"}, ("Agent", "Review the diff")),
        ("AskUserQuestion", {}, ("AskUserQuestion", "")),
        ("mcp__flipper__flipper_ask", {}, ("flipper_ask", "")),
        ("mcp__a__b__c", {"prompt": "p"}, ("c", "p")),
        ("Other", {"description": "something"}, ("Other", "something")),
        ("Other", {}, ("Other", "")),
        ("", {}, ("", "")),  # no tool name: no made-up title
    ],
)
def test_describe_tool(tool, ti, expected):
    assert cli.describe_tool(tool, ti) == expected


def test_describe_tool_cuts_the_detail_to_one_feed_entry():
    title, detail = cli.describe_tool("Bash", {"command": "x" * 500})
    assert title == "Bash" and len(detail) == cli.ACTIVITY_ENTRY_LIMIT
    _, detail = cli.describe_tool("Bash", {"command": "ls", "description": "d " * 100})
    assert len(detail) == cli.ACTIVITY_ENTRY_LIMIT and "  " not in detail
    _, detail = cli.describe_tool("Grep", {"pattern": "p" * 100})
    assert len(detail) == cli.ACTIVITY_ENTRY_LIMIT


def test_plain_command_strips_only_a_leading_cd():
    assert cli.plain_command("cd /a && make") == "make"
    assert cli.plain_command("cd '/a b' && make && cd /c") == "make && cd /c"
    assert cli.plain_command("make && cd /a") == "make && cd /a"
    assert cli.plain_command("cdx /a && make") == "cdx /a && make"
    assert cli.plain_command("  cd  /a\n&&\n  make\n") == "make"
    assert cli.plain_command("") == ""


# ---- cmd_hook ------------------------------------------------------------------------------------

ALLOW = {"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": {"behavior": "allow"}}}
DENY = {
    "hookSpecificOutput": {
        "hookEventName": "PermissionRequest",
        "decision": {"behavior": "deny", "message": "Denied from the Flipper"},
    }
}


def _hook_args(event: str = "", agent: str = "claude", timeout: float = 240.0):
    return SimpleNamespace(event=event, agent=agent, timeout=timeout)


def run_hook(monkeypatch, capsys, payload, result=None, raise_exc: Exception | None = None, args=None):
    """Run cmd_hook with `payload` on stdin and a fake client.call; return (calls, stdout, stderr)."""
    calls: list[tuple] = []

    def fake_call(op, wait=150.0, **params):
        if op == "outbox_pop":  # the Stop hook's first question: nothing queued in these tests
            return {"text": None}
        calls.append((op, wait, params))
        if raise_exc is not None:
            raise raise_exc
        return result

    monkeypatch.setattr(client, "call", fake_call)
    monkeypatch.setattr(
        sys, "stdin", io.StringIO(payload if isinstance(payload, str) else json.dumps(payload))
    )
    with pytest.raises(SystemExit) as ei:
        cli.cmd_hook(args or _hook_args())
    assert ei.value.code == 0, "the hook must never fail the agent"
    out = capsys.readouterr()
    return calls, out.out, out.err


def _only_notify(calls, **expected) -> dict:
    """The hook made exactly one notify call carrying `expected`; return its params."""
    ((op, wait, params),) = calls
    assert op == "notify" and wait == 30
    for k, v in expected.items():
        assert params.get(k) == v, f"{k}: {params.get(k)!r} != {v!r}"
    assert params["title"], "a notify always has a title"
    return params


PERM = {
    "hook_event_name": "PermissionRequest",
    "cwd": "/work/space/my-proj",
    "tool_name": "Bash",
    "tool_input": {"command": "rm -rf build"},
}


def test_permission_request_allow(monkeypatch, capsys):
    calls, out, err = run_hook(
        monkeypatch, capsys, PERM, result={"id": "req_1", "index": 0, "label": "Allow", "timed_out": False}
    )
    assert calls == [
        (
            "ask",
            250.0,
            {
                "title": "Allow Bash?",
                "body": "rm -rf build",
                "options": ["Allow", "Deny"],
                "timeout": 240.0,
                "sid": "claude:my-proj",
                "agent": "claude",
                "project": "my-proj",
                "cwd": "/work/space/my-proj",
            },
        )
    ]
    assert json.loads(out) == ALLOW and err == ""


@pytest.mark.parametrize("tool", ["AskUserQuestion", "ExitPlanMode"])
@pytest.mark.parametrize("timeout", [240.0, 0.0], ids=["wait on", "wait off"])
def test_a_question_or_a_plan_never_gets_allow_deny(monkeypatch, capsys, tool, timeout):
    """Their permission request is a question or a plan, not a yes or no: the hook stays silent,
    the computer asks, and the Notification hook shows Needs you. It was "Allow AskUserQuestion?"
    with Allow / Deny, which could not answer the question."""
    payload = {**PERM, "tool_name": tool, "tool_input": {"questions": [], "plan": "1. Refactor"}}
    calls, out, err = run_hook(
        monkeypatch, capsys, payload, result={"index": 0}, args=_hook_args(timeout=timeout)
    )
    assert calls == [] and out == "" and err == ""


def test_a_subagents_permission_request_is_never_held(monkeypatch, capsys):
    """The hook must not hold a subagent's request: no ask on the Flipper, one Needs-you note that
    says what is waiting, and nothing printed, so Claude Code asks by itself."""
    payload = {**PERM, "agent_id": "agent-abc123", "agent_type": "general-purpose"}
    calls, out, err = run_hook(monkeypatch, capsys, payload, result={"queued": True})
    params = _only_notify(calls, title="Allow Bash?", body="rm -rf build", state="idle", fire=True)
    assert "options" not in params
    assert out == "" and err == ""


def test_a_main_session_permission_request_still_asks_on_the_flipper(monkeypatch, capsys):
    answer = {"id": "req_1", "index": 1, "label": "Deny", "timed_out": False}
    calls, out, err = run_hook(monkeypatch, capsys, PERM, result=answer)
    ((op, _, params),) = calls
    assert op == "ask" and params["title"] == "Allow Bash?" and params["options"] == ["Allow", "Deny"]
    assert json.loads(out)["hookSpecificOutput"]["decision"]["behavior"] == "deny" and err == ""


def test_permission_request_deny(monkeypatch, capsys):
    _, out, _ = run_hook(monkeypatch, capsys, PERM, result={"index": 1, "label": "Deny", "timed_out": False})
    assert json.loads(out) == DENY


@pytest.mark.parametrize(
    "result",
    [{"index": -1, "label": None, "timed_out": False}, {"index": -1, "label": None, "timed_out": True}, {}],
    ids=["dismissed", "timed-out", "empty"],
)
def test_permission_request_without_a_decision_prints_nothing(monkeypatch, capsys, result):
    _, out, _ = run_hook(monkeypatch, capsys, PERM, result=result)
    assert out == ""


def test_permission_request_detail_fallbacks(monkeypatch, capsys):
    p = {**PERM, "tool_name": "Edit", "tool_input": {"file_path": "/work/space/my-proj/a.py"}}
    calls, _, _ = run_hook(monkeypatch, capsys, p, result={"index": 0})
    assert calls[0][2]["title"] == "Allow Edit?" and calls[0][2]["body"] == "/work/space/my-proj/a.py"
    p = {**PERM, "tool_input": {"description": "List files"}}
    calls, _, _ = run_hook(monkeypatch, capsys, p, result={"index": 0})
    assert calls[0][2]["body"] == "List files"
    p = {**PERM, "tool_input": {"x": 1}}
    calls, _, _ = run_hook(monkeypatch, capsys, p, result={"index": 0})
    assert calls[0][2]["body"] == '{"x": 1}'
    # the whole command goes to the daemon: it matches the badge rules, the device shows BODY_MAX
    p = {**PERM, "tool_input": {"command": "x" * 900}}
    calls, _, _ = run_hook(monkeypatch, capsys, p, result={"index": 0})
    assert len(calls[0][2]["body"]) == 900 > cli.BODY_MAX


def test_permission_request_uses_hook_timeout_and_agent(monkeypatch, capsys):
    calls, _, _ = run_hook(
        monkeypatch, capsys, PERM, result={"index": 0}, args=_hook_args(timeout=60.0, agent="cursor")
    )
    assert calls[0][1] == 70.0 and calls[0][2]["timeout"] == 60.0 and calls[0][2]["agent"] == "cursor"


def test_session_start_is_a_quiet_idle_fire_and_forget(monkeypatch, capsys):
    calls, out, _ = run_hook(
        monkeypatch, capsys, {"hook_event_name": "SessionStart", "cwd": "/w/proj/"}, result={"queued": True}
    )
    _only_notify(calls, state="idle", quiet=True, fire=True, agent="claude", project="proj")
    assert out == ""


def test_user_prompt_submit_carries_the_folded_truncated_prompt(monkeypatch, capsys):
    p = {
        "hook_event_name": "UserPromptSubmit",
        "cwd": "/w/proj",
        "prompt": "  first line\nsecond " + "p" * 300,
    }
    calls, out, _ = run_hook(monkeypatch, capsys, p, result={"queued": True})
    params = _only_notify(calls, state="running", quiet=True, fire=True, project="proj")
    assert params["body"] == ("first line second " + "p" * 300)[:120]
    assert "\n" not in params["body"]
    assert out == ""


def test_pre_tool_use_streams_the_tool_quietly(monkeypatch, capsys):
    p = {
        "hook_event_name": "PreToolUse",
        "cwd": "/w/proj",
        "tool_name": "Bash",
        "tool_input": {"command": "make test"},
    }
    calls, out, _ = run_hook(monkeypatch, capsys, p, result={"queued": True})
    _only_notify(
        calls, title="Bash", body="make test", state="running", quiet=True, fire=True, project="proj"
    )
    assert out == ""


def test_post_tool_use_is_silent(monkeypatch, capsys):
    calls, out, err = run_hook(
        monkeypatch, capsys, {"hook_event_name": "PostToolUse", "cwd": "/w/proj"}, result={}
    )
    assert calls == [] and out == "" and err == ""


def test_stop_marks_the_turn_done(monkeypatch, capsys):
    calls, out, _ = run_hook(
        monkeypatch, capsys, {"hook_event_name": "Stop", "cwd": "/w/proj"}, result={"queued": True}
    )
    params = _only_notify(calls, state="done", fire=True, agent="claude", project="proj")
    assert not params.get("quiet"), "the end of a turn must buzz"
    assert out == ""


def test_session_end_removes_the_row(monkeypatch, capsys):
    calls, out, _ = run_hook(
        monkeypatch,
        capsys,
        {"hook_event_name": "SessionEnd", "cwd": "/w/proj"},
        result={"removed": "claude:proj"},
    )
    assert calls == [
        ("remove", 30, {"sid": "claude:proj", "agent": "claude", "project": "proj", "cwd": "/w/proj"})
    ]
    assert out == ""


@pytest.mark.parametrize(
    "kind,message,title,body",
    [
        ("permission_prompt", "Claude needs your permission", "Needs you", "Claude needs your permission"),
        ("elicitation_dialog", "Pick\none", "Has a question", "Pick one"),
        ("something_else", "", "Note", "Check the terminal"),
    ],
)
def test_notification_kinds(monkeypatch, capsys, kind, message, title, body):
    p = {"hook_event_name": "Notification", "cwd": "/w/proj", "notification_type": kind, "message": message}
    calls, out, _ = run_hook(monkeypatch, capsys, p, result={})
    params = _only_notify(calls, title=title, body=body, state="idle", agent="claude", project="proj")
    assert not params.get("fire"), "a notification waits for the push so the buzz is not lost"
    assert out == ""


def test_idle_prompt_leaves_the_done_answer_on_screen(monkeypatch, capsys):
    """Claude Code sends idle_prompt a minute after Stop; the row keeps "Done" and the answer."""
    p = {
        "hook_event_name": "Notification",
        "cwd": "/w/proj",
        "notification_type": "idle_prompt",
        "message": "m",
    }
    calls, out, _ = run_hook(monkeypatch, capsys, p, result={})
    assert calls == [] and out == ""


def test_notification_falls_back_to_title_field_and_truncates(monkeypatch, capsys):
    p = {
        "hook_event_name": "Notification",
        "cwd": "/w/proj",
        "notification_type": "permission_prompt",
        "title": "T" * 900,
    }
    calls, _, _ = run_hook(monkeypatch, capsys, p, result={})
    assert calls[0][2]["body"] == "T" * cli.BODY_MAX


def test_unknown_event_notifies_quietly(monkeypatch, capsys):
    calls, _, _ = run_hook(
        monkeypatch, capsys, {"hook_event_name": "PreCompact", "cwd": "/w/proj"}, result={}
    )
    _only_notify(
        calls,
        title="PreCompact",
        body="",
        state="idle",
        quiet=True,
        fire=True,
        sid="claude:proj",
        agent="claude",
        project="proj",
    )


def test_cursor_pre_tool_use_spelling_stays_quiet(monkeypatch, capsys):
    p = {
        "hook_event_name": "preToolUse",
        "cwd": "/w/proj",
        "tool_name": "Bash",
        "tool_input": {"command": "make test"},
    }
    calls, out, _ = run_hook(monkeypatch, capsys, p, result={"queued": True})
    _only_notify(
        calls, title="Bash", body="make test", state="running", quiet=True, fire=True, project="proj"
    )
    assert out == ""


def test_cursor_post_tool_use_spelling_is_silent(monkeypatch, capsys):
    calls, out, err = run_hook(
        monkeypatch, capsys, {"hook_event_name": "postToolUse", "cwd": "/w/proj"}, result={}
    )
    assert calls == [] and out == "" and err == ""


SID = "1a2b3c4d-5e6f-7a8b-9c0d-1e2f3a4b5c6d"


def test_hook_sid_is_the_session_with_a_project_fallback():
    assert cli.hook_sid("claude", SID, "proj") == "claude:1a2b3c4d"
    assert cli.hook_sid("claude", "", "proj") == "claude:proj"
    assert cli.hook_sid("claude", "   ", "proj") == "claude:proj"
    assert cli.hook_sid("claude", None, "proj") == "claude:proj"
    assert cli.hook_sid("claude", 12345, "proj") == "claude:proj"
    assert cli.hook_sid("a" * 20, "x", "p" * 30) == "a" * 12 + ":x"
    assert cli.hook_sid("a" * 20, None, "p" * 30) == "a" * 12 + ":" + "p" * 24


@pytest.mark.parametrize(
    "event,extra",
    [
        ("SessionStart", {}),
        ("UserPromptSubmit", {"prompt": "go"}),
        ("PreToolUse", {"tool_name": "Bash", "tool_input": {"command": "ls"}}),
        ("Stop", {"last_assistant_message": "ok"}),
        ("Notification", {"notification_type": "permission_prompt", "message": "m"}),
        ("PermissionRequest", {"tool_name": "Bash", "tool_input": {"command": "ls"}}),
        ("SessionEnd", {}),
        ("PreCompact", {}),
    ],
)
def test_every_hook_call_is_keyed_by_the_session(monkeypatch, capsys, event, extra):
    p = {"hook_event_name": event, "cwd": "/w/proj/fap", "session_id": SID, **extra}
    calls, _, _ = run_hook(monkeypatch, capsys, p, result={"index": -1})
    ((_, _, params),) = calls
    assert params["sid"] == "claude:1a2b3c4d"
    assert params["agent"] == "claude" and params["project"] == "fap"


def test_a_session_that_changes_directory_stays_one_row(monkeypatch, capsys):
    """Same session_id, different cwd: same sid every time, so Stop updates and SessionEnd removes
    the row SessionStart created (the project the daemon shows is the first one, see test_device)."""
    sids = []
    for event, cwd in [("SessionStart", "/w/proj"), ("PreToolUse", "/w/proj/fap"), ("Stop", "/w/proj/fap")]:
        calls, _, _ = run_hook(monkeypatch, capsys, {"hook_event_name": event, "cwd": cwd, "session_id": SID})
        sids.append(calls[0][2]["sid"])
    calls, _, _ = run_hook(
        monkeypatch, capsys, {"hook_event_name": "SessionEnd", "cwd": "/w/proj/fap", "session_id": SID}
    )
    assert calls == [
        ("remove", 30, {"sid": "claude:1a2b3c4d", "agent": "claude", "project": "fap", "cwd": "/w/proj/fap"})
    ]
    assert sids == ["claude:1a2b3c4d"] * 3


def test_two_sessions_in_one_folder_get_two_rows(monkeypatch, capsys):
    a, _, _ = run_hook(
        monkeypatch, capsys, {"hook_event_name": "Stop", "cwd": "/w/p", "session_id": "aaaaaaaa1"}
    )
    b, _, _ = run_hook(
        monkeypatch, capsys, {"hook_event_name": "Stop", "cwd": "/w/p", "session_id": "bbbbbbbb1"}
    )
    assert a[0][2]["sid"] == "claude:aaaaaaaa" and b[0][2]["sid"] == "claude:bbbbbbbb"


def test_event_falls_back_to_argument_and_cwd(monkeypatch, capsys):
    calls, _, _ = run_hook(
        monkeypatch, capsys, "not json at all", result={}, args=_hook_args(event="SessionEnd")
    )
    assert calls[0][0] == "remove"
    assert calls[0][2]["project"] == os.path.basename(os.getcwd())


def test_no_event_anywhere_notifies_generic_event(monkeypatch, capsys):
    calls, _, _ = run_hook(monkeypatch, capsys, {}, result={})
    assert calls[0][2]["title"] == "Event" and calls[0][2]["state"] == "idle"


def test_hook_exits_zero_and_prints_nothing_when_daemon_fails(monkeypatch, capsys):
    calls, out, err = run_hook(
        monkeypatch, capsys, PERM, raise_exc=RuntimeError("bridge daemon did not come up")
    )
    assert len(calls) == 1
    assert out == ""
    assert "flipper-bridge hook: bridge daemon did not come up" in err


def test_hook_exits_zero_when_notify_fails(monkeypatch, capsys):
    _, out, err = run_hook(
        monkeypatch, capsys, {"hook_event_name": "Stop"}, raise_exc=ConnectionRefusedError()
    )
    assert out == "" and err.startswith("flipper-bridge hook:")


def test_last_assistant_text_reads_the_last_reply(tmp_path):
    from bridge.cli import last_assistant_text

    lines = [
        {"type": "user", "message": {"role": "user", "content": "hi"}},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "first **reply**"}]}},
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash"}]}},
        {
            "type": "assistant",
            "message": {"content": [{"type": "text", "text": "Done.\n\n```py\nx = 1\n```\nShip `v2` now"}]},
        },
        {"type": "progress", "data": {}},
    ]
    path = tmp_path / "t.jsonl"
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\nnot json\n")
    assert last_assistant_text(str(path)) == "Done. Ship v2 now"
    assert last_assistant_text(str(tmp_path / "missing.jsonl")) == ""
    assert len(last_assistant_text(str(path), limit=5)) == 5


def test_stop_hook_sends_the_answer_as_the_body(monkeypatch, capsys):
    import io
    import sys
    import types

    from bridge import client
    from bridge.cli import cmd_hook

    calls = []
    monkeypatch.setattr(
        client,
        "call",
        lambda op, **kw: {"text": None} if op == "outbox_pop" else (calls.append((op, kw)) or {}),
    )
    monkeypatch.setattr(
        sys,
        "stdin",
        io.StringIO(
            json.dumps(
                {"hook_event_name": "Stop", "cwd": "/tmp/proj", "last_assistant_message": "All tests pass."}
            )
        ),
    )
    with pytest.raises(SystemExit) as e:
        cmd_hook(types.SimpleNamespace(event="", agent="claude", timeout=5.0))
    assert e.value.code == 0
    assert (
        calls[0][0] == "notify"
        and calls[0][1]["body"] == "All tests pass."
        and calls[0][1]["state"] == "done"
    )
    assert "reply" not in calls[0][1]


# ---- session stats / meta ---------------------------------------------------------------------


def _transcript(tmp_path, usage, model="claude-opus-4-1-20250805", extra_lines=()):
    lines = [
        json.dumps({"type": "user", "message": {"content": "hi"}}),
        json.dumps(
            {"type": "assistant", "message": {"model": model, "usage": {"input_tokens": 1}, "content": []}}
        ),
        json.dumps({"type": "assistant", "message": {"model": model, "usage": usage, "content": []}}),
        *extra_lines,
    ]
    path = tmp_path / "t.jsonl"
    path.write_text("\n".join(lines) + "\n")
    return str(path)


def test_session_stats_reads_the_last_usage(tmp_path):
    usage = {
        "input_tokens": 1200,
        "cache_read_input_tokens": 46000,
        "cache_creation_input_tokens": 800,
        "output_tokens": 2100,
    }
    stats = cli.session_stats(
        _transcript(tmp_path, usage, extra_lines=["not json", json.dumps({"type": "progress"})])
    )
    stats.pop("turn_out", None)  # present only when the fixture has a prompt line
    assert stats == {
        "ctx": 48000,
        "out": 2100,
        "model": "opus",
        "model_id": "claude-opus-4-1-20250805",
    }
    assert cli.format_meta(stats) == "48k"  # the context size, nothing else


@pytest.mark.parametrize(
    "usage,expected",
    [
        ({}, {}),
        ({"input_tokens": "12", "output_tokens": None}, {"ctx": 12}),
        ({"input_tokens": -5, "output_tokens": 10**12}, {}),
        ({"input_tokens": True, "output_tokens": 3.9}, {"out": 3}),
        ("garbage", {"ctx": 1}),  # not a dict: the earlier turn's usage is the last valid one
        (None, {"ctx": 1}),
    ],
)
def test_session_stats_tolerates_bad_usage(tmp_path, usage, expected):
    stats = cli.session_stats(_transcript(tmp_path, usage, model=None))
    assert {k: v for k, v in stats.items() if k in ("ctx", "out")} == expected
    assert "model" not in stats and "model_id" not in stats


def test_session_stats_missing_file_and_garbage_tail(tmp_path):
    assert cli.session_stats(str(tmp_path / "nope.jsonl")) == {}
    bad = tmp_path / "bad.jsonl"
    bad.write_bytes(b"\xff\xfe{not json\n" * 50)
    assert cli.session_stats(str(bad)) == {}
    assert cli.format_meta({}) == ""


@pytest.mark.parametrize(
    "stats,expected",
    [
        # the context size only: never the last message's output tokens or the model name
        ({"ctx": 999}, "999"),
        ({"ctx": 9_950}, "10k"),
        ({"ctx": 123_456, "out": 10}, "123k"),
        ({"ctx": 1_250_000, "model": "sonnet"}, "1.2M"),
        ({"model": "fable"}, ""),
        ({"ctx": "abc", "model": "x" * 50}, ""),
        ({"ctx": 10**9, "out": 10**9, "model": "longmodelname"}, "1000.0M"),
    ],
)
def test_format_meta_is_short_ascii(stats, expected):
    out = cli.format_meta(stats)
    assert out == expected
    assert len(out) <= 32 and all(0x20 <= ord(c) <= 0x7E for c in out)


def test_short_model_names():
    assert cli._short_model("claude-opus-4-1-20250805") == "opus"
    assert cli._short_model("claude-sonnet-4-5") == "sonnet"
    assert cli._short_model("us.anthropic.claude-fable-5-1") == "fable"
    assert cli._short_model("gpt-5") == "gpt"
    assert cli._short_model(None) == "" and cli._short_model("") == "" and cli._short_model("123") == ""


def test_hook_passes_meta_only_when_the_transcript_has_usage(monkeypatch, capsys, tmp_path):
    path = _transcript(
        tmp_path, {"input_tokens": 1000, "cache_read_input_tokens": 47000, "output_tokens": 500}
    )
    for event, extra in (
        ("PreToolUse", {"tool_name": "Bash", "tool_input": {"command": "ls"}}),
        ("Stop", {}),
    ):
        calls, _, _ = run_hook(
            monkeypatch, capsys, {"hook_event_name": event, "cwd": "/tmp/p", "transcript_path": path, **extra}
        )
        assert calls[0][2]["meta"] == "48k"
    calls, _, _ = run_hook(
        monkeypatch,
        capsys,
        {"hook_event_name": "PreToolUse", "cwd": "/tmp/p", "tool_name": "Bash", "tool_input": {}},
    )
    assert "meta" not in calls[0][2]
    calls, _, _ = run_hook(
        monkeypatch,
        capsys,
        {"hook_event_name": "Stop", "cwd": "/tmp/p", "transcript_path": str(tmp_path / "missing.jsonl")},
    )
    assert "meta" not in calls[0][2]
    calls, _, _ = run_hook(
        monkeypatch, capsys, {"hook_event_name": "SessionStart", "cwd": "/tmp/p", "transcript_path": path}
    )
    assert "meta" not in calls[0][2]  # session start has no turn yet; stats are not sent


def test_notify_failure_is_one_line(monkeypatch, capsys):
    def boom(*_a, **_k):
        raise RuntimeError("bridge daemon sent a corrupt reply")

    monkeypatch.setattr(client, "call", boom)
    monkeypatch.setattr(sys, "argv", ["flipper-bridge", "notify", "Hi"])
    with pytest.raises(SystemExit) as ei:
        cli.main()
    err = capsys.readouterr().err
    assert ei.value.code == 1
    assert err.strip() == "flipper-bridge: bridge daemon sent a corrupt reply"
    assert "Traceback" not in err


def test_command_oserror_is_one_line(monkeypatch, capsys):
    async def boom(_args):
        raise OSError(5, "Input/output error")

    monkeypatch.setattr(cli, "cmd_ping", boom)
    monkeypatch.setattr(sys, "argv", ["flipper-bridge", "ping"])
    with pytest.raises(SystemExit) as ei:
        cli.main()
    err = capsys.readouterr().err
    assert ei.value.code == 1
    assert err.startswith("flipper-bridge: ")
    assert "Input/output error" in err
    assert "Traceback" not in err


def test_hook_entries_permission_wait_sets_timeout_and_argument():
    from bridge.cli import _hook_entries

    entries = _hook_entries(45)
    perm = entries["PermissionRequest"][0]["hooks"][0]
    assert perm["command"].endswith("--timeout 45")
    assert perm["timeout"] == 75
    assert "--timeout" not in entries["PreToolUse"][0]["hooks"][0]["command"]
    assert _hook_entries(-1)["PermissionRequest"][0]["hooks"][0]["command"].endswith("--timeout 0")
    assert _hook_entries(10**6)["PermissionRequest"][0]["hooks"][0]["command"].endswith("--timeout 600")


def test_help_lists_every_command_in_a_group(monkeypatch, capsys):
    """The top-level help is grouped by hand: a command in no group must still show, and a group
    must not name a command that is gone."""
    from bridge import cli

    for argv in (["flipper-bridge", "--help"], ["flipper-bridge"], ["flipper-bridge", "help"]):
        monkeypatch.setattr(sys, "argv", argv)
        try:
            cli.main()
        except SystemExit as e:
            assert e.code == 0
        out = capsys.readouterr().out
        assert "START HERE" in out and "flipper-bridge <command> --help" in out and "OTHER" not in out
        assert f"{cli.REPO_URL}#troubleshooting" in out and "\033[" not in out
        listed = {line.split()[0] for line in out.splitlines() if line.startswith("  ") and line[2] != " "}
        for _, names in cli.HELP_GROUPS:
            assert set(names) <= listed, names
    assert max(len(n) for _, names in cli.HELP_GROUPS for n in names) < cli.HELP_NAME_WIDTH


def test_guides_show_each_command_alone_on_its_line():
    """A command in the closing guide is a line of its own, so it can be copied as it is."""
    from bridge import cli

    lines = cli._guide(cli.GUIDE_DONE).splitlines()
    for command in ("test", "status", "log", "setup", "--help", "uninstall"):
        assert f"      flipper-bridge {command}" in lines, command
    for heading in ("HOW IT WORKS", "TEST IT NOW", "USE IT", "IF SOMETHING IS WRONG", "MORE"):
        assert heading in lines, heading
    assert not any(line.startswith(("# ", "> ")) or "{" in line for line in lines)


def test_setup_steps_print_indented_and_the_spinner_is_quiet_off_a_terminal(capsys):
    from bridge import cli

    assert all(len(line) < 80 for line in cli.BANNER.splitlines())
    out = cli._Indented(sys.stdout)
    out.write("installed\n   already indented\n")
    out.write("half a line, ")
    out.write("then its end\n\nnext\n")
    assert capsys.readouterr().out == (
        "   installed\n   already indented\n   half a line, then its end\n\n   next\n"
    )
    with cli._spinner("quiet off a terminal"):
        pass
    assert capsys.readouterr().out == ""


def test_remove_command_calls_the_daemon(monkeypatch, capsys):
    from bridge import client
    from bridge.cli import main

    calls = []
    monkeypatch.setattr(client, "call", lambda op, **kw: calls.append((op, kw)) or {"removed": "claude:demo"})
    monkeypatch.setattr(sys, "argv", ["flipper-bridge", "remove", "--project", "demo"])
    main()
    assert calls == [("remove", {"agent": "claude", "project": "demo", "sid": ""})]
    assert json.loads(capsys.readouterr().out) == {"removed": "claude:demo"}
    monkeypatch.setattr(sys, "argv", ["flipper-bridge", "remove", "--sid", "cursor:1a2b3c4d"])
    main()
    assert calls[-1][1]["sid"] == "cursor:1a2b3c4d"


def test_test_command_shows_hello_and_leaves_no_row(monkeypatch, capsys):
    from bridge import cli, client

    calls, naps = [], []
    monkeypatch.setattr(
        client, "call", lambda op, **kw: calls.append((op, kw)) or {"shown": True, "sid": "test:hello"}
    )
    monkeypatch.setattr(cli.time, "sleep", naps.append)
    monkeypatch.setattr(sys, "argv", ["flipper-bridge", "test"])
    cli.main()
    assert [op for op, _ in calls] == ["notify", "remove"]
    assert calls[0][1]["title"] == "Hello" and calls[0][1]["state"] == "done"
    assert calls[1][1] == {"sid": "test:hello", "agent": "test", "project": "hello"}
    assert naps == [cli.TEST_SHOW_S] and "Hello" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("answer", "hint"),
    [
        ({"shown": False, "sid": "test:hello", "paused": True}, "flipper-bridge connect"),
        ({"shown": False, "sid": "test:hello", "deferred": True}, "flipper-bridge status"),
    ],
)
def test_test_command_says_why_nothing_showed_and_still_removes_the_row(monkeypatch, capsys, answer, hint):
    from bridge import cli, client

    calls = []
    monkeypatch.setattr(client, "call", lambda op, **kw: calls.append(op) or answer)
    monkeypatch.setattr(cli.time, "sleep", lambda s: pytest.fail("no wait when nothing showed"))
    monkeypatch.setattr(sys, "argv", ["flipper-bridge", "test"])
    with pytest.raises(SystemExit) as e:
        cli.main()
    assert e.value.code == 3 and calls == ["notify", "remove"]
    assert hint in capsys.readouterr().err


# ---- flipper-bridge settings: the device settings file from the computer --------------------


def test_parse_and_format_settings_text():
    from bridge.cli import format_settings_text, parse_settings_text

    text = "# Agent Bridge settings\nsound=on\n EV_TOOL = light \njunk\n;c=1\nsound=off\n=x\n"
    assert parse_settings_text(text) == {"sound": "off", "ev_tool": "light"}
    assert format_settings_text({"sound": "off", "ev_tool": "light"}) == (
        "# Agent Bridge settings\nsound=off\nev_tool=light\n"
    )


def test_settings_command_shows_and_sets(monkeypatch, capsys):
    from bridge import client
    from bridge.cli import main

    calls = []
    current = {"text": "# Agent Bridge settings\nsound=on\nev_tool=light\n"}

    def fake_call(op, wait=30, **kw):
        calls.append((op, kw))
        if "text" in kw:
            return {
                "path": "/ext/apps_data/agent_bridge/settings.txt",
                "bytes": len(kw["text"]),
                "restarted": True,
            }
        return current

    monkeypatch.setattr(client, "call", fake_call)
    monkeypatch.setattr(sys, "argv", ["flipper-bridge", "settings"])
    main()
    assert capsys.readouterr().out == "# Agent Bridge settings\nsound=on\nev_tool=light\n"
    monkeypatch.setattr(sys, "argv", ["flipper-bridge", "settings", "set", "ev_tool=off", "EV_SUBAGENT=buzz"])
    main()
    out = json.loads(capsys.readouterr().out)
    assert out["restarted"] and out["settings"] == {"sound": "on", "ev_tool": "off", "ev_subagent": "buzz"}
    assert calls[-1][1]["text"] == "# Agent Bridge settings\nsound=on\nev_tool=off\nev_subagent=buzz\n"
    monkeypatch.setattr(sys, "argv", ["flipper-bridge", "settings", "set", "nonsense"])
    with pytest.raises(SystemExit) as e:
        main()
    assert e.value.code == 2


def test_messages_command_shows_and_sets(monkeypatch, capsys):
    from bridge import client
    from bridge.cli import main

    calls = []

    def fake_call(op, wait=30, **kw):
        calls.append((op, kw))
        if "text" in kw:
            return {
                "path": "/ext/apps_data/agent_bridge/messages.txt",
                "bytes": len(kw["text"]),
                "restarted": True,
            }
        return {"text": "# Agent Bridge: one message per line for the Queue tab\nContinue\nRun it\n"}

    monkeypatch.setattr(client, "call", fake_call)
    monkeypatch.setattr(sys, "argv", ["flipper-bridge", "messages"])
    main()
    assert (
        capsys.readouterr().out
        == "# Agent Bridge: one message per line for the Queue tab\nContinue\nRun it\n"
    )
    assert calls[-1] == ("device_file", {"name": "messages"})
    monkeypatch.setattr(
        sys,
        "argv",
        ["flipper-bridge", "messages", "set", "Continue", "  Run   the tests ", "", "x" * 100] + ["m"] * 9,
    )
    main()
    out = json.loads(capsys.readouterr().out)
    assert out["restarted"] and out["messages"] == ["Continue", "Run the tests", "x" * 60] + ["m"] * 5
    assert calls[-1][1]["text"].startswith(
        "# Agent Bridge: one message per line for the Queue tab\nContinue\nRun the tests\n"
    )


def test_setup_runs_every_step_and_reports_failures(monkeypatch, capsys, tmp_path):
    """`flipper-bridge setup` is the one install-or-update command: each step runs even when an earlier one
    fails, the app upload is retried, and the summary names the failed steps (exit 1)."""
    import shutil
    import subprocess
    from types import SimpleNamespace

    from bridge import hooks_cursor, hooks_pi

    order: list[str] = []
    monkeypatch.setattr(hooks_pi, "present", lambda: True)
    monkeypatch.setattr(
        hooks_pi, "_manage", lambda action, mcp_url=None: order.append(f"pi:{action}:{bool(mcp_url)}") or 0
    )
    monkeypatch.setattr(cli, "cmd_hooks", lambda a: order.append(f"hooks:{a.action}"))
    monkeypatch.setattr(cli, "cmd_statusline_setup", lambda a: order.append(f"statusline:{a.action}"))
    monkeypatch.setattr(hooks_cursor, "HOOKS_FILE", tmp_path / "cursor" / "hooks.json")
    (tmp_path / "cursor").mkdir()
    monkeypatch.setattr(hooks_cursor, "_manage", lambda action, path: order.append(f"cursor:{action}"))

    def daemon(a):
        order.append(f"daemon:{a.action}")
        raise RuntimeError("launchctl said no")

    monkeypatch.setattr(cli, "cmd_daemon", daemon)
    attempts: list[int] = []

    def call(op, wait=0, **params):
        attempts.append(1)
        if len(attempts) < 2:
            raise ConnectionError("write failed")
        order.append(f"install:{op}")
        return {"installed": "/ext/apps/Tools/agent_bridge.fap"}

    monkeypatch.setattr(client, "call", call)
    monkeypatch.setattr(cli.time, "sleep", lambda s: None)
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/" + name)
    runs: list[list[str]] = []

    def run(cmd, **kw):
        runs.append(cmd)
        return SimpleNamespace(
            returncode=1 if cmd[:3] == ["claude", "mcp", "get"] else 0, stderr="", stdout=""
        )

    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(SystemExit) as e:
        cli.cmd_setup(SimpleNamespace(no_mcp=False))
    assert e.value.code == 1
    out = capsys.readouterr().out
    assert order == [
        "hooks:install",
        "statusline:install",
        "cursor:install",
        "pi:install:True",
        "daemon:install",
        "install:install",
    ]
    assert len(attempts) == 2 and "attempt 1 of 3" in out
    assert runs[-1][:4] == ["claude", "mcp", "add", "--transport"]
    assert "done with failures: Daemon login service (restarted)" in out

    # all well, Cursor absent, MCP already registered: exit 0 and a note per skipped step
    order.clear()
    attempts.clear()
    monkeypatch.setattr(cli, "cmd_daemon", lambda a: order.append(f"daemon:{a.action}"))
    monkeypatch.setattr(hooks_cursor, "HOOKS_FILE", tmp_path / "nocursor" / "hooks.json")
    monkeypatch.setattr(hooks_pi, "present", lambda: False)
    monkeypatch.setattr(
        subprocess, "run", lambda cmd, **kw: SimpleNamespace(returncode=0, stderr="", stdout="")
    )
    attempts.append(1)  # the first call succeeds now
    cli.cmd_setup(SimpleNamespace(no_mcp=False))
    out = capsys.readouterr().out
    assert "skipped: no ~/.cursor folder" in out and "already registered" in out
    # the end says it is over, what happened to every step, and what to do next
    assert "Setup complete. You are done." in out and "[███████] 7/7  MCP server (Claude Code)" in out
    assert "✔ Claude Code hooks" in out and "– Cursor hooks  (skipped)" in out
    assert "\n      flipper-bridge test\n" in out and f"{cli.REPO_URL}#readme" in out
    assert "IF SOMETHING IS WRONG" in out and "\n      flipper-bridge --help\n" in out
    assert "\033[" not in out  # no colour codes when the output is not a terminal
    assert "skipped: no pi found" in out and not any(o.startswith("pi:") for o in order)


def test_permission_wait_zero_leaves_the_question_to_the_terminal(monkeypatch, capsys):
    """permission_wait_s = 0 (hook installed with --timeout 0): no ask on the Flipper, a loud
    Needs-you style row update instead, and nothing printed so Claude Code asks as usual."""
    calls, out, _ = run_hook(monkeypatch, capsys, PERM, result={"queued": True}, args=_hook_args(timeout=0))
    ((op, _, params),) = calls
    assert op == "notify" and params["state"] == "idle" and params["title"] == "Allow Bash?"
    assert params["body"] == "rm -rf build" and "quiet" not in params
    assert out == ""


# ---- release hardening: hook paths -------------------------------------------------------------


def test_post_tool_use_failure_reaches_the_feed(monkeypatch, capsys):
    # tool_label was called with two arguments: the TypeError was swallowed and nothing was sent
    payload = {
        "hook_event_name": "PostToolUseFailure",
        "cwd": "/work/space/my-proj",
        "tool_name": "mcp__flipper__flipper_ask",
        "tool_input": {"title": "x"},
        "error": "no\nanswer",
    }
    calls, out, err = run_hook(monkeypatch, capsys, payload)
    p = _only_notify(calls, title="flipper_ask", body="x flipper_ask: no answer", activity=True, ev="tool")
    assert p["quiet"] and p["fire"] and out == "" and err == ""
    calls, _, _ = run_hook(monkeypatch, capsys, {**payload, "error": ""})
    _only_notify(calls, title="flipper_ask", body="x flipper_ask")


def test_a_deleted_working_directory_never_breaks_the_hook(monkeypatch, capsys):
    def gone():
        raise FileNotFoundError(2, "No such file or directory")

    monkeypatch.setattr(cli.os, "getcwd", gone)
    calls, out, err = run_hook(monkeypatch, capsys, {"hook_event_name": "SessionStart"})
    assert calls == [] and out == "" and err.startswith("flipper-bridge hook:") and "Traceback" not in err


def test_stop_hands_a_queued_message_to_the_agent_with_one_feed_prefix(monkeypatch, capsys):
    from bridge import daemon

    calls: list = []

    def fake_call(op, wait=150.0, **params):
        calls.append((op, params))
        return {"text": "Run the tests"} if op == "outbox_pop" else {"queued": True}

    monkeypatch.setattr(client, "call", fake_call)
    monkeypatch.setattr(
        sys, "stdin", io.StringIO(json.dumps({"hook_event_name": "Stop", "cwd": "/w/my-app"}))
    )
    with pytest.raises(SystemExit) as ei:
        cli.cmd_hook(_hook_args())
    assert ei.value.code == 0
    assert json.loads(capsys.readouterr().out) == {"decision": "block", "reason": "Run the tests"}
    (op, p) = calls[1]
    assert op == "notify" and p["title"] == "Message" and p["activity"] and p["ev"] == "task"
    # the daemon owns the feed's "> ": the entry reads "> Run the tests", not "> > Run the tests"
    assert daemon.activity_body([p["body"]]) == "> Run the tests"
    assert [c[0] for c in calls] == ["outbox_pop", "notify"], "no Done row while the message runs"


def test_badge_rules_see_a_command_padded_past_the_screen(monkeypatch, capsys):
    from bridge import tags

    command = "echo " + "a" * 2000 + " && git push --force"
    calls, _, _ = run_hook(
        monkeypatch, capsys, {**PERM, "tool_input": {"command": command}}, result={"index": -1}
    )
    ((op, _, p),) = calls
    assert op == "ask" and p["body"] == command  # whole: the device itself cuts it to BODY_MAX
    rules = tags.parse_file({"badge_rules": ["git push --force"]})
    assert rules.rule_for(tags.question_text(p["title"], p["body"])) is not None


def test_a_permission_request_too_long_to_send_whole_is_left_to_the_terminal(monkeypatch, capsys):
    command = "x" * (cli.PERMISSION_TEXT_MAX + 1)
    calls, out, _ = run_hook(
        monkeypatch, capsys, {**PERM, "tool_input": {"command": command}}, result={"index": 0}
    )
    ((op, _, p),) = calls
    assert op == "notify" and p["state"] == "idle" and len(p["body"]) == cli.BODY_MAX
    assert out == "", "no decision: Claude Code's own prompt asks"


def test_a_slow_daemon_ends_the_hook_before_claude_code_kills_it(monkeypatch, capsys):
    monkeypatch.setattr(cli, "HOOK_DEADLINE_S", 0.05)

    def stuck(op, wait=150.0, **params):
        time.sleep(5)  # the deadline interrupts it

    monkeypatch.setattr(client, "call", stuck)
    monkeypatch.setattr(
        sys, "stdin", io.StringIO(json.dumps({"hook_event_name": "PreToolUse", "cwd": "/w/a"}))
    )
    t0 = time.monotonic()
    with pytest.raises(SystemExit) as ei:
        cli.cmd_hook(_hook_args())
    assert ei.value.code == 0 and time.monotonic() - t0 < 2
    out = capsys.readouterr()
    assert out.out == "" and "no answer from the bridge daemon" in out.err


def test_the_deadline_is_disarmed_after_the_hook():
    import signal

    disarm = cli.arm_deadline(30)
    assert signal.getitimer(signal.ITIMER_REAL)[0] > 0
    disarm()
    assert signal.getitimer(signal.ITIMER_REAL)[0] == 0
    cli.arm_deadline(0)()  # 0: no timer at all


def test_statusline_prints_its_line_even_when_the_daemon_hangs(monkeypatch, capsys):
    monkeypatch.setattr(cli, "STATUSLINE_DEADLINE_S", 0.05)
    monkeypatch.setattr(client, "call", lambda *a, **k: time.sleep(5))
    payload = {"session_id": "abc", "cwd": "/w/a", "model": {"display_name": "Opus"}}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    with pytest.raises(SystemExit) as ei:
        cli.cmd_statusline(SimpleNamespace(agent="claude", wrap=""))
    assert ei.value.code == 0
    assert capsys.readouterr().out.strip() == "Opus"


def test_transcript_lines_nested_too_deep_are_skipped(tmp_path):
    deep = "[" * 100_000 + "]" * 100_000
    good = {
        "type": "assistant",
        "message": {
            "content": [{"type": "text", "text": "All done"}],
            "usage": {"output_tokens": 5},
            "model": "claude-opus-4-1",
        },
    }
    prompt = {"type": "user", "message": {"content": "do it"}}
    path = tmp_path / "t.jsonl"
    path.write_text(
        "\n".join([json.dumps(prompt), '{"type":"user","x":' + deep + "}", json.dumps(good), deep]) + "\n"
    )
    assert cli.last_assistant_text(str(path)) == "All done"
    assert cli.session_stats(str(path))["out"] == 5
    assert cli.count_turns(str(path)) == 1


def test_non_utf8_bytes_and_a_cut_first_line_in_the_transcript(tmp_path):
    good = {"type": "assistant", "message": {"content": [{"type": "text", "text": "ok é"}]}}
    path = tmp_path / "t.jsonl"
    path.write_bytes(b'{"type": "assistant", "mess' + b"\xff\xfe\n" + json.dumps(good).encode() + b"\n")
    assert cli.last_assistant_text(str(path), tail_bytes=10_000) == "ok é"


# ---- release hardening: ~/.claude/settings.json installers -------------------------------------


@pytest.fixture
def settings(monkeypatch, tmp_path):
    """CLAUDE_SETTINGS in a temporary folder: the real home is never touched."""
    path = tmp_path / "home" / ".claude" / "settings.json"
    monkeypatch.setattr(cli, "CLAUDE_SETTINGS", path)
    return path


def _hooks(action: str, wait: int = 30) -> None:
    cli.cmd_hooks(SimpleNamespace(action=action, permission_wait=wait))


def _ours(group: dict) -> bool:
    return any("bridge.cli hook" in h.get("command", "") for h in group.get("hooks", []))


def test_hooks_install_is_idempotent_and_uninstall_removes_only_ours(settings, capsys):
    mine = {"type": "command", "command": "~/bin/flipper-agent-bridge-notes.sh"}  # names the repo: not ours
    settings.parent.mkdir(parents=True)
    settings.write_text(
        json.dumps(
            {
                "model": "opus",
                "hooks": {
                    "Stop": [{"hooks": [mine]}],
                    "PreToolUse": [
                        {"matcher": "Bash", "hooks": [{"type": "command", "command": "my-guard"}]}
                    ],
                    "PostToolUse": [{"hooks": [{"type": "command", "command": "fmt"}]}],
                },
            }
        )
    )
    _hooks("install")
    first = settings.read_text()
    _hooks("install")
    assert settings.read_text() == first, "a second install changes nothing"
    data = json.loads(first)
    assert data["model"] == "opus" and data["hooks"]["PostToolUse"] == [
        {"hooks": [{"type": "command", "command": "fmt"}]}
    ]
    assert sum(_ours(g) for g in data["hooks"]["Stop"]) == 1 and {"hooks": [mine]} in data["hooks"]["Stop"]
    assert "installed Flipper hooks" in capsys.readouterr().out
    # the user put a hook of their own into our group: uninstall keeps it
    data["hooks"]["SessionStart"][0]["hooks"].append({"type": "command", "command": "say hi"})
    settings.write_text(json.dumps(data))
    _hooks("uninstall")
    after = json.loads(settings.read_text())
    assert after["hooks"]["Stop"] == [{"hooks": [mine]}]
    assert after["hooks"]["SessionStart"] == [{"hooks": [{"type": "command", "command": "say hi"}]}]
    assert after["hooks"]["PreToolUse"] == [
        {"matcher": "Bash", "hooks": [{"type": "command", "command": "my-guard"}]}
    ]
    assert not any(_ours(g) for groups in after["hooks"].values() for g in groups)
    assert after["model"] == "opus"


def test_hooks_install_creates_a_missing_or_empty_file(settings):
    _hooks("install")
    assert set(json.loads(settings.read_text())["hooks"]) == set(cli.HOOK_EVENTS)
    assert not settings.with_name("settings.json.bak").exists()
    settings.write_text("  \n")
    _hooks("install")
    assert set(json.loads(settings.read_text())["hooks"]) == set(cli.HOOK_EVENTS)


@pytest.mark.parametrize(
    "text, says",
    [
        ("{not json", "is not valid JSON"),
        ("[1, 2]", "must hold a JSON object"),
        ('{"hooks": []}', "hooks in"),
        ('{"hooks": {"Stop": {"x": 1}}}', "hooks.Stop in"),
    ],
)
def test_installers_refuse_a_file_they_cannot_read_and_change_nothing(
    settings, monkeypatch, capsys, text, says
):
    settings.parent.mkdir(parents=True)
    settings.write_text(text)
    for argv in (
        ["flipper-bridge", "hooks", "install", "--permission-wait", "30"],
        ["flipper-bridge", "statusline", "install"],
    ):
        if argv[1] == "statusline" and "hooks" in text:
            continue  # the status line does not read the hooks
        monkeypatch.setattr(sys, "argv", argv)
        with pytest.raises(SystemExit) as ei:
            cli.main()
        assert ei.value.code == 1
        err = capsys.readouterr().err
        assert says in err and str(settings) in err and "Traceback" not in err
        assert settings.read_text() == text and not settings.with_name("settings.json.bak").exists()


def test_settings_write_is_atomic_and_keeps_a_symlink_and_its_mode(settings, monkeypatch, tmp_path):
    from bridge import hooks_pi

    real = tmp_path / "dotfiles" / "claude-settings.json"
    real.parent.mkdir()
    real.write_text('{"theme": "dark"}')
    real.chmod(0o600)
    settings.parent.mkdir(parents=True)
    settings.symlink_to(real)
    _hooks("install")
    assert settings.is_symlink() and json.loads(real.read_text())["theme"] == "dark"
    assert (real.stat().st_mode & 0o777) == 0o600
    assert json.loads(settings.with_name("settings.json.bak").read_text()) == {"theme": "dark"}
    # a failed write leaves the file as it was, and no temporary file behind
    before = real.read_text()

    def boom(*a, **k):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(hooks_pi.os, "replace", boom)
    with pytest.raises(OSError):
        _hooks("uninstall")
    assert real.read_text() == before
    assert [p.name for p in real.parent.iterdir()] == [real.name]


def _wrap_of(command: str) -> str:
    """What the shell hands `--wrap` when it runs the installed status line command."""
    import subprocess

    quoted = command.split(" --wrap ", 1)[1]
    return subprocess.run(
        ["/bin/sh", "-c", f"printf %s {quoted}"], capture_output=True, text=True, timeout=10
    ).stdout


@pytest.mark.parametrize(
    "wrapped",
    [
        "my-status --fast",
        'input=$(cat); echo "$(echo "$input" | jq -r .model.display_name)"',
        "echo \"→ `whoami` \\\\ done\" 'x' !",
        "printf 'a\\tb'\nprintf ok",
    ],
)
def test_statusline_wrap_reaches_the_shell_unchanged_and_uninstall_restores_it(settings, wrapped):
    settings.parent.mkdir(parents=True)
    settings.write_text(json.dumps({"statusLine": {"type": "command", "command": wrapped}}))
    cli.cmd_statusline_setup(SimpleNamespace(action="install"))
    command = json.loads(settings.read_text())["statusLine"]["command"]
    assert _wrap_of(command) == wrapped
    cli.cmd_statusline_setup(SimpleNamespace(action="install"))  # again: one wrap, the same one
    assert json.loads(settings.read_text())["statusLine"]["command"] == command
    cli.cmd_statusline_setup(SimpleNamespace(action="uninstall"))
    assert json.loads(settings.read_text())["statusLine"] == {"type": "command", "command": wrapped}


def test_statusline_uninstall_reads_the_json_quoting_an_earlier_version_wrote(settings):
    old = 'echo "→ $(pwd)"'
    legacy = 'PYTHONPATH="/r" "/py" -m bridge.cli statusline --wrap ' + json.dumps(old)
    settings.parent.mkdir(parents=True)
    settings.write_text(json.dumps({"statusLine": {"type": "command", "command": legacy}}))
    cli.cmd_statusline_setup(SimpleNamespace(action="uninstall"))
    assert json.loads(settings.read_text())["statusLine"]["command"] == old


@pytest.mark.parametrize(
    "text", ["/plain/path", "/My Projects/x", '/a"b', "/a$b", "/a`b`", "/a\\b", "/café", ""]
)
def test_sh_quote_is_one_shell_word(text):
    import subprocess

    out = subprocess.run(
        ["/bin/sh", "-c", f"printf %s {cli.sh_quote(text)}"], capture_output=True, text=True, timeout=10
    )
    assert out.stdout == text
    if cli.sh_quote(text).startswith('"'):
        assert json.loads(cli.sh_quote(text)) == text  # the docs' form is a JSON string too


def test_hook_commands_survive_a_repo_path_with_shell_characters(monkeypatch):
    import shlex

    monkeypatch.setattr(cli, "source_tree", lambda: Path('/fz-test/it\'s "$HOME"/repo'))
    monkeypatch.setattr(sys, "executable", "/tmp/py $x/bin/python")
    command = cli._hook_entries(30)["Stop"][0]["hooks"][0]["command"]
    words = shlex.split(command)
    assert words[:2] == ['PYTHONPATH=/fz-test/it\'s "$HOME"/repo', "/tmp/py $x/bin/python"]


def test_an_installed_package_needs_no_clone(monkeypatch):
    """`uv tool install`: nothing the setup writes points at a source folder, so no clone is kept
    and none can be moved away."""
    import plistlib
    import shlex

    from bridge import hooks_cursor

    monkeypatch.setattr(cli, "source_tree", lambda: None)
    monkeypatch.setattr(sys, "executable", "/tools/flipper-agent-bridge/bin/python")
    monkeypatch.delenv("FZ_HOME", raising=False)
    py = "/tools/flipper-agent-bridge/bin/python"
    # -P: a project folder with its own `bridge` package must not shadow ours
    run = [py, "-P", "-m"]
    assert shlex.split(cli._hook_entries(30)["Stop"][0]["hooks"][0]["command"]) == [
        *run,
        "bridge.cli",
        "hook",
    ]
    assert shlex.split(cli._statusline_command()) == [*run, "bridge.cli", "statusline"]
    assert shlex.split(hooks_cursor.entries()["stop"][0]["command"]) == [*run, "bridge.hooks_cursor", "stop"]
    plist = plistlib.loads(cli._launch_agent_plist().encode())
    assert plist["ProgramArguments"] == [*run, "bridge.daemon"]
    assert plist["WorkingDirectory"] == str(Path.home())
    assert cli.paths_note() == ""


def test_the_app_to_upload_is_the_clone_build_or_the_packaged_copy():
    from bridge import device

    assert device.FAP_LOCAL == device._FAP_BUILT  # the tests run from a clone, where the build is
    assert device._FAP_PACKAGED.parts[-3:] == ("bridge", "assets", "agent_bridge.fap")


# ---- release hardening: the login service --------------------------------------------------------


def test_launch_agent_plist_is_valid_xml_for_any_folder_and_follows_fz_home(monkeypatch, tmp_path):
    import plistlib

    from bridge import daemon

    monkeypatch.setattr(cli, "source_tree", lambda: Path("/fz-test/R&D <1>/repo"))
    monkeypatch.setattr(sys, "executable", "/fz-test/R&D <1>/repo/.venv/bin/python")
    monkeypatch.delenv("FZ_HOME", raising=False)
    plist = plistlib.loads(cli._launch_agent_plist().encode())
    assert plist["WorkingDirectory"] == "/fz-test/R&D <1>/repo"
    assert plist["ProgramArguments"] == ["/fz-test/R&D <1>/repo/.venv/bin/python", "-m", "bridge.daemon"]
    assert plist["KeepAlive"] is True and "EnvironmentVariables" not in plist
    monkeypatch.setenv("FZ_HOME", str(tmp_path / "fz"))
    monkeypatch.setattr(daemon, "HOME", tmp_path / "fz")
    plist = plistlib.loads(cli._launch_agent_plist().encode())
    assert plist["EnvironmentVariables"] == {"FZ_HOME": str(tmp_path / "fz")}
    assert plist["StandardOutPath"] == str(tmp_path / "fz" / "launchd.log")


def test_daemon_install_without_launchctl_says_so_and_writes_nothing(monkeypatch, capsys, tmp_path):
    import shutil
    import subprocess

    monkeypatch.setattr(cli, "LAUNCH_AGENT", tmp_path / "LaunchAgents" / "x.plist")
    monkeypatch.setattr(shutil, "which", lambda name: None)
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("nothing may run"))
    for action in ("install", "uninstall"):
        with pytest.raises(SystemExit) as ei:
            cli.cmd_daemon(SimpleNamespace(action=action))
        assert ei.value.code == 2 and "launchctl" in capsys.readouterr().err
    assert not (tmp_path / "LaunchAgents").exists()


def test_the_daemon_process_pattern_matches_only_the_daemon():
    import re

    pattern = re.compile(cli.DAEMON_PROCESS)
    assert pattern.search("/r/.venv/bin/python3 -m bridge.daemon")
    for other in (
        "vim bridge/daemon.py",
        "less bridge.daemon",
        "/r/.venv/bin/python -m bridge.cli daemon start",
    ):
        assert not pattern.search(other), other


def test_setup_survives_a_claude_command_that_hangs(monkeypatch, capsys, tmp_path):
    import shutil
    import subprocess

    from bridge import hooks_cursor, hooks_pi

    monkeypatch.setattr(cli, "cmd_hooks", lambda a: None)
    monkeypatch.setattr(cli, "cmd_statusline_setup", lambda a: None)
    monkeypatch.setattr(cli, "cmd_daemon", lambda a: None)
    monkeypatch.setattr(hooks_cursor, "HOOKS_FILE", tmp_path / "nocursor" / "hooks.json")
    monkeypatch.setattr(hooks_pi, "present", lambda: False)
    monkeypatch.setattr(client, "call", lambda op, **kw: {"unchanged": True})
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/" + name)
    runs: list = []

    def run(cmd, **kw):
        runs.append((cmd, kw.get("timeout")))
        if cmd[:3] == ["claude", "mcp", "get"]:
            raise subprocess.TimeoutExpired(cmd, kw["timeout"])
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(subprocess, "run", run)
    cli.cmd_setup(SimpleNamespace(no_mcp=False))
    assert [r[0][:3] for r in runs] == [["claude", "mcp", "get"], ["claude", "mcp", "add"]]
    assert all(t == cli.SETUP_CLAUDE_TIMEOUT_S for _, t in runs)
    assert "Setup complete" in capsys.readouterr().out


def test_daemon_status_stop_and_log_without_a_daemon(monkeypatch, capsys, tmp_path):
    from bridge import daemon

    monkeypatch.setattr(cli, "LAUNCH_AGENT", tmp_path / "none.plist")
    monkeypatch.setattr(daemon, "LOG", tmp_path / "daemon.log")
    monkeypatch.setattr(daemon, "SOCKET", tmp_path / "bridge.sock")
    monkeypatch.setattr(daemon, "PIDFILE", tmp_path / "daemon.pid")
    monkeypatch.setattr(client, "daemon_running", lambda: False)
    monkeypatch.setattr(client, "call", lambda *a, **k: pytest.fail("no daemon call"))
    cli.cmd_daemon(SimpleNamespace(action="status"))
    assert capsys.readouterr().out == "daemon: not running (started on demand)\n"
    (tmp_path / "bridge.sock").write_text("")
    (tmp_path / "daemon.pid").write_text("1")
    cli.cmd_daemon(SimpleNamespace(action="stop"))
    assert capsys.readouterr().out == "daemon: not running\n"
    assert not (tmp_path / "bridge.sock").exists() and not (tmp_path / "daemon.pid").exists()
    cli.cmd_daemon(SimpleNamespace(action="log"))
    assert capsys.readouterr().out == "(no log yet)\n"
    (tmp_path / "daemon.log").write_bytes(b"started\n\xff\xfe broken bytes\n")
    cli.cmd_daemon(SimpleNamespace(action="log"))
    assert "started" in capsys.readouterr().out


@pytest.mark.parametrize(
    "answer, code",
    [
        ({"index": 1, "label": "No", "timed_out": False}, 0),
        ({"index": -1, "timed_out": True}, 3),
        ({"index": 0, "timed_out": True}, 3),
    ],
)
def test_ask_exit_code_says_whether_a_button_was_pressed(monkeypatch, capsys, answer, code):
    seen: dict = {}
    monkeypatch.setattr(client, "call", lambda op, **kw: seen.update(kw, op=op) or answer)
    monkeypatch.setattr(
        sys, "argv", ["flipper-bridge", "ask", "Deploy?", "--opts", "Yes| No |", "--timeout", "5"]
    )
    with pytest.raises(SystemExit) as ei:
        cli.main()
    assert ei.value.code == code and json.loads(capsys.readouterr().out) == answer
    assert seen["op"] == "ask" and seen["options"] == ["Yes", "No"] and seen["wait"] == 15


def _reset_env(monkeypatch, tmp_path, running):
    from bridge import daemon

    saved = tmp_path / "sessions.json"
    saved.write_text(json.dumps({"claude:1a2b3c4d": {}, "cursor:5e6f7a8b": {}}))
    monkeypatch.setattr(daemon, "SESSIONS_FILE", saved)
    monkeypatch.setattr(client, "daemon_running", lambda: running)
    return saved


def test_reset_clears_the_rows_then_stops_the_daemon_like_daemon_stop(monkeypatch, capsys, tmp_path):
    _reset_env(monkeypatch, tmp_path, True)
    calls = []
    monkeypatch.setattr(
        client, "call", lambda op, **kw: calls.append(op) or {"removed": 2, "flipper": "cleared"}
    )
    actions = []
    monkeypatch.setattr(cli, "cmd_daemon", lambda a: actions.append(a.action) or print("daemon: stopped"))
    monkeypatch.setattr(sys, "argv", ["flipper-bridge", "reset"])
    cli.main()
    out = capsys.readouterr().out
    assert calls == ["reset"], "reset never pauses or resumes the link"
    assert actions == ["stop"]
    assert out.splitlines() == [
        "rows removed: 2",
        "Flipper: cleared",
        "daemon: stopped",
        "Check: flipper-bridge status",
    ]


def test_reset_says_when_the_flipper_was_not_reached(monkeypatch, capsys, tmp_path):
    _reset_env(monkeypatch, tmp_path, True)
    monkeypatch.setattr(client, "call", lambda op, **kw: {"removed": 2, "flipper": "not_reached"})
    monkeypatch.setattr(cli, "cmd_daemon", lambda a: None)
    cli.cmd_reset(SimpleNamespace())
    assert "Flipper: not reached" in capsys.readouterr().out


def test_reset_without_a_daemon_clears_the_saved_rows(monkeypatch, capsys, tmp_path):
    saved = _reset_env(monkeypatch, tmp_path, False)
    monkeypatch.setattr(client, "call", lambda *a, **k: pytest.fail("no daemon call"))
    monkeypatch.setattr(cli, "cmd_daemon", lambda a: pytest.fail("no daemon to stop"))
    cli.cmd_reset(SimpleNamespace())
    out = capsys.readouterr().out
    assert not saved.exists()
    assert "rows removed: 2" in out and "daemon: was not running" in out


def test_reset_is_listed_with_connect_and_disconnect():
    group = next(names for title, names in cli.HELP_GROUPS if "link" in title)
    assert {"connect", "disconnect", "reset"} <= set(group)
