"""daemon.Daemon: op dispatch against a stub device, and the JSON-lines Unix socket protocol."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import shutil
import tempfile
import time
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from conftest import until, until_pushed

from bridge import config, daemon, device


class StubDev:
    """Same async surface as BridgeDevice; records every call."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.connected = False
        self._asks: dict = {}
        self.last_used = time.monotonic()

    async def status(self) -> dict:
        self.calls.append(("status",))
        return {"connected": False, "flipper": None, "sessions": []}

    async def ping(self) -> float:
        self.calls.append(("ping",))
        return 12.345

    async def alert(self) -> None:
        self.calls.append(("alert",))

    async def notify(self, title, body, state, agent, project, sid, quiet, meta="", *, ev="", **tabs) -> dict:
        self.calls.append(("notify", title, body, state, agent, project, sid, quiet, meta))
        self.last_ev = ev
        return {"shown": True, "sid": sid or f"{agent}:{project}"}

    async def ask(self, title, options, body, agent, timeout, project, sid) -> dict:
        self.calls.append(("ask", title, options, body, agent, timeout, project, sid))
        return {"id": "req_1", "index": 0, "label": options[0], "elapsed_ms": 5, "timed_out": False}

    async def remove(self, agent="agent", project="", sid="") -> dict:
        self.calls.append(("remove", agent, project, sid))
        return {"removed": sid or f"{agent}:{project}"}

    def list_sessions(self) -> list[dict]:
        self.calls.append(("list_sessions",))
        return [{"sid": "a:b", "state": "running"}]

    async def screenshot(self) -> bytes:
        self.calls.append(("screenshot",))
        return bytes(range(256)) * 4

    async def install(self, path) -> dict:
        self.calls.append(("install", path))
        return {"installed": "/ext/apps/Tools/agent_bridge.fap", "bytes": 1}

    async def device_log(self, max_bytes=8192, rotated=False) -> str:
        self.calls.append(("device_log", max_bytes, rotated))
        return "     1.000 start mode=rpc\n"

    async def press(self, key, long=False, count=1) -> None:
        self.calls.append(("press", key))

    async def disconnect(self) -> None:
        self.calls.append(("disconnect",))

    async def reset(self) -> dict:
        self.calls.append(("reset",))
        return {"removed": 2, "flipper": "cleared"}


@pytest.fixture
def d(monkeypatch) -> daemon.Daemon:
    monkeypatch.setattr(
        daemon.config.rpc, "load_config", lambda: {}
    )  # the developer's own config.json stays out
    dm = daemon.Daemon()
    dm.dev = StubDev()  # type: ignore[assignment]
    return dm


@pytest.fixture
def stub(d: daemon.Daemon) -> StubDev:
    return d.dev  # type: ignore[return-value]


# ---- dispatch ------------------------------------------------------------------------------


async def test_status_adds_mcp_url_and_pid(d, stub):
    r = await d.dispatch({"op": "status"})
    assert r == {
        "connected": False,
        "flipper": None,
        "sessions": [],
        "mcp_url": daemon.MCP_URL,
        "pid": os.getpid(),
        "settings": config.defaults(),
        "inputs": d._inputs(),
    }
    assert daemon.MCP_URL.startswith("http://127.0.0.1:")


async def test_ping_rounds_ms(d, stub):
    assert await d.dispatch({"op": "ping"}) == {"ms": 12.3}


async def test_alert(d, stub):
    assert await d.dispatch({"op": "alert"}) == {"alerted": True}
    assert stub.calls == [("alert",)]


async def test_notify_forwards_fields_with_defaults(d, stub):
    r = await d.dispatch(
        {"op": "notify", "title": "Hi", "state": "done", "agent": "claude", "project": "api"}
    )
    assert r == {"shown": True, "sid": "claude:api"}
    assert stub.calls == [("notify", "Hi", "", "done", "claude", "api", "", False, "")]
    await d.dispatch({"op": "notify"})
    assert stub.calls[-1] == ("notify", "", "", "running", "agent", "", "", False, "")
    await d.dispatch({"op": "notify", "title": "x", "sid": "explicit:sid", "body": "b", "quiet": True})
    assert stub.calls[-1] == ("notify", "x", "b", "running", "agent", "", "explicit:sid", True, "")
    await d.dispatch({"op": "notify", "title": "x", "meta": "ctx 48k | opus"})
    assert stub.calls[-1][-1] == "ctx 48k | opus"
    await d.dispatch({"op": "notify", "title": "x", "meta": None})
    assert stub.calls[-1][-1] == ""


async def test_notify_fire_answers_now_and_pushes_in_the_background(d, stub):
    r = await d.dispatch(
        {"op": "notify", "title": "Hi", "agent": "a", "project": "p", "fire": True, "quiet": True}
    )
    assert r == {"queued": True}
    assert stub.calls == [] or stub.calls == [("notify", "Hi", "", "running", "a", "p", "", True, "")]
    await until(lambda: not d._tasks)  # the task ran and unregistered itself
    assert stub.calls == [("notify", "Hi", "", "running", "a", "p", "", True, "")]


async def test_notify_fire_failure_is_logged_not_raised(d, stub, caplog):
    async def boom(*a, **k):
        raise RuntimeError("no Flipper")

    stub.notify = boom  # type: ignore[method-assign]
    with caplog.at_level(logging.WARNING, logger="bridge.daemon"):
        assert await d.dispatch({"op": "notify", "title": "x", "fire": 1}) == {"queued": True}
        await until(lambda: not d._tasks)
    assert "background push failed" in caplog.text and "no Flipper" in caplog.text


