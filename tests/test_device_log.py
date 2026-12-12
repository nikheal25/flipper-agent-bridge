"""The app's own log file: reading it over Storage RPC (device.read_device_log, BridgeDevice.device_log)
and `flipper-bridge device-log`, against a FakeFlipper. The daemon op and the MCP tool are in test_daemon / test_mcp."""

from __future__ import annotations

import asyncio
import sys
from types import SimpleNamespace

import pytest
from conftest import FakeFlipper

from bridge import cli, client, rpc
from bridge.device import DEVICE_LOG, DEVICE_LOG_OLD, BridgeDevice, read_device_log
from bridge.proto import flipper_pb2 as pb


def _lines(prefix: str, n: int) -> bytes:
    return b"".join(f"{i:6d}.000 {prefix} {i}\n".encode() for i in range(n))


def _reads(fake: FakeFlipper) -> list[str]:
    return [c[1] for c in fake.calls if c[0] == "storage_read"]


def test_paths_match_the_app():
    # fap/agent_bridge.c writes APP_DATA_PATH("log.txt"), i.e. /ext/apps_data/<appid>/log.txt
    assert DEVICE_LOG == "/ext/apps_data/agent_bridge/log.txt"
    assert DEVICE_LOG_OLD == "/ext/apps_data/agent_bridge/log.1.txt"


# ---- read_device_log -------------------------------------------------------------------------


async def test_short_log_is_returned_whole(fake_fz: FakeFlipper):
    fake_fz.files[DEVICE_LOG] = b"     1.000 start mode=rpc\n     1.200 msg op=show sid=a\n"
    assert await read_device_log(fake_fz) == "     1.000 start mode=rpc\n     1.200 msg op=show sid=a\n"
    assert _reads(fake_fz) == [DEVICE_LOG]  # rotated file not asked for, not read


async def test_tail_is_cut_to_max_bytes_on_a_line_boundary(fake_fz: FakeFlipper):
    data = _lines("msg", 400)
    fake_fz.files[DEVICE_LOG] = data
    text = await read_device_log(fake_fz, max_bytes=1000)
    assert 1000 - 20 < len(text) <= 1000
    assert text.endswith(" msg 399\n")
    for line in text.splitlines():  # whole lines only: the stamp and the counter agree
        stamp, _, n = line.split()
        assert stamp == f"{int(n)}.000"
    assert data.decode().endswith(text)


async def test_cut_exactly_at_a_line_start_keeps_that_line(fake_fz: FakeFlipper):
    fake_fz.files[DEVICE_LOG] = b"aaaa\nbbbb\ncccc\n"
    assert await read_device_log(fake_fz, max_bytes=10) == "bbbb\ncccc\n"
    assert await read_device_log(fake_fz, max_bytes=11) == "bbbb\ncccc\n"  # mid-line: skip to the next


async def test_a_single_overlong_last_line_is_kept_partial(fake_fz: FakeFlipper):
    fake_fz.files[DEVICE_LOG] = b"x" * 50 + b"\n"
    assert await read_device_log(fake_fz, max_bytes=10) == "x" * 9 + "\n"


async def test_missing_files_read_as_empty(fake_fz: FakeFlipper):
    assert await read_device_log(fake_fz) == ""
    assert await read_device_log(fake_fz, max_bytes=0, rotated=True) == ""
    assert _reads(fake_fz) == [DEVICE_LOG, DEVICE_LOG, DEVICE_LOG_OLD]


async def test_rotated_file_goes_in_front_only_when_needed(fake_fz: FakeFlipper):
    fake_fz.files[DEVICE_LOG_OLD] = b"old 1\nold 2\n"
    fake_fz.files[DEVICE_LOG] = b"new 1\n"
    assert await read_device_log(fake_fz, max_bytes=8192, rotated=True) == "old 1\nold 2\nnew 1\n"
    assert _reads(fake_fz) == [DEVICE_LOG, DEVICE_LOG_OLD]

    fake_fz.calls.clear()
    fake_fz.files[DEVICE_LOG] = _lines("new", 100)  # longer than asked: log.1.txt is not read
    text = await read_device_log(fake_fz, max_bytes=500, rotated=True)
    assert "old" not in text and text.endswith(" new 99\n")
    assert _reads(fake_fz) == [DEVICE_LOG]


