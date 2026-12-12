"""bridge.hooks_cursor: the Cursor hook mapping and the hooks.json install/uninstall. No hardware."""

from __future__ import annotations

import io
import json
import os
import sys
from pathlib import Path

import pytest

from bridge import client
from bridge import hooks_cursor as hc

ALLOW = {"permission": "allow"}
ASK = {"permission": "ask"}
CONTINUE = {"continue": True}
ROOTS = ["/work/space/my-proj"]


def run(monkeypatch, capsys, payload, argv=(), result=None, raise_exc: Exception | None = None):
    """Run main(argv) with `payload` on stdin and a fake client.call; return (calls, stdout, stderr)."""
    calls: list[tuple] = []

    def fake_call(op, wait=150.0, **params):
        if op == "outbox_pop":  # the stop hook's first question: nothing queued in these tests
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
        hc.main(list(argv))
    assert ei.value.code == 0, "the hook must never fail Cursor (and 2 would deny the action)"
    out = capsys.readouterr()
    return calls, out.out, out.err


def only_notify(calls, **expected) -> dict:
    ((op, wait, params),) = calls
    assert op == "notify" and wait == 30
    for k, v in expected.items():
        assert params.get(k) == v, f"{k}: {params.get(k)!r} != {v!r}"
    assert params["title"]
    assert params["agent"] == "cursor"
    return params


def ev(name: str, **fields) -> dict:
    return {"hook_event_name": name, "workspace_roots": ROOTS, "conversation_id": "c1", **fields}


# ---- notify events --------------------------------------------------------------------------------


def test_session_start_is_a_quiet_idle_row(monkeypatch, capsys):
    calls, out, err = run(monkeypatch, capsys, ev("sessionStart", session_id="s1"), result={"queued": True})
    only_notify(
        calls,
        title="Session open",
        body="Waiting for a task",
        state="idle",
        quiet=True,
        fire=True,
        project="my-proj",
    )
    assert out == "" and err == ""


def test_before_submit_prompt_folds_and_truncates_and_continues(monkeypatch, capsys):
    p = ev("beforeSubmitPrompt", prompt="  first line\nsecond   " + "p" * 300)
    calls, out, _ = run(monkeypatch, capsys, p, result={"queued": True})
    params = only_notify(calls, title="New task", state="running", quiet=True, fire=True, project="my-proj")
    assert params["body"] == ("first line second " + "p" * 300)[:120]
    assert "\n" not in params["body"]
    assert json.loads(out) == CONTINUE


def test_before_read_file_only_allows(monkeypatch, capsys):
    """postToolUse lists the Read call; an older hooks.json still carrying beforeReadFile gets a
    plain allow and no second row update."""
    p = ev("beforeReadFile", file_path="/work/space/my-proj/src/app.py", content="x" * 10000)
    calls, out, _ = run(monkeypatch, capsys, p, result={"queued": True})
    assert calls == [] and json.loads(out) == ALLOW


def test_an_older_hooks_json_with_pre_tool_use_gets_allow_and_never_ask(monkeypatch, capsys):
    """Cursor refuses a tool call when a preToolUse hook answers "ask" ("not yet implemented"), so
    an entry left by an older version answers allow, at once and without the daemon."""
    p = ev("preToolUse", tool_name="Task", tool_input={"description": "audit comments"})
    calls, out, err = run(monkeypatch, capsys, p, result={"queued": True})
    assert calls == [] and json.loads(out) == ALLOW and err == ""


def test_no_installed_event_can_answer_ask():
    """The bridge only watches Cursor: it installs no hook that decides a tool call, and nothing
    it can print for an installed event is "ask"."""
    assert "preToolUse" not in hc.HOOK_EVENTS and "postToolUse" in hc.HOOK_EVENTS
    assert not {"beforeShellExecution", "beforeMCPExecution", "beforeReadFile"} & set(hc.HOOK_EVENTS)
    assert all(hc.FALLBACK.get(event) != ASK for event in hc.HOOK_EVENTS)
    assert hc.RETIRED["preToolUse"] == ALLOW and hc.FALLBACK["preToolUse"] == ALLOW


def test_after_file_edit_does_nothing(monkeypatch, capsys):
    p = ev("afterFileEdit", file_path="/work/space/my-proj/README.md", edits=[])
    calls, out, _ = run(monkeypatch, capsys, p, result={"queued": True})
    assert calls == [] and out == ""


