"""Infrared: a lamp that shows what the agents do, and a remote that answers questions.

The owner maps things on the computer, in ir.json in the bridge's config folder:

    {"on": {"done": "Lamp:Green", "failed": "Lamp:Red", "question": "Lamp:Blue", "idle": "Lamp:Off"},
     "allow": ["Lamp:White"],
     "keys": {"ok": {"proto": "NEC", "addr": "04", "cmd": "08", "action": "approve"}}}

`on` maps a session event to a signal. `Lamp:Green` is the button `Green` of the remote the owner
saved with the Flipper's own Infrared app as /ext/infrared/Lamp.ir; the daemon reads that file over
the link, keeps the decoded signal (protocol, address, command) and sends it to the app as `op=ir`
when the event happens. `keys` maps a key of any remote (as the app decoded it, `op=irkey`) to an
action: answer the open question, dismiss it, or start a launch template.

Nothing is ever transmitted that ir.json does not name: with no file, or an empty one, the daemon
sends no `op=ir` at all. Validation is tolerant like launch.json: a bad entry is skipped with a
line in `problems`, and nothing here stops the daemon or raises out of a callback.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Callable, Coroutine, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from bridge import inputs, rpc
from bridge.inputs import InputError
from bridge.proto import flipper_pb2 as pb

log = logging.getLogger("bridge.ir")

FILE_NAME = "ir.json"
REMOTE_DIR = "/ext/infrared"
EVENTS = ("question", "done", "failed", "needs_you", "working", "idle")
DAEMON_OPS = ("ir_send", "ir_remotes", "ir_check", "ir_reload", "ir_learn")
WAIT_OPS = ("ir_learn",)  # ops that wait for the owner: dropped when their client hangs up

SEND_GAP_S = 1.0  # at most one signal per second; of those that arrive meanwhile the newest wins
SAME_GAP_S = 10.0  # the signal sent last is not sent again within this time
KEY_REPEAT_S = 1.5  # a held key (repeat frames) counts once per this time
LINK_WAIT_S = 15.0  # an event whose own row message is still bringing the link up waits this long
LINK_POLL_S = 0.25
REPEAT_MAX = 3  # `n` of op=ir
IR_FILE_MAX = 256 * 1024  # bytes of one .ir file that are read
SIGNALS_MAX = 256  # buttons kept per remote
REMOTES_MAX = 24  # remotes `ir_remotes` reads
KEYS_MAX = 64
REMOTE_NAME_MAX = 32
BUTTON_NAME_MAX = 32
PROTO_MAX = 16
VALUE_MAX = 0xFFFFFFFF  # address and command are at most four bytes
_REMOTE = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _.+-]*")
_PROTO = re.compile(r"[A-Za-z0-9_-]+")
_HEX_BYTE = re.compile(r"[0-9A-Fa-f]{2}")
_HEX = re.compile(r"(?:0[xX])?([0-9A-Fa-f]{1,8})")


class IrError(InputError):
    """A signal that cannot be sent or a mapping the owner must fix; one plain line."""


@dataclass(frozen=True)
class Signal:
    """One decoded signal: what `op=ir` carries and what `op=irkey` reports."""

    proto: str
    addr: int
    cmd: int

    def public(self) -> dict[str, str]:
        return {"proto": self.proto, "addr": hex_text(self.addr), "cmd": hex_text(self.cmd)}

    def wire(self, n: int = 1) -> dict[str, Any]:
        """The `op=ir` message for the app."""
        return {"op": "ir", **self.public(), "n": str(max(1, min(int(n), REPEAT_MAX)))}

    @property
    def ident(self) -> tuple[str, int, int]:
        """What two reports of the same key have in common (protocol names differ in case only)."""
        return (self.proto.upper(), self.addr, self.cmd)


def hex_text(value: int) -> str:
    """A number as the wire and ir.json hold it: upper-case hex, whole bytes, no prefix."""
    text = f"{value:X}"
    return text if len(text) % 2 == 0 else "0" + text


def parse_hex(value: object, what: str) -> int:
    """A wire or ir.json number: 1 to 8 hex digits, an optional 0x in front. Raises IrError."""
    m = _HEX.fullmatch(value.strip()) if isinstance(value, str) else None
    if m is None:
        raise IrError(f"{what} must be 1 to 8 hex digits")
    return int(m.group(1), 16)


def parse_proto(value: object) -> str:
    text = value.strip() if isinstance(value, str) else ""
    if not text or len(text) > PROTO_MAX or not _PROTO.fullmatch(text):
        raise IrError(f"protocol must be 1 to {PROTO_MAX} letters, digits, _ or -")
    return text


def parse_signal(proto: object, addr: object, cmd: object) -> Signal:
    """A signal from three text fields (a key the app decoded, or an entry of `keys`)."""
    return Signal(parse_proto(proto), parse_hex(addr, "address"), parse_hex(cmd, "command"))


def split_name(value: object) -> tuple[str, str]:
    """`Remote:Button` as (remote, button). The remote is a file name without folder and
    extension, so nothing but letters, digits, space and `_.+-`; the button is what the Infrared
    app called it. Raises IrError."""
    text = value.strip() if isinstance(value, str) else ""
    remote, sep, button = text.partition(":")
    remote, button = remote.strip(), button.strip()
    if not sep or not remote or not button:
        raise IrError(f"{text!r} is not Remote:Button (for example Lamp:Green)")
    if len(remote) > REMOTE_NAME_MAX or not _REMOTE.fullmatch(remote) or ".." in remote:
        raise IrError(f"remote name {remote!r} must be letters, digits, space or _.+- (no folder)")
    if len(button) > BUTTON_NAME_MAX or any(not 0x20 <= ord(c) <= 0x7E for c in button):
        raise IrError(f"button name {button!r} must be at most {BUTTON_NAME_MAX} printable characters")
    return remote, button


def signal_name(value: object) -> str:
    """`Remote:Button` normalised (spaces around the colon dropped). Raises IrError."""
    return ":".join(split_name(value))


def remote_path(remote: str) -> str:
    return f"{REMOTE_DIR}/{remote}.ir"


# ---- the Flipper's .ir file format -----------------------------------------------------------------


@dataclass
class Remote:
    """One saved remote: its decoded buttons, and the buttons that cannot be sent with why."""

    buttons: dict[str, Signal] = field(default_factory=dict)
    unsupported: dict[str, str] = field(default_factory=dict)

    def public(self) -> dict[str, Any]:
        return {
            "buttons": [{"name": n, **s.public()} for n, s in self.buttons.items()],
            "unsupported": [{"name": n, "why": why} for n, why in self.unsupported.items()],
        }


def _le_bytes(value: str, what: str) -> int:
    """`46 00 00 00`: one to four hex bytes, least significant first."""
    parts = value.split()
    if not 1 <= len(parts) <= 4 or any(not _HEX_BYTE.fullmatch(p) for p in parts):
        raise IrError(f"bad {what}")
    return int.from_bytes(bytes(int(p, 16) for p in parts), "little")


def parse_ir_file(data: bytes | str) -> Remote:
    """The buttons of a Flipper `.ir` file (text, `key: value` lines, one block per signal that
    starts at `name:`). A `parsed` signal becomes a Signal; a `raw` one, or one with a missing or
    malformed line, is listed in `unsupported` with the reason. The first of two buttons with one
    name wins. Never raises, whatever the bytes."""
    text = data.decode("utf-8", "replace") if isinstance(data, bytes | bytearray) else str(data)
    out = Remote()
    block: dict[str, str] = {}

    def flush() -> None:
        name = block.get("name", "")
        if not name or name in out.buttons or name in out.unsupported:
            return
        if len(out.buttons) + len(out.unsupported) >= SIGNALS_MAX:
            return
        try:
            kind = block.get("type", "")
            if kind == "raw":
                raise IrError("raw signal (not decoded), not supported")
            if kind != "parsed":
                raise IrError(f"unknown signal type {kind[:16]!r}" if kind else "no type line")
            out.buttons[name] = Signal(
                parse_proto(block.get("protocol")),
                _le_bytes(block.get("address", ""), "address"),
                _le_bytes(block.get("command", ""), "command"),
            )
        except IrError as e:
            out.unsupported[name] = str(e)

    for line in text[:IR_FILE_MAX].splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, _, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "name":
            flush()
            ok = 0 < len(value) <= BUTTON_NAME_MAX and all(0x20 <= ord(c) <= 0x7E for c in value)
            block = {"name": value} if ok else {}
        elif block and key in ("type", "protocol", "address", "command") and key not in block:
            block[key] = value[:64]
    flush()
    return out


# ---- ir.json -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Key:
    name: str
    signal: Signal
    action: str

    def public(self) -> dict[str, str]:
        return {**self.signal.public(), "action": self.action}


@dataclass
class Loaded:
    on: dict[str, str] = field(default_factory=dict)  # event -> "Remote:Button"
    allow: tuple[str, ...] = ()  # more signals that may be sent by name (flipper-bridge ir send, MCP)
    keys: dict[str, Key] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)

    def mapped(self) -> set[str]:
        """Every signal the owner named: the only ones that are ever transmitted."""
        return set(self.on.values()) | set(self.allow)

    def find_key(self, signal: Signal) -> Key | None:
        return next((k for k in self.keys.values() if k.signal.ident == signal.ident), None)


def parse_key(name: object, raw: object) -> Key:
    """One entry of `keys`, checked. Raises InputError with a message that names the field."""
    name = inputs.clean_name(name, "key name")
    if not isinstance(raw, dict):
        raise InputError("a key must be an object with proto, addr, cmd and action")
    signal = parse_signal(raw.get("proto"), raw.get("addr"), raw.get("cmd"))
    return Key(name, signal, inputs.parse_action(raw.get("action")))


def parse_file(data: object) -> Loaded:
    """ir.json's content, checked: bad entries are skipped, each with a line in `problems` and in
    the log. Never raises."""
    out = Loaded()
    if not isinstance(data, dict):
        out.problems.append("ir.json must hold an object")
        return _logged(out)
    on = data.get("on", {})
    if not isinstance(on, dict):
        out.problems.append("on must be an object (event -> Remote:Button)")
        on = {}
    for event, value in on.items():
        try:
            if event not in EVENTS:
                raise IrError(f"unknown event (known: {', '.join(EVENTS)})")
            out.on[event] = signal_name(value)
        except InputError as e:
            out.problems.append(f"on {str(event)[:24]!r} skipped: {e}")
    allow = data.get("allow", [])
    if not isinstance(allow, list):
        out.problems.append("allow must be a list of Remote:Button names")
        allow = []
    names: list[str] = []
    if len(allow) > KEYS_MAX:
        out.problems.append(f"allow entries after the first {KEYS_MAX} ignored")
    for value in allow[:KEYS_MAX]:
        try:
            names.append(signal_name(value))
        except InputError as e:
            out.problems.append(f"allow entry skipped: {e}")
    out.allow = tuple(dict.fromkeys(names))
    keys = data.get("keys", {})
    if not isinstance(keys, dict):
        out.problems.append("keys must be an object (name -> proto, addr, cmd, action)")
        keys = {}
    for name, raw in keys.items():
        try:
            if len(out.keys) >= KEYS_MAX:
                raise InputError(f"more than {KEYS_MAX} keys")
            key = parse_key(name, raw)
            same = out.find_key(key.signal)
            if same is not None:
                raise InputError(f"the same remote key as {same.name!r}")
            out.keys[key.name] = key
        except InputError as e:
            out.problems.append(f"key {str(name)[:24]!r} skipped: {e}")
    return _logged(out)


def _logged(out: Loaded) -> Loaded:
    for p in out.problems:
        log.warning("ir.json: %s", p)
    return out


def load(path: Path) -> Loaded:
    """The checked content of ir.json; empty when the file is missing. Never raises."""
    try:
        return parse_file(inputs.read_raw(path)) if path.exists() else Loaded()
    except Exception as e:
        log.warning("ir.json not loaded: %s", e)
        out = Loaded()
        out.problems.append(str(e))
        return out


def set_event(path: Path, event: str, signal: str | None) -> None:
    """Map `event` to `signal` in ir.json, or take the mapping away (signal=None). Raises
    InputError; the file is not touched then."""
    if event not in EVENTS:
        raise IrError(f"unknown event {event!r} (known: {', '.join(EVENTS)})")
    data = inputs.read_raw(path)
    on = inputs.raw_section(data, "on", dict, FILE_NAME)
    if signal is None:
        if event not in on:
            raise IrError(f"no signal is mapped to {event!r}")
        del on[event]
    else:
        on[event] = signal_name(signal)
    inputs.write_raw(path, data)


def set_key(path: Path, key: Key) -> bool:
    """Store a learned key under its name. True when it replaced a key of that name. Raises
    InputError (the same remote key under another name included); the file is not touched then."""
    data = inputs.read_raw(path)
    keys = inputs.raw_section(data, "keys", dict, FILE_NAME)
    for name, raw in keys.items():
        if name == key.name:
            continue
        try:
            other = parse_key(name, raw)
        except InputError:
            continue
        if other.signal.ident == key.signal.ident:
            raise IrError(f"this remote key is already {name!r}; remove that first")
    replaced = key.name in keys
    keys[key.name] = key.public()
    inputs.write_raw(path, data)
    return replaced


def remove_key(path: Path, name: str) -> None:
    data = inputs.read_raw(path)
    keys = inputs.raw_section(data, "keys", dict, FILE_NAME)
    if name not in keys:
        raise IrError(f"no key named {name!r}")
    del keys[name]
    inputs.write_raw(path, data)


# ---- session events ------------------------------------------------------------------------------


def _fleet(states: Iterable[str]) -> str:
    """What the sessions do together: a question waits, else one works, else they rest."""
    states = set(states)
    return "question" if "ask" in states else "working" if "running" in states else "rest"


def _shows_result(states: Iterable[str]) -> bool:
    return any(s in ("done", "failed") for s in states)


def derive_event(after: Mapping[str, str], sid: str, old: str, new: str, loud: bool) -> str | None:
    """The event one row change is, or None. `after` is every row's state after the change
    (sid -> state), `old` and `new` the changed row's state before and after ("" = no row), `loud`
    whether the message was not quiet.

    A change is at most one event. First the ones the Flipper itself signals, by the same rule:
    `question` (a question opened), `failed` / `done` / `needs_you` (a loud message with state
    failed / done / idle). Else the sessions as a whole: `working` when the change makes them work
    (at least one row runs, no question waits) and they did not before; `idle` when after it no
    row runs or asks and either one did before, or the last row that showed a result (done,
    failed) went away or back to idle."""
    if new == old and not loud:
        return None
    if new == "ask":
        return "question"
    if loud and new in ("failed", "done"):
        return new
    if loud and new == "idle":
        return "needs_you"
    before = {k: v for k, v in after.items() if k != sid}
    if old:
        before[sid] = old
    was, now = _fleet(before.values()), _fleet(after.values())
    if now == "working" and was != "working":
        return "working"
    if now == "rest" and (
        was != "rest" or (_shows_result(before.values()) and not _shows_result(after.values()))
    ):
        return "idle"
    return None


class RateLimiter:
    """At most one signal per SEND_GAP_S; of the signals that arrive inside the gap the newest
    wins; the signal sent last is not sent again within SAME_GAP_S."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self.clock = clock
        self._last: str | None = None
        self._last_at = float("-inf")
        self._pending: str | None = None

    def _repeat(self, name: str, now: float) -> bool:
        return name == self._last and now - self._last_at < SAME_GAP_S

    def ready(self) -> bool:
        """True when a signal may go out now."""
        return self.clock() - self._last_at >= SEND_GAP_S

    def sent(self, name: str) -> None:
        """A signal went out (also one the owner or an agent sent by hand)."""
        self._last, self._last_at = name, self.clock()

    def offer(self, name: str) -> float | None:
        """An event wants `name` sent. 0.0: send it now (it is recorded as sent). A positive
        number: it is held as the newest; call take() after that many seconds. None: nothing to
        do, because it is a repeat of the signal sent last (dropped), or because it took the place
        of a signal that was already held (the take() for that one is still to come)."""
        now = self.clock()
        if now - self._last_at >= SEND_GAP_S:
            self._pending = None
            if self._repeat(name, now):
                return None
            self.sent(name)
            return 0.0
        waiting = self._pending is not None
        self._pending = name
        return None if waiting else self._last_at + SEND_GAP_S - now

    def take(self) -> str | None:
        """The held signal when it may go out now (recorded as sent), else None."""
        name, self._pending = self._pending, None
        if name is None or self._repeat(name, self.clock()):
            return None
        self.sent(name)
        return name

    @property
    def held(self) -> str | None:
        return self._pending