async def test_max_bytes_zero_reads_everything(fake_fz: FakeFlipper):
    fake_fz.files[DEVICE_LOG_OLD] = _lines("old", 300)
    fake_fz.files[DEVICE_LOG] = _lines("new", 300)
    text = await read_device_log(fake_fz, max_bytes=0, rotated=True)
    assert text == (_lines("old", 300) + _lines("new", 300)).decode()
    assert await read_device_log(fake_fz, max_bytes=0) == _lines("new", 300).decode()


async def test_bad_bytes_are_replaced_not_raised(fake_fz: FakeFlipper):
    fake_fz.files[DEVICE_LOG] = b"ok \xff\xfe\n"
    assert await read_device_log(fake_fz) == "ok ��\n"


async def test_retries_while_the_app_has_the_file_open(fake_fz: FakeFlipper):
    fake_fz.files[DEVICE_LOG] = b"line\n"
    fake_fz.read_outcomes = [rpc.RpcError(pb.ERROR_STORAGE_ALREADY_OPEN, 3)] * 2
    assert await read_device_log(fake_fz) == "line\n"
    assert _reads(fake_fz) == [DEVICE_LOG] * 3


async def test_gives_up_after_three_already_open(fake_fz: FakeFlipper):
    fake_fz.files[DEVICE_LOG] = b"line\n"
    fake_fz.read_outcomes = [rpc.RpcError(pb.ERROR_STORAGE_ALREADY_OPEN, 3)] * 3
    with pytest.raises(rpc.RpcError) as ei:
        await read_device_log(fake_fz)
    assert ei.value.name == "ERROR_STORAGE_ALREADY_OPEN"


async def test_other_storage_errors_propagate(fake_fz: FakeFlipper):
    fake_fz.read_outcomes = [rpc.RpcError(pb.ERROR_STORAGE_NOT_READY, 3)]
    with pytest.raises(rpc.RpcError) as ei:
        await read_device_log(fake_fz)
    assert ei.value.name == "ERROR_STORAGE_NOT_READY"


# ---- BridgeDevice.device_log ---------------------------------------------------------------


async def test_device_log_connects_and_reads(dev: BridgeDevice, fake_fz: FakeFlipper):
    fake_fz.files[DEVICE_LOG] = b"     2.000 start mode=rpc\n"
    assert await dev.device_log() == "     2.000 start mode=rpc\n"
    assert fake_fz.connect_calls == 1
    assert fake_fz.app_starts() == []  # reading the log never starts the app


async def test_device_log_passes_size_and_rotation(dev: BridgeDevice, fake_fz: FakeFlipper):
    fake_fz.files[DEVICE_LOG_OLD] = b"old\n"
    fake_fz.files[DEVICE_LOG] = b"new\n"
    assert await dev.device_log(0, rotated=True) == "old\nnew\n"
    assert await dev.device_log(4) == "new\n"


async def test_device_log_waits_for_the_link_lock(dev: BridgeDevice, fake_fz: FakeFlipper):
    fake_fz.files[DEVICE_LOG] = b"x\n"
    await dev._lock.acquire()
    task = asyncio.ensure_future(dev.device_log())
    for _ in range(5):
        await asyncio.sleep(0)
    assert _reads(fake_fz) == [] and not task.done()
    dev._lock.release()
    assert await task == "x\n"


# ---- flipper-bridge device-log ---------------------------------------------------------------


def _args(**kw):
    base = dict(all=False, force=False, address=None)
    base.update(kw)
    return SimpleNamespace(**base)


