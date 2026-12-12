"""Shared fakes and fixtures. Nothing in here touches Bluetooth.

- FakeBleakClient stands in for bleak's BleakClient so rpc.Flipper can be driven byte for byte.
- FakeFlipper stands in for rpc.Flipper so device.BridgeDevice can be driven at the message level.
"""

from __future__ import annotations

import asyncio
import shutil
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bridge import device, rpc
from bridge.proto import flipper_pb2 as pb


@pytest.fixture(autouse=True)
def pause_file(monkeypatch: pytest.MonkeyPatch, tmp_path_factory):
    """The developer's own `flipper-bridge disconnect` must not pause the daemons under test."""
    from bridge import client, daemon

    # a folder of its own: tests list what is in their tmp_path
    home = tmp_path_factory.mktemp("bridge-state")
    monkeypatch.setattr(daemon, "PAUSE_FILE", home / "paused")
    # ...and whether the developer's bridge is set up or uninstalled must not decide if a client
    # under test may start a daemon: here it is set up
    monkeypatch.setattr(client, "HOME", home)
    return home / "paused"


@pytest.fixture
def sock_path():
    # macOS caps a Unix socket path at 104 bytes; pytest's tmp_path is usually longer than that.
    folder = tempfile.mkdtemp(prefix="fzt")
    try:
        yield Path(folder) / "b.sock"
    finally:
        shutil.rmtree(folder, ignore_errors=True)


# ---- wire helpers ----------------------------------------------------------------------


def frame(msg: pb.Main) -> bytes:
    """One varint-delimited PB.Main frame, exactly as the Flipper sends it."""
    data = msg.SerializeToString()
    return rpc._varint(len(data)) + data


def parse_frames(buf: bytes) -> tuple[list[pb.Main], bytes]:
    """Split a byte stream into complete frames; return (messages, unconsumed tail)."""
    msgs: list[pb.Main] = []
    pos = 0
    while True:
        length, shift, i = 0, 0, pos
        while i < len(buf):
            b = buf[i]
            length |= (b & 0x7F) << shift
            shift += 7
            i += 1
            if not b & 0x80:
                break
        else:
            break  # varint incomplete
        if len(buf) < i + length:
            break  # body incomplete
        m = pb.Main()
        m.ParseFromString(buf[i : i + length])
        msgs.append(m)
        pos = i + length
    return msgs, buf[pos:]


def ok(command_id: int, *, has_next: bool = False) -> pb.Main:
    """An OK response; set a content field on it afterwards if the test needs one."""
    m = pb.Main()
    m.command_id = command_id
    m.command_status = pb.OK
    m.has_next = has_next
    m.empty.SetInParent()
    return m


def err(command_id: int, status: int) -> pb.Main:
    m = ok(command_id)
    m.command_status = status
    return m


def auto_ok(req: pb.Main) -> pb.Main:
    """Responder that answers every request with an empty OK."""
    return ok(req.command_id)


async def until(pred: Callable[[], Any], timeout: float = 1.0) -> Any:
    """Poll `pred` until it is truthy; fail the test if it never is."""
    deadline = time.monotonic() + timeout
    while True:
        v = pred()
        if v:
            return v
        if time.monotonic() > deadline:
            raise AssertionError("condition not met in time")
        await asyncio.sleep(0.001)


# ---- fake BleakClient for rpc.Flipper ----------------------------------------------------


