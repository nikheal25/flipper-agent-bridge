"""Flipper Zero protobuf RPC over Bluetooth LE (stock firmware, no custom code on the device).

One persistent BleakClient, varint-delimited PB.Main frames, requests matched by command_id,
multi-part responses reassembled on has_next. Unsolicited messages (an app pushing data back,
app state changes) go to `on_event`.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from bleak import BleakClient, BleakScanner
from bleak.backends.device import BLEDevice
from bleak.exc import BleakError

from bridge.proto import flipper_pb2 as pb

# Flipper BLE serial service (targets/f7/ble_glue/services/serial_service_uuid.inc)
SERIAL_SERVICE = "8fe5b3d5-2e7f-4a98-2a48-7acc60fe0000"
CHAR_FLIPPER_TO_HOST = "19ed82ae-ed21-4c9d-4145-228e61fe0000"  # indicate
CHAR_HOST_TO_FLIPPER = "19ed82ae-ed21-4c9d-4145-228e62fe0000"  # write
CHAR_FLOW_CONTROL = "19ed82ae-ed21-4c9d-4145-228e63fe0000"
CHAR_RPC_STATE = "19ed82ae-ed21-4c9d-4145-228e64fe0000"

CONFIG_PATH = Path(
    os.environ.get("FZ_CONFIG", Path.home() / ".config" / "flipper-agent-bridge" / "config.json")
)

DEFAULT_TIMEOUT = 5.0
CONNECT_TIMEOUT = 15.0
CLOSE_TIMEOUT = 10.0  # for each step of close(): a step that hangs must not keep the link
MAX_WRITE_CHUNK = 200  # bytes per GATT write, also capped at MTU-3
STORAGE_CHUNK = 512  # bytes of file data per Storage.Write message

STATUS_NAME = {v: k for k, v in pb.CommandStatus.items()}

log = logging.getLogger("bridge.rpc")

# why a scan finds nothing: one text for the NotFound error, `flipper-bridge scan` and the daemon's status
NOT_ADVERTISING_HINT = (
    "The Flipper is not advertising. Usual causes: Bluetooth is off on the Flipper, the phone's "
    "Flipper app holds the connection, the Flipper is out of range, or it needs a reboot. "
    "qFlipper over USB does not matter."
)


class BridgeError(Exception):
    """Base class for everything this module raises."""


class NotFound(BridgeError):
    """No Flipper advertising nearby."""


class Disconnected(BridgeError):
    """The BLE link dropped; every pending request was failed."""


class Timeout(BridgeError):
    def __init__(self, command_id: int, seconds: float):
        super().__init__(f"command {command_id} got no reply in {seconds:.1f}s")
        self.command_id = command_id


class RpcError(BridgeError):
    def __init__(self, status: int, command_id: int):
        self.status = status
        self.name = STATUS_NAME.get(status, f"UNKNOWN_{status}")
        self.command_id = command_id
        super().__init__(f"{self.name} ({status}) for command {command_id}")

    @property
    def busy(self) -> bool:
        return self.status in (pb.ERROR_BUSY, pb.ERROR_APP_SYSTEM_LOCKED)


def load_config() -> dict[str, Any]:
    """Saved address and name. A missing, unreadable, or non-object file is an empty config."""
    try:
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        log.warning("ignoring %s: %s", CONFIG_PATH, e)
        return {}
    if not isinstance(cfg, dict):
        log.warning("ignoring %s: not a JSON object", CONFIG_PATH)
        return {}
    return cfg


def write_private(path: Path, text: str) -> None:
    """Replace a file in one step (a reader never sees half of it), owner-only (0600). The
    temporary file is made new, so one left behind by a crash, or a link put in its place, never
    lends it its mode or its target. A new folder is owner-only too. Raises OSError."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_name(path.name + ".tmp")
    tmp.unlink(missing_ok=True)
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def save_config(cfg: dict[str, Any]) -> None:
    """Owner-only, replaced in one step: a reader (the daemon at start, the command line) never sees half a file."""
    write_private(CONFIG_PATH, json.dumps(cfg, indent=2))


def _varint(v: int) -> bytes:
    out = bytearray()
    while v > 0x7F:
        out.append((v & 0x7F) | 0x80)
        v >>= 7
    out.append(v)
    return bytes(out)


