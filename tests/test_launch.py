"""bridge.launch and bridge.launch_cli: launch.json, the launcher with a fake spawner, the schedule,
the daemon ops, the wire messages both ways, the MCP tools and the `flipper-bridge launch` commands.

Nothing here starts a real process: every Launcher gets FakeSpawner.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path

import pytest
from conftest import FakeFlipper, until, until_pushed
from test_daemon import StubDev, connect, serve, sock_path  # noqa: F401 - sock_path is a fixture

from bridge import cli, client, daemon, launch, mcp_server
from bridge.device import BridgeDevice, encode_message


class FakeProc:
    def __init__(self, pid: int) -> None:
        self.pid = pid
        self.code: int | None = None

    def poll(self) -> int | None:
        return self.code


class FakeSpawner:
    def __init__(self) -> None:
        self.calls: list[tuple[list[str], str, dict[str, str], Path]] = []
        self.procs: list[FakeProc] = []
        self.fail: OSError | None = None

    def __call__(self, argv, cwd, env, log_path) -> FakeProc:
        if self.fail:
            raise self.fail
        self.calls.append((list(argv), cwd, dict(env), Path(log_path)))
        self.procs.append(FakeProc(4000 + len(self.procs)))
        return self.procs[-1]


class Clock:
    def __init__(self, text: str = "2025-01-06 08:55") -> None:  # a Monday
        self.set(text)

    def set(self, text: str) -> datetime:
        self.t = datetime.strptime(text, "%Y-%m-%d %H:%M")
        return self.t

    def __call__(self) -> datetime:
        return self.t


@pytest.fixture
def home(tmp_path: Path) -> Path:
    """A config folder with a project folder and a fake `claude` program next to it."""
    (tmp_path / "proj").mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("claude", "my-agent"):
        (bin_dir / name).write_text("#!/bin/sh\n")
        (bin_dir / name).chmod(0o755)
    return tmp_path


def template(home: Path, **kw) -> dict:
    return {"name": "Review", "cwd": str(home / "proj"), "prompt": "Review {project} on {date}", **kw}


def write(home: Path, *templates: dict, **top) -> None:
    data = {"path": [str(home / "bin")], "templates": list(templates), **top}
    (home / launch.FILE_NAME).write_text(json.dumps(data))


@pytest.fixture
def spawner() -> FakeSpawner:
    return FakeSpawner()


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def launcher(home: Path, spawner: FakeSpawner, clock: Clock) -> launch.Launcher:
    return launch.Launcher(home, spawner=spawner, now=clock)


# ---- launch.json: load and validation -----------------------------------------------------------


def test_missing_file_is_an_empty_list(home):
    loaded = launch.load(home / launch.FILE_NAME)
    assert loaded.templates == [] and loaded.problems == [] and loaded.enabled is True


def test_load_reads_a_full_template(home):
    write(
        home,
        template(
            home, agent="codex", mode="terminal", schedule="0 9 * * 1-5", args=["--model", "x"], max_running=2
        ),
    )
    (t,) = launch.load(home / launch.FILE_NAME).templates
    assert (t.name, t.agent, t.mode, t.args, t.max_running, t.enabled) == (
        "Review",
        "codex",
        "terminal",
        ("--model", "x"),
        2,
        True,
    )
    assert t.schedule is not None and t.schedule.text == "0 9 * * 1-5"
    assert t.public()["schedule"] == "0 9 * * 1-5"


@pytest.mark.parametrize(
    ("change", "says"),
    [
        ({"name": ""}, "name is missing"),
        ({"name": "x" * 25}, "longer than 24"),
        ({"name": "a|b"}, "printable ASCII"),
        ({"name": "café"}, "printable ASCII"),
        ({"name": 7}, "name is missing"),
        ({"description": "x" * 41}, "description is longer than 40"),
        ({"description": "a|b"}, "description must be printable ASCII"),
        ({"description": "two\nlines"}, "description must be printable ASCII"),
        ({"description": "café"}, "description must be printable ASCII"),
        ({"description": 7}, "description must be text"),
        ({"cwd": ""}, "cwd"),
        ({"prompt": " "}, "prompt is missing"),
        ({"prompt": "--dangerous do it"}, "must not start with '-'"),
        ({"prompt": "x" * 8001}, "longer than"),
        ({"agent": "hal"}, "unknown agent 'hal'"),
        ({"mode": "tmux"}, "mode must be"),
        ({"schedule": "61 * * * *"}, "schedule: minute: 61 is outside 0-59"),
        ({"schedule": "0 0 30 2 *"}, "never matches"),
        ({"schedule": 5}, "schedule must be text"),
        ({"enabled": "yes"}, "enabled must be"),
        ({"args": "--flag"}, "args must be a list"),
        ({"args": ["ok", 3]}, "args must be a list"),
        ({"command": [""]}, "command must be a list"),
        ({"max_running": 0}, "max_running"),
        ({"max_running": True}, "max_running"),
    ],
)
def test_a_bad_template_is_skipped_with_a_reason_and_the_rest_load(home, caplog, change, says):
    write(home, template(home, **change), template(home, name="Good"))
    with caplog.at_level(logging.WARNING, logger="bridge.launch"):
        loaded = launch.load(home / launch.FILE_NAME)
    assert [t.name for t in loaded.templates] == ["Good"]
    assert len(loaded.problems) == 1 and says in loaded.problems[0]
    assert says in caplog.text


def test_description_is_optional_and_round_trips(home):
    write(home, template(home), template(home, name="Told", description="  Risks in the last commits "))
    plain, told = launch.load(home / launch.FILE_NAME).templates
    assert plain.description == "" and "description" not in plain.public()
    assert told.description == "Risks in the last commits"
    assert told.public()["description"] == "Risks in the last commits"
    assert launch.parse_template(told.public()) == told
    assert launch.parse_template(template(home, description="x" * launch.DESC_MAX)).description == "x" * 40
    assert launch.parse_template(template(home, description=None)).description == ""


def test_duplicate_names_keep_the_first(home):
    write(home, template(home, prompt="first"), template(home, prompt="second"))
    loaded = launch.load(home / launch.FILE_NAME)
    assert [t.prompt for t in loaded.templates] == ["first"]
    assert "comes earlier" in loaded.problems[0]


def test_an_unknown_agent_is_fine_with_a_command(home):
    write(home, template(home, agent="hal", command=["my-agent", "--say", "{prompt}"]))
    (t,) = launch.load(home / launch.FILE_NAME).templates
    assert t.command == ("my-agent", "--say", "{prompt}")


@pytest.mark.parametrize(
    "text", ["not json {", "[]", '"text"', '{"templates": 5}', '{"templates": [3, null]}']
)
def test_a_broken_file_never_raises(home, text):
    (home / launch.FILE_NAME).write_text(text)
    loaded = launch.load(home / launch.FILE_NAME)
    assert loaded.templates == [] and loaded.problems


def test_top_level_settings_are_checked(home):
    write(home, template(home), enabled=False, max_running=99, keep_runs=3)
    loaded = launch.load(home / launch.FILE_NAME)
    assert loaded.enabled is False and loaded.keep_runs == 3
    assert loaded.max_running == launch.SETTINGS["max_running"].default
    assert any("max_running=99 ignored" in p for p in loaded.problems)
    assert len(loaded.templates) == 1


# ---- the command --------------------------------------------------------------------------------


def test_prompt_placeholders():
    now = datetime(2025, 1, 31, 9, 5)
    out = launch.expand_prompt("{project} {cwd} {date} {time} {other} {}", "/w/my-app/", now)
    assert out == "my-app /w/my-app/ 2025-01-31 09:05 {other} {}"


def test_build_argv_for_each_mode(home):
    path = str(home / "bin")
    now = datetime(2025, 1, 31, 9, 5)
    t = launch.parse_template(template(home, args=["--model", "small"]))
    argv = launch.build_argv(t, "/w/my-app", now, path)
    assert argv == [str(home / "bin" / "claude"), "--model", "small", "-p", "Review my-app on 2025-01-31"]
    t = launch.parse_template(template(home, mode="terminal", prompt="two\nlines"))
    assert launch.build_argv(t, "/w/my-app", now, path) == [str(home / "bin" / "claude"), "two lines"]


def test_no_default_command_skips_permission_prompts():
    for modes in launch.AGENT_COMMANDS.values():
        assert set(modes) == set(launch.MODES)
        for argv in modes.values():
            assert "{prompt}" in argv
            assert not any("skip" in a or "yolo" in a or "bypass" in a or "force" in a for a in argv)


def test_command_override_and_missing_program(home):
    path = str(home / "bin")
    now = datetime(2025, 1, 31, 9, 5)
    t = launch.parse_template(
        template(home, command=["my-agent", "--ask", "{prompt}", "--json"], prompt="hi")
    )
    assert launch.build_argv(t, "/w/a", now, path) == [
        str(home / "bin" / "my-agent"),
        "--ask",
        "hi",
        "--json",
    ]
    t = launch.parse_template(template(home, command=["my-agent"], prompt="hi"))
    assert launch.build_argv(t, "/w/a", now, path)[1:] == ["hi"]  # no placeholder: the prompt goes last
    t = launch.parse_template(template(home, command=["no-such-agent-program"]))
    with pytest.raises(launch.LaunchError, match="no-such-agent-program not found"):
        launch.build_argv(t, "/w/a", now, path)


def test_terminal_argv_quotes_the_shell_line_and_keeps_it_out_of_the_script():
    argv = launch.terminal_argv("/w/it's here", ["/bin/claude", 'say "hi"; rm -rf $HOME `x`'])
    assert argv[0] == launch.OSASCRIPT
    script = argv[1:-1]
    assert script[0::2] == ["-e"] * (len(script) // 2)
    assert "do script (item 1 of argv)" in script and not any("rm -rf" in s for s in script)
    assert argv[-1] == "cd '/w/it'\"'\"'s here' && /bin/claude 'say \"hi\"; rm -rf $HOME `x`'"


def test_search_path_adds_the_usual_folders_once():
    path = launch.search_path(("~/tools", "/opt/x"), env={"PATH": "/usr/bin:/opt/homebrew/bin"}).split(
        os.pathsep
    )
    assert path[:2] == ["/usr/bin", "/opt/homebrew/bin"]
    assert os.path.expanduser("~/tools") in path and "/opt/x" in path and "/usr/local/bin" in path
    assert len(path) == len(set(path))


def test_child_env_drops_the_parent_session_markers(monkeypatch):
    monkeypatch.setenv("CLAUDECODE", "1")
    monkeypatch.setenv("KEEP_ME", "yes")
    env = launch.child_env("/bin")
    assert "CLAUDECODE" not in env and env["KEEP_ME"] == "yes" and env["PATH"] == "/bin"


# ---- the launcher ---------------------------------------------------------------------------


def test_run_starts_the_agent_in_the_folder_with_a_log(home, launcher, spawner):
    write(home, template(home))
    r = launcher.run("Review", "cli")
    assert r == {"name": "Review", "ok": True, "note": "Started", "pid": 4000, "log": r["log"]}
    (argv, cwd, env, log_path), *_ = spawner.calls
    assert os.path.basename(argv[0]) == "claude" and argv[1:] == ["-p", "Review proj on 2025-01-06"]
    assert cwd == str(home / "proj")
    assert str(home / "bin") in env["PATH"].split(os.pathsep)
    assert log_path.parent == home / "runs" and log_path.name == "20250106-085500-review.log"
    assert "template='Review' source=cli mode=headless" in log_path.read_text()
    assert (log_path.stat().st_mode & 0o777) == 0o600
    (run,) = launcher.list_runs()
    assert run["alive"] is True and run["pid"] == 4000 and run["exit_code"] is None and run["source"] == "cli"


def test_run_refusals(home, launcher, spawner, caplog):
    write(
        home,
        template(home),
        template(home, name="Off", enabled=False),
        template(home, name="Gone", cwd=str(home / "nope")),
        template(home, name="NoBin", command=["no-such-agent-program"]),
    )
    assert launcher.run("Nope")["note"] == "Unknown template"
    assert launcher.run("Off") == {"name": "Off", "ok": False, "note": "Disabled"}
    assert launcher.run("Gone")["note"] == "Folder missing"
    assert launcher.run("NoBin")["note"] == "no-such-agent-program not found"
    assert spawner.calls == [] and launcher.list_runs() == []
    spawner.fail = PermissionError(13, "Permission denied")
    with caplog.at_level(logging.WARNING, logger="bridge.launch"):
        r = launcher.run("Review")
    assert r == {"name": "Review", "ok": False, "note": "Start failed: Permission denied"}
    assert "not started: Start failed" in caplog.text
    assert list((home / "runs").glob("*.log")) == []  # no log left for a run that never started


def test_max_running_per_template_and_reaping(home, launcher, spawner):
    write(home, template(home), template(home, name="Twice", max_running=2))
    assert launcher.run("Review")["ok"] is True
    assert launcher.run("Review") == {"name": "Review", "ok": False, "note": "Already running"}
    assert launcher.run("Twice")["ok"] and launcher.run("Twice")["ok"]
    assert launcher.run("Twice")["note"] == "Already running"
    spawner.procs[0].code = 3  # the first Review run ends
    assert launcher.alive("Review") == 1  # not reaped yet
    r = launcher.run("Review")
    assert r["ok"] is True and r["pid"] == 4003
    first = launcher.list_runs()[-1]
    assert first["alive"] is False and first["exit_code"] == 3 and first["ended"] is not None


def test_global_cap(home, launcher):
    write(home, *(template(home, name=f"T{i}") for i in range(3)), max_running=2)
    assert launcher.run("T0")["ok"] and launcher.run("T1")["ok"]
    assert launcher.run("T2") == {"name": "T2", "ok": False, "note": "Too many runs"}


def test_master_switch_stops_every_start(home, launcher, spawner):
    write(home, template(home, schedule="* * * * *"), enabled=False)
    assert launcher.run("Review") == {"name": "Review", "ok": False, "note": "Launching is off"}
    assert launcher.tick() == [] and spawner.calls == []
    assert launcher.list()["templates"][0]["next_run"] is None


def test_terminal_mode_goes_through_osascript(home, launcher, spawner, monkeypatch):
    write(home, template(home, mode="terminal"))
    monkeypatch.setattr(launch.sys, "platform", "linux")
    assert launcher.run("Review")["note"] == "Terminal mode needs macOS"
    monkeypatch.setattr(launch.sys, "platform", "darwin")
    r = launcher.run("Review")
    assert r["ok"] is True and r["note"] == "Opened in Terminal"
    argv = spawner.calls[0][0]
    assert argv[0] == launch.OSASCRIPT and argv[-1].startswith(f"cd {home / 'proj'} && ")
    assert argv[-1].endswith("'Review proj on 2025-01-06'")


def test_changes_to_the_file_are_picked_up_without_restart(home, launcher):
    assert launcher.list() == {"enabled": True, "templates": [], "problems": []}
    write(home, template(home))
    assert [t["name"] for t in launcher.list()["templates"]] == ["Review"]
    write(home, template(home), template(home, name="Second one"))
    assert [t["name"] for t in launcher.list()["templates"]] == ["Review", "Second one"]
    (home / launch.FILE_NAME).unlink()
    assert launcher.list()["templates"] == []


def test_old_logs_and_finished_runs_are_pruned(home, launcher, spawner, clock):
    write(home, template(home, max_running=8), keep_runs=2, max_running=16)
    for minute in range(5):
        clock.set(f"2025-01-06 09:0{minute}")
        assert launcher.run("Review")["ok"]
        if minute < 4:
            spawner.procs[-1].code = 0
    logs = sorted(p.name for p in (home / "runs").glob("*.log"))
    # two finished logs kept, plus the log of the run still alive
    assert logs == ["20250106-090200-review.log", "20250106-090300-review.log", "20250106-090400-review.log"]
    assert len(launcher.list_runs()) == 3


def test_two_runs_in_one_second_get_their_own_log(home, launcher):
    write(home, template(home, max_running=2))
    a, b = launcher.run("Review"), launcher.run("Review")
    assert a["log"] != b["log"] and b["log"].endswith("-review-2.log")


def test_list_shows_next_run_and_running(home, launcher):
    write(
        home,
        template(home, schedule="0 9 * * 1-5"),
        template(home, name="Nightly", schedule="30 2 * * *", enabled=False),
        template(home, name="By hand", description="Start it when you like"),
    )
    launcher.run("Review")
    rows = launcher.list()["templates"]
    assert [r["description"] for r in rows] == ["", "", "Start it when you like"]
    assert [(r["name"], r["next_run"], r["next"], r["running"]) for r in rows] == [
        ("Review", "2025-01-06 09:00", "in 5m", 1),
        ("Nightly", None, "-", 0),
        ("By hand", None, "-", 0),
    ]
    assert "prompt" not in rows[0]


# ---- the schedule ---------------------------------------------------------------------------


def test_tick_fires_a_matching_minute_once(home, launcher, spawner, clock):
    write(home, template(home, schedule="0 9 * * 1-5", max_running=8), template(home, name="By hand"))
    assert launcher.tick(clock.set("2025-01-06 08:59")) == []
    (r,) = launcher.tick(clock.set("2025-01-06 09:00"))
    assert r["ok"] is True and r["name"] == "Review"
    assert launcher.tick(clock.set("2025-01-06 09:00")) == []  # the same minute again
    assert launcher.tick(clock.set("2025-01-06 09:01")) == []
    assert len(spawner.calls) == 1 and launcher.list_runs()[0]["source"] == "schedule"


def test_tick_honours_max_running(home, launcher, spawner, clock, caplog):
    write(home, template(home, schedule="* * * * *"))
    assert launcher.tick(clock.set("2025-01-06 09:00"))[0]["ok"] is True
    with caplog.at_level(logging.WARNING, logger="bridge.launch"):
        (r,) = launcher.tick(clock.set("2025-01-06 09:01"))
    assert r == {"name": "Review", "ok": False, "note": "Already running"}
    assert "asked by schedule not started: Already running" in caplog.text
    spawner.procs[0].code = 0
    assert launcher.tick(clock.set("2025-01-06 09:02"))[0]["ok"] is True


def test_missed_minutes_are_logged_once_and_not_caught_up(home, launcher, spawner, clock, caplog):
    write(home, template(home, schedule="0 * * * *", max_running=8))
    launcher.tick(clock.set("2025-01-06 08:30"))
    with caplog.at_level(logging.INFO, logger="bridge.launch"):
        results = launcher.tick(clock.set("2025-01-06 12:30"))  # asleep over 09:00 .. 12:00
    assert results == [] and spawner.calls == []
    lines = [r.message for r in caplog.records if "missed" in r.message]
    assert lines == [
        "schedule: 4 run(s) missed between 2025-01-06 08:30 and 2025-01-06 12:30 (asleep?); not catching up"
    ]
    assert len(launcher.tick(clock.set("2025-01-06 13:00"))) == 1  # the next one runs as usual


def test_waking_on_a_scheduled_minute_runs_it_once(home, launcher, spawner, clock):
    write(home, template(home, schedule="0 * * * *", max_running=8))
    launcher.tick(clock.set("2025-01-06 08:30"))
    assert len(launcher.tick(clock.set("2025-01-06 11:00"))) == 1
    assert len(spawner.calls) == 1


def test_a_clock_stepped_back_does_not_fire_a_minute_twice(home, launcher, spawner, clock):
    write(home, template(home, schedule="30 1 * * *", max_running=8))
    assert len(launcher.tick(clock.set("2025-01-06 01:30"))) == 1
    launcher.tick(clock.set("2025-01-06 01:59"))
    assert launcher.tick(clock.set("2025-01-06 01:00")) == []  # the hour repeats (end of DST)
    assert launcher.tick(clock.set("2025-01-06 01:30")) == []
    # a clock set far back is a new start, not a repeat
    assert len(launcher.tick(clock.set("2025-01-03 01:30"))) == 1


async def test_schedule_loop_ticks_at_the_minute_and_survives_errors(
    home, launcher, clock, monkeypatch, caplog
):
    clock.t = datetime(2025, 1, 6, 8, 59, 40)
    stop = asyncio.Event()
    slept: list[float] = []
    ticks: list[int] = []

    async def fake_sleep(delay: float) -> None:
        slept.append(delay)
        if len(slept) == 3:
            stop.set()

    def tick() -> list:
        ticks.append(1)
        if len(ticks) == 1:
            raise RuntimeError("boom")
        return []

    monkeypatch.setattr(launch.asyncio, "sleep", fake_sleep)
    monkeypatch.setattr(launcher, "tick", tick)
    with caplog.at_level(logging.WARNING, logger="bridge.launch"):
        await launcher.schedule_loop(stop)
    assert slept[0] == pytest.approx(20.05) and len(ticks) == 3
    assert "schedule tick failed" in caplog.text


# ---- the wire: the device's Launch screen ---------------------------------------------------


def test_wire_list_shape(home, launcher):
    write(
        home,
        template(home, schedule="0 9 * * 1-5"),
        template(home, name="By hand", description="Tidy the open branches"),
        template(home, name="Last"),
    )
    launcher.run("By hand")
    msg = launcher.wire_list()
    assert msg == {
        "op": "launchlist",
        "items": ["Review", "By hand", "Last"],
        "next": ["in 5m", "-", "-"],
        "run": ["0", "1", "0"],
        "desc": ["", "Tidy the open branches", ""],
    }
    assert encode_message(msg) == (
        b"op=launchlist\nitems=Review|By hand|Last\nnext=in 5m|-|-\nrun=0|1|0\n"
        b"desc=|Tidy the open branches|\n"
    )


def test_wire_list_is_capped_at_eight_and_empty_lists_are_still_sent(home, launcher):
    assert encode_message(launcher.wire_list()) == b"op=launchlist\nitems=\nnext=\nrun=\ndesc=\n"
    write(home, *(template(home, name=f"Template number {i:02d}", schedule="0 9 1 6 *") for i in range(11)))
    msg = launcher.wire_list()
    assert len(msg["items"]) == len(msg["next"]) == len(msg["run"]) == launch.DEVICE_MAX
    assert msg["desc"] == [""] * launch.DEVICE_MAX
    assert all(len(n) <= launch.NAME_MAX and "|" not in n for n in msg["items"])
    assert all(len(n) <= launch.NEXT_MAX for n in msg["next"])


def test_wire_list_at_every_limit_fits_one_message(home, launcher, clock):
    clock.set("2025-01-06 10:00")  # a Monday after 09:00: "next" is the longest text, "Tue 09:00"
    names = [f"{i} ".ljust(launch.NAME_MAX, "n") for i in range(launch.DEVICE_MAX + 1)]
    write(
        home,
        *(template(home, name=n, description="d" * launch.DESC_MAX, schedule="0 9 * * *") for n in names),
        max_running=16,
    )
    for n in names[: launch.DEVICE_MAX]:
        assert launcher.run(n)["ok"]
    msg = launcher.wire_list()
    assert msg["items"] == names[: launch.DEVICE_MAX] and msg["run"] == ["1"] * launch.DEVICE_MAX
    assert all(len(d) == launch.DESC_MAX for d in msg["desc"])
    # the same message with every next text at its limit, whatever the clock made of it
    msg["next"] = [n.ljust(launch.NEXT_MAX, "x") for n in msg["next"]]
    assert len(encode_message(msg)) == 666 <= launch.LIST_BYTES_MAX


def test_wire_launch_answers(home, launcher, spawner):
    write(home, template(home), template(home, name="Gone", cwd=str(home / "nope")))
    assert launcher.wire_launch("Review") == {
        "op": "launched",
        "name": "Review",
        "ok": "1",
        "note": "Started",
    }
    assert launcher.wire_launch("Review")["note"] == "Already running"
    assert launcher.wire_launch("Gone") == {
        "op": "launched",
        "name": "Gone",
        "ok": "0",
        "note": "Folder missing",
    }
    r = launcher.wire_launch("no|such\x07 template with a very long name")
    assert r["ok"] == "0" and r["note"] == "Unknown template" and len(r["name"]) <= launch.NAME_MAX
    assert "|" not in r["name"]
    assert launcher.list_runs()[0]["source"] == "device"
    assert len(spawner.calls) == 1


def test_notes_fit_the_device():
    assert launch.note_text("Start failed: " + "x" * 80) == ("Start failed: " + "x" * 80)[:40]
    assert launch.note_text("café\nline") == "caf  line"


async def test_device_requests_reach_the_launcher_and_answers_go_back(
    dev: BridgeDevice, fake_fz: FakeFlipper, home, launcher, spawner
):
    write(home, template(home, schedule="0 9 * * 1-5"))
    tasks: set[asyncio.Task] = set()

    def on_launch(op: str, name: str) -> None:
        tasks.add(asyncio.ensure_future(launcher.answer(dev.push, op, name)))

    dev.on_launch = on_launch
    await dev.notify("Hi", "", "running", "claude", "api", sid="claude:1a2b3c4d")
    before = dict(dev.sessions)

    fake_fz.emit_reply(op="launches")
    msg = await until_pushed(fake_fz, lambda m: m.get("op") == "launchlist")
    assert msg == {"op": "launchlist", "items": "Review", "next": "in 5m", "run": "0", "desc": ""}

    fake_fz.emit_reply(op="launch", name="Review")
    msg = await until_pushed(fake_fz, lambda m: m.get("op") == "launched")
    assert msg == {"op": "launched", "name": "Review", "ok": "1", "note": "Started"}
    assert len(spawner.calls) == 1

    fake_fz.emit_reply(op="launch", name="Nope")
    msg = await until_pushed(fake_fz, lambda m: m.get("op") == "launched" and m.get("ok") == "0")
    assert msg == {"op": "launched", "name": "Nope", "ok": "0", "note": "Unknown template"}

    fake_fz.emit_reply(op="launch")  # no name at all
    await until(lambda: sum(1 for m in fake_fz.pushed if m.get("ok") == "0") == 2)
    assert dev.sessions == before and dev._asks == {}  # no session touched, no question answered
    await asyncio.gather(*tasks)


async def test_device_requests_without_a_daemon_callback_are_harmless(
    dev: BridgeDevice, fake_fz: FakeFlipper
):
    await dev.notify("Hi", "", "running", "claude", "api")
    n = len(fake_fz.pushed)
    fake_fz.emit_reply(op="launches")
    fake_fz.emit_reply(op="launch", name="Review")
    assert len(fake_fz.pushed) == n


# ---- daemon ops ---------------------------------------------------------------------------


@pytest.fixture
def d(monkeypatch, launcher) -> daemon.Daemon:
    monkeypatch.setattr(daemon.config.rpc, "load_config", lambda: {})
    dm = daemon.Daemon()
    dm.dev = StubDev()  # type: ignore[assignment]
    dm.launcher = launcher
    return dm


async def test_daemon_ops(d, home, spawner):
    write(home, template(home, schedule="@weekdays"))
    r = await d.dispatch({"op": "launch_list"})
    assert r["enabled"] is True and r["problems"] == []
    assert r["templates"] == [
        {
            "name": "Review",
            "description": "",
            "cwd": str(home / "proj"),
            "agent": "claude",
            "mode": "headless",
            "schedule": "@weekdays",
            "enabled": True,
            "next_run": "2025-01-06 09:00",
            "next": "in 5m",
            "running": 0,
        }
    ]
    r = await d.dispatch({"op": "launch_run", "name": "Review"})
    assert r["ok"] is True and r["note"] == "Started" and r["pid"] == 4000
    assert (await d.dispatch({"op": "launch_run", "name": "Review"}))["note"] == "Already running"
    assert (await d.dispatch({"op": "launch_run"}))["note"] == "Unknown template"
    (run,) = await d.dispatch({"op": "launch_runs"})
    assert run["template"] == "Review" and run["alive"] is True and run["source"] == "cli"
    json.dumps(await d.dispatch({"op": "launch_list"}))  # every answer is JSON


async def test_daemon_wires_the_device_callback_to_the_launcher(monkeypatch, home, launcher):
    monkeypatch.setattr(daemon.config.rpc, "load_config", lambda: {})
    dm = daemon.Daemon()
    dm.launcher = launcher
    pushed: list[dict] = []

    async def push(fields):
        pushed.append(fields)

    dm.dev.push = push  # type: ignore[method-assign]
    write(home, template(home))
    dm.dev.on_launch("launches", "")
    dm.dev.on_launch("launch", "Review")
    await until(lambda: len(pushed) == 2)
    assert pushed[0]["op"] == "launchlist" and pushed[0]["items"] == ["Review"]
    assert pushed[1] == {"op": "launched", "name": "Review", "ok": "1", "note": "Started"}


async def test_launch_ops_over_the_socket(d, home, sock_path):  # noqa: F811
    write(home, template(home))
    async with serve(d, sock_path), connect(sock_path) as (reader, writer):
        writer.write(b'{"op": "launch_run", "name": "Review", "source": "cli"}\n')
        await writer.drain()
        resp = json.loads(await reader.readline())
        assert resp["ok"] is True and resp["result"]["note"] == "Started"
        writer.write(b'{"op": "launch_runs"}\n')
        await writer.drain()
        resp = json.loads(await reader.readline())
        assert resp["result"][0]["template"] == "Review"


# ---- MCP tools ----------------------------------------------------------------------------


async def test_mcp_launch_tools(home, launcher, spawner):
    write(home, template(home))
    server = mcp_server.build_server(object(), launch.LocalLaunch(launcher))  # type: ignore[arg-type]
    tools = {t.name: t for t in await server.list_tools()}
    assert {"flipper_launch_list", "flipper_launch_run"} <= set(tools)
    assert tools["flipper_launch_run"].input_schema["required"] == ["name"]
    assert all(tools[n].description.strip() for n in ("flipper_launch_list", "flipper_launch_run"))
    r = await server.call_tool("flipper_launch_list", {})
    assert json.loads(r.content[0].text)["templates"][0]["name"] == "Review"
    r = await server.call_tool("flipper_launch_run", {"name": "Review"})
    assert json.loads(r.content[0].text)["ok"] is True
    assert launcher.list_runs()[0]["source"] == "mcp"
    r = await server.call_tool("flipper_launch_run", {"name": "Nope"})
    assert json.loads(r.content[0].text) == {"name": "Nope", "ok": False, "note": "Unknown template"}


async def test_mcp_without_a_launcher_has_no_launch_tools():
    server = mcp_server.build_server(object())  # type: ignore[arg-type]
    assert not any(t.name.startswith("flipper_launch") for t in await server.list_tools())


async def test_stdio_proxy_forwards_to_the_daemon(monkeypatch):
    calls: list[tuple] = []

    async def request(op, wait=150.0, **params):
        calls.append((op, params))
        return {"ok": True}

    monkeypatch.setattr(client, "request", request)
    proxy = launch.DaemonLaunch()
    await proxy.launch_list()
    await proxy.launch_run("Review")
    assert calls == [("launch_list", {}), ("launch_run", {"name": "Review", "source": "mcp"})]


# ---- flipper-bridge launch ----------------------------------------------------------------


@pytest.fixture
def fz(monkeypatch, home, capsys):
    """Run `flipper-bridge launch ...` against a temporary config folder; daemon calls are recorded."""
    monkeypatch.setattr(daemon, "HOME", home)
    state = {
        "running": True,
        "calls": [],
        "result": {"name": "Review", "ok": True, "note": "Started", "pid": 7},
    }
    monkeypatch.setattr(client, "daemon_running", lambda: state["running"])

    def call(op, wait=150.0, **params):
        state["calls"].append((op, params))
        return state["result"]

    monkeypatch.setattr(client, "call", call)

    def run(*argv: str) -> tuple[int, str, str]:
        monkeypatch.setattr(sys, "argv", ["flipper-bridge", "launch", *argv])
        code = 0
        try:
            cli.main()
        except SystemExit as e:
            code = int(e.code or 0)
        out = capsys.readouterr()
        return code, out.out, out.err

    run.state = state  # type: ignore[attr-defined]
    return run


def test_cli_add_writes_the_file(fz, home):
    code, out, _ = fz("add", "Morning review", "--cwd", str(home / "proj"), "--prompt", "Review {date}")
    assert code == 0 and json.loads(out)["added"] == "Morning review"
    data = json.loads((home / launch.FILE_NAME).read_text())
    assert data == {
        "templates": [
            {
                "name": "Morning review",
                "cwd": str(home / "proj"),
                "prompt": "Review {date}",
                "agent": "claude",
                "mode": "headless",
                "enabled": True,
            }
        ]
    }
    assert ((home / launch.FILE_NAME).stat().st_mode & 0o777) == 0o600


def test_cli_add_with_every_option_and_replace(fz, home):
    base = ("add", "Nightly", "--cwd", str(home / "proj"), "--prompt", "Check")
    assert fz(*base, "--agent", "codex", "--mode", "terminal", "--schedule", "30 2 * * *")[0] == 0
    code, _, err = fz(*base)
    assert code == 1 and "exists; use --replace" in err
    code, _, _ = fz(
        *base,
        "--replace",
        "--schedule",
        "@daily",
        "--arg=--model",
        "--arg",
        "small",
        "--max-running",
        "2",
        "--description",
        "Check the nightly build",
    )
    assert code == 0
    (t,) = json.loads((home / launch.FILE_NAME).read_text())["templates"]
    assert (t["schedule"], t["args"], t["max_running"], t["agent"], t["description"]) == (
        "@daily",
        ["--model", "small"],
        2,
        "claude",
        "Check the nightly build",
    )


@pytest.mark.parametrize(
    ("extra", "says"),
    [
        (("--schedule", "61 9 * * *"), "schedule: minute: 61 is outside 0-59"),
        (("--schedule", "every morning"), "expected 5: minute hour day-of-month month day-of-week"),
        (("--schedule", "@sometimes"), "unknown alias"),
        (("--agent", "hal"), "unknown agent"),
        (("--max-running", "50"), "max_running"),
        (("--description", "x" * 41), "description is longer than 40"),
        (("--description", "a|b"), "description must be printable ASCII"),
    ],
)
def test_cli_add_rejects_bad_input_and_leaves_the_file_alone(fz, home, extra, says):
    code, _, err = fz("add", "Bad", "--cwd", str(home / "proj"), "--prompt", "x", *extra)
    assert code == 1 and says in err and err.startswith("flipper-bridge: ")
    assert not (home / launch.FILE_NAME).exists()


def test_cli_add_rejects_a_bad_name_and_a_missing_folder(fz, home):
    code, _, err = fz("add", "x" * 25, "--cwd", str(home / "proj"), "--prompt", "x")
    assert code == 1 and "longer than 24" in err
    code, _, err = fz("add", "Ok", "--cwd", str(home / "nope"), "--prompt", "x")
    assert code == 1 and "does not exist" in err


def test_cli_edits_keep_what_they_do_not_know(fz, home):
    write(home, template(home), template(home, name="Other"), note_to_self="keep me")
    assert fz("disable", "Review")[0] == 0
    assert fz("remove", "Other")[0] == 0
    assert fz("off")[0] == 0
    data = json.loads((home / launch.FILE_NAME).read_text())
    assert data["note_to_self"] == "keep me" and data["enabled"] is False and data["path"]
    assert [(t["name"], t["enabled"]) for t in data["templates"]] == [("Review", False)]
    assert fz("enable", "Review")[0] == 0 and fz("on")[0] == 0
    data = json.loads((home / launch.FILE_NAME).read_text())
    assert data["enabled"] is True and data["templates"][0]["enabled"] is True
    code, _, err = fz("remove", "Nope")
    assert code == 1 and "no template named 'Nope'" in err


def test_cli_will_not_overwrite_a_file_it_cannot_read(fz, home):
    (home / launch.FILE_NAME).write_text("{ not json")
    code, _, err = fz("add", "New", "--cwd", str(home / "proj"), "--prompt", "x")
    assert code == 1 and "not valid JSON" in err
    assert (home / launch.FILE_NAME).read_text() == "{ not json"


def test_cli_list_and_show(fz, home):
    code, out, _ = fz("list")
    assert code == 0 and "no templates" in out
    write(
        home,
        template(home, schedule="0 9 * * 1-5"),
        template(home, name="Off", enabled=False, description="Not now"),
        {"name": "Broken"},
    )
    code, out, _ = fz("list")
    assert code == 0
    lines = out.splitlines()
    assert lines[0].startswith("Review") and "0 9 * * 1-5  next 20" in lines[0]
    assert lines[1].strip() == str(home / "proj")
    assert lines[2].startswith("Off") and lines[2].rstrip().endswith("disabled")
    assert lines[4].strip() == "Not now"
    assert "problem: template 'Broken' skipped" in lines[-1]
    code, out, _ = fz("show", "Review")
    assert code == 0 and json.loads(out)["prompt"] == "Review {project} on {date}"
    assert json.loads(fz("show", "Off")[1])["description"] == "Not now"
    code, _, err = fz("show", "Nope")
    assert code == 1 and "no template named 'Nope' (templates: Review, Off)" in err


def test_cli_run_goes_through_the_daemon(fz, home):
    write(home, template(home))
    code, out, _ = fz("run", "Review")
    assert code == 0 and json.loads(out)["note"] == "Started"
    assert fz.state["calls"] == [("launch_run", {"name": "Review", "source": "cli"})]
    fz.state["result"] = {"name": "Review", "ok": False, "note": "Already running"}
    code, out, _ = fz("run", "Review")
    assert code == 1 and json.loads(out)["note"] == "Already running"
    code, _, err = fz("run", "Nope")
    assert code == 1 and "no template named 'Nope'" in err
    assert len(fz.state["calls"]) == 2


def test_cli_run_and_runs_say_when_the_daemon_is_not_running(fz, home):
    write(home, template(home))
    fz.state["running"] = False
    for argv in (("run", "Review"), ("runs",)):
        code, _, err = fz(*argv)
        assert code == 1 and "the daemon is not running" in err and "flipper-bridge daemon start" in err
    assert fz.state["calls"] == []  # and nothing started one


def test_cli_runs_prints_one_line_per_run(fz):
    fz.state["result"] = []
    assert "no runs" in fz("runs")[1]
    fz.state["result"] = [
        {"template": "Review", "pid": 7, "started": 1736150000.0, "source": "schedule", "mode": "headless",
         "log": "/c/runs/a.log", "alive": False, "exit_code": 0, "ended": 1736150100.0},
        {"template": "Review", "pid": 8, "started": 1736160000.0, "source": "device", "mode": "headless",
         "log": "/c/runs/b.log", "alive": True, "exit_code": None, "ended": None},
    ]  # fmt: skip
    code, out, _ = fz("runs")
    a, b = out.splitlines()
    assert code == 0 and "exit 0" in a and "schedule" in a and a.endswith("/c/runs/a.log")
    assert "running" in b and "pid 8" in b


# ---- a finished run stays on the device as a row ----------------------------------------------


def test_reap_calls_on_end_once_and_survives_a_failing_callback(home, launcher, spawner, caplog):
    write(home, template(home))
    ended: list[launch.Run] = []
    launcher.on_end = ended.append
    launcher.run("Review")
    launcher.reap()
    assert ended == []  # still running
    spawner.procs[0].code = 3
    launcher.reap()
    launcher.reap()
    assert [(r.template, r.exit_code) for r in ended] == [("Review", 3)]

    def boom(_run):
        raise RuntimeError("no device")

    launcher.on_end = boom
    launcher.run("Review")
    spawner.procs[1].code = 0
    launcher.reap()  # must not raise
    assert "end note for 'Review' failed" in caplog.text


def test_run_output_is_the_end_of_the_log_without_the_header(home, launcher, spawner):
    write(home, template(home))
    launcher.run("Review")
    run = launcher.runs[0]
    with open(run.log, "a") as f:
        f.write("first line\n" + "x" * 700 + "\nthe answer\n")
    out = launcher.run_output(run)
    assert out.endswith("the answer") and len(out) <= 600 and "template=" not in out
    run.log = str(home / "gone.log")
    assert launcher.run_output(run) == ""


class NoteDev:
    def __init__(self) -> None:
        self.notes: list[dict] = []

    async def notify(self, title, body="", **kw):
        self.notes.append({"title": title, "body": body, **kw})
        return {}


async def test_daemon_shows_a_finished_headless_run_as_its_own_row(d, home, launcher, spawner):
    write(home, template(home), template(home, name="Window", mode="terminal"))
    d.dev = NoteDev()  # type: ignore[assignment]
    launcher.run("Review")
    run = launcher.runs[0]
    with open(run.log, "a") as f:
        f.write("all good\n")
    run.exit_code = 0
    await d._show_run_end(run)
    run.exit_code = 2
    await d._show_run_end(run)
    ok, bad = d.dev.notes
    assert ok == {
        "title": "Done",
        "body": "all good",
        "state": "done",
        "agent": "claude",
        "project": "Review",
        "sid": "launch:Review",
    }
    assert bad["title"] == "Failed (exit 2)" and bad["state"] == "failed" and bad["sid"] == "launch:Review"
    # a terminal run is the owner's own window: no row from the launcher
    await d._show_run_end(launch.Run("Window", 1, 0.0, "cli", "terminal", "", exit_code=0))
    assert len(d.dev.notes) == 2


async def test_reap_loop_collects_an_ended_run(home, launcher, spawner):
    write(home, template(home))
    ended: list[launch.Run] = []
    launcher.on_end = ended.append
    stop = asyncio.Event()
    task = asyncio.create_task(launcher.reap_loop(stop, every=0.01))
    launcher.run("Review")
    spawner.procs[0].code = 0
    await asyncio.sleep(0.05)
    stop.set()
    await asyncio.wait_for(task, 1)
    assert len(ended) == 1


# ---- release hardening ----------------------------------------------------------------------------


def test_write_raw_starts_a_fresh_owner_only_file_over_a_stale_tmp(home):
    path = home / launch.FILE_NAME
    stale = path.with_name(path.name + ".tmp")
    stale.write_text("half a file from a crash")
    stale.chmod(0o644)
    launch.write_raw(path, {"templates": []})
    assert json.loads(path.read_text()) == {"templates": []}
    assert path.stat().st_mode & 0o777 == 0o600 and not stale.exists()


def test_the_runs_folder_is_owner_only(home, launcher):
    write(home, template(home))
    assert launcher.run("Review", "cli")["ok"]
    assert (home / "runs").stat().st_mode & 0o777 == 0o700


def test_the_socket_source_is_one_short_word_in_the_run_log(home, launcher):
    write(home, template(home))
    r = launcher.dispatch("launch_run", {"name": "Review", "source": "mcp\n# template='Other' source=x"})
    assert r["ok"]
    header = Path(r["log"]).read_text().splitlines()
    assert len(header) == 1 and " source=mcptemplateOther " in header[0]
    assert launcher.list_runs()[0]["source"] == "mcptemplateOther"
    r2 = launcher.dispatch("launch_run", {"name": "Review", "source": "\n"})
    assert r2["note"] == "Already running"  # the empty source became "cli"; the run itself was refused
