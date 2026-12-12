"""rpc.Flipper over a fake BleakClient: framing, matching, errors, multi-part writes, key presses."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest
from bleak.exc import BleakError
from conftest import FakeBleakClient, auto_ok, err, frame, ok, until

from bridge import rpc
from bridge.proto import flipper_pb2 as pb
from bridge.proto import gui_pb2

# ---- framing -----------------------------------------------------------------------------


def test_varint_encoding():
    assert rpc._varint(0) == b"\x00"
    assert rpc._varint(1) == b"\x01"
    assert rpc._varint(127) == b"\x7f"
    assert rpc._varint(128) == b"\x80\x01"
    assert rpc._varint(300) == b"\xac\x02"
    assert rpc._varint(16384) == b"\x80\x80\x01"


@pytest.mark.parametrize(
    "mtu,chunk", [(247, 200), (103, 100), (10, 20)], ids=["cap-200", "mtu-3", "floor-20"]
)
async def test_request_is_varint_framed_and_chunked(fz, client: FakeBleakClient, mtu, chunk):
    client.mtu_size = mtu
    client.responder = auto_ok
    payload = bytes(range(256)) * 2  # 512 bytes: bigger than any single GATT write
    await fz.ping(payload)

    (req,) = client.requests
    assert req.command_id == 1
    assert req.system_ping_request.data == payload
    body = req.SerializeToString()
    assert len(body) > 127  # a two-byte varint prefix is actually exercised
    expected = rpc._varint(len(body)) + body
    assert b"".join(client.writes) == expected
    full, rem = divmod(len(expected), chunk)
    assert [len(w) for w in client.writes] == [chunk] * full + ([rem] if rem else [])


async def test_frame_split_across_notifications(fz, client: FakeBleakClient):
    task = asyncio.create_task(fz.ping())
    await until(lambda: client.requests)
    data = frame(ok(1))
    client.inject(data[:1])  # just the length varint
    await asyncio.sleep(0)
    assert not task.done()
    client.inject(data[1:3])  # part of the body
    await asyncio.sleep(0)
    assert not task.done()
    client.inject(data[3:])
    assert isinstance(await asyncio.wait_for(task, 1), float)


async def test_two_frames_in_one_notification(fz, client: FakeBleakClient):
    t1 = asyncio.create_task(fz.ping())
    t2 = asyncio.create_task(fz.ping())
    await until(lambda: len(client.requests) == 2)
    client.inject(frame(ok(1)) + frame(ok(2)))
    await asyncio.wait_for(asyncio.gather(t1, t2), 1)
    assert fz._pending == {}


async def test_undecodable_payload_is_skipped(fz, client: FakeBleakClient):
    task = asyncio.create_task(fz.ping())
    await until(lambda: client.requests)
    client.inject(rpc._varint(1) + b"\x08" + frame(ok(1)))  # b"\x08" is not a valid PB.Main
    await asyncio.wait_for(task, 1)


def test_new_id_wraps_before_overflowing_int32(client):
    async def go():
        f = rpc.Flipper(client, None)  # type: ignore[arg-type]
        f._next_id = 0x7FFFFFFF
        assert f._new_id() == 0x7FFFFFFF
        assert f._new_id() == 1

    asyncio.run(go())


# ---- matching ----------------------------------------------------------------------------


async def test_responses_are_matched_by_command_id_not_order(fz, client: FakeBleakClient):
    t1 = asyncio.create_task(fz.protobuf_version())
    t2 = asyncio.create_task(fz.app_lock_status())
    await until(lambda: len(client.requests) == 2)
    assert [m.command_id for m in client.requests] == [1, 2]

    r2 = ok(2)
    r2.app_lock_status_response.locked = True
    r1 = ok(1)
    r1.system_protobuf_version_response.major = 0
    r1.system_protobuf_version_response.minor = 23
    client.inject(frame(r2))  # second request answered first
    client.inject(frame(r1))
    assert await asyncio.wait_for(t2, 1) is True
    assert await asyncio.wait_for(t1, 1) == (0, 23)
    assert fz._pending == {}


async def test_unsolicited_messages_go_to_on_event(fz, client: FakeBleakClient):
    events: list[pb.Main] = []
    fz.on_event = events.append
    task = asyncio.create_task(fz.ping())
    await until(lambda: client.requests)

    ev = pb.Main()  # command_id 0: the app pushing state
    ev.app_state_response.state = 1
    client.inject(frame(ev))
    client.inject(frame(ok(99)))  # an id nobody is waiting on
    await asyncio.sleep(0)
    assert not task.done()

    client.inject(frame(ok(1)))
    await asyncio.wait_for(task, 1)
    assert [(m.command_id, m.WhichOneof("content")) for m in events] == [
        (0, "app_state_response"),
        (99, "empty"),
    ]


async def test_async_on_event_is_scheduled_as_task(fz, client: FakeBleakClient):
    got: asyncio.Queue[str] = asyncio.Queue()

    async def on_event(m: pb.Main) -> None:
        await got.put(m.WhichOneof("content"))

    fz.on_event = on_event
    ev = pb.Main()
    ev.app_data_exchange_request.data = b"id=req_1\nindex=0\n"
    client.inject(frame(ev))
    assert await asyncio.wait_for(got.get(), 1) == "app_data_exchange_request"


async def test_has_next_parts_are_reassembled(fz, client: FakeBleakClient):
    def responder(req: pb.Main):
        p1 = ok(req.command_id, has_next=True)
        f = p1.storage_list_response.file.add()
        f.name, f.size, f.type = "a.txt", 3, 0
        p2 = ok(req.command_id)
        f = p2.storage_list_response.file.add()
        f.name, f.type = "dir", 1
        return [p1, p2]

    client.responder = responder
    assert await fz.storage_list("/ext") == [
        {"name": "a.txt", "size": 3, "dir": False},
        {"name": "dir", "size": 0, "dir": True},
    ]
    assert fz._pending == {}


async def test_device_info_and_storage_read_join_parts(fz, client: FakeBleakClient):
    def responder(req: pb.Main):
        if req.WhichOneof("content") == "system_device_info_request":
            p1 = ok(req.command_id, has_next=True)
            p1.system_device_info_response.key, p1.system_device_info_response.value = (
                "hardware_name",
                "Flipper",
            )
            p2 = ok(req.command_id)
            p2.system_device_info_response.key, p2.system_device_info_response.value = (
                "firmware_version",
                "1.0",
            )
            return [p1, p2]
        p1 = ok(req.command_id, has_next=True)
        p1.storage_read_response.file.data = b"hello "
        p2 = ok(req.command_id)
        p2.storage_read_response.file.data = b"world"
        return [p1, p2]

    client.responder = responder
    assert await fz.device_info() == {"hardware_name": "Flipper", "firmware_version": "1.0"}
    assert await fz.storage_read("/ext/x") == b"hello world"


async def test_last_part_status_decides(fz, client: FakeBleakClient):
    client.responder = lambda req: [
        ok(req.command_id, has_next=True),
        err(req.command_id, pb.ERROR_STORAGE_INTERNAL),
    ]
    with pytest.raises(rpc.RpcError) as ei:
        await fz.storage_list("/ext")
    assert ei.value.name == "ERROR_STORAGE_INTERNAL"


# ---- errors ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "status,name,busy",
    [
        (pb.ERROR_APP_SYSTEM_LOCKED, "ERROR_APP_SYSTEM_LOCKED", True),
        (pb.ERROR_BUSY, "ERROR_BUSY", True),
        (pb.ERROR_INVALID_PARAMETERS, "ERROR_INVALID_PARAMETERS", False),
        (pb.ERROR_APP_NOT_RUNNING, "ERROR_APP_NOT_RUNNING", False),
        (pb.ERROR_STORAGE_NOT_EXIST, "ERROR_STORAGE_NOT_EXIST", False),
    ],
)
async def test_non_ok_status_raises_rpc_error(fz, client: FakeBleakClient, status, name, busy):
    client.responder = lambda req: err(req.command_id, status)
    with pytest.raises(rpc.RpcError) as ei:
        await fz.app_start("/ext/apps/Tools/x.fap", "RPC")
    e = ei.value
    assert (e.status, e.name, e.busy, e.command_id) == (status, name, busy, 1)
    assert name in str(e) and f"({status})" in str(e)
    assert fz._pending == {}


def test_rpc_error_unknown_status_name():
    e = rpc.RpcError(999, 7)
    assert e.name == "UNKNOWN_999" and e.status == 999 and not e.busy
    assert str(e) == "UNKNOWN_999 (999) for command 7"


async def test_timeout_when_nothing_answers(fz, client: FakeBleakClient):
    m = pb.Main()
    m.system_ping_request.data = b""
    with pytest.raises(rpc.Timeout) as ei:
        await fz.request(m, timeout=0.05)
    assert ei.value.command_id == 1
    assert "command 1" in str(ei.value)
    assert fz._pending == {}
    assert len(client.requests) == 1


async def test_link_drop_fails_pending_and_future_requests(fz, client: FakeBleakClient):
    task = asyncio.create_task(fz.ping())
    await until(lambda: client.requests)
    client.drop_link()
    with pytest.raises(rpc.Disconnected, match="link dropped"):
        await task
    assert fz._pending == {}
    with pytest.raises(rpc.Disconnected, match="not connected"):
        await fz.ping()


async def test_write_failure_is_reported_as_disconnected(fz, client: FakeBleakClient):
    client.write_error = BleakError("boom")
    with pytest.raises(rpc.Disconnected, match="write failed"):
        await fz.ping()
    assert fz._pending == {}


@pytest.mark.parametrize(
    "garbage",
    [b"\x80" * 6, rpc._varint(1 << 21) + b"\x00"],
    ids=["varint-never-ends", "length-over-1MiB"],
)
async def test_corrupt_frame_fails_callers_and_resyncs(fz, client: FakeBleakClient, garbage):
    task = asyncio.create_task(fz.ping())
    await until(lambda: client.requests)
    client.inject(garbage)
    with pytest.raises(rpc.Disconnected, match="corrupt frame"):
        await task
    assert bytes(fz._rx) == b"" and fz._pending == {}
    # the link itself is still up: the next request works
    client.responder = auto_ok
    assert isinstance(await fz.ping(), float)


async def test_close_stops_notify_and_disconnects(fz, client: FakeBleakClient):
    await fz.close()
    assert client.stopped_notify == [rpc.CHAR_FLIPPER_TO_HOST]
    assert client.disconnect_calls == 1
    await fz.close()  # already down: nothing more, no error
    assert client.disconnect_calls == 1


async def test_close_disconnects_even_when_stop_notify_fails(fz, client: FakeBleakClient):
    """A link left open stays open in the system, and a connected Flipper does not advertise:
    the next scan would never find it."""

    async def stop_notify(char: str) -> None:
        raise rpc.BleakError("notify is not active")

    client.stop_notify = stop_notify  # type: ignore[method-assign]
    await fz.close()
    assert client.disconnect_calls == 1 and not client.is_connected


def test_name_falls_back_when_device_has_none(client):
    from types import SimpleNamespace

    async def go():
        assert rpc.Flipper(client, SimpleNamespace(name=None, address="x")).name == "Flipper"  # type: ignore[arg-type]
        assert rpc.Flipper(client, SimpleNamespace(name="Flipper Abc", address="x")).name == "Flipper Abc"  # type: ignore[arg-type]

    asyncio.run(go())


# ---- storage -----------------------------------------------------------------------------


async def test_storage_write_multipart_shares_one_command_id(fz, client: FakeBleakClient):
    client.responder = lambda req: None if req.has_next else ok(req.command_id)
    data = bytes(1100)
    progress: list[tuple[int, int]] = []
    await fz.storage_write("/ext/f.bin", data, progress=lambda s, t: progress.append((s, t)))

    reqs = client.requests
    assert len(reqs) == 3
    assert len({m.command_id for m in reqs}) == 1
    assert [m.has_next for m in reqs] == [True, True, False]
    assert [len(m.storage_write_request.file.data) for m in reqs] == [512, 512, 76]
    assert all(m.storage_write_request.path == "/ext/f.bin" for m in reqs)
    assert b"".join(m.storage_write_request.file.data for m in reqs) == data
    assert progress == [(512, 1100), (1024, 1100), (1100, 1100)]
    assert fz._pending == {}


async def test_storage_write_empty_file_is_one_part(fz, client: FakeBleakClient):
    client.responder = auto_ok
    await fz.storage_write("/ext/empty", b"")
    (req,) = client.requests
    assert req.has_next is False and req.storage_write_request.file.data == b""


async def test_storage_write_stops_when_flipper_errors_early(fz, client: FakeBleakClient):
    client.responder = lambda req: err(req.command_id, pb.ERROR_STORAGE_DENIED)
    with pytest.raises(rpc.RpcError) as ei:
        await fz.storage_write("/ext/f", bytes(2000))
    assert ei.value.name == "ERROR_STORAGE_DENIED"
    assert len(client.requests) == 1  # aborted after the first part, no point sending the rest
    assert fz._pending == {}


async def test_storage_helpers_swallow_expected_statuses(fz, client: FakeBleakClient):
    client.responder = lambda req: err(req.command_id, pb.ERROR_STORAGE_NOT_EXIST)
    assert await fz.storage_stat("/ext/missing") is None
    await fz.storage_delete("/ext/missing", recursive=True)  # no raise
    assert client.requests[-1].storage_delete_request.recursive is True
    client.responder = lambda req: err(req.command_id, pb.ERROR_STORAGE_EXIST)
    await fz.storage_mkdir("/ext/apps/Tools")  # no raise
    client.responder = lambda req: err(req.command_id, pb.ERROR_STORAGE_DENIED)
    with pytest.raises(rpc.RpcError):
        await fz.storage_mkdir("/ext/apps/Tools")


async def test_storage_stat_and_md5(fz, client: FakeBleakClient):
    def responder(req: pb.Main):
        r = ok(req.command_id)
        if req.WhichOneof("content") == "storage_stat_request":
            r.storage_stat_response.file.size = 42
            r.storage_stat_response.file.type = 0
        else:
            r.storage_md5sum_response.md5sum = "abc"
        return r

    client.responder = responder
    assert await fz.storage_stat("/ext/f") == {"size": 42, "dir": False}
    assert await fz.storage_md5("/ext/f") == "abc"


# ---- gui -----------------------------------------------------------------------------------


def _events(client: FakeBleakClient) -> list[tuple[int, int]]:
    return [
        (m.gui_send_input_event_request.key, m.gui_send_input_event_request.type) for m in client.requests
    ]


async def test_press_sends_press_short_release(fz, client: FakeBleakClient):
    client.responder = auto_ok
    await fz.press("ok")
    assert _events(client) == [
        (gui_pb2.OK, gui_pb2.PRESS),
        (gui_pb2.OK, gui_pb2.SHORT),
        (gui_pb2.OK, gui_pb2.RELEASE),
    ]
    assert _events(client) == [(4, 0), (4, 2), (4, 1)]  # the wire values the firmware expects
    assert [m.command_id for m in client.requests] == [1, 2, 3]  # three separate requests


async def test_press_long_uses_long_type(fz, client: FakeBleakClient):
    client.responder = auto_ok
    await fz.press("Back", long=True)
    assert _events(client) == [
        (gui_pb2.BACK, gui_pb2.PRESS),
        (gui_pb2.BACK, gui_pb2.LONG),
        (gui_pb2.BACK, gui_pb2.RELEASE),
    ]


@pytest.mark.parametrize(
    "key,code", [("up", 0), ("down", 1), ("right", 2), ("left", 3), ("ok", 4), ("back", 5)]
)
async def test_press_key_codes(fz, client: FakeBleakClient, key, code):
    client.responder = auto_ok
    await fz.press(key.upper())
    assert {k for k, _ in _events(client)} == {code}


async def test_press_unknown_key_sends_nothing(fz, client: FakeBleakClient):
    with pytest.raises(KeyError):
        await fz.press("fire")
    assert client.writes == []


@pytest.mark.parametrize(
    "payload",
    [b"\xff", b"{", b"[]", b"null", b'"nope"', b"1"],
    ids=["bad-utf8", "truncated", "array", "null", "string", "number"],
)
def test_corrupt_config_is_treated_as_empty(tmp_path, monkeypatch, payload):
    path = tmp_path / "config.json"
    path.write_bytes(payload)
    monkeypatch.setattr(rpc, "CONFIG_PATH", path)
    assert rpc.load_config() == {}


def test_config_path_that_is_not_a_file_is_treated_as_empty(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    path.mkdir()
    monkeypatch.setattr(rpc, "CONFIG_PATH", path)
    assert rpc.load_config() == {}


def test_missing_config_is_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(rpc, "CONFIG_PATH", tmp_path / "config.json")
    assert rpc.load_config() == {}


def test_config_object_is_returned(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    path.write_text('{"address": "AA:BB", "name": "Flipper"}\n')
    monkeypatch.setattr(rpc, "CONFIG_PATH", path)
    assert rpc.load_config() == {"address": "AA:BB", "name": "Flipper"}


async def test_app_calls_carry_their_fields(fz, client: FakeBleakClient):
    client.responder = auto_ok
    await fz.app_start("/ext/apps/Tools/agent_bridge.fap", "RPC")
    await fz.app_data_exchange(b"op=show\n")
    await fz.alert()
    kinds = [m.WhichOneof("content") for m in client.requests]
    assert kinds == [
        "app_start_request",
        "app_data_exchange_request",
        "system_play_audiovisual_alert_request",
    ]
    assert client.requests[0].app_start_request.name == "/ext/apps/Tools/agent_bridge.fap"
    assert client.requests[0].app_start_request.args == "RPC"
    assert client.requests[1].app_data_exchange_request.data == b"op=show\n"


async def test_link_drop_calls_on_disconnect(fz, client: FakeBleakClient):
    seen = []
    fz.on_disconnect = seen.append
    client.drop_link()
    assert seen == [fz]
    fz.on_disconnect = lambda _fz: 1 / 0  # a failing callback must not break bleak's
    client.drop_link()


async def test_connect_closes_a_half_made_link(monkeypatch, tmp_path):
    """start_notify fails after the link is up: the client is disconnected, not leaked (a
    connected Flipper stops advertising, so a leaked client hides it from every later scan)."""
    made: list[FakeBleakClient] = []

    class HalfClient(FakeBleakClient):
        def __init__(self, device, timeout=None, disconnected_callback=None) -> None:
            super().__init__()
            made.append(self)

        async def connect(self) -> None:
            self.is_connected = True

        async def start_notify(self, char, cb) -> None:
            raise rpc.BleakError("notify failed")

    async def find(address=None, timeout=10.0):
        return SimpleNamespace(name="Flipper Test", address="00:11:22:33:44:55")

    monkeypatch.setattr(rpc, "BleakClient", HalfClient)
    monkeypatch.setattr(rpc, "find_flipper", find)
    monkeypatch.setattr(rpc, "CONFIG_PATH", tmp_path / "config.json")
    with pytest.raises(rpc.BleakError):
        await rpc.Flipper.connect()
    assert made[0].disconnect_calls == 1 and not (tmp_path / "config.json").exists()


def test_not_found_names_the_usual_causes():
    hint = rpc.NOT_ADVERTISING_HINT
    assert all(w in hint for w in ("Bluetooth is off", "phone", "out of range", "reboot", "qFlipper"))


async def test_a_failing_event_handler_does_not_stall_the_next_frames(fz, client: FakeBleakClient, caplog):
    seen: list[int] = []

    def on_event(m: pb.Main) -> None:
        seen.append(m.command_id)
        if m.command_id == 7:
            raise KeyError("title")

    fz.on_event = on_event
    task = asyncio.create_task(fz.ping())
    await until(lambda: client.requests)
    client.inject(frame(ok(7)) + frame(ok(8)) + frame(ok(1)))  # one notification, three frames
    await asyncio.wait_for(task, 1)
    assert seen == [7, 8] and "event handler failed" in caplog.text


class _Linked(FakeBleakClient):
    made: list[_Linked] = []

    def __init__(self, device, timeout=None, disconnected_callback=None) -> None:
        super().__init__()
        self.made.append(self)

    async def connect(self) -> None:
        self.is_connected = True


def _connect_with(monkeypatch, tmp_path, seen: list) -> None:
    async def find(address=None, timeout=10.0):
        seen.append(address)
        return SimpleNamespace(name="Flipper Test", address="00:11:22:33:44:55")

    _Linked.made = []
    monkeypatch.setattr(rpc, "BleakClient", _Linked)
    monkeypatch.setattr(rpc, "find_flipper", find)
    monkeypatch.setattr(rpc, "CONFIG_PATH", tmp_path / "config.json")


async def test_connect_saves_the_address_owner_only_and_only_when_it_changed(monkeypatch, tmp_path):
    seen: list = []
    _connect_with(monkeypatch, tmp_path, seen)
    cfg = tmp_path / "config.json"
    cfg.write_text('{"address": 42, "idle_disconnect_s": 0}')  # a hand-edited file
    await rpc.Flipper.connect()
    assert seen == [None]  # an address that is not text is not used
    assert rpc.load_config() == {
        "address": "00:11:22:33:44:55",
        "idle_disconnect_s": 0,
        "name": "Flipper Test",
    }
    assert cfg.stat().st_mode & 0o777 == 0o600 and not (tmp_path / "config.json.tmp").exists()
    cfg.write_text(cfg.read_text() + "\n")  # the user's own formatting stays: no rewrite
    await rpc.Flipper.connect()
    assert seen[-1] == "00:11:22:33:44:55" and cfg.read_text().endswith("}\n")


async def test_connect_keeps_the_link_when_the_address_cannot_be_saved(monkeypatch, tmp_path, caplog):
    """An unwritable config.json must not turn a made link into a failed attempt that leaks it
    (a connected Flipper stops advertising)."""
    _connect_with(monkeypatch, tmp_path, [])

    def boom(cfg) -> None:
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(rpc, "save_config", boom)
    fz = await rpc.Flipper.connect()
    assert fz.client is _Linked.made[0] and _Linked.made[0].disconnect_calls == 0
    assert "address not saved" in caplog.text
