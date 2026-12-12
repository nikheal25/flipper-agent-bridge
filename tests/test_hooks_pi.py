"""bridge.hooks_pi and bridge/pi/flipper-bridge.ts: the settings.json install/uninstall, and the
extension itself run under Node against a fake daemon socket. No hardware, no pi."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import threading
from pathlib import Path

import pytest

from bridge import hooks_pi as hp

# ---- settings.json ---------------------------------------------------------------------------------


def test_install_keeps_other_entries_and_replaces_an_older_path(tmp_path):
    path = tmp_path / "agent" / "settings.json"
    path.parent.mkdir()
    path.write_text(
        json.dumps(
            {"theme": "light", "extensions": ["-builtin:mcp", "/old/repo/bridge/pi/flipper-bridge.ts"]}
        )
    )
    cfg = hp.install(path)
    assert cfg["extensions"] == ["-builtin:mcp", str(hp.EXTENSION)]
    assert cfg["theme"] == "light"
    assert json.loads(path.read_text()) == cfg
    assert json.loads(path.with_suffix(".json.bak").read_text())["extensions"][1].startswith("/old/")
    assert hp.install(path)["extensions"] == ["-builtin:mcp", str(hp.EXTENSION)]  # no duplicate


def test_install_creates_the_file_and_uninstall_removes_only_ours(tmp_path):
    path = tmp_path / "agent" / "settings.json"
    assert hp.uninstall(path) == {} and not path.exists()  # nothing to remove: no file appears
    assert hp.install(path) == {"extensions": [str(hp.EXTENSION)]}
    assert hp.uninstall(path) == {}  # the empty list goes too
    path.write_text(json.dumps({"extensions": ["/mine.ts", str(hp.EXTENSION)]}))
    assert hp.uninstall(path) == {"extensions": ["/mine.ts"]}


def test_manage_reports_broken_settings_and_changes_nothing(tmp_path, capsys):
    path = tmp_path / "settings.json"
    path.write_text("{not json")
    assert hp._manage("install", path) == 1
    assert "not valid JSON" in capsys.readouterr().err and path.read_text() == "{not json"
    assert hp._manage("show") == 0
    assert json.loads(capsys.readouterr().out) == {"extensions": [str(hp.EXTENSION)]}


def test_install_registers_the_mcp_server_once(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("PI_CODING_AGENT_DIR", str(tmp_path))
    runs: list[list[str]] = []
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/pi")
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: runs.append(cmd))
    assert hp._manage("install", mcp_url="http://127.0.0.1:1/mcp") == 0
    assert runs[0][:6] == ["pi", "mcp", "add", "flipper", "--url", "http://127.0.0.1:1/mcp"]
    assert "registered with pi" in capsys.readouterr().out
    (tmp_path / "mcp.json").write_text(json.dumps({"mcpServers": {"flipper": {"url": "x"}}}))
    assert hp._manage("install", mcp_url="http://127.0.0.1:1/mcp") == 0
    assert len(runs) == 1 and "already registered" in capsys.readouterr().out
    assert hp._manage("install", mcp_url="") == 0 and len(runs) == 1  # --no-mcp


def test_the_extension_file_is_where_install_points():
    assert hp.EXTENSION.is_file() and hp._is_ours(str(hp.EXTENSION))
    assert not hp._is_ours("-builtin:mcp") and not hp._is_ours(None)


def test_install_handles_an_empty_file_and_refuses_odd_extensions(tmp_path, capsys):
    path = tmp_path / "settings.json"
    path.write_text("")
    assert hp.install(path) == {"extensions": [str(hp.EXTENSION)]}
    path.write_text(json.dumps({"extensions": "/mine.ts"}))
    for action in ("install", "uninstall"):
        assert hp._manage(action, path) == 1
        assert "is not a list" in capsys.readouterr().err
        assert json.loads(path.read_text()) == {"extensions": "/mine.ts"}


def test_install_writes_through_a_symlink_and_keeps_the_mode(tmp_path):
    real = tmp_path / "dotfiles" / "pi.json"
    real.parent.mkdir()
    real.write_text(json.dumps({"extensions": ["/mine.ts"]}))
    real.chmod(0o600)
    link = tmp_path / "agent" / "settings.json"
    link.parent.mkdir()
    link.symlink_to(real)
    hp.install(link)
    assert link.is_symlink() and real.stat().st_mode & 0o777 == 0o600
    assert json.loads(real.read_text())["extensions"] == ["/mine.ts", str(hp.EXTENSION)]
    assert sorted(p.name for p in real.parent.iterdir()) == ["pi.json"], "no temporary file left behind"


def test_a_pi_that_hangs_on_mcp_add_does_not_hang_the_install(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("PI_CODING_AGENT_DIR", str(tmp_path))
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/pi")
    seen: dict = {}

    def run(cmd, **kw):
        seen.update(kw)
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])

    monkeypatch.setattr(subprocess, "run", run)
    assert hp._manage("install", mcp_url="http://127.0.0.1:1/mcp") == 1
    assert seen["timeout"] == hp.MCP_ADD_TIMEOUT_S and seen["stdin"] == subprocess.DEVNULL
    assert "MCP server not registered" in capsys.readouterr().err


def test_main_usage(capsys):
    with pytest.raises(SystemExit) as ei:
        hp.main(["--help"])
    assert ei.value.code == 0 and "install | uninstall | show" in capsys.readouterr().out
    with pytest.raises(SystemExit) as ei:
        hp.main(["nonsense"])
    assert ei.value.code == 2 and "usage" in capsys.readouterr().err


# ---- the extension, under Node ---------------------------------------------------------------------


def _node_runs_typescript() -> bool:
    node = shutil.which("node")
    if not node:
        return False
    try:
        r = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=10)
        major, minor = (int(x) for x in r.stdout.strip().lstrip("v").split(".")[:2])
    except (OSError, ValueError, subprocess.SubprocessError):
        return False
    return (major, minor) >= (22, 18)  # runs .ts files by itself (type stripping)


def _serve(sock: socket.socket, calls: list[dict], outbox: list[str]) -> None:
    while True:
        try:
            conn, _ = sock.accept()
        except OSError:
            return
        with conn, conn.makefile("rwb") as f:
            line = f.readline()
            if not line:
                continue
            req = json.loads(line)
            result: dict = {"queued": True}
            if req["op"] == "outbox_pop":
                # the Flipper's message arrives once the first turn is over
                done = any(c.get("title") == "Done" for c in calls)
                result = {"text": outbox.pop(0) if outbox and done else None}
            else:
                calls.append(req)
            f.write((json.dumps({"ok": True, "result": result}) + "\n").encode())
            f.flush()


@pytest.mark.skipif(not _node_runs_typescript(), reason="needs Node 22.18+ (runs TypeScript files)")
def test_extension_maps_a_pi_session_to_daemon_calls(tmp_path):
    home = tmp_path / "h"  # short: a Unix socket path has about 100 characters
    home.mkdir()
    calls: list[dict] = []
    cwd = os.getcwd()
    os.chdir(home)  # bind by a relative name: pytest's tmp_path can be longer than the limit
    try:
        sock = socket.socket(socket.AF_UNIX)
        sock.bind("bridge.sock")
    finally:
        os.chdir(cwd)
    sock.listen(16)
    threading.Thread(target=_serve, args=(sock, calls, ["run the tests"]), daemon=True).start()
    try:
        r = subprocess.run(
            ["node", str(Path(__file__).parent / "pi_driver.mjs"), str(hp.EXTENSION)],
            cwd=home,
            env={**os.environ, "FZ_HOME": ".", "FZ_PI_POLL_MS": "50"},
            capture_output=True,
            text=True,
            timeout=60,
        )
    finally:
        sock.close()
    assert r.returncode == 0, r.stderr
    # the Flipper's message went to pi as a user message: it started a turn in the idle session
    assert json.loads(r.stdout.strip().splitlines()[-1]) == [{"text": "run the tests", "options": None}]

    for c in calls:
        assert c["sid"] == "pi:01234567" and c["agent"] == "pi" and c["project"] == "my-proj"
        assert c["cwd"] == "/work/space/my-proj"
    rows = [(c["op"], c.get("title"), c.get("body"), c.get("state")) for c in calls]
    assert rows == [
        ("notify", "Session open", "Waiting for a task", "idle"),
        ("notify", "New task", "fix the bug", "running"),
        ("notify", "bash", "make test", "running"),
        ("notify", "flipper_ask", "notes.md", "running"),
        ("notify", "flipper_ask", "x flipper_ask: no answer", "running"),
        ("notify", "Needs you", "Allow rm -rf?", "idle"),
        ("notify", "Working", "", "running"),
        ("notify", "Done", "Fixed\nAll green now.", "done"),
        ("notify", "Message", "run the tests", "running"),  # the daemon adds "> "
        ("notify", "Stopped", "Aborted. Waiting for you.", "done"),
        ("notify", "New task", "again", "running"),
        ("notify", "Failed", "429 rate limited", "failed"),
        ("remove", None, None, None),
    ]
    by_title = {c.get("title"): c for c in calls}
    # tool calls and row updates are quiet; what needs the owner is not
    assert all(by_title[t].get("quiet") for t in ("Session open", "New task", "bash", "Message", "Working"))
    assert not any(by_title[t].get("quiet") for t in ("Needs you", "Done", "Stopped", "Failed"))
    assert by_title["bash"]["activity"] and by_title["bash"]["ev"] == "tool"
    assert by_title["Message"]["ev"] == "task" and by_title["Session open"]["ev"] == "session"
    # stats come from pi: one earlier prompt and $0.50 in the resumed session, then this turn
    done = by_title["Done"]
    assert (done["model"], done["ctx_pct"], done["meta"]) == ("grok-latest", 6, "11k/200k")
    assert (done["cost"], done["tok"], done["turns"]) == ("$0.75", "2k", 2)
    assert by_title["Failed"]["turns"] == 4


def _bind(home: Path) -> socket.socket:
    cwd = os.getcwd()
    os.chdir(home)  # bind by a relative name: pytest's tmp_path can be longer than the limit
    try:
        sock = socket.socket(socket.AF_UNIX)
        sock.bind("bridge.sock")
    finally:
        os.chdir(cwd)
    sock.listen(64)
    return sock


def _hang(sock: socket.socket, conns: list) -> None:
    """A daemon that takes every call and never answers."""
    while True:
        try:
            conns.append(sock.accept()[0])
        except OSError:
            return


@pytest.mark.skipif(not _node_runs_typescript(), reason="needs Node 22.18+ (runs TypeScript files)")
def test_a_daemon_that_never_answers_does_not_hold_pi(tmp_path):
    home = tmp_path / "h"
    home.mkdir()
    sock = _bind(home)
    conns: list = []
    threading.Thread(target=_hang, args=(sock, conns), daemon=True).start()
    try:
        r = subprocess.run(
            ["node", str(Path(__file__).parent / "pi_driver.mjs"), str(hp.EXTENSION), "slow"],
            cwd=home,
            env={**os.environ, "FZ_HOME": ".", "FZ_PI_POLL_MS": "100000", "FZ_PI_CALL_MS": "300"},
            capture_output=True,
            text=True,
            timeout=60,
        )
    finally:
        sock.close()
        for c in conns:
            c.close()
    assert r.returncode == 0, r.stderr
    times = json.loads(r.stdout.strip().splitlines()[-1])
    # twenty tool calls queued behind a stuck daemon: each call's limit counts from when it was
    # made, so the end of the turn and the quit wait one limit at most, not twenty in a row
    assert times["settled"] < 1500 and times["shutdown"] < 1500, times