async def test_ask_forwards_options_and_float_timeout(d, stub):
    r = await d.dispatch(
        {"op": "ask", "title": "Q", "options": ["Yes", "No"], "timeout": "30", "agent": "a", "project": "p"}
    )
    assert r["label"] == "Yes" and r["index"] == 0
    assert stub.calls == [("ask", "Q", ["Yes", "No"], "", "a", 30.0, "p", "")]
    assert isinstance(stub.calls[0][5], float)
    await d.dispatch({"op": "ask", "title": "Q"})
    assert stub.calls[-1] == ("ask", "Q", ["OK"], "", "agent", 120.0, "", "")
    await d.dispatch({"op": "ask", "title": "Q", "options": []})
    assert stub.calls[-1][2] == ["OK"]  # empty list falls back too


async def test_remove(d, stub):
    assert await d.dispatch({"op": "remove", "agent": "a", "project": "p"}) == {"removed": "a:p"}
    assert stub.calls == [("remove", "a", "p", "")]


async def test_sessions(d, stub):
    assert await d.dispatch({"op": "sessions"}) == [{"sid": "a:b", "state": "running"}]


async def test_screen_is_base64_of_the_raw_frame(d, stub):
    r = await d.dispatch({"op": "screen"})
    assert set(r) == {"frame_b64"}
    assert base64.b64decode(r["frame_b64"]) == bytes(range(256)) * 4
    json.dumps(r)  # transportable as a JSON line


async def test_press_defaults_to_ok(d, stub):
    assert await d.dispatch({"op": "press", "key": "down"}) == {"pressed": "down"}
    assert await d.dispatch({"op": "press"}) == {"pressed": "ok"}
    assert stub.calls == [("press", "down"), ("press", "ok")]


async def test_install_passes_path_or_none(d, stub):
    assert (await d.dispatch({"op": "install", "path": "/tmp/x.fap"}))["installed"].endswith(
        "agent_bridge.fap"
    )
    await d.dispatch({"op": "install"})
    assert stub.calls == [("install", "/tmp/x.fap"), ("install", None)]


async def test_device_log_defaults_and_params(d, stub):
    assert await d.dispatch({"op": "device_log"}) == {"text": "     1.000 start mode=rpc\n"}
    await d.dispatch({"op": "device_log", "max_bytes": 0, "rotated": True})
    await d.dispatch({"op": "device_log", "max_bytes": "2048", "rotated": 0})
    assert stub.calls == [
        ("device_log", 8192, False),
        ("device_log", 0, True),
        ("device_log", 2048, False),
    ]


async def test_disconnect(d, stub):
    assert await d.dispatch({"op": "disconnect"}) == {"disconnected": True}
    assert stub.calls == [("disconnect",)]


async def test_stop_sets_the_event(d, stub):
    assert not d.stop.is_set()
    assert await d.dispatch({"op": "stop"}) == {"stopping": True}
    assert d.stop.is_set()


@pytest.mark.parametrize("req", [{"op": "nope"}, {}, {"op": None}])
async def test_unknown_op_raises(d, stub, req):
    with pytest.raises(ValueError, match="unknown op"):
        await d.dispatch(req)
    assert stub.calls == []


# ---- socket protocol -------------------------------------------------------------------------


@asynccontextmanager
async def serve(d: daemon.Daemon, path: Path):
    server = await asyncio.start_unix_server(d.handle, path=str(path))
    try:
        yield server
    finally:
        server.close()
        if hasattr(server, "close_clients"):  # Python 3.13 and later
            server.close_clients()  # never wait on a connection a failed assertion left open
        await asyncio.wait_for(server.wait_closed(), 2)


@asynccontextmanager
async def connect(path: Path):
    reader, writer = await asyncio.open_unix_connection(str(path))
    try:
        yield reader, writer
    finally:
        writer.close()
        try:
            await asyncio.wait_for(writer.wait_closed(), 2)
        except Exception:
            pass


async def _roundtrip(reader: asyncio.StreamReader, writer: asyncio.StreamWriter, line: bytes) -> dict:
    writer.write(line)
    await writer.drain()
    raw = await asyncio.wait_for(reader.readline(), 2)
    assert raw.endswith(b"\n")
    return json.loads(raw)


async def test_socket_json_lines_ok_and_error(d, stub, sock_path):
    async with serve(d, sock_path):
        async with connect(sock_path) as (reader, writer):
            assert await _roundtrip(reader, writer, b'{"op": "ping"}\n') == {
                "ok": True,
                "result": {"ms": 12.3},
            }

            resp = await _roundtrip(reader, writer, b'{"op": "bogus"}\n')  # same connection keeps serving
            assert resp == {"ok": False, "error": "ValueError: unknown op 'bogus'"}

            resp = await _roundtrip(reader, writer, b"this is not json\n")
            assert resp["ok"] is False and resp["error"].startswith("JSONDecodeError:")

            line = json.dumps({"op": "notify", "title": "Hi", "agent": "a", "project": "p"}).encode() + b"\n"
            assert await _roundtrip(reader, writer, line) == {
                "ok": True,
                "result": {"shown": True, "sid": "a:p"},
            }

            line = json.dumps({"op": "notify", "title": "Hi", "fire": True}).encode() + b"\n"
            assert await _roundtrip(reader, writer, line) == {"ok": True, "result": {"queued": True}}

        # a dropped client does not take the server down
        async with connect(sock_path) as (reader, writer):
            resp = await _roundtrip(reader, writer, b'{"op": "sessions"}\n')
            assert resp == {"ok": True, "result": [{"sid": "a:b", "state": "running"}]}
        await until(lambda: not d._tasks)
    assert [c[0] for c in stub.calls] == ["ping", "notify", "notify", "list_sessions"]


