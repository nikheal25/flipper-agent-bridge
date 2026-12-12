"""The link on demand: `flipper-bridge disconnect` / `connect`, Disconnect in the app's settings
(`op=pause`), and the short `status` and `log` commands."""

from __future__ import annotations

import json
import sys

import pytest

from bridge import cli, client, daemon, device
from tests.conftest import FakeFlipper

# ---- the device: paused means nothing connects ------------------------------------------------


async def test_pause_closes_the_link_and_nothing_brings_it_back(
    dev: device.BridgeDevice, fake_fz: FakeFlipper
):
    await dev.notify("Working", sid="s")
    assert dev.connected and fake_fz.connect_calls == 1
    await dev.pause()
    assert not dev.connected and fake_fz.close_calls == 1
    r = await dev.notify("Still working", "step 2", sid="s")
    assert r == {"shown": False, "sid": "s", "paused": True}
    await dev.push(None)  # what the daemon's link watch does
    assert fake_fz.connect_calls == 1 and not dev.connected
    assert dev.sessions["s"]["title"] == "Still working"  # remembered for the reconnect


async def test_a_question_goes_back_to_its_asker_at_once_while_paused(
    dev: device.BridgeDevice, fake_fz: FakeFlipper
):
    await dev.pause()
    r = await dev.ask("Run the tests?", ["Yes", "No"], sid="s", timeout=120)
    assert r["timed_out"] and r["paused"] and r["index"] == -1 and r["label"] is None
    assert fake_fz.connect_calls == 0 and "s" not in dev.sessions  # no row that asks nobody


async def test_calls_that_need_the_link_say_how_to_turn_it_on(dev: device.BridgeDevice, fake_fz: FakeFlipper):
    await dev.pause()
    with pytest.raises(device.Paused, match="flipper-bridge connect"):
        await dev.connect()
    assert isinstance(device.Paused("x"), device.rpc.NotFound)  # handled like an absent Flipper
    assert fake_fz.connect_calls == 0


async def test_resume_connects_and_replays_the_rows(dev: device.BridgeDevice, fake_fz: FakeFlipper):
    await dev.pause()
    await dev.notify("Tests pass", state="done", sid="s")
    assert fake_fz.pushed == []
    await dev.resume()
    assert dev.connected and not dev.paused and fake_fz.connect_calls == 1
    assert [(m["sid"], m["title"]) for m in fake_fz.pushed] == [("s", "Tests pass")]