# ---- the daemon's side ----------------------------------------------------------------------------


class Infrared:
    """Owns ir.json (read again when it changes), the remotes read from the Flipper, the rate
    limit and the learn. Every method is safe to call at any time; the callbacks (on_state,
    on_key) never raise."""

    def __init__(
        self,
        home: Path,
        dev: Callable[[], Any],
        launcher: Callable[[], Any],
        spawn: Callable[[Coroutine], None],
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Coroutine] = asyncio.sleep,
    ) -> None:
        self.path = Path(home) / FILE_NAME
        self._file = inputs.JsonFile(self.path)
        self._dev, self._launcher, self._spawn = dev, launcher, spawn
        self.clock, self.sleep = clock, sleep
        self.loaded = Loaded()
        self.limiter = RateLimiter(clock)
        self.remotes_cache: dict[str, Remote | str] = {}  # remote -> its buttons, or why it cannot be read
        self._warned: set[str] = set()  # signals already warned about: one line each, not one per event
        self.learners = inputs.Waiters()
        self._last_key: tuple[tuple[str, int, int], float] | None = None

    # -- ir.json

    def reload(self) -> Loaded:
        if self._file.changed():
            self.loaded = load(self.path) if self._file.exists else Loaded()
            self._warned.clear()
            log.info(
                "ir.json: %d event(s), %d key(s)%s",
                len(self.loaded.on),
                len(self.loaded.keys),
                f", {len(self.loaded.problems)} problem(s)" if self.loaded.problems else "",
            )
        return self.loaded

    def summary(self) -> dict[str, int]:
        """For the daemon's status: how much is mapped, nothing else."""
        loaded = self.reload()
        return {"ir_events": len(loaded.on), "ir_keys": len(loaded.keys)}

    # -- the remotes on the Flipper's SD card

    async def remote(self, name: str, fresh: bool = False) -> Remote:
        """The buttons of /ext/infrared/<name>.ir, read once and kept. fresh=True reads it again.
        Raises IrError saying exactly what is wrong."""
        if fresh or name not in self.remotes_cache:
            path = remote_path(name)
            try:
                data = await self._dev().storage_read(path, IR_FILE_MAX)
                self.remotes_cache[name] = parse_ir_file(data)
            except rpc.RpcError as e:
                if e.status != pb.ERROR_STORAGE_NOT_EXIST:
                    raise IrError(f"{path} not read: the Flipper said {e.name}") from None
                self.remotes_cache[name] = f"{path} is not on the Flipper"
            except Exception as e:  # no link: not a fact about the file, so it is not kept
                raise IrError(f"{path} not read: {e}") from None
        found = self.remotes_cache[name]
        if isinstance(found, str):
            raise IrError(found)
        return found

    async def resolve(self, name: str, fresh: bool = False) -> Signal:
        """The decoded signal `Remote:Button` names. Raises IrError: the file is missing, the
        button is missing, or it is a raw signal. fresh=True reads the file again when the kept
        copy does not have the button (the owner may have just saved it)."""
        remote_name, button = split_name(name)
        remote = await self.remote(remote_name)
        if fresh and button not in remote.buttons:
            remote = await self.remote(remote_name, fresh=True)
        if button in remote.buttons:
            return remote.buttons[button]
        if button in remote.unsupported:
            raise IrError(f"{remote_name}:{button} cannot be sent: {remote.unsupported[button]}")
        known = ", ".join(remote.buttons) or "none"
        raise IrError(f"{remote_path(remote_name)} has no button {button!r} (buttons: {known})")

    def _named(self, text: str) -> str:
        """The mapped signal a caller names: an event of `on` (`done`) or a `Remote:Button` that
        ir.json names. Raises IrError for anything else: nothing unmapped is ever sent."""
        loaded = self.reload()
        text = str(text or "").strip()
        if text in loaded.on:
            return loaded.on[text]
        name = signal_name(text)
        if name not in loaded.mapped():
            raise IrError(
                f"{name} is not in ir.json: map it first (`flipper-bridge ir on EVENT {name}`, or add it to the "
                "allow list). Nothing is sent that ir.json does not name"
            )
        return name

    # -- transmit

    def _link_ready(self) -> bool:
        dev = self._dev()
        return bool(
            getattr(dev, "connected", False)
            and getattr(dev, "app_running", False)
            and not getattr(dev, "in_use", False)
        )

    def on_state(self, sid: str, old: str, new: str, loud: bool) -> None:
        """BridgeDevice.on_state: a row's state was set. Sends the signal mapped to the event this
        is, inside the rate limit. Nothing happens without a mapping. Never raises."""
        try:
            loaded = self.reload()
            if not loaded.on:
                return
            states = {s: str(sess.get("state") or "") for s, sess in self._dev().sessions.items()}
            event = derive_event(states, sid, old, new, loud)
            name = loaded.on.get(event) if event else None
            if name is None:
                return
            if self._link_ready():
                self._offer(name, event)
            else:
                self._spawn(self._when_linked(name, event))
        except Exception as e:
            log.warning("ir: event for %s dropped: %r", sid, e)

    def _offer(self, name: str, event: str) -> None:
        wait = self.limiter.offer(name)
        log.debug("ir: event %s -> %s (%s)", event, name, "no send" if wait is None else f"in {wait:.1f}s")
        if wait == 0.0:
            self._spawn(self._transmit(name, event))
        elif wait:
            self._spawn(self._later(wait))

    async def _when_linked(self, name: str, event: str) -> None:
        """The link to the app is not up. The row message that made this event may be bringing it
        up right now (the first message after an idle disconnect): wait for that, at most
        LINK_WAIT_S. The event itself never connects, and with the link down there is no light
        change: it is dropped, not kept for later. Never raises."""
        try:
            for _ in range(int(LINK_WAIT_S / LINK_POLL_S)):
                await self.sleep(LINK_POLL_S)
                if self._link_ready():
                    self._offer(name, event)
                    return
            log.debug("ir: %s (%s) not sent: no link to the app", event, name)
        except Exception as e:
            log.warning("ir: event %s dropped: %r", event, e)

    async def _later(self, wait: float) -> None:
        await self.sleep(wait)
        name = self.limiter.take()
        if name is not None and self._link_ready():
            await self._transmit(name, "held")

    async def _transmit(self, name: str, why: str) -> None:
        """Send a mapped signal for an event. A signal that cannot be sent (file or button
        missing, raw) is one warning, not one per event. Never raises."""
        try:
            signal = await self.resolve(name)
            await self._dev().push(signal.wire())
            log.info("ir: sent %s (%s)", name, why)
        except IrError as e:
            if name not in self._warned:
                self._warned.add(name)
                log.warning("ir: %s is not sent: %s", name, e)
        except Exception as e:
            log.log(logging.DEBUG if isinstance(e, rpc.NotFound) else logging.WARNING, "ir: %s: %r", name, e)

    async def send(self, text: str, n: int = 1, source: str = "cli") -> dict[str, Any]:
        """Send a signal by name, for the owner (`flipper-bridge ir send`) or an agent (MCP): an event of `on`
        or a `Remote:Button` that ir.json names. Returns {"ok", "signal", "note"}; never raises:
        every refusal is ok=False with the reason."""
        name = str(text or "").strip()
        try:
            name = self._named(text)
            if not self.limiter.ready():
                raise IrError("too soon after the last signal (one per second)")
            signal = await self.resolve(name, fresh=True)
            dev = self._dev()
            if getattr(dev, "in_use", False):
                raise IrError("the Flipper is in use by another app")
            if inputs.link_off(dev):
                raise IrError(inputs.LINK_OFF)
            self.limiter.sent(name)
            await dev.push(signal.wire(n))
        except Exception as e:
            note = str(e) if isinstance(e, InputError) else f"not sent: {e}"
            log.warning("ir: %r asked by %s not sent: %s", name[:80], source, note)
            return {"ok": False, "signal": name[:80], "note": note}
        log.info("ir: sent %s (asked by %s)", name, source)
        return {"ok": True, "signal": name, "note": "Sent", **signal.public()}

    async def check(self, text: str) -> dict[str, Any]:
        """Is `Remote:Button` a signal that can be sent? Reads the file again. Never transmits."""
        try:
            name = signal_name(text)
            signal = await self.resolve(name, fresh=True)
        except InputError as e:
            return {"ok": False, "signal": str(text)[:80], "note": str(e)}
        return {"ok": True, "signal": name, "note": "Found", **signal.public()}

    async def remotes(self) -> dict[str, Any]:
        """The saved remotes on the Flipper with their buttons, read again from the SD card.
        {"remotes": {name: {buttons, unsupported}}, "problems": [...], "more": bool}."""
        try:
            entries = await self._dev().storage_list(REMOTE_DIR)
        except Exception as e:
            return {"remotes": {}, "problems": [f"{REMOTE_DIR} not listed: {e}"], "more": False}
        names = sorted(
            str(e.get("name"))[: -len(".ir")]
            for e in entries
            if isinstance(e, dict) and not e.get("dir") and str(e.get("name") or "").endswith(".ir")
        )
        out: dict[str, Any] = {}
        problems: list[str] = []
        for name in names[:REMOTES_MAX]:
            try:
                split_name(f"{name}:x")  # a file name this bridge can name
                out[name] = (await self.remote(name, fresh=True)).public()
            except IrError as e:
                problems.append(f"{name}: {e}")
        return {"remotes": out, "problems": problems, "more": len(names) > REMOTES_MAX}

    def forget_remotes(self) -> dict[str, Any]:
        """`flipper-bridge ir reload`: drop every remote read so far; each is read again when next needed."""
        n = len(self.remotes_cache)
        self.remotes_cache.clear()
        self._warned.clear()
        return {"forgotten": n}

    # -- the clicker

    async def learn(self, name: object, action: object, timeout: object = None) -> dict[str, Any]:
        """Wait for the next key the app decodes and store it in ir.json as `name` with `action`.
        Raises InputError for a bad name or action, a second learn, or a key that cannot be
        stored; returns {"ok": False, "note": "No key ..."} when none came in time."""
        key_name = inputs.clean_name(name, "key name")
        action_text = inputs.parse_action(action)
        wait = inputs.clean_wait(timeout)
        if inputs.link_off(self._dev()):
            raise InputError(inputs.LINK_OFF)
        signal = await self.learners.wait(wait, learn=True)
        if signal is None:
            return {"ok": False, "name": key_name, "note": f"No key in {wait:g} s"}
        try:
            replaced = set_key(self.path, Key(key_name, signal, action_text))
        except InputError as e:
            await self._notice(False, "Not stored")
            raise e
        log.info("ir: key %r learned as %s (%s)", key_name, action_text, signal.proto)
        await self._notice(True, f"Learned {key_name}")
        return {
            "ok": True,
            "name": key_name,
            "action": action_text,
            "replaced": replaced,
            **signal.public(),
            "note": "Learned",
        }

    def _held(self, signal: Signal) -> bool:
        """True for a repeat of the key seen last inside KEY_REPEAT_S (a held key)."""
        now = self.clock()
        last = self._last_key
        if last is not None and last[0] == signal.ident and now - last[1] < KEY_REPEAT_S:
            return True
        self._last_key = (signal.ident, now)
        return False

    async def on_key(self, proto: str, addr: str, cmd: str) -> None:
        """`op=irkey` from the app: a learn takes the key; else its action from ir.json runs. A
        key that is not in the table is ignored silently. Never raises."""
        try:
            try:
                signal = parse_signal(proto, addr, cmd)
            except IrError as e:
                log.info("ir: malformed key from the device ignored: %s", e)
                return
            if self._held(signal):
                return
            if self.learners.deliver(signal, learn=True):
                return
            key = self.reload().find_key(signal)
            if key is None:
                log.debug("ir: unknown key %s ignored", signal.proto)
                return
            ok, note = self._act(key.action)
            log.info("ir: key %r (%s): %s", key.name, key.action, note)
            await self._notice(ok, note)
        except Exception as e:
            log.warning("ir: key from the device dropped: %r", e)

    def _act(self, action: str) -> tuple[bool, str]:
        """Run one action; (ok, the notice for the device)."""
        dev = self._dev()
        if action.startswith("launch:"):
            name = action[len("launch:") :]
            r = self._launcher().run(name, "ir")
            return bool(r["ok"]), f"Started {name}" if r["ok"] else str(r["note"])
        if action == "deny":
            return (
                (True, "Dismissed") if dev.answer_open(-1, "ir") is not None else (False, "No open question")
            )
        index = 0 if action == "approve" else int(action.rsplit(":", 1)[1]) - 1
        label = dev.answer_open(index, "ir")
        if label is None:
            return False, "Nothing to approve" if action == "approve" else f"No option {index + 1} to pick"
        return True, "Approved" if action == "approve" else f"Picked {label}"

    async def _notice(self, ok: bool, note: str) -> None:
        """`op=irdone`: what a key did, for the device to show. Best effort."""
        try:
            await self._dev().push({"op": "irdone", "ok": "1" if ok else "0", "note": inputs.note_text(note)})
        except Exception as e:
            log.debug("ir: notice %r not shown: %r", note, e)

    # -- the daemon socket

    async def dispatch(self, op: str, req: dict) -> object:
        """The daemon socket ops in DAEMON_OPS."""
        if op == "ir_send":
            n = req.get("n")
            n = n if isinstance(n, int) and not isinstance(n, bool) else 1
            return await self.send(str(req.get("signal") or ""), n, str(req.get("source") or "cli"))
        if op == "ir_check":
            return await self.check(str(req.get("signal") or ""))
        if op == "ir_remotes":
            return await self.remotes()
        if op == "ir_reload":
            return self.forget_remotes()
        if op == "ir_learn":
            return await self.learn(req.get("name"), req.get("action"), req.get("timeout"))
        raise ValueError(f"unknown op {op!r}")


# ---- what the MCP tools call --------------------------------------------------------------------


class IrOps(Protocol):
    async def ir_send(self, signal: str) -> dict: ...
    async def ir_remotes(self) -> dict: ...


class LocalIr:
    """IrOps inside the daemon."""

    def __init__(self, infrared: Infrared) -> None:
        self.infrared = infrared

    async def ir_send(self, signal: str) -> dict:
        return await self.infrared.send(signal, 1, "mcp")

    async def ir_remotes(self) -> dict:
        return await self.infrared.remotes()


class DaemonIr:
    """IrOps for the stdio MCP server: forwards to the daemon socket."""

    async def ir_send(self, signal: str) -> dict:
        from bridge import client

        return await client.request("ir_send", wait=60, signal=signal, source="mcp")

    async def ir_remotes(self) -> dict:
        from bridge import client

        return await client.request("ir_remotes", wait=120)