async def test_idle_disconnect_failure_is_logged_and_the_watch_continues(d, stub, caplog, monkeypatch):
    stub.connected = True
    stub.last_used = time.monotonic() - 100_000  # idle for a day, whatever the machine's uptime
    stub.updated = {}
    calls = 0

    async def flaky() -> None:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("ble dropped")
        d.stop.set()

    stub.disconnect = flaky  # type: ignore[method-assign]

    async def fast_sleep(_seconds: float) -> None:
        return None

    monkeypatch.setattr(daemon.asyncio, "sleep", fast_sleep)
    with caplog.at_level(logging.WARNING, logger="bridge.daemon"):
        await d.idle_watch()
    assert calls == 2
    assert "idle disconnect failed" in caplog.text and "ble dropped" in caplog.text


async def test_socket_reports_device_exceptions_without_dying(d, stub, sock_path):
    async def boom(*a, **k):
        raise RuntimeError("Flipper is away")

    stub.ping = boom  # type: ignore[method-assign]
    async with serve(d, sock_path):
        async with connect(sock_path) as (reader, writer):
            assert await _roundtrip(reader, writer, b'{"op": "ping"}\n') == {
                "ok": False,
                "error": "RuntimeError: Flipper is away",
            }
            assert await _roundtrip(reader, writer, b'{"op": "alert"}\n') == {
                "ok": True,
                "result": {"alerted": True},
            }


# ---- activity feed (PreToolUse hooks) ------------------------------------------------------------


def _activity(sid: str, body: str, activity: bool = True) -> dict:
    return {
        "op": "notify",
        "title": "Running",
        "body": body,
        "state": "running",
        "sid": sid,
        "activity": activity,
    }


def _body(stub: StubDev) -> str:
    return stub.calls[-1][2]


async def test_activity_feed_lists_tool_calls_newest_first(d, stub):
    await d.dispatch(_activity("s", "Read the daemon log"))
    assert _body(stub) == "> Read the daemon log"
    await d.dispatch(_activity("s", "Edit cli.py"))
    await d.dispatch(_activity("s", "Run the tests"))
    assert (
        _body(stub) == "> Read the daemon log\n> Edit cli.py\n> Run the tests"
    )  # oldest first, like a terminal


async def test_activity_feed_keeps_the_last_four_entries(d, stub):
    for i in range(7):
        await d.dispatch(_activity("s", f"call {i}"))
    assert _body(stub) == "> call 3\n> call 4\n> call 5\n> call 6"
    assert len(_body(stub)) <= 200  # the device body limit


async def test_activity_feed_entries_are_one_line_and_bounded(d, stub):
    await d.dispatch(_activity("s", "  a\n\n  b\tc  " + "x" * 200))
    body = _body(stub)
    assert body.startswith("> a b c ") and "\n" not in body[2:] and len(body) == 2 + daemon.ACTIVITY_ENTRY_MAX
    body = daemon.activity_body(["y" * 100] * 9)
    assert body.count("\n") == daemon.ACTIVITY_KEEP - 1 and len(body) <= 600


async def test_any_other_message_shows_as_is_and_starts_the_feed_over(d, stub):
    await d.dispatch(_activity("s", "call 1"))
    await d.dispatch(_activity("s", "call 2"))
    await d.dispatch({"op": "notify", "title": "Done", "body": "All green.", "state": "done", "sid": "s"})
    assert _body(stub) == "All green."
    await d.dispatch(_activity("s", "call 3"))
    assert _body(stub) == "> call 3"  # a new turn starts a new feed
    await d.dispatch({"op": "notify", "title": "New task", "body": "fix it", "sid": "s", "quiet": True})
    assert _body(stub) == "fix it" and "s" not in d.activity


async def test_activity_feeds_are_per_session_and_dropped_on_remove(d, stub):
    await d.dispatch(_activity("a", "a1"))
    await d.dispatch(_activity("b", "b1"))
    await d.dispatch(_activity("a", "a2"))
    assert _body(stub) == "> a1\n> a2"
    await d.dispatch({"op": "remove", "sid": "a"})
    assert "a" not in d.activity and "b" in d.activity
    await d.dispatch(_activity("a", "a3"))
    assert _body(stub) == "> a3"


async def test_activity_feed_without_a_sid_or_text_is_left_alone(d, stub):
    await d.dispatch(_activity("", "no sid"))
    assert _body(stub) == "no sid" and d.activity == {}
    await d.dispatch(_activity("s", "   "))
    assert _body(stub) == "   " and d.activity["s"] is not None and len(d.activity["s"]) == 0


async def test_activity_feeds_are_bounded_in_sessions(d, stub):
    for i in range(daemon.ACTIVITY_SESSIONS_MAX + 3):
        await d.dispatch(_activity(f"s{i}", "x"))
    assert len(d.activity) == daemon.ACTIVITY_SESSIONS_MAX and "s0" not in d.activity


# ---- stale session rows ----------------------------------------------------------------------------


async def test_expire_sessions_removes_rows_without_updates(d, stub, monkeypatch):
    now = 10_000.0
    monkeypatch.setattr(daemon.time, "monotonic", lambda: now)
    ttl = d.settings["session_ttl_s"]
    stub.updated = {"old": now - ttl - 1, "fresh": now - 10, "edge": now - ttl}
    stub.connected = True
    d.activity["old"] = daemon.deque(["x"])
    d.running_subagents["old"] = {"a1": ("Explore", now)}
    await d.expire_sessions()
    assert stub.calls == [("remove", "agent", "", "old")]
    assert "old" not in d.activity and "old" not in d.running_subagents
    assert set(stub.updated) == {"old", "fresh", "edge"}  # the stub does not forget; the device does