def test_post_tool_use_feeds_the_tool_call_and_prints_nothing(monkeypatch, capsys):
    p = ev(
        "postToolUse",
        tool_name="Shell",
        tool_input={"command": "cd /w && pytest -q"},
        tool_output='{"exitCode":0}',
        model="claude-4.5-sonnet",
    )
    calls, out, _ = run(monkeypatch, capsys, p, result={"queued": True})
    params = only_notify(
        calls, title="Shell", state="running", quiet=True, fire=True, activity=True, ev="tool"
    )
    assert params["body"] == "pytest -q" and params["model"] == "claude-4.5-sonnet"
    assert out == "", "the tool has run: there is no decision to print"
    # tool_input as a JSON string, an MCP tool named as Cursor names it
    p = ev("postToolUse", tool_name="MCP:flipper_notify", tool_input=json.dumps({"title": "hi"}))
    calls, out, _ = run(monkeypatch, capsys, p, result={"queued": True})
    assert calls[0][2]["title"] == "MCP:flipper_notify" and out == ""


def test_post_tool_use_failure_feeds_an_x_line(monkeypatch, capsys):
    p = ev(
        "postToolUseFailure",
        tool_name="Shell",
        tool_input={"command": "make"},
        error_message="exit 2\n  boom",
    )
    calls, out, _ = run(monkeypatch, capsys, p, result={"queued": True})
    only_notify(calls, title="Shell", body="x Shell: exit 2 boom", activity=True, ev="tool")
    assert out == ""


def test_subagent_events_go_to_the_subagent_op(monkeypatch, capsys):
    p = ev("subagentStart", subagent_id="s1", subagent_type="explore", task="find it")
    calls, out, _ = run(monkeypatch, capsys, p, result={"queued": True})
    ((op, _, params),) = calls
    assert op == "subagent" and (params["event"], params["agent_id"], params["name"]) == (
        "start",
        "s1",
        "explore",
    )
    assert "result" not in params and json.loads(out) == ALLOW  # a permission hook: it must answer
    p = ev("subagentStop", subagent_id="s1", subagent_type="explore", status="completed", summary="found\nit")
    calls, out, _ = run(monkeypatch, capsys, p, result={"queued": True})
    ((op, _, params),) = calls
    assert op == "subagent" and params["event"] == "stop" and params["result"] == "found it"
    # no summary (what Cursor sends for most subagents): the short description is the result
    p = ev("subagentStop", subagent_id="s1", subagent_type="explore", description="Explore the auth flow")
    calls, _, _ = run(monkeypatch, capsys, p, result={"queued": True})
    assert calls[0][2]["result"] == "Explore the auth flow"


PARENT = "6a948c24-0000-4000-8000-000000000001"
CHILD = "3c04dbed-0000-4000-8000-000000000002"


def test_a_subagents_own_events_never_open_a_row_of_their_own(monkeypatch, capsys):
    """Cursor gives a subagent its own conversation id and names its parent in `parent_agent_id`.
    Its tool calls must not make a second row: they are dropped, and nothing is printed."""
    for name in ("postToolUse", "postToolUseFailure", "stop", "sessionEnd"):
        p = ev(name, conversation_id=CHILD, parent_agent_id=PARENT, tool_name="Shell", tool_input={})
        calls, out, err = run(monkeypatch, capsys, p, result={"queued": True})
        assert calls == [] and out == "" and err == "", name
    p = ev("beforeSubmitPrompt", conversation_id=CHILD, parent_agent_id=PARENT, prompt="go")
    calls, out, _ = run(monkeypatch, capsys, p, result={"queued": True})
    assert calls == [] and json.loads(out) == CONTINUE, "an event that must answer still answers"