class FakeBleakClient:
    """Enough of bleak.BleakClient for rpc.Flipper. Collects GATT writes, lets tests inject
    notification bytes, and can answer requests automatically through `responder`."""

    def __init__(self, mtu_size: int = 247) -> None:
        self.is_connected = True
        self.mtu_size = mtu_size
        self.writes: list[bytes] = []  # every GATT write, chunked exactly as sent
        self.requests: list[pb.Main] = []  # complete frames reassembled from the writes
        self.responder: Callable[[pb.Main], pb.Main | list[pb.Main] | None] | None = None
        self.write_error: Exception | None = None  # raised by the next write(s)
        self.notify_callback: Callable[[Any, bytearray], None] | None = None
        self.disconnected_callback: Callable[[Any], None] | None = None
        self.started_notify: list[str] = []
        self.stopped_notify: list[str] = []
        self.disconnect_calls = 0
        self._out = b""

    def attach(self, fz: rpc.Flipper) -> None:
        """Wire the callbacks Flipper.connect() would have registered with bleak."""
        self.notify_callback = fz._on_data
        self.disconnected_callback = fz._on_disconnect

    # bleak API used by rpc.py
    async def write_gatt_char(self, char: str, data: bytes, response: bool = True) -> None:
        if self.write_error is not None:
            raise self.write_error
        assert char == rpc.CHAR_HOST_TO_FLIPPER
        self.writes.append(bytes(data))
        self._out += bytes(data)
        msgs, self._out = parse_frames(self._out)
        for m in msgs:
            self.requests.append(m)
            if self.responder is not None:
                r = self.responder(m)
                if r is not None:
                    for resp in r if isinstance(r, list) else [r]:
                        asyncio.get_running_loop().call_soon(self.inject, frame(resp))
        await asyncio.sleep(0)  # a real GATT write suspends; let scheduled replies land

    async def start_notify(self, char: str, cb: Callable[[Any, bytearray], None]) -> None:
        self.started_notify.append(char)
        self.notify_callback = cb

    async def stop_notify(self, char: str) -> None:
        self.stopped_notify.append(char)

    async def disconnect(self) -> None:
        self.disconnect_calls += 1
        self.is_connected = False

    # test helpers
    def inject(self, data: bytes) -> None:
        """Deliver bytes as if the Flipper indicated them on the serial characteristic."""
        assert self.notify_callback is not None, "no notify callback attached"
        self.notify_callback(rpc.CHAR_FLIPPER_TO_HOST, bytearray(data))

    def drop_link(self) -> None:
        """The BLE link goes away: bleak flips is_connected and fires the callback."""
        self.is_connected = False
        assert self.disconnected_callback is not None
        self.disconnected_callback(self)


@pytest.fixture
def client() -> FakeBleakClient:
    return FakeBleakClient()


@pytest.fixture
async def fz(client: FakeBleakClient) -> rpc.Flipper:
    f = rpc.Flipper(client, SimpleNamespace(name="Flipper Test", address="00:11:22:33:44:55"))  # type: ignore[arg-type]
    client.attach(f)
    return f


# ---- fake rpc.Flipper for device.BridgeDevice ---------------------------------------------


