"""What the hardware inputs share (infrared keys in bridge/ir.py, NFC tags in bridge/tags.py).

The device sends facts (a tag's UID, a decoded remote key). The tables that say what a fact means
are JSON files in the bridge's config folder, read with the same tolerance as launch.json: a bad
entry is skipped with a line in `problems`, the rest work, and nothing here stops the daemon.
"""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from typing import Any

from bridge import rpc
from bridge.launch import NAME_MAX as TEMPLATE_NAME_MAX
from bridge.launch import NOTE_MAX, note_text

__all__ = [
    "NAME_MAX",
    "NOTE_MAX",
    "WAIT_DEFAULT_S",
    "InputError",
    "JsonFile",
    "Waiters",
    "clean_name",
    "clean_wait",
    "note_text",
    "parse_action",
    "read_raw",
    "write_raw",
]

NAME_MAX = 24  # a tag's or a key's name
WAIT_DEFAULT_S = 30.0  # how long a learn waits for the tap or the key
WAIT_MIN_S, WAIT_MAX_S = 1.0, 120.0
OPTIONS_MAX = 4  # options of a question on the device
_OPTION = re.compile(r"option:([1-9])")


class InputError(ValueError):
    """A table entry or an edit the owner must fix; the message is one plain line."""


LINK_OFF = "the link is off: run `flipper-bridge connect`"


def link_off(dev: object) -> bool:
    """The owner turned the link off (`flipper-bridge disconnect`): no tap or key can arrive, so
    a wait for one must not sit out its whole timeout."""
    return bool(getattr(dev, "paused", False))


def clean_name(value: object, what: str = "name") -> str:
    """A tag's or key's name: 1 to NAME_MAX printable ASCII characters. Raises InputError."""
    if not isinstance(value, str) or not value.strip():
        raise InputError(f"{what} is missing")
    name = value.strip()
    if len(name) > NAME_MAX:
        raise InputError(f"{what} {name!r} is longer than {NAME_MAX} characters")
    if any(not 0x20 <= ord(c) <= 0x7E for c in name):
        raise InputError(f"{what} {name!r} must be printable ASCII")
    return name


def clean_wait(value: object, default: float = WAIT_DEFAULT_S) -> float:
    """Seconds a learn or a wait may take, pulled into WAIT_MIN_S..WAIT_MAX_S; `default` for
    anything that is not a number."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return default
    if value != value:  # NaN
        return default
    return max(WAIT_MIN_S, min(float(value), WAIT_MAX_S))


def parse_action(value: object, launch: bool = True) -> str:
    """What a remote key does: `approve` (the first option of the open question), `deny` (dismiss
    it), `option:N` (N = 1..4) or `launch:<template>`. Returns it normalised. Raises InputError."""
    if not isinstance(value, str) or not value.strip():
        raise InputError("action is missing")
    text = value.strip()
    if text in ("approve", "deny"):
        return text
    m = _OPTION.fullmatch(text)
    if m and int(m.group(1)) <= OPTIONS_MAX:
        return text
    if launch and text.startswith("launch:"):
        return "launch:" + template_name(text[len("launch:") :])
    known = "approve, deny, option:1..4" + (" or launch:<template>" if launch else "")
    raise InputError(f"unknown action {text!r} ({known})")


def template_name(value: object) -> str:
    """The template a `launch:` action names, as launch.json would hold it. Raises InputError."""
    name = value.strip() if isinstance(value, str) else ""
    if not name:
        raise InputError("launch: needs a template name")
    if len(name) > TEMPLATE_NAME_MAX or "|" in name or any(not 0x20 <= ord(c) <= 0x7E for c in name):
        raise InputError(f"{name!r} is not a template name")
    return name


# ---- the JSON files ------------------------------------------------------------------------------


def read_raw(path: Path) -> dict:
    """The file as written, for an edit; {} when there is none. Raises InputError when the file
    is there but is not a JSON object, so an edit never overwrites what it cannot read."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeError) as e:
        raise InputError(f"{path}: {getattr(e, 'strerror', None) or e}") from None
    try:
        data = json.loads(text)
    except (ValueError, RecursionError) as e:
        raise InputError(f"{path} is not valid JSON ({e}); fix it by hand first") from None
    if not isinstance(data, dict):
        raise InputError(f"{path} must hold a JSON object; fix it by hand first")
    return data


def write_raw(path: Path, data: dict) -> None:
    """Replace the file in one step (a reader never sees half a file); owner-only."""
    try:
        rpc.write_private(path, json.dumps(data, indent=2) + "\n")
    except OSError as e:
        raise InputError(f"{path} not written: {e.strerror or e}") from None


def raw_section(data: dict, key: str, kind: type, file_name: str) -> Any:
    """`data[key]` for an edit, created empty when missing. Raises InputError when it is there with
    the wrong type."""
    section = data.setdefault(key, kind())
    if not isinstance(section, kind):
        raise InputError(f"{key} in {file_name} has the wrong type; fix it by hand first")
    return section


class JsonFile:
    """One table file that is read again when it changed on disk (or appeared, or went away)."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._stamp: tuple[int, int] | None = None  # (mtime_ns, size) when last read

    def changed(self) -> bool:
        """True once after every change of the file; a missing file that stays missing is no change."""
        try:
            st = self.path.stat()
            stamp: tuple[int, int] | None = (st.st_mtime_ns, st.st_size)
        except OSError:
            stamp = None
        if stamp == self._stamp:
            return False
        self._stamp = stamp
        return True

    @property
    def exists(self) -> bool:
        return self._stamp is not None


# ---- waiting for the next input (learn, wait for a tap) ---------------------------------------------


class Waiters:
    """Calls that wait for the next input of one kind. While one waits, the daemon hands it the
    next tag or key instead of running that input's action. At most one `learn` waits at a time
    (two would store the same input under two names); any number of plain waits may."""

    def __init__(self) -> None:
        self._waiting: list[tuple[asyncio.Future, bool]] = []  # (future, is a learn)

    def pending(self, learn: bool | None = None) -> int:
        return sum(1 for fut, is_learn in self._waiting if not fut.done() and learn in (None, is_learn))

    async def wait(self, timeout: float, learn: bool = False) -> Any:
        """The next delivered value, or None when none came in `timeout` seconds. Raises
        InputError for a second learn. A cancelled wait (the asker hung up) is forgotten."""
        if learn and self.pending(learn=True):
            raise InputError("another learn is waiting; let it finish first")
        entry = (asyncio.get_running_loop().create_future(), learn)
        self._waiting.append(entry)
        try:
            return await asyncio.wait_for(entry[0], timeout)
        except TimeoutError:
            return None
        finally:
            if entry in self._waiting:
                self._waiting.remove(entry)

    def deliver(self, value: Any, learn: bool | None = None) -> int:
        """Hand `value` to every waiter (learn=True/False: only that kind); how many got it."""
        n = 0
        for entry in list(self._waiting):
            fut, is_learn = entry
            if learn is not None and is_learn != learn:
                continue
            self._waiting.remove(entry)
            if not fut.done():
                fut.set_result(value)
                n += 1
        return n