def test_subagent_start_and_stop_go_to_the_parents_row(monkeypatch, capsys):
    """As Cursor sends them: on start and stop `conversation_id` is the parent's and equals
    `parent_agent_id`, so the row is the parent's. A nested one names its parent the same way."""
    p = ev("subagentStart", conversation_id=PARENT, parent_agent_id=PARENT, subagent_id="0_tool_x")
    calls, out, _ = run(monkeypatch, capsys, p, result={"queued": True})
    assert calls[0][2]["sid"] == "cursor:6a948c24" and json.loads(out) == ALLOW
    p = ev("subagentStop", conversation_id=PARENT, parent_agent_id=PARENT, subagent_id="0_tool_x")
    calls, _, _ = run(monkeypatch, capsys, p, result={"queued": True})
    assert calls[0][2]["sid"] == "cursor:6a948c24" and calls[0][2]["agent_id"] == "0_tool_x"
    p = ev("subagentStart", conversation_id=CHILD, parent_agent_id=PARENT, subagent_id="1_tool_y")
    calls, _, _ = run(monkeypatch, capsys, p, result={"queued": True})
    assert calls[0][2]["sid"] == "cursor:6a948c24"
    assert hc.parent_of({"conversation_id": PARENT}) == "" and hc.parent_of({"parent_agent_id": 7}) == ""


def test_pre_compact_updates_the_context_stat(monkeypatch, capsys):
    p = ev("preCompact", context_usage_percent=81.4, model="gpt-5")
    calls, out, _ = run(monkeypatch, capsys, p, result={"queued": True})
    ((op, _, params),) = calls
    assert op == "stats" and params["ctx_pct"] == 81 and params["model"] == "gpt-5" and params["fire"] is True
    assert out == ""


def test_agent_response_becomes_the_done_body(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(hc, "REPLY_DIR", tmp_path / "replies")
    p = ev("afterAgentResponse", text="**Done.** I changed `a.py`.\n\n```\ncode\n```\nAll green.")
    calls, out, _ = run(monkeypatch, capsys, p, result={"queued": True})
    assert calls == [] and out == "" and (tmp_path / "replies" / "c1.txt").exists()
    calls, out, _ = run(monkeypatch, capsys, ev("stop", status="completed"), result={"queued": True})
    params = only_notify(calls, title="Done", state="done", fire=True)
    assert params["body"] == "Done. I changed a.py.\nAll green."
    assert not (tmp_path / "replies" / "c1.txt").exists()  # taken
    calls, _, _ = run(monkeypatch, capsys, ev("stop", status="completed"), result={"queued": True})
    assert calls[0][2]["body"] == "Turn finished. Waiting for you."  # nothing kept: the stock text


def test_unknown_event_shows_its_name_quietly(monkeypatch, capsys):
    calls, out, _ = run(monkeypatch, capsys, ev("afterAgentThought"), result={})
    params = only_notify(calls, title="afterAgentThought", body="", state="idle", quiet=True, fire=True)
    assert out == ""
    assert not params["ev"], "like an unknown Claude Code event: a row update, no device event"


# ---- permission events: never a question on the Flipper ------------------------------------------

SHELL = ev("beforeShellExecution", command="rm -rf build", cwd="/work/space/my-proj", sandbox=False)
MCP = ev(
    "beforeMCPExecution", tool_name="create_issue", tool_input='{"title": "bug"}', mcp_server_name="linear"
)


def test_shell_and_mcp_hooks_are_not_installed():
    assert "beforeShellExecution" not in hc.HOOK_EVENTS and "beforeMCPExecution" not in hc.HOOK_EVENTS


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["beforeShellExecution", "--timeout", "30"],
        ["beforeShellExecution", "--timeout=30"],
        ["--timeout", "0"],
    ],
)
@pytest.mark.parametrize("payload", [SHELL, MCP], ids=["shell", "mcp"])
def test_an_older_hooks_json_gets_ask_and_no_question(monkeypatch, capsys, payload, argv):
    """A hooks.json written by an older version still runs these two: Cursor decides, the daemon
    is not called, and the old --timeout flag is ignored."""
    calls, out, err = run(monkeypatch, capsys, payload, argv=argv, result={"index": 0})
    assert calls == [] and json.loads(out) == ASK and err == ""


def test_parse_skips_the_old_timeout_flag():
    assert hc._parse(["stop"]) == "stop"
    assert hc._parse(["--timeout", "30", "stop"]) == "stop"
    assert hc._parse(["stop", "--timeout", "soon"]) == "stop"
    assert hc._parse(["--timeout=30"]) == "" and hc._parse(["--timeout"]) == "" and hc._parse([]) == ""


def test_permission_stdout_is_exactly_one_json_object(monkeypatch, capsys):
    for payload in (SHELL, ev("beforeReadFile", file_path="a.py"), MCP):
        _, out, _ = run(monkeypatch, capsys, payload, result={"index": 0})
        assert out.count("\n") == 1 and isinstance(json.loads(out), dict)