async def test_expire_sessions_forgets_in_memory_while_the_link_is_down(d, stub, monkeypatch):
    now = 10_000.0
    monkeypatch.setattr(daemon.time, "monotonic", lambda: now)
    forgotten = []
    stub.forget = forgotten.append  # type: ignore[attr-defined]
    stub.updated = {"old": now - d.settings["session_ttl_s"] - 1}
    stub.connected = False
    await d.expire_sessions()
    assert forgotten == ["old"] and stub.calls == []


async def test_idle_watch_uses_the_configured_delay(d, stub, monkeypatch):
    d.settings = {**d.settings, "idle_disconnect_s": 120}
    stub.connected = True
    stub.updated = {}
    stub.last_used = time.monotonic() - 121

    async def fast_sleep(_seconds: float) -> None:
        d.stop.set()

    monkeypatch.setattr(daemon.asyncio, "sleep", fast_sleep)
    await d.idle_watch()
    assert stub.calls == [("disconnect",)]


async def test_activity_feed_keeps_owner_messages_without_the_prompt_mark(d, stub):
    await d.dispatch(_activity("s", "Read the daemon log"))
    await d.dispatch(_activity("s", "< Continue (queued)"))
    assert _body(stub) == "> Read the daemon log\n< Continue (queued)"


async def test_always_connected_brings_the_link_up_and_retries(d, stub, monkeypatch, caplog):
    """idle_disconnect_s = 0: link_watch connects at start and tries again at the device's retry
    delay while the Flipper is away, logging a failure that is not "away" once; idle_watch never
    drops the link."""
    d.settings = {**d.settings, "idle_disconnect_s": 0}
    stub.updated = {}
    stub.app_running = False
    stub.in_use = False
    stub.link_lost = asyncio.Event()
    stub.retry_in = lambda: 4.0
    tries: list[object] = []

    async def push(fields) -> None:
        tries.append(fields)
        if len(tries) < 3:
            raise RuntimeError("another app is open")
        if len(tries) == 3:
            raise daemon.rpc.NotFound("Flipper away")
        stub.connected = True
        stub.app_running = True

    stub.push = push  # type: ignore[attr-defined]
    sleeps: list[float] = []

    async def fast_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    async def wait_for(aw, timeout):  # connected: the watch waits for a drop; end the test here
        aw.close()
        d.stop.set()
        raise TimeoutError

    monkeypatch.setattr(daemon.asyncio, "sleep", fast_sleep)
    monkeypatch.setattr(daemon.asyncio, "wait_for", wait_for)
    with caplog.at_level(logging.DEBUG, logger="bridge.daemon"):
        await d.link_watch()
    assert tries == [None] * 4 and stub.connected  # push(None): link, app, rows replayed
    assert sleeps == [4.0, 4.0, 4.0]  # the device's retry delay, not a fixed 30 s
    assert caplog.text.count("link not kept, retrying") == 1 and "link kept" in caplog.text
    assert "Flipper away" not in caplog.text  # the device logs an absent Flipper, not the watch
    d.stop.clear()
    stub.last_used = time.monotonic() - 100_000  # idle for a day, whatever the machine's uptime

    async def one_pass(_seconds: float) -> None:
        d.stop.set()

    monkeypatch.setattr(daemon.asyncio, "sleep", one_pass)
    await d.idle_watch()
    assert ("disconnect",) not in stub.calls


async def test_link_watch_does_nothing_when_the_link_is_on_demand(d, stub):
    d.settings = {**d.settings, "idle_disconnect_s": 900}
    await d.link_watch()  # returns at once; a push connects when one comes
    assert stub.calls == []


async def test_link_watch_wakes_on_a_drop(d, stub, monkeypatch):
    """A drop sets the device's link_lost event: the watch reconnects at once, not 30 s later."""
    d.settings = {**d.settings, "idle_disconnect_s": 0}
    stub.connected = True
    stub.app_running = True
    stub.in_use = False
    stub.link_lost = asyncio.Event()
    stub.retry_in = lambda: 0.0
    pushes: list[object] = []

    async def push(fields) -> None:
        pushes.append(fields)
        stub.connected = True
        stub.link_lost.clear()

    stub.push = push  # type: ignore[attr-defined]
    task = asyncio.create_task(d.link_watch())
    await asyncio.sleep(0.01)
    assert pushes == []  # up: nothing to do
    stub.connected = False
    stub.link_lost.set()
    await until(lambda: pushes == [None])
    task.cancel()


async def test_background_push_to_an_absent_flipper_is_not_a_warning(d, stub, caplog):
    async def away(*a, **k):
        raise daemon.rpc.NotFound("Flipper away for 3m")

    stub.notify = away  # type: ignore[method-assign]
    with caplog.at_level(logging.INFO, logger="bridge.daemon"):
        assert await d.dispatch({"op": "notify", "title": "x", "fire": 1}) == {"queued": True}
        await until(lambda: not d._tasks)
    assert "background push failed" not in caplog.text