class FakeFlipper:
    """Records what BridgeDevice asks of the Flipper and emits device events into on_event."""

    def __init__(self) -> None:
        self.client = SimpleNamespace(is_connected=True)
        self.device = SimpleNamespace(name="Flipper Test", address="00:11:22:33:44:55")
        self.on_event: Callable[[pb.Main], Any] | None = None
        self.on_disconnect: Callable[[Any], None] | None = None
        self.connect_outcomes: list[Exception | None] = []  # per rpc.Flipper.connect call; None = success
        self.calls: list[tuple] = []
        self.pushed: list[dict[str, str]] = []  # decoded app_data_exchange payloads
        self.app_start_outcomes: list[Exception | None] = []  # per call; None = success
        self.app_exit_outcomes: list[Exception | None] = []
        self.exchange_outcomes: list[Exception | None] = []
        self.auto_started = True  # emit APP_STARTED right after app_start
        self.connect_calls = 0
        self.close_calls = 0
        self.frame = bytes(1024)
        self.md5 = "d41d8cd98f00b204e9800998ecf8427e"
        self.files: dict[str, bytes] = {}  # SD card for storage_read; a missing path is NOT_EXIST
        self.read_outcomes: list[Exception | None] = []  # per storage_read call; None = normal

    @property
    def name(self) -> str:
        return self.device.name

    def app_starts(self) -> list[tuple]:
        return [c for c in self.calls if c[0] == "app_start"]

    # rpc.Flipper API used by device.py
    async def app_start(self, name: str, args: str = "") -> None:
        self.calls.append(("app_start", name, args))
        if self.app_start_outcomes:
            exc = self.app_start_outcomes.pop(0)
            if exc is not None:
                raise exc
        if self.auto_started:
            self.emit_app_state(True)

    locked = False  # app_lock_status: another app on screen

    async def app_lock_status(self) -> bool:
        self.calls.append(("app_lock_status",))
        return self.locked

    async def storage_list(self, path: str) -> list[dict]:
        self.calls.append(("storage_list", path))
        return [{"name": "TV.ir", "size": 120, "dir": False}, {"name": "old", "size": 0, "dir": True}]

    async def app_exit(self) -> None:
        self.calls.append(("app_exit",))
        if self.app_exit_outcomes:
            exc = self.app_exit_outcomes.pop(0)
            if exc is not None:
                raise exc

    async def app_data_exchange(self, data: bytes) -> None:
        self.calls.append(("app_data_exchange", bytes(data)))
        if self.exchange_outcomes:
            exc = self.exchange_outcomes.pop(0)
            if exc is not None:
                raise exc
        self.pushed.append(device.decode_reply(bytes(data)))

    async def close(self) -> None:
        self.close_calls += 1
        self.client.is_connected = False

    async def ping(self) -> float:
        self.calls.append(("ping",))
        return 1.5

    async def alert(self) -> None:
        self.calls.append(("alert",))

    async def request(self, m: pb.Main, timeout: float = 5.0) -> list[pb.Main]:
        kind = m.WhichOneof("content")
        self.calls.append(("request", kind))
        if kind == "gui_start_screen_stream_request":
            asyncio.get_running_loop().call_soon(self.emit_frame)
        return [m]

    async def storage_mkdir(self, path: str) -> None:
        self.calls.append(("storage_mkdir", path))

    async def storage_write(self, path: str, data: bytes, progress=None) -> None:
        self.calls.append(("storage_write", path, bytes(data)))
        self.files[path] = bytes(data)  # a later storage_read sees it, like the SD card

    async def storage_md5(self, path: str) -> str:
        self.calls.append(("storage_md5", path))
        return self.md5

    async def storage_delete(self, path: str, recursive: bool = False) -> None:
        self.calls.append(("storage_delete", path, recursive))
        self.files.pop(path, None)

    async def storage_read(self, path: str) -> bytes:
        self.calls.append(("storage_read", path))
        if self.read_outcomes:
            exc = self.read_outcomes.pop(0)
            if exc is not None:
                raise exc
        if path not in self.files:
            raise rpc.RpcError(pb.ERROR_STORAGE_NOT_EXIST, 1)
        return self.files[path]

    async def press(self, key: str, long: bool = False) -> None:
        self.calls.append(("press", key, long))

    # events from the device
    def drop_link(self) -> None:
        """The BLE link goes away by itself: is_connected flips and the callback fires."""
        self.client.is_connected = False
        if self.on_disconnect:
            self.on_disconnect(self)

    def emit_app_state(self, started: bool) -> None:
        assert self.on_event is not None
        m = pb.Main()
        m.app_state_response.state = 1 if started else 0
        self.on_event(m)

    def emit_reply(self, **fields: Any) -> None:
        """The bridge app answering a question (app_data_exchange_request)."""
        assert self.on_event is not None
        m = pb.Main()
        m.app_data_exchange_request.data = device.encode_message(fields)
        self.on_event(m)

    def emit_frame(self, data: bytes | None = None) -> None:
        assert self.on_event is not None
        m = pb.Main()
        m.gui_screen_frame.data = self.frame if data is None else data
        self.on_event(m)


class _FastAsyncio:
    """`asyncio` for device.py with sleep() reduced to a single yield: retries stay instant."""

    def __getattr__(self, name: str) -> Any:
        return getattr(asyncio, name)

    async def sleep(self, delay: float, result: Any = None) -> Any:
        await asyncio.sleep(0)
        return result


@pytest.fixture
def fake_fz(monkeypatch: pytest.MonkeyPatch) -> FakeFlipper:
    fake = FakeFlipper()

    async def connect(cls, address: str | None = None, scan_timeout: float = 10.0) -> FakeFlipper:
        fake.connect_calls += 1
        if fake.connect_outcomes:
            exc = fake.connect_outcomes.pop(0)
            if exc is not None:
                raise exc
        fake.client.is_connected = True  # a (re)connect hands back a live link
        return fake

    monkeypatch.setattr(rpc.Flipper, "connect", classmethod(connect))
    monkeypatch.setattr(device, "asyncio", _FastAsyncio())
    return fake


@pytest.fixture
def dev(fake_fz: FakeFlipper) -> device.BridgeDevice:
    return device.BridgeDevice()


async def until_pushed(
    fake: FakeFlipper, pred: Callable[[dict[str, str]], bool], timeout: float = 1.0
) -> dict[str, str]:
    """Wait for the first message pushed to the app that satisfies `pred`."""
    return await until(lambda: next((m for m in fake.pushed if pred(m)), None), timeout)