@pytest.fixture
def via_daemon(monkeypatch):
    """The daemon is up; record what the CLI asks it."""
    calls: list[tuple] = []
    reply: dict = {"text": "     1.000 start mode=rpc\n"}

    async def fake_request(op, wait=150.0, **params):
        calls.append((op, wait, params))
        if isinstance(reply.get("raise"), Exception):
            raise reply["raise"]
        return {"text": reply["text"]}

    monkeypatch.setattr(client, "daemon_running", lambda: True)
    monkeypatch.setattr(client, "request", fake_request)
    return SimpleNamespace(calls=calls, reply=reply)


class _Link:
    """What `await cli._connected(args)` hands back: an async context manager around a FakeFlipper."""

    def __init__(self, fz: FakeFlipper) -> None:
        self.fz = fz
        self.closed = False

    async def __aenter__(self) -> FakeFlipper:
        return self.fz

    async def __aexit__(self, *exc) -> None:
        self.closed = True


@pytest.fixture
def direct(monkeypatch):
    """No daemon: the CLI connects itself."""
    fake = FakeFlipper()
    link = _Link(fake)

    async def connected(args):
        return link

    monkeypatch.setattr(client, "daemon_running", lambda: False)
    monkeypatch.setattr(cli, "_connected", connected)
    return SimpleNamespace(fz=fake, link=link)


async def test_cli_goes_through_the_daemon_when_it_runs(via_daemon, capsys):
    await cli.cmd_device_log(_args())
    assert via_daemon.calls == [("device_log", 120, {"max_bytes": 8192, "rotated": False})]
    assert capsys.readouterr().out == "     1.000 start mode=rpc\n"


async def test_cli_all_asks_for_both_files_whole(via_daemon, capsys):
    await cli.cmd_device_log(_args(all=True))
    assert via_daemon.calls[0][2] == {"max_bytes": 0, "rotated": True}


async def test_cli_adds_a_final_newline(via_daemon, capsys):
    via_daemon.reply["text"] = "no newline"
    await cli.cmd_device_log(_args())
    assert capsys.readouterr().out == "no newline\n"


async def test_cli_empty_log_prints_a_hint_on_stderr(via_daemon, capsys):
    via_daemon.reply["text"] = ""
    await cli.cmd_device_log(_args())
    out = capsys.readouterr()
    assert out.out == ""
    assert "no device log yet" in out.err and DEVICE_LOG in out.err


async def test_cli_daemon_error_exits_5(via_daemon, capsys):
    via_daemon.reply["raise"] = RuntimeError("Flipper not found")
    with pytest.raises(SystemExit) as ei:
        await cli.cmd_device_log(_args())
    assert ei.value.code == 5
    assert "Flipper not found" in capsys.readouterr().err


async def test_cli_reads_directly_without_a_daemon(direct, capsys):
    direct.fz.files[DEVICE_LOG_OLD] = b"old\n"
    direct.fz.files[DEVICE_LOG] = b"new\n"
    await cli.cmd_device_log(_args())
    assert capsys.readouterr().out == "new\n"
    await cli.cmd_device_log(_args(all=True))
    assert capsys.readouterr().out == "old\nnew\n"
    assert direct.link.closed


async def test_cli_force_skips_the_daemon(direct, monkeypatch, capsys):
    monkeypatch.setattr(client, "daemon_running", lambda: True)

    async def no_daemon(*a, **kw):
        raise AssertionError("--force must not use the daemon")

    monkeypatch.setattr(client, "request", no_daemon)
    direct.fz.files[DEVICE_LOG] = b"forced\n"
    await cli.cmd_device_log(_args(force=True))
    assert capsys.readouterr().out == "forced\n"


def test_cli_parser_wires_device_log(via_daemon, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["flipper-bridge", "device-log", "--all"])
    cli.main()
    assert via_daemon.calls == [("device_log", 120, {"max_bytes": 0, "rotated": True})]
    assert capsys.readouterr().out == "     1.000 start mode=rpc\n"