def test_sessions_survive_a_daemon_restart(d, stub, monkeypatch, tmp_path):
    """The rows the Flipper shows are saved with their age and restored by the next daemon,
    skipping the ones already past session_ttl_s; a rewrite happens only when something changed."""
    monkeypatch.setattr(daemon, "SESSIONS_FILE", tmp_path / "sessions.json")
    stub.sessions = {
        "claude:1a2b3c4d": {
            "agent": "claude",
            "project": "api",
            "state": "running",
            "title": "Bash",
            "body": "x",
            "cwd": "/w/api",
        },
        "claude:old00000": {
            "agent": "claude",
            "project": "old",
            "state": "done",
            "title": "Done",
            "body": "",
        },
    }
    now = time.monotonic()
    stub.updated = {"claude:1a2b3c4d": now - 10, "claude:old00000": now - d.settings["session_ttl_s"] - 60}
    d.save_sessions()
    text = (tmp_path / "sessions.json").read_text()
    d.save_sessions()
    assert (tmp_path / "sessions.json").read_text() == text  # unchanged: not rewritten
    fresh = daemon.Daemon()
    fresh.dev = type("Dev", (), {"sessions": {}, "updated": {}})()  # type: ignore[assignment]
    fresh.load_sessions()
    assert list(fresh.dev.sessions) == ["claude:1a2b3c4d"]
    assert (
        fresh.dev.sessions["claude:1a2b3c4d"]["cwd"] == "/w/api"
        and "_age" not in fresh.dev.sessions["claude:1a2b3c4d"]
    )
    assert 9 < time.monotonic() - fresh.dev.updated["claude:1a2b3c4d"] < 12
    (tmp_path / "sessions.json").write_text("nonsense")
    fresh.load_sessions()  # a bad file is ignored, never fatal


# ---- the Files and Diff tabs read the folder the hooks sent -------------------------------------


def _browser(stub: StubDev, sessions: dict) -> list:
    pages: list = []
    stub.sessions = sessions  # type: ignore[attr-defined]

    async def browse_page(sid, path, items, more):
        pages.append(("list", path, items, more))

    async def browse_file(sid, path, text):
        pages.append(("file", path, text))

    stub.browse_page = browse_page  # type: ignore[attr-defined]
    stub.browse_file = browse_file  # type: ignore[attr-defined]
    return pages


async def test_browse_uses_the_folder_as_sent_not_the_rows_short_text(d, stub, tmp_path):
    """The row's `cwd` is cut to 96 printable ASCII characters for the Info tab; the Files tab
    must list the real folder, also for a long path or one with accents."""
    root = tmp_path / ("deep" * 25) / "café app"
    root.mkdir(parents=True)
    (root / "a.txt").write_text("hi")
    shown = device.clean_host_keys({"cwd": str(root)})["cwd"]
    assert shown != str(root)
    pages = _browser(stub, {"s": {"cwd": shown}})
    await d.dispatch({"op": "notify", "sid": "s", "title": "x", "cwd": str(root)})
    await d.browse("s", "ls", "")
    assert pages[-1] == ("list", "", ["a.txt"], False)
    await d.dispatch({"op": "remove", "sid": "s"})
    assert "s" not in d.roots


async def test_browse_needs_an_absolute_folder(d, stub, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "rel").mkdir()
    (tmp_path / "rel" / "secret.txt").write_text("x")
    pages = _browser(stub, {"r": {"cwd": "rel"}})
    await d.dispatch({"op": "notify", "sid": "r", "title": "x", "cwd": "rel"})
    assert "r" not in d.roots
    await d.browse("r", "ls", "")  # never the daemon's own working directory
    assert pages[-1] == ("list", "", [], False)


def test_session_folders_are_bounded(d):
    for i in range(daemon.ACTIVITY_SESSIONS_MAX + 5):
        d._note_root(f"s{i}", f"/w/p{i}")
    d._note_root("s0", 5)  # not a path: ignored
    assert len(d.roots) == daemon.ACTIVITY_SESSIONS_MAX and "s0" not in d.roots
    assert list(d.roots)[-1] == f"s{daemon.ACTIVITY_SESSIONS_MAX + 4}"


def test_diff_without_the_tool_says_so_on_both_pages(monkeypatch, tmp_path):
    monkeypatch.setattr(daemon, "VCS_TOOL", "no-such-vcs-tool-for-tests")
    assert daemon.vcs_changes(str(tmp_path), "") == (["(no version control tool)"], "")
    assert daemon.vcs_changes(str(tmp_path), "a.py") == (
        ["(no version control tool)"],
        "(no version control tool)",
    )


def test_vcs_runs_without_the_callers_repository_variables(monkeypatch):
    seen: dict = {}

    def run(cmd, **kw):
        seen.update(cmd=cmd, env=kw["env"])
        return type("R", (), {"returncode": 0, "stdout": ""})()

    import subprocess

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setenv("GIT_DIR", "/elsewhere/.git")
    monkeypatch.setenv("GIT_INDEX_FILE", "/elsewhere/index")
    assert daemon._vcs("/w", "status") == (0, "")
    assert not {"GIT_DIR", "GIT_INDEX_FILE"} & set(seen["env"])
    assert seen["env"]["GIT_LITERAL_PATHSPECS"] == "1"
    assert "core.fsmonitor=false" in seen["cmd"]


# ---- sessions.json --------------------------------------------------------------------------------


def test_saved_rows_are_owner_only_and_keep_the_folder(d, stub, monkeypatch, tmp_path):
    monkeypatch.setattr(daemon, "SESSIONS_FILE", tmp_path / "sessions.json")
    stub.sessions = {"s": {"agent": "claude", "project": "p", "state": "done", "title": "t", "body": ""}}
    stub.updated = {"s": time.monotonic()}
    d._note_root("s", "/w/a folder with a very long name")
    d.save_sessions()
    f = tmp_path / "sessions.json"
    assert f.stat().st_mode & 0o777 == 0o600 and not (tmp_path / "sessions.json.tmp").exists()
    fresh = daemon.Daemon()
    fresh.dev = type("Dev", (), {"sessions": {}, "updated": {}})()  # type: ignore[assignment]
    fresh.load_sessions()
    assert fresh.roots == {"s": "/w/a folder with a very long name"}
    assert "_cwd" not in fresh.dev.sessions["s"]