# ---- event and project resolution -----------------------------------------------------------------


def test_event_comes_from_argv_when_the_payload_has_none(monkeypatch, capsys):
    calls, _, _ = run(monkeypatch, capsys, {"workspace_roots": ROOTS}, argv=["sessionEnd"], result={})
    assert calls[0][0] == "remove"


def test_payload_event_name_wins_over_argv(monkeypatch, capsys):
    calls, _, _ = run(monkeypatch, capsys, ev("sessionEnd"), argv=["stop"], result={})
    assert calls[0][0] == "remove"


@pytest.mark.parametrize("payload", ["", "not json at all", "[1, 2]", "null"])
def test_bad_stdin_is_tolerated(monkeypatch, capsys, payload):
    monkeypatch.delenv("CURSOR_PROJECT_DIR", raising=False)
    calls, out, _ = run(monkeypatch, capsys, payload, argv=["sessionEnd"], result={})
    assert calls[0][0] == "remove"
    assert calls[0][2]["project"] == os.path.basename(os.getcwd())
    assert out == ""


def test_no_event_anywhere_notifies_generic_event(monkeypatch, capsys):
    calls, _, _ = run(monkeypatch, capsys, {"workspace_roots": ROOTS}, result={})
    assert calls[0][2]["title"] == "Event" and calls[0][2]["state"] == "idle"


def test_sid_is_the_conversation_with_a_project_fallback():
    assert hc.sid_of({"conversation_id": "0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0"}, "p") == "cursor:0f1e2d3c"
    assert hc.sid_of({"conversation_id": ""}, "p") == "cursor:p"
    assert hc.sid_of({"conversation_id": None}, "p") == "cursor:p"
    assert hc.sid_of({"conversation_id": 7}, "p") == "cursor:p"
    assert hc.sid_of({}, "x" * 30) == "cursor:" + "x" * 24


@pytest.mark.parametrize(
    "name,fields",
    [
        ("sessionStart", {}),
        ("beforeSubmitPrompt", {"prompt": "go"}),
        ("postToolUse", {"tool_name": "Shell", "tool_input": {"command": "ls"}}),
        ("postToolUseFailure", {"tool_name": "Shell", "error_message": "boom"}),
        ("subagentStart", {"subagent_id": "s1", "subagent_type": "explore"}),
        ("subagentStop", {"subagent_id": "s1", "subagent_type": "explore", "summary": "found it"}),
        ("preCompact", {"context_usage_percent": 81}),
        ("stop", {"status": "completed"}),
        ("sessionEnd", {}),
    ],
)
def test_every_call_is_keyed_by_the_conversation(monkeypatch, capsys, name, fields):
    payload = {**ev(name, **fields), "conversation_id": "0f1e2d3c-4b5a", "workspace_roots": ["/w/other"]}
    calls, _, _ = run(monkeypatch, capsys, payload, result={"index": -1})
    ((_, _, params),) = calls
    assert params["sid"] == "cursor:0f1e2d3c" and params["project"] == "other"


def test_no_conversation_id_falls_back_to_the_project_row(monkeypatch, capsys):
    calls, _, _ = run(monkeypatch, capsys, {"hook_event_name": "stop", "workspace_roots": ROOTS}, result={})
    assert calls[0][2]["sid"] == "cursor:my-proj"


def test_project_fallbacks(monkeypatch):
    monkeypatch.delenv("CURSOR_PROJECT_DIR", raising=False)
    assert hc.project_of({"workspace_roots": ["/a/b/first/", "/a/b/second"]}) == "first"
    assert hc.project_of({"workspace_roots": [], "cwd": "/x/y/from-cwd"}) == "from-cwd"
    monkeypatch.setenv("CURSOR_PROJECT_DIR", "/env/dir/from-env")
    assert hc.project_of({"workspace_roots": [""], "cwd": "/x/y/from-cwd"}) == "from-env"
    monkeypatch.delenv("CURSOR_PROJECT_DIR")
    assert hc.project_of({}) == os.path.basename(os.getcwd())
    assert hc.project_of({"workspace_roots": ["/"]}) == "home"


# ---- a dead Flipper never blocks Cursor ------------------------------------------------------------