@dataclass
class _Pending:
    future: asyncio.Future
    parts: list[pb.Main] = field(default_factory=list)
    started: float = field(default_factory=time.monotonic)


async def find_flipper(address: str | None = None, timeout: float = 10.0) -> BLEDevice:
    """Find a Flipper by saved address (fast) or by scanning for a name starting with 'Flipper'."""
    if address:
        dev = await BleakScanner.find_device_by_address(address, timeout=timeout)
        if dev:
            return dev
    found: asyncio.Future[BLEDevice] = asyncio.get_running_loop().create_future()

    def on_adv(dev: BLEDevice, _adv) -> None:
        if not found.done() and dev.name and dev.name.startswith("Flipper"):
            found.set_result(dev)

    async with BleakScanner(detection_callback=on_adv):
        try:
            return await asyncio.wait_for(found, timeout)
        except TimeoutError:
            raise NotFound(f"no Flipper found. {NOT_ADVERTISING_HINT}") from None


class Flipper:
    """A connected Flipper. Use `async with Flipper.connect() as fz:`."""

    def __init__(self, client: BleakClient, device: BLEDevice):
        self.client = client
        self.device = device
        self.on_event: Callable[[pb.Main], Awaitable[None] | None] | None = None
        # called with this Flipper when the link goes away, whoever closed it
        self.on_disconnect: Callable[[Flipper], None] | None = None
        self._next_id = 1
        self._rx = bytearray()
        self._pending: dict[int, _Pending] = {}
        self._send_lock = asyncio.Lock()
        self._loop = asyncio.get_running_loop()

    # ---- lifecycle -----------------------------------------------------------------

    @classmethod
    async def connect(
        cls, address: str | None = None, scan_timeout: float = 10.0, remember: bool = True
    ) -> Flipper:
        """Find the Flipper and connect. remember=False leaves config.json alone (uninstall: it
        must not write the file it is about to remove, nor make one where there was none)."""
        cfg = load_config()
        saved = cfg.get("address")
        device = await find_flipper(
            address or (saved if isinstance(saved, str) else None), timeout=scan_timeout
        )
        self = cls(None, device)  # type: ignore[arg-type]
        self.client = BleakClient(device, timeout=CONNECT_TIMEOUT, disconnected_callback=self._on_disconnect)
        try:
            await self.client.connect()
            await self.client.start_notify(CHAR_FLIPPER_TO_HOST, self._on_data)
        except BaseException:
            # a half-made link must not stay open: a connected Flipper stops advertising, so a
            # leaked client would hide it from the next scan
            with contextlib.suppress(Exception):
                await self.client.disconnect()
            raise
        if remember and (cfg.get("address"), cfg.get("name")) != (device.address, device.name):
            cfg.update({"address": device.address, "name": device.name})
            try:
                save_config(cfg)
            except OSError as e:  # the link is up: an unwritable file must not leak it
                log.warning("address not saved to %s: %s", CONFIG_PATH, e)
        return self

    async def close(self) -> None:
        """Let go of the link. Never raises. The disconnect runs whatever stop_notify did: a link
        left open here stays open in the system, and a connected Flipper does not advertise, so
        the next scan would not find it."""
        if not self.client.is_connected:
            return
        try:
            await asyncio.wait_for(self.client.stop_notify(CHAR_FLIPPER_TO_HOST), CLOSE_TIMEOUT)
        except Exception as e:
            log.info("close: stop_notify failed: %r", e)
        try:
            await asyncio.wait_for(self.client.disconnect(), CLOSE_TIMEOUT)
        except Exception as e:
            log.warning("close: disconnect failed, the link may still be open: %r", e)

    async def __aenter__(self) -> Flipper:
        return self

    async def __aexit__(self, *exc) -> None:
        await self.close()

    @property
    def name(self) -> str:
        return self.device.name or "Flipper"

    # ---- wire ----------------------------------------------------------------------

    def _on_disconnect(self, _client: BleakClient) -> None:
        for p in self._pending.values():
            if not p.future.done():
                p.future.set_exception(Disconnected("Bluetooth link dropped"))
        self._pending.clear()
        self._rx.clear()
        if self.on_disconnect:
            try:
                self.on_disconnect(self)
            except Exception:
                log.exception("on_disconnect failed")

    def _on_data(self, _char, data: bytearray) -> None:
        self._rx.extend(data)
        while True:
            length, shift, i = 0, 0, 0
            while i < len(self._rx):
                b = self._rx[i]
                length |= (b & 0x7F) << shift
                shift += 7
                i += 1
                if not b & 0x80:
                    break
                if shift > 35:
                    break
            else:
                return  # varint incomplete
            if shift > 35 or length > (1 << 20):  # garbage: drop the buffer, fail callers, resync
                self._rx.clear()
                for p in list(self._pending.values()):
                    if not p.future.done():
                        p.future.set_exception(Disconnected("corrupt frame from the Flipper"))
                self._pending.clear()
                return
            if len(self._rx) < i + length:
                return  # frame incomplete
            payload = bytes(self._rx[i : i + length])
            del self._rx[: i + length]
            msg = pb.Main()
            try:
                msg.ParseFromString(payload)
            except Exception:
                continue
            self._dispatch(msg)

    def _dispatch(self, msg: pb.Main) -> None:
        p = self._pending.get(msg.command_id)
        if p is None:
            if self.on_event:
                try:
                    r = self.on_event(msg)
                except Exception:  # a failing handler must not stall the frames after this one
                    log.exception("event handler failed")
                    return
                if asyncio.iscoroutine(r):
                    self._loop.create_task(r)
            return
        p.parts.append(msg)
        if msg.has_next:
            return
        del self._pending[msg.command_id]
        if not p.future.done():
            p.future.set_result(p.parts)

    def _new_id(self) -> int:
        cid = self._next_id
        self._next_id = cid + 1 if cid < 0x7FFFFFFF else 1
        return cid

    async def _write(self, msg: pb.Main) -> None:
        data = msg.SerializeToString()
        frame = _varint(len(data)) + data
        chunk = max(20, min(self.client.mtu_size - 3, MAX_WRITE_CHUNK))
        async with self._send_lock:
            for i in range(0, len(frame), chunk):
                await self.client.write_gatt_char(CHAR_HOST_TO_FLIPPER, frame[i : i + chunk], response=True)

    async def request(self, msg: pb.Main, timeout: float = DEFAULT_TIMEOUT) -> list[pb.Main]:
        """Send one request, return all response parts (has_next reassembled). Raises RpcError on bad status."""
        if not self.client.is_connected:
            raise Disconnected("not connected")
        cid = self._new_id()
        msg.command_id = cid
        pending = _Pending(self._loop.create_future())
        self._pending[cid] = pending
        try:
            await self._write(msg)
            parts = await asyncio.wait_for(pending.future, timeout)
        except TimeoutError:
            raise Timeout(cid, timeout) from None
        except BleakError as e:
            raise Disconnected(f"write failed: {e}") from None
        finally:
            self._pending.pop(cid, None)
        last = parts[-1]
        if last.command_status != pb.OK:
            raise RpcError(last.command_status, cid)
        return parts

    # ---- system --------------------------------------------------------------------

    async def ping(self, payload: bytes = b"") -> float:
        """Round trip in milliseconds."""
        m = pb.Main()
        m.system_ping_request.data = payload
        t0 = time.monotonic()
        await self.request(m)
        return (time.monotonic() - t0) * 1000

    async def device_info(self) -> dict[str, str]:
        m = pb.Main()
        m.system_device_info_request.SetInParent()
        parts = await self.request(m, timeout=10.0)
        return {p.system_device_info_response.key: p.system_device_info_response.value for p in parts}

    async def protobuf_version(self) -> tuple[int, int]:
        m = pb.Main()
        m.system_protobuf_version_request.SetInParent()
        r = (await self.request(m))[-1].system_protobuf_version_response
        return r.major, r.minor

    async def alert(self) -> None:
        """Stock LED + vibration + beep alert. Zero device code."""
        m = pb.Main()
        m.system_play_audiovisual_alert_request.SetInParent()
        await self.request(m)

    # ---- storage -------------------------------------------------------------------

    async def storage_list(self, path: str) -> list[dict[str, Any]]:
        m = pb.Main()
        m.storage_list_request.path = path
        parts = await self.request(m, timeout=10.0)
        return [
            {"name": f.name, "size": f.size, "dir": f.type == 1}
            for p in parts
            for f in p.storage_list_response.file
        ]

    async def storage_stat(self, path: str) -> dict[str, Any] | None:
        m = pb.Main()
        m.storage_stat_request.path = path
        try:
            f = (await self.request(m))[-1].storage_stat_response.file
        except RpcError as e:
            if e.status == pb.ERROR_STORAGE_NOT_EXIST:
                return None
            raise
        return {"size": f.size, "dir": f.type == 1}

    async def storage_read(self, path: str) -> bytes:
        m = pb.Main()
        m.storage_read_request.path = path
        parts = await self.request(m, timeout=30.0)
        return b"".join(p.storage_read_response.file.data for p in parts)

    async def storage_write(
        self, path: str, data: bytes, progress: Callable[[int, int], None] | None = None
    ) -> None:
        """Multi-part write: every part shares one command_id, has_next on all but the last."""
        cid = self._new_id()
        pending = _Pending(self._loop.create_future())
        self._pending[cid] = pending
        total = len(data) or 1
        try:
            sent = 0
            first = True
            while first or sent < len(data):
                first = False
                end = min(sent + STORAGE_CHUNK, len(data))
                m = pb.Main()
                m.command_id = cid
                m.has_next = end < len(data)
                m.storage_write_request.path = path
                m.storage_write_request.file.data = data[sent:end]
                await self._write(m)
                sent = end
                if progress:
                    progress(sent, total)
                if pending.future.done():
                    break  # the Flipper already answered (an error)
            parts = await asyncio.wait_for(pending.future, 30.0)
        except TimeoutError:
            raise Timeout(cid, 30.0) from None
        except BleakError as e:
            raise Disconnected(f"write failed: {e}") from None
        finally:
            self._pending.pop(cid, None)
        if parts[-1].command_status != pb.OK:
            raise RpcError(parts[-1].command_status, cid)

    async def storage_mkdir(self, path: str) -> None:
        m = pb.Main()
        m.storage_mkdir_request.path = path
        try:
            await self.request(m)
        except RpcError as e:
            if e.status != pb.ERROR_STORAGE_EXIST:
                raise

    async def storage_delete(self, path: str, recursive: bool = False) -> None:
        m = pb.Main()
        m.storage_delete_request.path = path
        m.storage_delete_request.recursive = recursive
        try:
            await self.request(m)
        except RpcError as e:
            if e.status != pb.ERROR_STORAGE_NOT_EXIST:
                raise

    async def storage_md5(self, path: str) -> str:
        m = pb.Main()
        m.storage_md5sum_request.path = path
        return (await self.request(m, timeout=30.0))[-1].storage_md5sum_response.md5sum

    # ---- apps ----------------------------------------------------------------------

    async def app_start(self, name: str, args: str = "") -> None:
        """Start an app by id or .fap path. Raises RpcError(ERROR_APP_SYSTEM_LOCKED) if another app is open."""
        m = pb.Main()
        m.app_start_request.name = name
        m.app_start_request.args = args
        await self.request(m, timeout=10.0)

    async def app_exit(self) -> None:
        m = pb.Main()
        m.app_exit_request.SetInParent()
        await self.request(m)

    async def app_lock_status(self) -> bool:
        m = pb.Main()
        m.app_lock_status_request.SetInParent()
        return (await self.request(m))[-1].app_lock_status_response.locked

    async def app_data_exchange(self, data: bytes) -> None:
        """Push bytes to the running RPC-aware app (our bridge app). Needs the app started by us."""
        m = pb.Main()
        m.app_data_exchange_request.data = data
        await self.request(m)

    async def press(self, key: str, long: bool = False) -> None:
        """Inject a button press into the Flipper GUI (same mechanism as the phone app's remote)."""
        from bridge.proto import gui_pb2

        keys = {"up": 0, "down": 1, "right": 2, "left": 3, "ok": 4, "back": 5}
        k = keys[key.lower()]
        for t in (
            (gui_pb2.PRESS, gui_pb2.LONG if long else gui_pb2.SHORT, gui_pb2.RELEASE)
            if long
            else (gui_pb2.PRESS, gui_pb2.SHORT, gui_pb2.RELEASE)
        ):
            m = pb.Main()
            m.gui_send_input_event_request.key = k
            m.gui_send_input_event_request.type = t
            await self.request(m)
