"""`flipper-bridge uninstall`: the reverse of setup. Nothing here touches the real home folder,
a real daemon or a real Flipper."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pytest

from bridge import cli, client, daemon, hooks_cursor, hooks_pi, rpc

MCP_REMOVE = ["claude", "mcp", "remove", "--scope", "user", "flipper"]


class Flipper:
    """What rpc.Flipper.connect hands back: records what was deleted."""

    def __init__(self, log: list[str], app_open: bool = True) -> None:
        self.log, self.app_open = log, app_open

    async def __aenter__(self) -> Flipper:
        return self

    async def __aexit__(self, *exc) -> None:
        self.log.append("close")

    async def app_exit(self) -> None:
        if not self.app_open:
            raise rpc.RpcError(16, "no app")
        self.log.append("app_exit")

    async def storage_delete(self, path: str, recursive: bool = False) -> None:
        self.log.append(f"delete:{path}:{recursive}")


@pytest.fixture
def rig(monkeypatch, tmp_path):
    """A home with everything setup installs, and recorders for every outside effect."""
    home = tmp_path / "bridge-home"
    home.mkdir(exist_ok=True)
    r = SimpleNamespace(home=home, order=[], runs=[], flipper=[], connects=[], tmp=tmp_path)
    monkeypatch.setattr(daemon, "HOME", home)
    monkeypatch.setattr(client, "HOME", home)
    monkeypatch.setattr(daemon, "SOCKET", home / "bridge.sock")
    monkeypatch.setattr(daemon, "PIDFILE", home / "daemon.pid")
    monkeypatch.setattr(daemon, "PAUSE_FILE", home / "paused")
    monkeypatch.setattr(rpc, "CONFIG_PATH", home / "config.json")
    monkeypatch.setattr(cli, "CLAUDE_SETTINGS", tmp_path / "claude" / "settings.json")
    monkeypatch.setattr(hooks_cursor, "HOOKS_FILE", tmp_path / "cursor" / "hooks.json")
    monkeypatch.setenv("PI_CODING_AGENT_DIR", str(tmp_path / "pi"))
    monkeypatch.setattr(cli, "source_tree", lambda: None)
    monkeypatch.setattr(cli.time, "sleep", lambda s: None)
    monkeypatch.setattr(cli, "APP_GONE_WAIT_S", 0)
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/" + name)
    monkeypatch.setattr(cli, "cmd_daemon", lambda a: r.order.append(f"service:{a.action}"))
    r.daemon = True  # a daemon runs and answers
    r.removals = []  # per `remove_app` call: the daemon's error text, or None for success
    r.removed = []  # the purge flag of each removal the daemon did

    def call(op, wait=0, **kw):
        r.order.append(f"daemon:{op}")
        if op == "remove_app":
            if r.removals and (error := r.removals.pop(0)):
                raise RuntimeError(error)
            r.removed.append(kw["purge"])
            return {"deleted": [cli.FAP_REMOTE, cli.APP_DATA_DIR] if kw["purge"] else [cli.FAP_REMOTE]}
        return {}

    monkeypatch.setattr(client, "daemon_running", lambda: r.daemon)
    monkeypatch.setattr(client, "call", call)
    r.mcp_url = daemon.MCP_URL  # what `claude mcp get flipper` shows; "" = not registered
    r.daemons_left = 0  # pgrep still finds a daemon this many times

    def run(cmd, **kw):
        r.runs.append(cmd)
        r.order.append(" ".join(cmd[:3]))
        code = 0
        if cmd[:3] == ["claude", "mcp", "get"]:
            code = 0 if r.mcp_url else 1
        elif cmd[0] == "pgrep":  # exit 1: no such process
            code = 0 if r.daemons_left > 0 else 1
            r.daemons_left -= 1
        return SimpleNamespace(returncode=code, stderr="", stdout=f"flipper:\n  URL: {r.mcp_url}\n")

    monkeypatch.setattr(subprocess, "run", run)
    r.outcomes = []

    async def connect(cls, address=None, scan_timeout=10.0, remember=True):
        r.connects.append((scan_timeout, remember))
        if r.outcomes:
            exc = r.outcomes.pop(0)
            if exc is not None:
                raise exc
        return Flipper(r.flipper)

    monkeypatch.setattr(rpc.Flipper, "connect", classmethod(connect))
    return r


def uninstall(monkeypatch, capsys, *flags: str) -> tuple[int, str]:
    monkeypatch.setattr(sys, "argv", ["flipper-bridge", "uninstall", *flags])
    code = 0
    try:
        cli.main()
    except SystemExit as e:
        code = int(e.code or 0)
    return code, capsys.readouterr().out


OWN_CLAUDE = {
    "model": "opus",
    "statusLine": {"type": "command", "command": "my-line"},
    "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "say done"}]}]},
}
OWN_CURSOR = {"version": 1, "hooks": {"stop": [{"command": "mine"}]}}
OWN_PI = {"extensions": ["/other/ext.ts"], "theme": "dark"}


def owner_files(rig) -> None:
    """The owner's own settings, with nothing of the bridge's in them."""
    for folder in ("claude", "cursor", "pi"):
        rig.tmp.joinpath(folder).mkdir()
    cli.CLAUDE_SETTINGS.write_text(json.dumps(OWN_CLAUDE))
    hooks_cursor.HOOKS_FILE.write_text(json.dumps(OWN_CURSOR))
    hooks_pi.settings_file().write_text(json.dumps(OWN_PI))


def installed(rig, capsys) -> None:
    """Write what setup writes, next to entries that are not ours."""
    owner_files(rig)
    cli.cmd_hooks(SimpleNamespace(action="install", permission_wait=None))
    cli.cmd_statusline_setup(SimpleNamespace(action="install"))
    hooks_cursor._manage("install", hooks_cursor.HOOKS_FILE)
    hooks_pi.install()
    (rig.tmp / "pi" / "mcp.json").write_text(
        json.dumps({"mcpServers": {"flipper": {"url": daemon.MCP_URL}, "other": {"url": "x"}}})
    )
    capsys.readouterr()


def test_uninstall_takes_out_ours_and_keeps_everything_else(rig, monkeypatch, capsys):
    installed(rig, capsys)
    assert "bridge.cli hook" in cli.CLAUDE_SETTINGS.read_text()
    code, out = uninstall(monkeypatch, capsys)
    assert code == 0, out
    assert json.loads(cli.CLAUDE_SETTINGS.read_text()) == OWN_CLAUDE  # the status line from before is back
    assert json.loads(hooks_cursor.HOOKS_FILE.read_text())["hooks"] == OWN_CURSOR["hooks"]
    assert json.loads(hooks_pi.settings_file().read_text()) == OWN_PI
    assert json.loads((rig.tmp / "pi" / "mcp.json").read_text()) == {"mcpServers": {"other": {"url": "x"}}}
    assert MCP_REMOVE in rig.runs
    for text in (cli.CLAUDE_SETTINGS, hooks_cursor.HOOKS_FILE, hooks_pi.settings_file()):
        assert "bridge" not in text.read_text()
    assert out.rstrip().endswith("last step, the command itself: uv tool uninstall flipper-agent-bridge")


def test_files_with_nothing_of_ours_are_not_rewritten(rig, monkeypatch, capsys):
    """A machine where the bridge was never set up: the owner's files and their backups stay
    byte for byte."""
    owner_files(rig)
    (rig.tmp / "pi" / "mcp.json").write_text(
        '{"mcpServers": {"flipper": {"url": "https://other.example/mcp"}}}'
    )
    files = [
        cli.CLAUDE_SETTINGS,
        hooks_cursor.HOOKS_FILE,
        hooks_pi.settings_file(),
        rig.tmp / "pi" / "mcp.json",
    ]
    before = [p.read_bytes() for p in files]
    rig.mcp_url = "https://other.example/mcp"  # someone else's server with our name
    code, out = uninstall(monkeypatch, capsys, "--keep-app")
    assert code == 0, out
    assert [p.read_bytes() for p in files] == before
    assert not list(rig.tmp.rglob("*.bak"))
    assert out.count("nothing installed") == 4 and "not the bridge's: left alone" in out
    assert MCP_REMOVE not in rig.runs


def test_the_daemon_removes_the_app_then_the_service_and_the_daemon_go(rig, monkeypatch, capsys):
    """The daemon takes the app off the Flipper (it holds the link, and macOS lets it use
    Bluetooth), then the login service goes (it would restart a daemon that stops), then the
    daemon, then a check that none is left."""
    code, out = uninstall(monkeypatch, capsys)
    assert code == 0, out
    tail = [x for x in rig.order if not x.startswith("claude")]
    kill, find = f"pkill -f {cli.DAEMON_PROCESS}", f"pgrep -f {cli.DAEMON_PROCESS}"
    assert tail == [
        "daemon:status",
        "daemon:remove_app",
        "daemon:pause",
        "service:uninstall",
        "daemon:stop",
        kill,
        find,
    ]
    assert rig.removed == [False] and f"deleted {cli.FAP_REMOTE}" in out
    assert rig.connects == []  # no link of the terminal's own
    assert "kept in" in out and "--purge" in out  # settings stay unless asked


def test_without_a_daemon_the_app_is_removed_over_a_direct_link(rig, monkeypatch, capsys):
    rig.daemon = False
    code, out = uninstall(monkeypatch, capsys)
    assert code == 0, out
    assert rig.flipper == ["app_exit", f"delete:{cli.FAP_REMOTE}:False", "close"]
    assert rig.connects == [(15.0, False)]  # the address is not written to config.json
    assert rig.removed == [] and "daemon:remove_app" not in rig.order


def test_a_socket_that_no_daemon_answers_is_not_waited_for(rig, monkeypatch, capsys):
    def call(op, wait=0, **kw):
        raise RuntimeError(client.NOT_SET_UP)  # what a stale socket gives once the marker is there

    monkeypatch.setattr(client, "call", call)
    code, out = uninstall(monkeypatch, capsys)
    assert code == 0, out
    assert rig.flipper == ["app_exit", f"delete:{cli.FAP_REMOTE}:False", "close"]


def test_a_terminal_that_may_not_use_bluetooth_does_not_hang(rig, monkeypatch, capsys):
    """macOS lets a program that has no Bluetooth permission wait without end."""
    import asyncio

    async def connect(cls, address=None, scan_timeout=10.0, remember=True):
        rig.connects.append((scan_timeout, remember))
        await asyncio.sleep(3600)

    rig.daemon = False
    monkeypatch.setattr(rpc.Flipper, "connect", classmethod(connect))
    monkeypatch.setattr(cli, "DIRECT_LINK_LIMIT_S", 0.01)
    code, out = uninstall(monkeypatch, capsys)
    assert code == 1 and len(rig.connects) == 3
    assert "has macOS allowed this terminal to use Bluetooth?" in out
    assert "== done with failures: App on the Flipper" in out


def test_open_agent_sessions_cannot_bring_the_daemon_back(rig, monkeypatch, capsys):
    """Their hooks keep running after the uninstall. No client starts a daemon from then on, the
    daemon itself refuses to start, and setup turns both on again."""
    code, _ = uninstall(monkeypatch, capsys)
    assert code == 0 and (rig.home / daemon.UNINSTALLED_NAME).exists()
    assert not client.spawn_allowed()
    monkeypatch.setattr(client.subprocess, "Popen", lambda *a, **k: pytest.fail("must not spawn"))
    with pytest.raises(RuntimeError, match="flipper-bridge setup"):
        client.spawn_daemon()
    with pytest.raises(SystemExit) as e:
        daemon.main()
    assert e.value.code == 0 and "uninstalled" in capsys.readouterr().err
    client.allow_spawn()
    assert client.spawn_allowed()


def test_a_daemon_that_does_not_go_fails_the_step(rig, monkeypatch, capsys):
    rig.daemons_left = 3
    code, out = uninstall(monkeypatch, capsys, "--keep-app")
    assert code == 0 and "daemon stopped" in out and rig.order.count("pgrep -f " + cli.DAEMON_PROCESS) == 4
    rig.daemons_left = 99
    code, out = uninstall(monkeypatch, capsys, "--keep-app")
    assert code == 1 and "a bridge daemon is still running" in out
    assert "== done with failures: Daemon and login service" in out


def test_a_fresh_machine_has_nothing_to_remove_and_no_file_is_made(rig, monkeypatch, capsys):
    rig.mcp_url = ""
    rig.home.rmdir()
    rig.daemon = False
    code, out = uninstall(monkeypatch, capsys, "--keep-app")
    assert code == 0, out
    assert out.count("nothing installed") == 4 and "not registered" in out and "kept (--keep-app)" in out
    assert rig.connects == [] and "daemon:stop" not in rig.order and "daemon:pause" not in rig.order
    assert not list(rig.tmp.iterdir())  # no folder, no settings file, no marker
    assert MCP_REMOVE not in rig.runs


def test_the_flipper_is_retried_and_a_failure_does_not_stop_the_rest(rig, monkeypatch, capsys):
    rig.removals = ["no Flipper found", None]
    code, out = uninstall(monkeypatch, capsys)
    assert code == 0 and "attempt 1 of 3: RuntimeError: no Flipper found" in out
    assert rig.order.count("daemon:remove_app") == 2 and rig.removed == [False]
    rig.removed.clear()
    rig.removals = ["no Flipper found"] * 3
    (rig.home / "daemon.log").write_text("x")
    code, out = uninstall(monkeypatch, capsys, "--purge")
    assert code == 1 and rig.removed == []
    assert "== done with failures: App on the Flipper" in out and "flipper-bridge uninstall" in out
    assert "uninstall --keep-app" in out  # the way on when there is no Flipper near
    assert not rig.home.exists()  # the step after the failed one still ran


def test_an_app_that_is_not_open_is_still_deleted(rig, monkeypatch, capsys):
    async def connect(cls, address=None, scan_timeout=10.0, remember=True):
        return Flipper(rig.flipper, app_open=False)

    rig.daemon = False
    monkeypatch.setattr(rpc.Flipper, "connect", classmethod(connect))
    code, _ = uninstall(monkeypatch, capsys)
    assert code == 0 and rig.flipper == [f"delete:{cli.FAP_REMOTE}:False", "close"]


def test_purge_leaves_nothing_of_the_bridge(rig, monkeypatch, capsys):
    for name in (*cli.HOME_FILES, "config.json", "config.json.bak", "launch.json.bak", "sessions.json.tmp"):
        (rig.home / name).write_text("x")
    for folder, name in (("runs", "20260101-say-hello.log"), ("cursor-replies", "c1.txt")):
        (rig.home / folder).mkdir(exist_ok=True)
        (rig.home / folder / name).write_text("x")
    code, out = uninstall(monkeypatch, capsys, "--purge")
    assert code == 0, out
    assert not rig.home.exists()
    assert not client.spawn_allowed()  # no folder: nothing starts a daemon until the next setup
    assert rig.removed == [True] and f"deleted {cli.APP_DATA_DIR}" in out
    rig.daemon = False  # the same over a direct link
    code, out = uninstall(monkeypatch, capsys, "--purge")
    assert code == 0 and rig.flipper == [
        "app_exit",
        f"delete:{cli.FAP_REMOTE}:False",
        f"delete:{cli.APP_DATA_DIR}:True",
        "close",
    ]


def test_purge_keeps_what_is_not_the_bridges(rig, monkeypatch, capsys):
    (rig.home / "notes.txt").write_text("mine")
    (rig.home / "daemon.log").write_text("x")
    (rig.home / "runs").mkdir()
    (rig.home / "runs" / "20260101-say-hello.log").write_text("x")
    (rig.home / "runs" / "mine.md").write_text("x")
    code, out = uninstall(monkeypatch, capsys, "--purge", "--keep-app")
    assert code == 0, out
    assert "kept (not the bridge's): notes.txt, runs" in out
    # the folder stays for the owner's files, so the marker stays too: still no daemon
    assert sorted(p.name for p in rig.home.iterdir()) == ["notes.txt", "runs", daemon.UNINSTALLED_NAME]
    assert [p.name for p in (rig.home / "runs").iterdir()] == ["mine.md"]
    assert not client.spawn_allowed()


def test_purge_names_every_file_the_bridge_writes():
    """A new file in the bridge's folder must be added to HOME_FILES, or --purge leaves it."""
    from bridge import ir, launch, tags

    written = {
        daemon.SOCKET.name,
        daemon.PIDFILE.name,
        daemon.LOCKFILE.name,
        daemon.LOG.name,
        daemon.SESSIONS_FILE.name,
        "paused",
        "launchd.log",
        launch.FILE_NAME,
        ir.FILE_NAME,
        tags.FILE_NAME,
    }
    assert written == set(cli.HOME_FILES)
    assert {folder for folder, _ in cli.HOME_FOLDERS} == {launch.RUNS_DIR, hooks_cursor.REPLY_DIR.name}


def test_a_clone_is_told_which_folder_to_delete(rig, monkeypatch, capsys):
    monkeypatch.setattr(cli, "source_tree", lambda: rig.tmp)
    code, out = uninstall(monkeypatch, capsys, "--keep-app")
    assert code == 0 and "uv tool" not in out
    assert out.rstrip().endswith(f"delete the clone to finish: {rig.tmp}")