@pytest.mark.parametrize(
    "payload,expected",
    [
        (ev("postToolUse", tool_name="Read", tool_input={"path": "/p/a.py"}), None),
        (ev("beforeSubmitPrompt", prompt="hi"), CONTINUE),
        (ev("stop", status="completed"), None),
        (ev("sessionStart"), None),
        (ev("preCompact", context_usage_percent=1), None),
        (ev("sessionEnd"), None),
    ],
    ids=["tool", "prompt", "stop", "start", "compact", "end"],
)
def test_daemon_failure_prints_the_permissive_default(monkeypatch, capsys, payload, expected):
    calls, out, err = run(
        monkeypatch, capsys, payload, raise_exc=RuntimeError("bridge daemon did not come up")
    )
    assert len(calls) == 1
    assert "flipper hook: bridge daemon did not come up" in err
    assert (json.loads(out) if out else None) == expected


def test_a_bug_in_the_mapping_still_exits_zero(monkeypatch, capsys):
    monkeypatch.setattr(hc, "handle", lambda *a, **k: 1 / 0)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(SHELL)))
    with pytest.raises(SystemExit) as ei:
        hc.main([])
    assert ei.value.code == 0
    out = capsys.readouterr()
    assert json.loads(out.out)["permission"] == "ask" and "division" in out.err


# ---- hooks.json ------------------------------------------------------------------------------------

FOREIGN_EDIT = {"command": "./hooks/format.sh"}
FOREIGN_SHELL = {"command": "./hooks/audit.sh", "timeout": 5}
STALE_OURS = {"command": 'PYTHONPATH="/old/place" "/old/python" -m bridge.hooks_cursor stop', "timeout": 20}


def test_entries_command_shape():
    e = hc.entries()
    assert set(e) == set(hc.HOOK_EVENTS)
    repo = Path(hc.__file__).resolve().parent.parent
    for event, (entry,) in e.items():
        base = f'PYTHONPATH="{repo}" "{sys.executable}" -P -m bridge.hooks_cursor {event}'
        assert entry["command"] == base and "--timeout" not in entry["command"]
        assert entry["timeout"] == hc.HOOK_EVENTS[event]


def test_install_creates_the_file(tmp_path):
    path = tmp_path / ".cursor" / "hooks.json"
    cfg = hc.install(path)
    on_disk = json.loads(path.read_text())
    assert on_disk == cfg
    assert on_disk["version"] == 1
    assert set(on_disk["hooks"]) == set(hc.HOOK_EVENTS)
    assert all(len(v) == 1 and "bridge.hooks_cursor" in v[0]["command"] for v in on_disk["hooks"].values())
    assert path.read_text().endswith("\n")
    assert not path.with_suffix(".json.bak").exists(), "no backup when there was nothing to back up"


def test_install_uninstall_round_trip_keeps_foreign_hooks(tmp_path):
    path = tmp_path / "hooks.json"
    original = {
        "version": 1,
        "hooks": {
            "afterFileEdit": [FOREIGN_EDIT],
            "beforeShellExecution": [FOREIGN_SHELL],
            "preToolUse": [FOREIGN_SHELL],
            "stop": [STALE_OURS],
            "afterAgentThought": [STALE_OURS],
        },
    }
    path.write_text(json.dumps(original))

    hc.install(path)
    cfg = json.loads(path.read_text())
    assert cfg["hooks"]["afterFileEdit"] == [FOREIGN_EDIT], "no longer ours: the foreign one stays alone"
    assert cfg["hooks"]["beforeShellExecution"] == [FOREIGN_SHELL], "we add nothing under this event"
    assert cfg["hooks"]["preToolUse"] == [FOREIGN_SHELL], "we add nothing under this event either"
    assert cfg["hooks"]["postToolUse"] == hc.entries()["postToolUse"]
    assert cfg["hooks"]["stop"] == hc.entries()["stop"], "the stale copy of ours is replaced, not duplicated"
    assert "afterAgentThought" not in cfg["hooks"], (
        "a stale copy of ours under an event we no longer install goes"
    )
    assert json.loads(path.with_suffix(".json.bak").read_text()) == original

    hc.install(path)  # idempotent
    assert json.loads(path.read_text()) == cfg

    hc.uninstall(path)
    cfg = json.loads(path.read_text())
    assert cfg == {
        "version": 1,
        "hooks": {
            "afterFileEdit": [FOREIGN_EDIT],
            "beforeShellExecution": [FOREIGN_SHELL],
            "preToolUse": [FOREIGN_SHELL],
        },
    }, "ours gone everywhere, foreign kept, empty lists dropped"