async def test_status_says_paused_and_how_to_resume(dev: device.BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("Working", sid="s")
    await dev.pause()
    st = await dev.status()
    assert st["link"] == "paused" and st["connected"] is False
    assert st["attempts"] == 0 and st["last_error"] is None and "flipper-bridge connect" in st["hint"]
    await dev.resume()
    assert (await dev.status())["link"] == "up"


async def test_a_pause_during_a_scan_lets_the_found_link_go(dev: device.BridgeDevice, fake_fz, monkeypatch):
    """`flipper-bridge disconnect` while a connect runs: the link it finds must not come up."""

    async def connect(cls, address=None, scan_timeout=10.0):
        fake_fz.connect_calls += 1
        dev.paused = True  # the owner's disconnect lands during the scan
        return fake_fz

    monkeypatch.setattr(device.rpc.Flipper, "connect", classmethod(connect))
    with pytest.raises(device.Paused):
        await dev.connect()
    assert not dev.connected and fake_fz.close_calls == 1 and fake_fz.app_starts() == []


async def test_a_pause_ends_the_attempts_of_a_connect_in_progress(
    dev: device.BridgeDevice, fake_fz, monkeypatch
):
    async def connect(cls, address=None, scan_timeout=10.0):
        fake_fz.connect_calls += 1
        dev.paused = True
        raise device.rpc.NotFound("no Flipper found")

    monkeypatch.setattr(device.rpc.Flipper, "connect", classmethod(connect))
    with pytest.raises(device.Paused):
        await dev.connect()
    assert fake_fz.connect_calls == 1 < device.FIRST_TRIES


async def test_connect_does_not_wait_out_a_retry_delay(dev: device.BridgeDevice, fake_fz: FakeFlipper):
    """The owner typed `flipper-bridge connect`: the delay left by earlier failures is dropped."""
    fake_fz.connect_outcomes = [device.rpc.NotFound("no Flipper found")] * device.FIRST_TRIES
    with pytest.raises(device.rpc.NotFound):
        await dev.connect()
    assert dev.retry_in() > 0
    await dev.resume()
    assert dev.connected and dev.attempts == 0


async def test_pause_closes_the_app_unless_the_app_asked(dev: device.BridgeDevice, fake_fz: FakeFlipper):
    await dev.notify("Working", sid="s")
    await dev.pause()  # from the computer: the Flipper is free at once, no link-lost screen
    assert ("app_exit",) in fake_fz.calls and not dev.connected
    await dev.resume()
    fake_fz.calls.clear()
    await dev.pause(close_app=False)  # the app asked: it closes itself
    assert ("app_exit",) not in fake_fz.calls and not dev.connected
    fake_fz.app_exit_outcomes = [RuntimeError("gone")]
    await dev.resume()
    await dev.pause()  # an app that cannot be closed does not keep the link open
    assert not dev.connected


async def test_remove_app_closes_it_deletes_it_and_leaves_the_link_off(dev: device.BridgeDevice, fake_fz):
    """`flipper-bridge uninstall` through the daemon: the process macOS lets use Bluetooth."""
    await dev.notify("Working", sid="s")
    fake_fz.calls.clear()
    assert await dev.remove_app() == {"deleted": [device.FAP_REMOTE]}
    assert fake_fz.calls == [("app_exit",), ("storage_delete", device.FAP_REMOTE, False)]
    assert dev.paused and not dev.connected
    await dev.notify("Still working", sid="s")  # an open agent session after the uninstall
    assert fake_fz.app_starts() == []  # nothing starts an app that is gone


async def test_remove_app_with_purge_also_deletes_the_apps_data(dev: device.BridgeDevice, fake_fz):
    await dev.pause()  # the link was off: an uninstall still reaches the Flipper
    fake_fz.app_exit_outcomes = [device.rpc.RpcError(16, "no app")]
    r = await dev.remove_app(purge=True)
    assert r == {"deleted": [device.FAP_REMOTE, device.APP_DATA_DIR]}
    assert ("storage_delete", device.APP_DATA_DIR, True) in fake_fz.calls
    assert dev.paused and not dev.connected


async def test_remove_app_without_a_flipper_fails_and_leaves_the_link_off(dev: device.BridgeDevice, fake_fz):
    fake_fz.connect_outcomes = [device.rpc.NotFound("no Flipper found")] * device.FIRST_TRIES
    with pytest.raises(device.rpc.NotFound):
        await dev.remove_app()
    assert dev.paused and not dev.connected and fake_fz.calls == []


# ---- the daemon: the pause is a file, so it outlives a restart ---------------------------------


async def test_pause_and_resume_ops_keep_a_marker_file(fake_fz: FakeFlipper, pause_file):
    d = daemon.Daemon()
    assert not d.dev.paused
    await d.dispatch({"op": "notify", "title": "Working", "sid": "s"})
    assert await d.dispatch({"op": "pause"}) == {"paused": True}
    assert pause_file.exists() and d.dev.paused and not d.dev.connected
    assert daemon.Daemon().dev.paused  # the next daemon (a restart, a new login) starts paused
    st = await d.dispatch({"op": "resume"})
    assert st["link"] == "up" and st["connected"] and not pause_file.exists()
    assert not daemon.Daemon().dev.paused


async def test_the_remove_app_op_deletes_the_app_over_the_daemons_link(fake_fz: FakeFlipper, pause_file):
    d = daemon.Daemon()
    await d.dispatch({"op": "notify", "title": "Working", "sid": "s"})
    r = await d.dispatch({"op": "remove_app", "purge": True})
    assert r == {"deleted": [device.FAP_REMOTE, device.APP_DATA_DIR]}
    assert ("storage_delete", device.FAP_REMOTE, False) in fake_fz.calls
    assert d.dev.paused and not d.dev.connected


async def test_resume_reports_a_flipper_that_is_not_there(fake_fz: FakeFlipper, pause_file):
    d = daemon.Daemon()
    await d.dispatch({"op": "pause"})
    fake_fz.connect_outcomes = [device.rpc.NotFound("no Flipper found")] * 5
    st = await d.dispatch({"op": "resume"})
    assert st["link"] == "down" and not st["connected"]
    assert not pause_file.exists() and not d.dev.paused  # on again: the link watch keeps trying


async def test_disconnect_confirmed_on_the_flipper_pauses_the_daemon(fake_fz: FakeFlipper, pause_file):
    """The app's Settings > General > Disconnect sends `op=pause` and closes."""
    d = daemon.Daemon()
    await d.dispatch({"op": "notify", "title": "Working", "sid": "s"})
    fake_fz.emit_reply(op="pause")
    assert d.dev.paused  # at once: the app's exit that follows must not restart it
    for task in list(d._tasks):
        await task
    assert pause_file.exists() and not d.dev.connected and fake_fz.close_calls == 1
    fake_fz.emit_app_state(False)
    await d._keep_link()
    assert fake_fz.connect_calls == 1 and len(fake_fz.app_starts()) == 1  # nothing came back


async def test_the_link_watch_leaves_a_paused_link_alone(fake_fz: FakeFlipper, pause_file):
    pause_file.write_text("")
    d = daemon.Daemon()
    await d._keep_link()
    assert fake_fz.connect_calls == 0 and (await d.dev.status())["link"] == "paused"


# ---- the commands ---------------------------------------------------------------------------


def run(monkeypatch, capsys, *argv: str) -> tuple[int, str, str]:
    monkeypatch.setattr(sys, "argv", ["flipper-bridge", *argv])
    code = 0
    try:
        cli.main()
    except SystemExit as e:
        code = int(e.code or 0)
    out, err = capsys.readouterr()
    return code, out, err


UP = {"link": "up", "flipper": "Flipper Test", "app_running": True, "sessions": [{}, {}], "open_questions": 1}
PAUSED = {"link": "paused", "flipper": None, "app_running": False, "sessions": [], "open_questions": 0}


def test_disconnect_tells_the_daemon_and_says_how_to_undo_it(monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(client, "daemon_running", lambda: True)
    monkeypatch.setattr(client, "call", lambda op, wait=0, **kw: calls.append(op) or {"paused": True})
    code, out, _ = run(monkeypatch, capsys, "disconnect")
    assert code == 0 and calls == ["pause"]
    assert out.startswith("link: off") and "flipper-bridge connect" in out


def test_disconnect_without_a_daemon_still_holds_after_it_starts(monkeypatch, capsys, pause_file):
    monkeypatch.setattr(client, "daemon_running", lambda: False)
    monkeypatch.setattr(client, "call", lambda *a, **kw: pytest.fail("must not start the daemon"))
    code, out, _ = run(monkeypatch, capsys, "disconnect")
    assert code == 0 and pause_file.exists() and out.startswith("link: off")
    assert pause_file.stat().st_mode & 0o777 == 0o600


def test_connect_resumes_and_reports_the_link(monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(client, "call", lambda op, wait=0, **kw: calls.append((op, wait)) or UP)
    code, out, _ = run(monkeypatch, capsys, "connect")
    assert code == 0 and calls == [("resume", cli.LINK_WAIT_S)]
    assert out.splitlines()[0] == "link: up (Flipper Test, app running)"


def test_connect_exits_1_and_says_why_when_the_flipper_is_away(monkeypatch, capsys):
    away = {
        "link": "down",
        "last_error": "no Flipper found",
        "next_try_in_s": 4,
        "hint": "Is it on?",
        "sessions": [],
    }
    monkeypatch.setattr(client, "call", lambda op, wait=0, **kw: away)
    code, out, _ = run(monkeypatch, capsys, "connect")
    assert code == 1 and "link: down (no Flipper found), next try in 4s" in out and "Is it on?" in out


def test_connect_reports_a_daemon_that_does_not_start(monkeypatch, capsys):
    def call(op, wait=0, **kw):
        raise RuntimeError("bridge daemon did not come up")

    monkeypatch.setattr(client, "call", call)
    code, out, err = run(monkeypatch, capsys, "connect")
    assert code == 5 and out == "" and err == "flipper-bridge: bridge daemon did not come up\n"


def test_status_is_short_and_json_is_complete(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(cli, "LAUNCH_AGENT", tmp_path / "service.plist")
    monkeypatch.setattr(client, "daemon_running", lambda: True)
    monkeypatch.setattr(client, "call", lambda op, wait=0, **kw: UP)
    code, out, _ = run(monkeypatch, capsys, "status")
    assert code == 0 and out.splitlines() == [
        "link: up (Flipper Test, app running)",
        "rows: 2, open questions: 1",
        "daemon: running (started on demand)",
    ]
    (tmp_path / "service.plist").write_text("")
    _, out, _ = run(monkeypatch, capsys, "status", "--json")
    assert json.loads(out) == {"managed_by": "login service", **UP}
    monkeypatch.setattr(client, "call", lambda op, wait=0, **kw: PAUSED)
    _, out, _ = run(monkeypatch, capsys, "status")
    assert out.splitlines()[0] == "link: off (disconnected by you). Turn it on: flipper-bridge connect"


def test_status_does_not_start_a_daemon(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(cli, "LAUNCH_AGENT", tmp_path / "service.plist")
    monkeypatch.setattr(client, "daemon_running", lambda: False)
    monkeypatch.setattr(client, "call", lambda *a, **kw: pytest.fail("must not start the daemon"))
    code, out, _ = run(monkeypatch, capsys, "status")
    assert code == 0 and out.startswith("daemon: not running (started on demand)")


def test_log_prints_the_last_lines(monkeypatch, capsys, tmp_path):
    log = tmp_path / "daemon.log"
    monkeypatch.setattr(daemon, "LOG", log)
    assert run(monkeypatch, capsys, "log")[1] == "(no log yet)\n"
    log.write_text("".join(f"line {i}\n" for i in range(100)))
    assert run(monkeypatch, capsys, "log")[1].splitlines() == [f"line {i}" for i in range(60, 100)]
    assert run(monkeypatch, capsys, "log", "-n", "2")[1] == "line 98\nline 99\n"
    assert run(monkeypatch, capsys, "log", "-n", "0")[1] == ""


def test_daemon_start_does_not_end_an_uninstall(monkeypatch, capsys):
    """The pi extension of a session that is still open runs `daemon start` by itself."""
    (client.HOME / daemon.UNINSTALLED_NAME).write_text("")
    monkeypatch.setattr(client, "call", lambda *a, **k: pytest.fail("must not reach the daemon"))
    monkeypatch.setattr("subprocess.run", lambda *a, **k: pytest.fail("must not run anything"))
    code, _, err = run(monkeypatch, capsys, "daemon", "start")
    assert code == 5 and "flipper-bridge setup" in err
    assert (client.HOME / daemon.UNINSTALLED_NAME).exists()


def test_version_prints_the_package_version(monkeypatch, capsys):
    from importlib import metadata

    code, out, _ = run(monkeypatch, capsys, "--version")
    assert code == 0 and out.strip() == f"flipper-bridge {metadata.version('flipper-agent-bridge')}"


def test_status_after_an_uninstall_points_at_setup(monkeypatch, capsys):
    monkeypatch.setattr(client, "daemon_running", lambda: False)
    (client.HOME / daemon.UNINSTALLED_NAME).write_text("")
    code, out, _ = run(monkeypatch, capsys, "status")
    assert code == 0 and "flipper-bridge setup" in out and "connect" not in out
    code, out, _ = run(monkeypatch, capsys, "status", "--json")
    assert code == 0 and json.loads(out)["daemon"] == "not running"


async def test_a_direct_command_may_use_the_link_while_it_is_off(monkeypatch, capsys, pause_file, fake_fz):
    """The daemon holds the only link; after `flipper-bridge disconnect` it holds none."""
    from types import SimpleNamespace

    monkeypatch.setattr(client, "daemon_running", lambda: True)
    args = SimpleNamespace(address=None, force=False)
    with pytest.raises(SystemExit):
        await cli._connected(args)
    assert "flipper-bridge disconnect" in capsys.readouterr().err
    pause_file.write_text("")
    assert await cli._connected(args) is fake_fz


def test_setup_ends_a_disconnect(monkeypatch, capsys, pause_file):
    """`flipper-bridge setup` connects to upload the app: a pause from before is over."""
    from bridge import hooks_cursor, hooks_pi

    pause_file.write_text("")
    monkeypatch.setattr(hooks_pi, "present", lambda: False)
    monkeypatch.setattr(hooks_cursor, "HOOKS_FILE", pause_file.parent / "no-cursor" / "hooks.json")
    for name in ("cmd_hooks", "cmd_statusline_setup", "cmd_daemon"):
        monkeypatch.setattr(cli, name, lambda a: None)
    monkeypatch.setattr(client, "call", lambda op, wait=0, **kw: {"unchanged": True})
    code, out, _ = run(monkeypatch, capsys, "setup", "--no-mcp")
    assert code == 0 and "Setup complete" in out and not pause_file.exists()