def test_a_hostile_sessions_file_loads_only_clean_rows(d, monkeypatch, tmp_path):
    """Whatever sessions.json holds, the daemon starts, and every row it keeps has the fields a
    row always has, as strings, with a known state and clean tab keys."""
    f = tmp_path / "sessions.json"
    monkeypatch.setattr(daemon, "SESSIONS_FILE", f)
    good = {"agent": "claude", "project": "p", "state": "ask", "title": "Q?", "body": "b"}
    rows = {
        "nofields": {"state": "running"},
        "badtype": {**good, "title": 5},
        "badstate": {**good, "state": "exploded"},
        "notdict": [1, 2],
        "": good,
        "inf": {**good, "_age": 1e400},
        "long": {**good, "title": "t" * 5000, "body": "b" * 5000, "ctx_pct": 900, "subs": 7, "_cwd": 3},
        "ok": {**good, "meta": "ctx\n48k|x", "_cwd": "/w/p"},
    }
    f.write_text(json.dumps(rows))  # the age as Infinity
    d.dev = type("Dev", (), {"sessions": {}, "updated": {}})()  # type: ignore[assignment]
    d.load_sessions()
    assert set(d.dev.sessions) == {"nofields", "inf", "long", "ok"}
    assert d.dev.sessions["nofields"] == {
        "agent": "",
        "project": "",
        "state": "running",
        "title": "",
        "body": "",
    }
    assert all(r["state"] == "running" for r in d.dev.sessions.values())  # no question survives
    long = d.dev.sessions["long"]
    assert len(long["title"]) == device.TITLE_MAX and len(long["body"]) == device.BODY_MAX
    assert long["ctx_pct"] == 100 and "subs" not in long
    assert d.dev.sessions["ok"]["meta"] == "ctx 48k x" and d.roots == {"ok": "/w/p"}
    for text in ("[]", "{", "null", '{"a": 1}', "\udcff"):
        f.write_text(text, errors="surrogateescape")
        d.load_sessions()  # never fatal


async def test_a_restored_row_takes_a_canned_message(d, monkeypatch, tmp_path):
    """A row from an old or hand-edited file has every field, so a message from the device's
    Queue tab for it reaches the feed instead of failing inside the Bluetooth callback."""
    f = tmp_path / "sessions.json"
    monkeypatch.setattr(daemon, "SESSIONS_FILE", f)
    f.write_text(json.dumps({"s": {"state": "idle"}}))
    sent: list = []

    class Dev:
        sessions: dict = {}
        updated: dict = {}

        async def notify(self, *a, **k):
            sent.append(a)

    d.dev = Dev()  # type: ignore[assignment]
    d.load_sessions()
    assert d.dev.sessions["s"] == {"agent": "", "project": "", "state": "idle", "title": "", "body": ""}
    d._queue_message("s", "run the tests")
    await until(lambda: sent)
    assert sent[0][1] == "< run the tests (queued for its next turn)" and list(d.outbox["s"]) == [
        "run the tests"
    ]


# ---- trust boundaries: the socket, the folder, the MCP endpoint -----------------------------------


async def test_run_serves_an_owner_only_socket_and_long_lines(monkeypatch):
    folder = Path(tempfile.mkdtemp(prefix="fzr"))
    try:
        home = folder / "h"
        home.mkdir(mode=0o755)
        os.chmod(home, 0o755)
        for name, value in (
            ("HOME", home),
            ("SOCKET", home / "b.sock"),
            ("PIDFILE", home / "d.pid"),
            ("LOCKFILE", home / "d.lock"),
            ("SESSIONS_FILE", home / "s.json"),
        ):
            monkeypatch.setattr(daemon, name, value)
        (home / "b.sock").symlink_to(home / "gone")  # a stale link from a crash
        monkeypatch.setattr(daemon.config.rpc, "load_config", lambda: {})
        dm = daemon.Daemon()
        dm.dev = StubDev()  # type: ignore[assignment]
        dm.dev.sessions, dm.dev.updated = {}, {}  # type: ignore[attr-defined]

        async def idle(*_a) -> None:
            await dm.stop.wait()

        monkeypatch.setattr(dm, "serve_mcp", idle)
        monkeypatch.setattr(dm.launcher, "schedule_loop", idle)
        monkeypatch.setattr(dm.launcher, "reap_loop", idle)
        born: list = []
        start = asyncio.start_unix_server

        async def start_and_look(*a, **k):
            server = await start(*a, **k)
            born.append(os.stat(k["path"]).st_mode & 0o777)  # before any chmod
            return server

        monkeypatch.setattr(daemon.asyncio, "start_unix_server", start_and_look)
        run = asyncio.create_task(dm.run())
        await until(lambda: (home / "d.pid").exists())
        assert born == [0o600]
        assert home.stat().st_mode & 0o777 == 0o700
        assert (home / "b.sock").stat().st_mode & 0o777 == 0o600
        async with connect(home / "b.sock") as (reader, writer):
            line = json.dumps({"op": "outbox", "pad": "x" * 300_000}).encode() + b"\n"
            assert await _roundtrip(reader, writer, line) == {"ok": True, "result": {}}
            assert await _roundtrip(reader, writer, b'{"op": "stop"}\n') == {
                "ok": True,
                "result": {"stopping": True},
            }
        await asyncio.wait_for(run, 5)
        assert not (home / "b.sock").exists() and not (home / "d.pid").exists()
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_mcp_endpoint_refuses_other_hosts_and_web_pages():
    """DNS rebinding (a foreign Host) and a web page of any other origin, localhost included, get
    no tool call; an agent (no Origin header) does."""
    from starlette.testclient import TestClient

    from bridge.mcp_server import build_server

    app = build_server(StubDev()).streamable_http_app(  # type: ignore[arg-type]
        stateless_http=True, json_response=True, transport_security=daemon.mcp_security()
    )
    init = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "t", "version": "1"},
        },
    }
    base = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    with TestClient(app, base_url=f"http://127.0.0.1:{daemon.MCP_PORT}") as c:
        assert c.post("/mcp", json=init, headers=base).status_code == 200
        r = c.post("/mcp", json=init, headers={**base, "Host": f"evil.example:{daemon.MCP_PORT}"})
        assert r.status_code == 421
        for origin in ("http://evil.example", "http://localhost:3000", "null"):
            assert c.post("/mcp", json=init, headers={**base, "Origin": origin}).status_code == 403
        r = c.post("/mcp", json=init, headers={**base, "Content-Type": "text/plain"})
        assert r.status_code == 400  # a form post from a page cannot be a "simple" request either