def test_uninstall_without_a_file_creates_nothing(tmp_path):
    path = tmp_path / "hooks.json"
    assert hc.uninstall(path) == {}
    assert not path.exists()


def test_install_tolerates_odd_shapes_and_keeps_version(tmp_path):
    path = tmp_path / "hooks.json"
    path.write_text(json.dumps({"version": 2, "hooks": {"stop": FOREIGN_EDIT}, "other": True}))
    cfg = hc.install(path)
    assert cfg["version"] == 2 and cfg["other"] is True
    assert cfg["hooks"]["stop"][0] == FOREIGN_EDIT and len(cfg["hooks"]["stop"]) == 2
    path.write_text(json.dumps({"hooks": "nonsense"}))
    cfg = hc.install(path)
    assert cfg["version"] == 1 and set(cfg["hooks"]) == set(hc.HOOK_EVENTS)


def test_install_refuses_to_overwrite_invalid_json(tmp_path, capsys):
    path = tmp_path / "hooks.json"
    path.write_text("{not json")
    with pytest.raises(ValueError):
        hc.install(path)
    assert path.read_text() == "{not json"
    assert hc._manage("install", path) == 1
    assert "not valid JSON" in capsys.readouterr().err


def test_main_install_show_uninstall(tmp_path, monkeypatch, capsys):
    path = tmp_path / "hooks.json"
    monkeypatch.setattr(hc, "HOOKS_FILE", path)
    monkeypatch.setattr(sys, "stdin", io.StringIO("{}"))

    with pytest.raises(SystemExit) as ei:
        hc.main(["show"])
    assert ei.value.code == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown == {"version": 1, "hooks": hc.entries()}
    assert not path.exists(), "show writes nothing"

    with pytest.raises(SystemExit) as ei:
        hc.main(["install"])
    assert ei.value.code == 0
    assert f"installed Flipper hooks in {path} ({len(hc.HOOK_EVENTS)} of ours now" in capsys.readouterr().out
    assert set(json.loads(path.read_text())["hooks"]) == set(hc.HOOK_EVENTS)

    with pytest.raises(SystemExit) as ei:
        hc.main(["uninstall"])
    assert ei.value.code == 0
    assert "uninstalled Flipper hooks" in capsys.readouterr().out
    assert json.loads(path.read_text()) == {"version": 1, "hooks": {}}


def test_stop_returns_a_queued_message_as_the_follow_up_prompt(monkeypatch, capsys):
    from bridge import client
    from bridge.hooks_cursor import main

    calls = []

    def fake_call(op, wait=30, **kw):
        calls.append((op, kw))
        return {"text": "Continue"} if op == "outbox_pop" else {}

    monkeypatch.setattr(client, "call", fake_call)
    monkeypatch.setattr(
        sys,
        "stdin",
        io.StringIO(json.dumps({"hook_event_name": "stop", "conversation_id": "c1", "status": "completed"})),
    )
    with pytest.raises(SystemExit) as e:
        main(["stop"])
    assert e.value.code == 0
    out = json.loads(capsys.readouterr().out)
    assert out == {"followup_message": "Continue"}
    assert [c[0] for c in calls] == ["outbox_pop", "notify"]
    assert calls[1][1]["body"] == "> Continue"


def test_install_removes_the_permission_hooks_an_older_version_wrote(tmp_path):
    path = tmp_path / "hooks.json"
    old = {
        "command": '"/old/python" -m bridge.hooks_cursor beforeShellExecution --timeout 30',
        "timeout": 300,
    }
    old_mcp = {
        "command": '"/old/python" -m bridge.hooks_cursor beforeMCPExecution --timeout 30',
        "timeout": 300,
    }
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "hooks": {"beforeShellExecution": [FOREIGN_SHELL, old], "beforeMCPExecution": [old_mcp]},
            }
        )
    )
    hooks = hc.install(path)["hooks"]
    assert hooks["beforeShellExecution"] == [FOREIGN_SHELL], "someone else's hook stays, ours goes"
    assert "beforeMCPExecution" not in hooks
    assert set(hooks) == set(hc.HOOK_EVENTS) | {"beforeShellExecution"}


