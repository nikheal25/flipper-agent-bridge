"""bridge.client: the Unix socket to the daemon fails as a one-line RuntimeError."""

from __future__ import annotations

import asyncio
import contextlib
import shutil
import tempfile
import time
from pathlib import Path

import pytest

from bridge import client


@pytest.fixture
def sock():
    # macOS caps a Unix socket path at 104 bytes; pytest's tmp_path is usually longer than that.
    folder = tempfile.mkdtemp(prefix="fzc")
    try:
        yield Path(folder) / "b.sock"
    finally:
        shutil.rmtree(folder, ignore_errors=True)


async def _serve(path: Path, handler):
    return await asyncio.start_unix_server(handler, path=str(path))


def _point_at(monkeypatch, path: Path) -> None:
    monkeypatch.setattr(client, "SOCKET", path)

    def no_spawn() -> None:
        raise AssertionError("must not spawn")

    monkeypatch.setattr(client, "spawn_daemon", no_spawn)


async def test_corrupt_reply_is_a_clear_error(sock, monkeypatch):
    async def handler(reader, writer):
        await reader.readline()
        writer.write(b"not-json\n")
        await writer.drain()
        writer.close()

    _point_at(monkeypatch, sock)
    server = await _serve(sock, handler)
    try:
        with pytest.raises(RuntimeError, match="corrupt reply"):
            await client.request("status", wait=2)
    finally:
        server.close()
        await server.wait_closed()


async def test_non_object_reply_is_a_clear_error(sock, monkeypatch):
    async def handler(reader, writer):
        await reader.readline()
        writer.write(b"[1]\n")
        await writer.drain()
        writer.close()

    _point_at(monkeypatch, sock)
    server = await _serve(sock, handler)
    try:
        with pytest.raises(RuntimeError, match="corrupt reply"):
            await client.request("status", wait=2)
    finally:
        server.close()
        await server.wait_closed()


async def test_silent_daemon_is_a_clear_timeout(sock, monkeypatch):
    async def handler(reader, writer):
        await reader.readline()
        await asyncio.sleep(5)
        writer.close()

    _point_at(monkeypatch, sock)
    server = await _serve(sock, handler)
    try:
        with pytest.raises(RuntimeError, match="did not answer"):
            await client.request("status", wait=0.2)
    finally:
        server.close()
        if hasattr(server, "close_clients"):  # Python 3.13 and later
            server.close_clients()
        with contextlib.suppress(TimeoutError):  # the silent handler still holds its connection
            await asyncio.wait_for(server.wait_closed(), 1)


async def test_daemon_error_text_is_kept(sock, monkeypatch):
    async def handler(reader, writer):
        await reader.readline()
        writer.write(b'{"ok": false, "error": "Flipper is away"}\n')
        await writer.drain()
        writer.close()

    _point_at(monkeypatch, sock)
    server = await _serve(sock, handler)
    try:
        with pytest.raises(RuntimeError, match="Flipper is away"):
            await client.request("ping", wait=2)
    finally:
        server.close()
        await server.wait_closed()


async def test_ok_result_is_returned(sock, monkeypatch):
    async def handler(reader, writer):
        await reader.readline()
        writer.write(b'{"ok": true, "result": {"ms": 3}}\n')
        await writer.drain()
        writer.close()

    _point_at(monkeypatch, sock)
    server = await _serve(sock, handler)
    try:
        assert await client.request("ping", wait=2) == {"ms": 3}
    finally:
        server.close()
        await server.wait_closed()


async def test_socket_permission_error_is_a_clear_error(sock, monkeypatch):
    monkeypatch.setattr(client, "SOCKET", sock)

    async def boom(*_a, **_k):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(client.asyncio, "open_unix_connection", boom)
    with pytest.raises(RuntimeError, match="Permission denied"):
        await client.request("status", wait=30)


async def test_a_long_reply_is_read_and_a_too_long_one_is_a_clear_error(sock, monkeypatch):
    """A file read through the stdio MCP proxy comes back as one base64 line far longer than
    asyncio's 64 KiB default."""
    size = {"n": 300_000}

    async def handler(reader, writer):
        await reader.readline()
        writer.write(b'{"ok": true, "result": {"data_b64": "' + b"A" * size["n"] + b'"}}\n')
        await writer.drain()
        writer.close()

    _point_at(monkeypatch, sock)
    server = await _serve(sock, handler)
    try:
        assert len((await client.request("storage_read", wait=2))["data_b64"]) == 300_000
        monkeypatch.setattr(client, "LINE_MAX", 1000)
        with pytest.raises(RuntimeError, match="too long"):
            await client.request("storage_read", wait=2)
    finally:
        server.close()
        await server.wait_closed()


async def test_a_missing_daemon_is_started_once_then_waited_for(sock, monkeypatch):
    monkeypatch.setattr(client, "SOCKET", sock)
    spawned: list = []
    monkeypatch.setattr(client, "spawn_daemon", lambda: spawned.append(1))
    with pytest.raises(RuntimeError, match="did not come up"):
        await client._open(timeout=0.01)
    assert spawned == [1]


def test_spawn_is_left_to_launchd_when_it_manages_the_daemon(monkeypatch, tmp_path):
    monkeypatch.setattr(client, "LAUNCH_AGENT", tmp_path / "agent.plist")
    (tmp_path / "agent.plist").write_text("x")
    monkeypatch.setattr(client.subprocess, "Popen", lambda *a, **k: pytest.fail("must not spawn"))
    client.spawn_daemon()


def test_a_spawned_daemon_logs_to_an_owner_only_file(monkeypatch, tmp_path):
    monkeypatch.setattr(client, "LAUNCH_AGENT", tmp_path / "none.plist")
    monkeypatch.setattr(client, "HOME", tmp_path / "fz")
    monkeypatch.setattr(client, "LOG", tmp_path / "fz" / "daemon.log")
    started: list = []
    monkeypatch.setattr(client.subprocess, "Popen", lambda cmd, **k: started.append(cmd))
    client.allow_spawn()  # what setup, `daemon start` and `connect` do
    client.spawn_daemon()
    assert started and started[0][1:] == ["-m", "bridge.daemon"]
    assert (tmp_path / "fz").stat().st_mode & 0o777 == 0o700
    assert (tmp_path / "fz" / "daemon.log").stat().st_mode & 0o777 == 0o600


def test_no_daemon_is_started_before_setup_or_after_an_uninstall(monkeypatch, tmp_path):
    """The hooks of an agent session that is still open keep running after an uninstall: they
    must not bring the daemon back, nor make the bridge's folder again."""
    home = Path(tempfile.mkdtemp(prefix="fzc")) / "fz"  # short: a socket path has a length limit
    monkeypatch.setattr(client, "LAUNCH_AGENT", tmp_path / "none.plist")
    monkeypatch.setattr(client, "HOME", home)
    monkeypatch.setattr(client, "SOCKET", home / "bridge.sock")
    monkeypatch.setattr(client.subprocess, "Popen", lambda *a, **k: pytest.fail("must not spawn"))
    with pytest.raises(RuntimeError, match="flipper-bridge setup"):  # never set up
        client.call("notify", title="x")
    assert not home.exists()
    client.allow_spawn()
    (home / client.UNINSTALLED_NAME).write_text("")  # what uninstall leaves
    started = time.monotonic()
    with pytest.raises(RuntimeError, match="flipper-bridge setup"):
        client.call("notify", title="x")
    assert time.monotonic() - started < 1  # at once: a hook must not wait for a daemon
    client.allow_spawn()  # setup again
    assert client.spawn_allowed() and not (home / client.UNINSTALLED_NAME).exists()