async def test_serve_mcp_binds_loopback_with_the_checks(d, monkeypatch):
    from mcp.server.mcpserver import MCPServer

    seen: dict = {}

    async def run(self, **kw):
        seen.update(kw)
        await d.stop.wait()

    monkeypatch.setattr(MCPServer, "run_streamable_http_async", run)
    task = asyncio.create_task(d.serve_mcp())
    await until(lambda: seen)
    d.stop.set()
    await asyncio.wait_for(task, 2)
    sec = seen["transport_security"]
    assert seen["host"] == "127.0.0.1" and sec.enable_dns_rebinding_protection
    assert sec.allowed_hosts == [f"127.0.0.1:{daemon.MCP_PORT}", f"localhost:{daemon.MCP_PORT}"]


async def test_socket_press_cannot_answer_a_question(monkeypatch, fake_fz, sock_path):
    monkeypatch.setattr(daemon.config.rpc, "load_config", lambda: {})
    dm = daemon.Daemon()
    ask = asyncio.create_task(dm.dev.ask("Run rm?", ["Allow", "Deny"], agent="claude", project="api"))
    msg = await until_pushed(fake_fz, lambda m: "opts" in m)
    async with serve(dm, sock_path), connect(sock_path) as (reader, writer):
        for req in (
            {"op": "press", "key": "ok"},
            {"op": "app_open", "name": "Infrared"},
            {"op": "app_close"},
        ):
            resp = await _roundtrip(reader, writer, json.dumps(req).encode() + b"\n")
            assert resp == {
                "ok": False,
                "error": "QuestionOpen: a question is open on the Flipper: only the person holding it can answer",
            }
        req = {"op": "storage_write", "path": "/ext/apps/Tools/agent_bridge.fap", "data_b64": "eA=="}
        resp = await _roundtrip(reader, writer, json.dumps(req).encode() + b"\n")
        assert resp["ok"] is False and resp["error"].startswith("BadPath:")
    assert not [c for c in fake_fz.calls if c[0] in ("press", "app_exit", "storage_write")]
    fake_fz.emit_reply(id=msg["id"], index=0, label="Allow")
    assert (await asyncio.wait_for(ask, 1))["label"] == "Allow"


def test_private_home_makes_the_folder_owner_only(monkeypatch, tmp_path):
    home = tmp_path / "fz"
    home.mkdir(mode=0o755)
    os.chmod(home, 0o755)
    monkeypatch.setattr(daemon, "HOME", home)
    daemon.private_home()
    assert home.stat().st_mode & 0o777 == 0o700
    monkeypatch.setattr(daemon, "HOME", tmp_path / "new" / "fz")
    daemon.private_home()
    assert (tmp_path / "new" / "fz").stat().st_mode & 0o777 == 0o700


async def test_a_queued_message_handed_to_the_agent_is_not_marked_twice(d, stub):
    """The Stop hook and the pi extension send the delivered message as "> text"; the feed shows
    it once marked, next to tool calls ("> Bash ...") and the owner's own notice ("< ...")."""
    for body in ("Bash ls", "< run the tests (queued)", "> run the tests"):
        await d.dispatch({"op": "notify", "sid": "s", "title": "t", "body": body, "activity": True})
    assert stub.calls[-1][2] == "> Bash ls\n< run the tests (queued)\n> run the tests"


async def test_a_busy_mcp_port_stops_the_daemon_for_its_supervisor(d, monkeypatch, caplog):
    from mcp.server.mcpserver import MCPServer

    async def returns(self, **kw):  # uvicorn returns without raising when the port is taken
        return None

    monkeypatch.setattr(MCPServer, "run_streamable_http_async", returns)
    await asyncio.wait_for(d.serve_mcp(), 2)
    assert d.stop.is_set() and d.exit_code == 3 and "port" in caplog.text


async def test_a_headless_run_leaves_its_result_as_a_row(d, stub, monkeypatch):
    from types import SimpleNamespace

    shown: list = []

    async def notify(*a, **k):
        shown.append((a, k))

    stub.notify = notify  # type: ignore[method-assign]
    monkeypatch.setattr(d.launcher, "run_output", lambda run: "")
    monkeypatch.setattr(d.launcher.loaded, "find", lambda name: SimpleNamespace(agent="claude"))
    run = SimpleNamespace(mode="headless", exit_code=2, template="nightly", log="/l/nightly.log")
    await d._show_run_end(run)  # type: ignore[arg-type]
    assert shown == [
        (
            ("Failed (exit 2)", "No output. Log: /l/nightly.log"),
            {"state": "failed", "agent": "claude", "project": "nightly", "sid": "launch:nightly"},
        )
    ]
    await d._show_run_end(SimpleNamespace(mode="terminal"))  # type: ignore[arg-type]
    assert len(shown) == 1