# ---- release hardening ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "pct, expected",
    [
        (42.6, 43),
        (0, 0),
        (100, 100),
        (101, None),
        (-1, None),
        (True, None),
        (float("nan"), None),
        ("50", None),
    ],
)
def test_pre_compact_sends_only_a_sane_percentage(monkeypatch, capsys, pct, expected):
    calls, _, _ = run(
        monkeypatch, capsys, ev("preCompact", context_usage_percent=pct), result={"queued": True}
    )
    ((op, _, params),) = calls
    assert op == "stats" and params.get("ctx_pct") == expected


def test_a_slow_daemon_still_gets_cursor_its_answer(monkeypatch, capsys):
    import time

    monkeypatch.setattr(hc, "HOOK_DEADLINE_S", 0.05)
    monkeypatch.setattr(client, "call", lambda *a, **k: time.sleep(5))
    for payload, expected in (
        (ev("subagentStart", subagent_id="s1"), ALLOW),
        (ev("postToolUse", tool_name="Shell"), None),
    ):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
        t0 = time.monotonic()
        with pytest.raises(SystemExit) as ei:
            hc.main([])
        assert ei.value.code == 0 and time.monotonic() - t0 < 2
        out = capsys.readouterr()
        assert (json.loads(out.out) if out.out else None) == expected
        assert "no answer from the bridge daemon" in out.err


@pytest.mark.parametrize("flag", ["-h", "--help"])
def test_help_is_not_a_hook_call(monkeypatch, capsys, flag):
    monkeypatch.setattr(client, "call", lambda *a, **k: pytest.fail("help must not reach the daemon"))
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    with pytest.raises(SystemExit) as ei:
        hc.main([flag])
    assert ei.value.code == 0 and "install | uninstall | show" in capsys.readouterr().out


def test_install_treats_an_empty_file_as_new(tmp_path):
    path = tmp_path / ".cursor" / "hooks.json"
    path.parent.mkdir()
    path.write_text("\n")
    assert set(hc.install(path)["hooks"]) == set(hc.HOOK_EVENTS)


def test_a_failed_write_is_reported_and_leaves_the_file(tmp_path, monkeypatch, capsys):
    from bridge import hooks_pi

    path = tmp_path / "hooks.json"
    path.write_text('{"version": 1, "hooks": {}}')

    def boom(*a, **k):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(hooks_pi.os, "replace", boom)
    assert hc._manage("install", path) == 1
    assert "Permission denied" in capsys.readouterr().err
    assert path.read_text() == '{"version": 1, "hooks": {}}'
    assert sorted(p.name for p in tmp_path.iterdir()) == ["hooks.json", "hooks.json.bak"]


def test_install_keeps_the_mode_of_the_users_file(tmp_path):
    path = tmp_path / "hooks.json"
    path.write_text("{}")
    path.chmod(0o640)
    hc.install(path)
    assert path.stat().st_mode & 0o777 == 0o640


def test_entries_are_shell_safe_for_any_repo_path(monkeypatch):
    import shlex

    from bridge import cli

    monkeypatch.setattr(cli, "source_tree", lambda: Path('/fz-test/a "b" $c'))
    cmd = hc.entries()["stop"][0]["command"]
    assert shlex.split(cmd)[0] == 'PYTHONPATH=/fz-test/a "b" $c' and cmd.endswith(
        "-m bridge.hooks_cursor stop"
    )


def test_the_kept_answer_is_owner_only(monkeypatch, tmp_path):
    monkeypatch.setattr(hc, "REPLY_DIR", tmp_path / "replies")
    hc.remember_reply({"conversation_id": "c1", "text": "secret plan"})
    assert (tmp_path / "replies" / "c1.txt").stat().st_mode & 0o777 == 0o600
    assert (tmp_path / "replies").stat().st_mode & 0o777 == 0o700


@pytest.mark.parametrize("state", ["uninstalled", "purged"])
def test_an_open_session_keeps_no_answer_after_an_uninstall(monkeypatch, tmp_path, state):
    """After `uninstall --purge` the bridge's folder is gone: a hook of a Cursor session that is
    still open must not make it again, or the next hook could start a daemon."""
    home = tmp_path / "home"
    if state == "uninstalled":
        home.mkdir()
        (home / "uninstalled").touch()
    monkeypatch.setattr(client, "HOME", home)
    monkeypatch.setattr(hc, "REPLY_DIR", home / "cursor-replies")
    hc.remember_reply({"conversation_id": "c1", "text": "secret plan"})
    assert not (home / "cursor-replies").exists()
    assert not client.spawn_allowed()