def test_start_tightens_the_files_that_hold_what_the_user_typed(monkeypatch, tmp_path):
    """An older version left the folder 0755 and the files 0644: the next start makes them
    owner-only, and leaves everything else in the folder alone."""
    home = tmp_path / "fz"
    home.mkdir()
    files = {name: home / name for name in ("daemon.log", "sessions.json", "config.json", "ir.json")}
    for f in files.values():
        f.write_text("{}")
        os.chmod(f, 0o644)
    os.chmod(home, 0o755)
    monkeypatch.setattr(daemon, "HOME", home)
    monkeypatch.setattr(daemon, "LOG", files["daemon.log"])
    monkeypatch.setattr(daemon, "SESSIONS_FILE", files["sessions.json"])
    monkeypatch.setattr(daemon.rpc, "CONFIG_PATH", files["config.json"])
    daemon.private_home()
    assert home.stat().st_mode & 0o777 == 0o700
    modes = {name: f.stat().st_mode & 0o777 for name, f in files.items()}
    assert modes == {"daemon.log": 0o600, "sessions.json": 0o600, "config.json": 0o600, "ir.json": 0o644}


def test_a_stale_temp_file_never_lends_its_mode(monkeypatch, tmp_path):
    f = tmp_path / "sessions.json"
    tmp = tmp_path / "sessions.json.tmp"
    tmp.write_text("left by a crash")
    os.chmod(tmp, 0o666)
    daemon.rpc.write_private(f, "{}")
    assert f.read_text() == "{}" and f.stat().st_mode & 0o777 == 0o600 and not tmp.exists()
    other = tmp_path / "elsewhere.txt"
    other.write_text("keep")
    (tmp_path / "sessions.json.tmp").symlink_to(other)  # a link in its place is not followed
    daemon.rpc.write_private(f, "{}")
    assert other.read_text() == "keep" and f.stat().st_mode & 0o777 == 0o600


def test_table_files_are_written_fresh_and_owner_only(tmp_path):
    from bridge import inputs

    f = tmp_path / "tags.json"
    (tmp_path / "tags.json.tmp").write_text("stale")
    os.chmod(tmp_path / "tags.json.tmp", 0o644)
    inputs.write_raw(f, {"tags": []})
    assert json.loads(f.read_text()) == {"tags": []} and f.stat().st_mode & 0o777 == 0o600


async def test_reset_clears_every_row_the_daemon_remembers_and_the_saved_file(d, stub, monkeypatch, tmp_path):
    saved = tmp_path / "sessions.json"
    monkeypatch.setattr(daemon, "SESSIONS_FILE", saved)
    stub.sessions, stub.updated = {}, {}
    saved.write_text('{"claude:1a2b3c4d": {}}')
    d.activity["claude:1a2b3c4d"] = ["x"]
    d.outbox["claude:1a2b3c4d"] = ["hi"]
    d.roots["claude:1a2b3c4d"] = "/w/api"
    d.running_subagents["claude:1a2b3c4d"] = {"a": "b"}
    assert await d.dispatch({"op": "reset"}) == {"removed": 2, "flipper": "cleared"}
    assert stub.calls == [("reset",)]
    assert not (d.activity or d.outbox or d.roots or d.running_subagents)
    assert json.loads(saved.read_text()) == {}


async def test_reset_leaves_the_paused_state_alone(d, stub, tmp_path):
    daemon.PAUSE_FILE.write_text("")
    stub.sessions, stub.updated = {}, {}
    await d.dispatch({"op": "reset"})
    assert daemon.PAUSE_FILE.exists()


async def test_device_reset_removes_rows_and_questions_and_keeps_the_pause(monkeypatch):
    dev = device.BridgeDevice()
    for sid in ("claude:a", "cursor:b"):
        dev._remember(sid, sid.split(":")[0], "p", "running", "t", "")
    pushed = []

    async def push(fields):
        pushed.append(fields)

    monkeypatch.setattr(dev, "push", push)
    fut = asyncio.get_running_loop().create_future()
    dev._asks["req_1"] = (fut, time.monotonic(), "claude:a")
    assert await dev.reset() == {"removed": 2, "flipper": "cleared"}
    assert dev.sessions == {} and dev.updated == {} and dev._asks == {}
    assert fut.done() and fut.exception() is not None
    assert pushed == [{"op": "remove", "sid": "claude:a"}, {"op": "remove", "sid": "cursor:b"}]
    assert not dev.paused

    dev.paused = True
    dev._remember("claude:c", "claude", "p", "running", "t", "")
    pushed.clear()
    assert await dev.reset() == {"removed": 1, "flipper": "paused"}
    assert dev.paused and pushed == []


async def test_device_reset_out_of_range_still_clears_memory(monkeypatch):
    dev = device.BridgeDevice()
    for sid in ("claude:a", "claude:b"):
        dev._remember(sid, "claude", "p", "running", "t", "")
    tries = []

    async def push(fields):
        tries.append(fields)
        raise RuntimeError("away")

    monkeypatch.setattr(dev, "push", push)
    assert await dev.reset() == {"removed": 2, "flipper": "not_reached"}
    assert dev.sessions == {} and len(tries) == 1
