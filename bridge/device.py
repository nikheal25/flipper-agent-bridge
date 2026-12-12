"""One Flipper, one app, one link: the state machine the daemon drives.

Keeps the BLE connection, makes sure the Agent Bridge app is running on the device, pushes
messages to it, and matches button answers back to the question that asked.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import time
import unicodedata
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from bridge import rpc
from bridge.proto import flipper_pb2 as pb

log = logging.getLogger("bridge.device")

FAP_REMOTE = "/ext/apps/Tools/agent_bridge.fap"
APP_DATA_DIR = "/ext/apps_data/agent_bridge"  # the app's settings, messages and log on the SD card
APP_GONE_WAIT_S = 1.0  # between closing the app and deleting its file
# the app to upload: the build in a clone (fap/dist, the newest), else the copy the package ships
_FAP_BUILT = Path(__file__).resolve().parent.parent / "fap" / "dist" / "agent_bridge.fap"
_FAP_PACKAGED = Path(__file__).resolve().parent / "assets" / "agent_bridge.fap"
FAP_LOCAL = _FAP_BUILT if _FAP_BUILT.exists() else _FAP_PACKAGED
# the app's own log on the SD card (fap/bridge_log.h): rotated to log.1.txt at 16 KB
DEVICE_LOG = "/ext/apps_data/agent_bridge/log.txt"
DEVICE_LOG_OLD = "/ext/apps_data/agent_bridge/log.1.txt"
DEVICE_SETTINGS = "/ext/apps_data/agent_bridge/settings.txt"  # the app's settings file (see docs/running.md)
DEVICE_MESSAGES = "/ext/apps_data/agent_bridge/messages.txt"  # the Queue tab's canned messages, one per line
DEVICE_FILES = {
    "settings": (DEVICE_SETTINGS, 1024),
    "messages": (DEVICE_MESSAGES, 768),
}  # name -> path, max read
SEND_TEXT_MAX = 60  # a canned message (CANNED_LEN on the device)
BADGE_OPTION = "Tap badge"  # the one option of a badge question (docs/hardware.md)
# close_app: the presses (key, long) that walk another app back to the desktop, tried in order
# until no app is open. Back then Left answers an "Exit?" dialog; the next Back leaves the menu.
# One long Back near the end is for an app that only closes that way.
_BACK, _LEFT = ("back", False), ("left", False)
CLOSE_KEYS = (_BACK, _LEFT, _BACK) * 3 + (("back", True), _BACK, _LEFT)
CLOSE_SETTLE_S = 1.5  # how long an app may take to close after a press, checked CLOSE_POLLS times
CLOSE_POLLS = 5

META_MAX = 32
BODY_MAX = 600  # characters of a body (BODY_LEN on the device): the whole answer of a turn
TITLE_MAX = 60
SESSIONS_MAX = 8  # rows the app keeps; the oldest goes first
STATES = ("idle", "running", "ask", "done", "failed")

# keys for the session tabs (Feed, Stats, Subs, Info): all optional, sanitised here, sticky per session
CTX_PCT_MAX = 100
MODEL_MAX = 12
TURNS_MAX = 9999
SUBS_MAX = 4  # names sent; subn carries the full count
SUB_NAME_MAX = 16
SUBN_MAX = 99
SUBDONE_MAX = 3  # finished subagents shown per session, newest first
SUBDONE_ENTRY_MAX = 120  # one "<type>: <final text>" entry, escapes included
MSG_EVENTS = ("tool", "task", "subagent", "subagent_done", "session")  # the `ev` key the device knows
PLAN_PCT_MAX = 100
COST_MAX = 12  # "$12.34"
TOK_MAX = 8  # "5.7k"
CWD_MAX = 96  # the agent's working directory (Info tab)
RESET_MAX = 8  # "2h13m": time until a plan window resets
BROWSE_MAX = 16  # entries per browser page (BROWSE_MAX on the device)
BROWSE_NAME_MAX = 24
BROWSE_TEXT_MAX = 600  # the head of a file shown on the device
# the link. A connect attempt is one scan (up to 20 s: by saved address, then by name). The first
# attempt after the link was up, or was closed on purpose, is patient: FIRST_TRIES scans, because
# a Flipper takes up to ~20 s to advertise again after a disconnect. After a failed attempt the
# Flipper is "away": the next scan waits RETRY_DELAYS_S (by number of failures, the last one
# repeats) and until then every caller fails at once instead of scanning again.
FIRST_TRIES = 2
FIRST_TRY_PAUSE_S = 2
RETRY_DELAYS_S = (2, 4, 8, 16, 30)
# what a notify client may send: the Stats tab (plan5h / plan7d / cost come from the status line)
# and the Feed title's token count (tok, the turn's output tokens from the transcript)
HOST_KEYS = (
    "ctx_pct",
    "model",
    "turns",
    "subs",
    "subn",
    "plan5h",
    "plan7d",
    "cost",
    "tok",
    "cwd",
    "reset5h",
    "reset7d",
)
# every tab key the app keeps per session: HOST_KEYS plus `subdone`, which only the daemon produces
# (from SubagentStop); all sticky here and on the app
TAB_KEYS = (*HOST_KEYS, "subdone")
CLEARABLE = ("subs", "subdone")  # sent even when empty: `subs=` / `subdone=` clear the list on the app
DELTA_KEYS = ("subdone",)  # long and sticky on the app: sent only when it changed
_PUNCT = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u2026": "...",
        "\u2022": "*",
        "\u2192": "->",
        "\u00a0": " ",
    }
)


def encode_message(fields: dict[str, Any]) -> bytes:
    lines = []
    for k, v in fields.items():
        if v is None or (v == "" and k not in CLEARABLE):
            continue
        if isinstance(v, list | tuple):
            v = "|".join(str(x).replace("|", "/") for x in v)
        lines.append(f"{k}={str(v).replace(chr(10), '\\n')}")
    return ("\n".join(lines) + "\n").encode(errors="replace")  # a lone surrogate must not cost the message


def cut_utf8(text: str, limit: int) -> str:
    """text cut to at most `limit` bytes of UTF-8, never inside a character: the app cuts a field
    by bytes (BODY_LEN, TITLE_LEN), so a cut by characters would lose the tail of a non-ASCII
    text on the device."""
    data = text.encode(errors="replace")
    return text if len(data) <= limit else data[:limit].decode(errors="ignore")


def decode_reply(data: bytes) -> dict[str, str]:
    return dict(line.split("=", 1) for line in data.decode(errors="replace").splitlines() if "=" in line)


# ---- sanitising the tab keys (the app sanitises again; neither side ever trusts the other) ----


def _ascii(text: str) -> str:
    """Printable ASCII only: curly quotes and dashes mapped, accents dropped, anything else a space."""
    text = unicodedata.normalize("NFKD", text.translate(_PUNCT))
    return "".join(c if 0x20 <= ord(c) <= 0x7E else ("" if unicodedata.combining(c) else " ") for c in text)


def clean_int(v: object, hi: int) -> int | None:
    """An int clamped to 0..hi; None for anything that is not a finite number (bools included)."""
    if isinstance(v, bool) or not isinstance(v, int | float | str):
        return None
    try:
        n = v if isinstance(v, int) else int(float(v))
    except (ValueError, OverflowError):
        return None
    return max(0, min(hi, n))


def clean_text(v: object, limit: int) -> str:
    """Printable ASCII on one line, no pipes, whitespace collapsed, <= limit chars; '' for non-strings."""
    if not isinstance(v, str):
        return ""
    return " ".join(_ascii(v).replace("|", " ").split())[:limit].rstrip()


def _escaped_lines(v: object, limit: int, pipes: bool = True) -> str:
    """Printable ASCII lines (blank ones dropped) joined by a literal backslash-n, the app's line
    break, <= limit chars including the escapes; pipes=False turns '|' into spaces. '' for non-strings."""
    if not isinstance(v, str):
        return ""
    text = v.replace("\r\n", "\n").replace("\r", "\n")
    if not pipes:
        text = text.replace("|", " ")
    lines = (" ".join(_ascii(line).split()) for line in text.split("\n"))
    out = "\\n".join(line for line in lines if line)[:limit]
    return out.rstrip("\\ ")  # never end on half an escape


def clean_subdone_entry(v: object) -> str:
    """One finished subagent ("<type>: <final text>") for `subdone`: line breaks as a literal
    backslash-n, no pipes, <= SUBDONE_ENTRY_MAX chars; '' for non-strings."""
    return _escaped_lines(v, SUBDONE_ENTRY_MAX, pipes=False)


def clean_subdone(v: object) -> str | None:
    """Finished subagents for `subdone`, newest first: at most SUBDONE_MAX entries cleaned by
    clean_subdone_entry, joined by '|'. '' (clears) for an empty list, None for anything that is not
    a list or a string (a string is split on '|')."""
    if isinstance(v, str):
        entries: list = v.split("|")
    elif isinstance(v, list | tuple):
        entries = list(v)
    else:
        return None
    cleaned = (clean_subdone_entry(e) for e in entries if isinstance(e, str))
    return "|".join([e for e in cleaned if e][:SUBDONE_MAX])


def clean_subs(v: object) -> str | None:
    """Running subagent names for `subs`: at most SUBS_MAX, each printable ASCII without pipes and
    <= SUB_NAME_MAX chars, joined by '|'. '' (clears) for an empty list, None for anything that is not
    a list or a string."""
    if isinstance(v, str):
        names: list = v.split("|")
    elif isinstance(v, list | tuple):
        names = list(v)
    else:
        return None
    cleaned = (clean_text(n, SUB_NAME_MAX) for n in names if isinstance(n, str))
    return "|".join([n for n in cleaned if n][:SUBS_MAX])


def clean_host_keys(raw: dict[str, Any]) -> dict[str, Any]:
    """The tab keys of one request, sanitised. A missing or malformed key is left out, so the session
    keeps its previous value; only `subs` and `subdone` can be cleared (empty list or string). Never
    raises."""
    out: dict[str, Any] = {}
    try:
        for key, hi in (
            ("ctx_pct", CTX_PCT_MAX),
            ("turns", TURNS_MAX),
            ("subn", SUBN_MAX),
            ("plan5h", PLAN_PCT_MAX),
            ("plan7d", PLAN_PCT_MAX),
        ):
            n = clean_int(raw.get(key), hi)
            if n is not None:
                out[key] = n
        model = clean_text(raw.get("model"), MODEL_MAX)
        if model:
            out["model"] = model
        cost = clean_text(raw.get("cost"), COST_MAX)
        if cost:
            out["cost"] = cost
        tok = clean_text(raw.get("tok"), TOK_MAX)
        if tok:
            out["tok"] = tok
        cwd = clean_text(raw.get("cwd"), CWD_MAX)
        if cwd:
            out["cwd"] = cwd
        for key in ("reset5h", "reset7d"):
            left = clean_text(raw.get(key), RESET_MAX)
            if left:
                out[key] = left
        subs = clean_subs(raw.get("subs"))
        if subs is not None:
            out["subs"] = subs
            shown = len(subs.split("|")) if subs else 0
            out["subn"] = max(out.get("subn", shown), shown)  # never fewer than the names listed
        subdone = clean_subdone(raw.get("subdone"))
        if subdone is not None:
            out["subdone"] = subdone
    except Exception as e:  # a bad key must never cost the message
        log.warning("dropping malformed tab keys: %r", e)
        return {}
    return {k: out[k] for k in TAB_KEYS if k in out}


async def _read_if_present(fz: rpc.Flipper, path: str) -> bytes:
    """A file's bytes, b"" if it does not exist. Retries briefly while the app has it open to append."""
    attempt = 0
    while True:
        try:
            return await fz.storage_read(path)
        except rpc.RpcError as e:
            if e.status == pb.ERROR_STORAGE_NOT_EXIST:
                return b""
            if e.status != pb.ERROR_STORAGE_ALREADY_OPEN or attempt == 2:
                raise
            attempt += 1
            await asyncio.sleep(0.2)


async def read_device_log(fz: rpc.Flipper, max_bytes: int = 8192, rotated: bool = False) -> str:
    """The app's log from the SD card, oldest line first: the last max_bytes (0 = everything) of
    log.txt. rotated=True puts log.1.txt in front when log.txt alone is shorter than max_bytes (or
    always, for max_bytes=0). A cut tail starts on a whole line. Missing files read as empty."""
    data = await _read_if_present(fz, DEVICE_LOG)
    if rotated and (max_bytes <= 0 or len(data) < max_bytes):
        data = await _read_if_present(fz, DEVICE_LOG_OLD) + data
    if 0 < max_bytes < len(data):
        start = len(data) - max_bytes
        if data[start - 1 : start] != b"\n":
            nl = data.find(b"\n", start)
            if 0 <= nl < len(data) - 1:  # skip the cut line, unless it is the only one left
                start = nl + 1
        data = data[start:]
    return data.decode(errors="replace")


def _dur(seconds: float) -> str:
    """A time span for a log line: 42s, 16m05s, 3h07m."""
    s = max(0, int(seconds))
    if s < 60:
        return f"{s}s"
    if s < 3600:
        return f"{s // 60}m{s % 60:02d}s"
    return f"{s // 3600}h{s % 3600 // 60:02d}m"


def _stamp(wall: float | None) -> str | None:
    """A wall-clock time as the daemon log writes it (local time), None for None."""
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(wall)) if wall is not None else None


def _log_level(e: BaseException) -> int:
    """A push that failed because the Flipper is away is expected (the link log says so once):
    DEBUG for it, WARNING for anything else."""
    return logging.DEBUG if isinstance(e, rpc.NotFound) else logging.WARNING


async def _walk_to_desktop(fz: rpc.Flipper) -> bool:
    """Press the open app back to the desktop; True when no app is open any more. Stock apps
    ignore AppExit, and some screens (the Sub-GHz scan) ignore a long Back too, so walk up with
    short Backs. A screen with unsaved results answers Back with an "Exit?" dialog where Left is
    Exit and Back is Stay, so Left follows Back (CLOSE_KEYS). OK is never pressed: in some apps
    it sends a signal. Unsaved results are lost, as on any exit; a Sub-GHz RAW recording still
    running is erased (Back stops it, Left is Erase there). After each press the app gets CLOSE_SETTLE_S to finish closing, so the
    next key does not land on the desktop."""
    for key, long in CLOSE_KEYS:
        if not await fz.app_lock_status():
            return True
        await fz.press(key, long=long)
        for _ in range(CLOSE_POLLS):
            await asyncio.sleep(CLOSE_SETTLE_S / CLOSE_POLLS)
            if not await fz.app_lock_status():
                return True
    log.warning("the open app did not close after %d presses", len(CLOSE_KEYS))
    return False


QUESTION_OPEN = "a question is open on the Flipper: only the person holding it can answer"


class QuestionOpen(RuntimeError):
    """An injected key press, or another app, while a question waits on the device."""


PAUSED = "the link is off: run `flipper-bridge connect`"
APP_EXIT_TIMEOUT_S = 3.0  # pause(): how long closing the app may take before the link is closed


class Paused(rpc.NotFound):
    """The owner turned the link off (`flipper-bridge disconnect`, or Disconnect in the app's
    settings). A NotFound, so everything that already copes with an absent Flipper copes with
    this: rows are remembered, nothing waits, nothing is logged as a failure."""


class BadPath(ValueError):
    """An SD card path the storage calls do not touch."""


SD_ROOT = "/ext"
# where an agent must not write: app binaries (a changed app could answer questions itself), this
# app's own files (settings.txt decides who answers what; `flipper-bridge settings` and `messages` write
# them through device_file), firmware updates. Compared case-folded: the SD card is FAT.
SD_WRITE_DENY = ("/ext/apps", "/ext/apps_data/agent_bridge", "/ext/update")


def sd_path(path: object, write: bool = False) -> str:
    """An absolute path under /ext, without empty, "." or ".." parts, control characters or
    backslashes; for a write also outside SD_WRITE_DENY. Returns it without a trailing "/".
    Raises BadPath."""
    if not isinstance(path, str):
        raise BadPath("path must be text")
    p = path.rstrip("/") if path not in ("", "/") else path
    # FAT ignores case and a name's trailing dots and spaces: "/EXT/Apps./x" is "/ext/apps/x"
    parts = [part.rstrip(". ") for part in p.split("/")]
    folded = "/".join(parts).casefold()
    if (
        not p.startswith("/")
        or any(part in ("", ".", "..") for part in parts[1:])
        or any(ord(c) < 0x20 or c in "\\\x7f" for c in p)
        or not (folded == SD_ROOT or folded.startswith(SD_ROOT + "/"))
    ):
        raise BadPath(f"{path!r} is not a path on the SD card (an absolute path under {SD_ROOT})")
    if write and not p.isascii():
        raise BadPath(f"{path!r}: a path to write must be ASCII")
    if write and any(folded == d or folded.startswith(d + "/") for d in SD_WRITE_DENY):
        raise BadPath(f"{path!r} is protected: no writes under " + ", ".join(SD_WRITE_DENY))
    return p


class BridgeDevice:
    def __init__(self) -> None:
        self.fz: rpc.Flipper | None = None
        self.app_running = False
        self.last_error: str | None = None  # why the link is down; None while up or closed on purpose
        self.attempts = 0  # failed connect attempts since the link was last up
        self.last_connected: float | None = None  # wall clock of the last successful connect
        self.link_lost = asyncio.Event()  # set while the link is down without us closing it
        self._connect_lock = asyncio.Lock()  # one scan/connect in flight, whoever asks
        self._up_since: float | None = None  # monotonic; None while down
        self._down_since: float | None = None  # monotonic; None while up or never connected
        self._down_wall: float | None = None  # the same moment on the wall clock, for status
        self._closed = False  # the link is down because disconnect() closed it (idle, an op)
        self._not_found = False  # the last failed attempt found no advertising Flipper
        self._retry_at = 0.0  # monotonic: no new scan before this while away
        self._lock = asyncio.Lock()
        self._started = asyncio.Event()
        self._asks: dict[str, tuple[asyncio.Future, float]] = {}
        self._frames: asyncio.Queue[bytes] = asyncio.Queue(maxsize=4)
        self.last_used = time.monotonic()
        self.sessions: dict[str, dict[str, Any]] = {}  # sid -> last known state, mirrored on the device
        self.updated: dict[str, float] = {}  # sid -> monotonic time of its last message (for expiry)
        self._synced = False  # device list matches self.sessions
        # sid -> DELTA_KEYS values the app has (sticky there): not resent while unchanged
        self._sent: dict[str, dict[str, str]] = {}
        # called with (sid, text) when the owner sends a canned message from the device's Queue tab
        self.on_send: Callable[[str, str], None] | None = None
        # returns True while night mode is on and the hour is inside its window; every message then
        # is checked; when it differs from what the app holds, night=1 or night=0 goes out with the message.
        # While on, the app plays no sound. None = never send the key
        self.night: Callable[[], bool] | None = None
        self._night_sent = (
            False  # what the app holds (it starts with night off); the key goes out on a change
        )
        # called with (sid, op, path) when the device asks for a page: "ls" / "cat" (the folder) or
        # "diff" (version-control changes: path "" lists the changed files, a path gives one diff)
        self.on_browse: Callable[[str, str, str, str], None] | None = None
        # called with (op, name) for the Launch screen: "launches" (it wants the list) or "launch"
        # (start the template `name`); the answers go back with push(), see bridge/launch.py
        self.on_launch: Callable[[str, str], None] | None = None
        # called with (uid, kind) when the app read an NFC tag (`op=tag`), and with (proto, addr,
        # cmd) when it decoded a key of an infrared remote (`op=irkey`); the device sends the fact,
        # the daemon decides what it means (bridge/tags.py, bridge/ir.py)
        self.on_tag: Callable[[str, str], None] | None = None
        self.on_irkey: Callable[[str, str, str], None] | None = None
        # called with (sid, old state, new state, loud) whenever a row's state is set ("" = no
        # row: new, or removed); loud = a message that was not quiet. The one place session
        # events are derived from (bridge/ir.py, derive_event). It must not raise.
        self.on_state: Callable[[str, str, str, bool], None] | None = None
        # req id -> the open question's options and whether it is a badge question
        self._ask_info: dict[str, dict[str, Any]] = {}
        self._after_ask: dict[str, dict[str, Any]] = {}  # a show held while the row's question is open
        self.busy_until = 0.0  # an agent drives another Flipper app (open_app) until this monotonic time
        # the owner turned the link off: nothing connects or restarts the app until resume()
        self.paused = False
        self.on_pause: Callable[[], None] | None = None  # the app's Disconnect row was confirmed

    def _connected_fz(self) -> rpc.Flipper | None:
        return self.fz if self.fz and self.fz.client.is_connected else None

    @property
    def connected(self) -> bool:
        return self._connected_fz() is not None

    @property
    def away(self) -> bool:
        """True after a failed connect attempt, until the link is up again."""
        return self.attempts > 0 and not self.connected

    def retry_in(self) -> float:
        """Seconds until the next scan is allowed; 0 when one may start now."""
        return max(0.0, self._retry_at - time.monotonic()) if self.away else 0.0

    def _away_error(self) -> rpc.NotFound:
        down = _dur(time.monotonic() - (self._down_since or time.monotonic()))
        return rpc.NotFound(
            f"Flipper away for {down} ({self.attempts} failed attempts, last: {self.last_error}); "
            f"the rows are kept and shown when it is back. {rpc.NOT_ADVERTISING_HINT}"
        )

    def _fail_fast(self) -> None:
        """While the Flipper is away only one caller per retry window scans; everyone else gets
        NotFound at once (what they wanted to show is remembered and replayed on reconnect)."""
        if self.away and (self._connect_lock.locked() or self.retry_in() > 0):
            raise self._away_error()

    async def connect(self) -> rpc.Flipper:
        """The link, brought up if needed. One attempt at a time: callers that arrive during a
        scan wait for it and share its result, so there is never a second BleakClient. Raises
        Paused while the owner has the link turned off."""
        if self.paused:
            raise Paused(PAUSED)
        if (fz := self._connected_fz()) is not None:
            return fz
        async with self._connect_lock:
            if (fz := self._connected_fz()) is not None:  # the attempt we waited for made it
                return fz
            if self._up_since is not None:  # gone without the disconnect callback
                self._link_down("link lost")
            if self.retry_in() > 0:
                raise self._away_error()
            self.app_running = False
            self._started.clear()
            tries = 1 if self.away else FIRST_TRIES
            attempt = 0
            while True:
                if attempt:
                    await asyncio.sleep(FIRST_TRY_PAUSE_S)
                if self.paused:  # turned off while this waited or scanned: no further attempt
                    raise Paused(PAUSED)
                try:
                    fz = await rpc.Flipper.connect()
                    break
                except Exception as e:
                    self._attempt_failed(e)
                    if attempt + 1 >= tries:
                        raise
                    attempt += 1
            if self.paused:  # turned off during the scan: the link it found is let go at once
                await fz.close()
                raise Paused(PAUSED)
            await self._link_up(fz)
            return fz

    def _attempt_failed(self, e: Exception) -> None:
        now = time.monotonic()
        if self._down_since is None or self._closed:  # the outage starts here, not at an idle close
            self._down_since, self._down_wall = now, time.time()
        self._closed = False
        self._up_since = None
        self.attempts += 1
        self._not_found = isinstance(e, rpc.NotFound)
        self.last_error = "no Flipper found" if self._not_found else f"{type(e).__name__}: {e}"
        delay = RETRY_DELAYS_S[min(self.attempts, len(RETRY_DELAYS_S)) - 1]
        self._retry_at = now + delay
        self.link_lost.set()
        n = self.attempts
        if n & (n - 1) == 0:  # attempts 1, 2, 4, 8, ...: an absent Flipper must not fill the log
            log.info(
                "%s (attempt %d, down for %s); next try in %ds%s",
                self.last_error,
                n,
                _dur(now - self._down_since),
                delay,
                f". {rpc.NOT_ADVERTISING_HINT}" if n == 1 and self._not_found else "",
            )

    async def _link_up(self, fz: rpc.Flipper) -> None:
        old, self.fz = self.fz, fz
        if old is not None and old is not fz:  # a superseded client must not hold the Flipper
            await old.close()
        fz.on_event = self._on_event
        fz.on_disconnect = self._on_link_lost
        now = time.monotonic()
        if self._down_since is not None and not self._closed:
            log.info(
                "link restored after %s (%d failed attempts)", _dur(now - self._down_since), self.attempts
            )
        log.info("connected to %s", fz.name)
        self._up_since, self._down_since, self._down_wall = now, None, None
        self.last_connected = time.time()
        self.attempts, self._retry_at = 0, 0.0
        self.last_error, self._not_found, self._closed = None, False, False
        self.link_lost.clear()

    def _link_down(self, reason: str) -> None:
        """The link went away without us closing it: log it once, with how long it was up."""
        if self._up_since is None:
            return
        now = time.monotonic()
        log.warning("link dropped after %s up: %s", _dur(now - self._up_since), reason)
        self._up_since, self._down_since, self._down_wall = None, now, time.time()
        self._closed = False
        self.last_error = reason
        self.app_running = False
        self._synced = False
        self.link_lost.set()

    def _on_link_lost(self, fz: object) -> None:
        """rpc.Flipper's disconnect callback. A client we closed or replaced is not self.fz."""
        if fz is not self.fz:
            return
        self._link_down("Bluetooth link dropped")
        self._started.clear()
        self._fail_asks("Bluetooth link dropped")

    async def _close(self) -> None:
        fz, self.fz = self.fz, None  # first: the client's disconnect callback must not read as a drop
        if fz:
            await fz.close()
        self.app_running = False
        self._synced = False
        self._fail_asks("Bluetooth link dropped")

    async def pause(self, close_app: bool = True) -> None:
        """Turn the link off and keep it off. Rows are still remembered; questions go back to
        their asker at once; nothing connects or restarts the app until resume(). close_app:
        close our app first, so the Flipper is free at once and does not show its link-lost
        screen (False when the app asked for the pause: it closes itself)."""
        self.paused = True
        if close_app and (fz := self._connected_fz()) is not None and self.app_running:
            try:
                await asyncio.wait_for(fz.app_exit(), APP_EXIT_TIMEOUT_S)
            except Exception as e:  # the link is closed next either way
                log.info("pause: app not closed: %r", e)
        await self.disconnect()

    async def resume(self) -> None:
        """Turn the link on again: connect now, start the app and replay the rows. The owner
        asked, so a retry delay left by an earlier failure does not hold this attempt back."""
        self.paused = False
        self.attempts, self._retry_at = 0, 0.0
        await self.push(None)

    async def disconnect(self) -> None:
        """Close the link on purpose (idle, the disconnect op, shutdown). The next call that
        needs the link brings it up again, with a patient first attempt."""
        await self._close()
        if self._up_since is not None or self._down_since is None:
            self._down_since, self._down_wall = time.monotonic(), time.time()
        self._up_since = None
        self._closed = True
        self.attempts, self._retry_at = 0, 0.0
        self.last_error, self._not_found = None, False
        self.link_lost.clear()

    def _on_event(self, msg: pb.Main) -> None:
        content = msg.WhichOneof("content")
        if content == "app_state_response":
            # APP_STARTED; an app an agent opened (in_use) is not ours, so ours stays "not running"
            self.app_running = msg.app_state_response.state == 1 and not self.in_use
            if self.app_running:
                self._started.set()
            else:
                self._started.clear()
                self._fail_asks("app closed on the Flipper")
            log.info("app %s", "started" if self.app_running else "closed")
        elif content == "app_data_exchange_request":
            reply = decode_reply(bytes(msg.app_data_exchange_request.data))
            if reply.get("op") == "send":
                self._on_send(reply)
            elif reply.get("op") in ("ls", "cat", "diff"):
                sid, path = reply.get("sid", ""), reply.get("path", "")
                if sid in self.sessions and self.on_browse:
                    self.on_browse(sid, str(reply["op"]), path, str(reply.get("part") or ""))
                else:
                    log.info("browse request ignored: sid=%r", sid)
            elif reply.get("op") in ("launches", "launch"):
                if self.on_launch:
                    self.on_launch(str(reply["op"]), str(reply.get("name") or ""))
            elif reply.get("op") in ("tag", "irkey"):
                self._on_input(reply)
            elif reply.get("op") == "pause":  # Disconnect, confirmed in the app's settings
                log.info("the app asked to disconnect")
                self.paused = True  # now: the app closes next, and nothing may start it again
                if self.on_pause:
                    self.on_pause()
            else:
                self._resolve_ask(reply)
        elif content == "gui_screen_frame":
            if not self._frames.full():
                self._frames.put_nowait(bytes(msg.gui_screen_frame.data))

    @property
    def in_use(self) -> bool:
        """True while an agent has another Flipper app open through open_app (see busy_until)."""
        return time.monotonic() < self.busy_until

    async def ensure_app(self) -> rpc.Flipper:
        fz = await self.connect()
        if self.app_running:
            return fz
        if self.in_use:
            raise RuntimeError(
                "the Flipper is in use: an agent has another app open (flipper_close_app ends it)"
            )
        self._started.clear()
        for attempt in range(10):
            try:
                await fz.app_start(FAP_REMOTE, "RPC")
                break
            except rpc.RpcError as e:
                if e.status == pb.ERROR_INVALID_PARAMETERS:
                    raise RuntimeError(
                        "Agent Bridge app is not installed on the Flipper (run: flipper-bridge setup)"
                    ) from None
                if not e.busy:
                    raise
                if attempt == 0:
                    log.info("another app is open, waiting for it to close")
                if attempt == 4:
                    # our own app left behind by a dead daemon (its session is gone, so AppExit cannot
                    # reach it): a long Back closes any app, then we start fresh
                    log.info("still locked after 4 s: closing the open app with a long Back")
                    try:
                        await fz.app_exit()
                    except rpc.RpcError:
                        pass
                    await fz.press("back", long=True)
                    await asyncio.sleep(1.5)
                    if self.busy_until:
                        # an agent's app whose time ran out: a stock app needs the short Backs.
                        # An app the owner opened by hand is not walked: that could drop their work.
                        self.busy_until = 0.0
                        await _walk_to_desktop(fz)
                    continue
                await asyncio.sleep(1.0)
        else:
            raise RuntimeError("another app is open on the Flipper; press Back to the desktop")
        try:
            await asyncio.wait_for(self._started.wait(), 3.0)
        except TimeoutError:
            log.warning("no started event; assuming the app is up")
        self.app_running = True
        self.busy_until = 0.0  # ours is back: a later app on the screen is not an agent's
        self._synced = False
        return fz

    async def push(self, fields: dict[str, Any] | None) -> None:
        """Send one message, (re)starting the app or link if needed. While an agent drives another
        app (in_use) nothing is sent: the rows are remembered and replayed when ours comes back.
        fields=None only (re)starts the app and replays the rows."""
        self.last_used = time.monotonic()
        if self.in_use or self.paused:
            self._synced = False
            return
        self._fail_fast()
        async with self._lock:
            for attempt in range(2):
                try:
                    fz = await self.ensure_app()
                    if not self._synced:  # app (re)started: replay what it should be showing
                        self._synced = True
                        self._sent.clear()  # the app lost its sticky keys: send everything again
                        self._night_sent = False  # ...and night mode: a fresh app starts with it off
                        for sid, sess in list(self.sessions.items()):
                            if fields is None or sid != fields.get("sid"):  # a sync, not news: no buzz
                                replay = {"op": "show", "sid": sid, **sess, "quiet": "1", **self._night_key()}
                                await fz.app_data_exchange(encode_message(replay))
                                self._note_sent(replay)
                                self._note_night(replay)
                        sid = fields.get("sid") if fields else None
                        if fields and fields.get("op", "show") == "show" and sid in self.sessions:
                            fields = {"op": "show", "sid": sid, **self.sessions[sid], **fields}
                    if fields is None:
                        return
                    fields = {**fields, **self._night_key()}
                    await fz.app_data_exchange(encode_message(fields))
                    self._note_sent(fields)
                    self._note_night(fields)
                    return
                except rpc.RpcError as e:
                    if e.status == pb.ERROR_APP_NOT_RUNNING and attempt == 0:
                        self.app_running = False
                        continue
                    raise
                except (rpc.Disconnected, rpc.Timeout) as e:
                    if attempt == 0:
                        self._link_down(str(e))  # a drop, unless the callback already said so
                        await self._close()
                        continue
                    raise

    def _night_key(self) -> dict[str, str]:
        """{"night": "1" | "0"} when night mode changed since the app was told, else {}. Never raises."""
        if self.night is None:
            return {}
        try:
            now = bool(self.night())
        except Exception as e:
            log.warning("night mode check failed: %r", e)
            return {}
        return {"night": "1" if now else "0"} if now != self._night_sent else {}

    def _note_night(self, fields: dict[str, Any]) -> None:
        """The app has the night key of a message that went out."""
        if "night" in fields:
            self._night_sent = fields["night"] == "1"

    def _on_input(self, reply: dict[str, str]) -> None:
        """A fact from the device's hardware: `op=tag uid= kind=` or `op=irkey proto= addr= cmd=`.
        Handed to the daemon's callback as it came; never an answer to a question. Never raises."""
        try:
            if reply["op"] == "tag" and self.on_tag:
                self.on_tag(str(reply.get("uid") or ""), str(reply.get("kind") or ""))
            elif reply["op"] == "irkey" and self.on_irkey:
                self.on_irkey(
                    str(reply.get("proto") or ""), str(reply.get("addr") or ""), str(reply.get("cmd") or "")
                )
        except Exception as e:
            log.warning("%s from the device dropped: %r", reply.get("op"), e)

    def _state_changed(self, sid: str, old: str, new: str, loud: bool = False) -> None:
        if self.on_state is None:
            return
        try:
            self.on_state(sid, old, new, loud)
        except Exception as e:  # a failed light must never cost the row
            log.warning("state callback for %s failed: %r", sid, e)

    def _note_sent(self, fields: dict[str, Any]) -> None:
        if fields.get("op", "show") != "show" or not fields.get("sid"):
            return
        for key in DELTA_KEYS:
            if key in fields:
                self._sent.setdefault(fields["sid"], {})[key] = fields[key]

    def _show(self, sid: str, sess: dict[str, Any]) -> dict[str, Any]:
        """op=show for a remembered session. `subdone` (up to 362 chars) is left out while the app
        already has that exact text; a resync in push() puts it back."""
        msg = {"op": "show", "sid": sid, **sess}
        sent = self._sent.get(sid, {})
        for key in DELTA_KEYS:
            if key in msg and key in sent and sent[key] == msg[key]:
                del msg[key]
        return msg

    @staticmethod
    def make_sid(agent: str, project: str) -> str:
        return f"{agent[:12]}:{project[:24]}"

    def _sid_for(self, agent: str, project: str) -> str:
        """sid for a call that names none (MCP tools): the newest remembered row of that agent in
        that project, so it lands on the hook's per-session row; else `agent:project`."""
        agent, project = agent[:12], project[:24]
        for sid, sess in reversed(self.sessions.items()):
            if sess.get("agent") == agent and sess.get("project") == project:
                return sid
        return self.make_sid(agent, project)

    @staticmethod
    def clean_meta(meta: object) -> str:
        """Printable ASCII, no pipes or newlines, <= META_MAX chars; '' for anything else."""
        if not isinstance(meta, str):
            return ""
        out = "".join(c if 0x20 <= ord(c) <= 0x7E and c != "|" else " " for c in meta)
        return " ".join(out.split())[:META_MAX]

    def _remember(
        self,
        sid: str,
        agent: str,
        project: str,
        state: str,
        title: str,
        body: str,
        meta: str = "",
        extra: dict[str, Any] | None = None,
        loud: bool = False,
    ) -> dict[str, Any]:
        # sid is opaque: the row keeps the agent and the first non-empty project it was seen with,
        # so a session that changes directory does not rename its row
        prev = self.sessions.get(sid) or {}
        sess = {
            "agent": prev.get("agent") or agent[:12],
            "project": prev.get("project") or project[:24],
            "state": state,
            "title": cut_utf8(title, TITLE_MAX),
            "body": cut_utf8(body, BODY_MAX),
        }
        # the stats line is sticky: a message without one keeps the last known value
        meta = self.clean_meta(meta) or prev.get("meta", "")
        if meta:
            sess["meta"] = meta
        # so are the tab keys (extra: already cleaned by clean_host_keys)
        for key in TAB_KEYS:
            if extra and key in extra:
                sess[key] = extra[key]
            elif key in prev:
                sess[key] = prev[key]
        self.sessions[sid] = sess
        self.updated[sid] = time.monotonic()
        if len(self.sessions) > SESSIONS_MAX:  # the device keeps 8; drop the oldest here too
            self.forget(next(iter(self.sessions)))
        self._state_changed(sid, str(prev.get("state") or ""), state, loud)
        return sess

    def forget(self, sid: str) -> None:
        """Drop a session from memory only (the device is not told): for a row that expired while
        the link was down, and for the oldest row when the table is full."""
        gone = self.sessions.pop(sid, None)
        self.updated.pop(sid, None)
        self._sent.pop(sid, None)
        if gone is not None:
            self._state_changed(sid, str(gone.get("state") or ""), "")

    async def notify(
        self,
        title: str,
        body: str = "",
        state: str = "running",
        agent: str = "agent",
        project: str = "",
        sid: str = "",
        quiet: bool = False,
        meta: str = "",
        *,
        ev: str = "",
        **keys: object,
    ) -> dict[str, Any]:
        """quiet=True updates the row without buzzing or changing the screen (streamed tool activity).
        meta: optional stats line (<= 32 chars) on the Stats tab; sticky per session. ev names the
        event for the device's notification policy. Every other keyword is a tab key (TAB_KEYS:
        ctx_pct, model, turns, subs, subn, plan5h, plan7d, cost, tok, and subdone from the
        daemon's subagent tracking): optional, sanitised by clean_host_keys, sticky per session,
        unknown names ignored."""
        if state not in STATES or state == "ask":
            state = "running"
        sid = sid or self._sid_for(agent, project)
        if self.ask_open(sid):
            # the row is asking: any show for it would take the buttons off the screen (the app
            # closes a question when its row changes). It is kept, and shown when the question
            # is over without an answer from the device; an answer makes it moot.
            self._after_ask[sid] = dict(
                title=title,
                body=body,
                state=state,
                agent=agent,
                project=project,
                sid=sid,
                quiet=quiet,
                meta=meta,
                ev=ev,
                **keys,
            )
            log.info("ask open for %s: held %r", sid, title)
            return {"shown": False, "sid": sid, "deferred": True}
        extra = clean_host_keys(keys)
        sess = self._remember(sid, agent, project, state, title, body, meta, extra, loud=not quiet)
        msg = self._show(sid, sess)
        if quiet:
            msg["quiet"] = "1"
        if ev in MSG_EVENTS:  # what kind of update this is, for the device's notification policy
            msg["ev"] = ev
        await self.push(msg)
        if self.paused:  # remembered, and shown when the owner connects again
            return {"shown": False, "sid": sid, "paused": True}
        return {"shown": True, "sid": sid}

    async def ask(
        self,
        title: str,
        options: list[str],
        body: str = "",
        agent: str = "agent",
        timeout: float = 120.0,
        project: str = "",
        sid: str = "",
        badge: bool = False,
    ) -> dict[str, Any]:
        """badge=True: a button is not enough. The question goes out with `badge=1` and the one
        option BADGE_OPTION; only badge_answer() (a registered NFC badge was tapped) answers it
        with index 0. A button answer to it (an app that does not know `badge`) is not an
        answer: the call returns like a timeout, so the asker's own prompt asks."""
        options = [BADGE_OPTION] if badge else [str(o)[:24] for o in options][:4] or ["OK"]
        sid = sid or self._sid_for(agent, project)
        req_id = f"req_{uuid.uuid4().hex[:6]}"
        if self.in_use:  # no screen for it: the asker falls back to its own prompt
            log.info("ask for %s: the Flipper is in use, not shown", sid)
            return {"id": req_id, "index": -1, "label": None, "timed_out": True, "busy": True}
        if self.paused:  # the link is off on purpose: the asker's own prompt asks, at once
            log.info("ask for %s: paused, not shown", sid)
            return {"id": req_id, "index": -1, "label": None, "timed_out": True, "paused": True}
        before = dict(self.sessions.get(sid) or {})  # the row as it was, to put back
        sess = self._remember(sid, agent, project, "ask", title, body, loud=True)
        fut: asyncio.Future = asyncio.get_running_loop().create_future()
        self._asks[req_id] = (fut, time.monotonic(), sid)
        self._ask_info[req_id] = {"options": options, "badge": badge}
        log.info("ask %s open for %s: %r%s", req_id, sid, title, " (badge)" if badge else "")
        try:
            msg = {**self._show(sid, sess), "opts": options, "id": req_id}
            if badge:
                msg["badge"] = "1"
            await self.push(msg)
            reply = await asyncio.wait_for(fut, timeout)
        except TimeoutError:
            # the device's window passed: the row goes back to what it showed before, or to
            # the message that arrived meanwhile (the terminal's own prompt, a tool call...)
            log.info("ask %s for %s: no answer in %.0fs", req_id, sid, timeout)
            self._asks.pop(req_id, None)
            await self._ask_over(sid, before)
            return {"id": req_id, "index": -1, "label": None, "timed_out": True}
        except asyncio.CancelledError:
            # the asker is gone (the hook was killed: the question was answered on the
            # computer): the buttons come off the screen, the row goes back to what it showed
            log.info("ask %s for %s: asker gone", req_id, sid)
            self._asks.pop(req_id, None)
            self._after_ask.pop(sid, None)
            await self._ask_over(sid, before)
            raise
        except Exception as e:
            # never shown (the Flipper is away) or the link dropped while it waited: the asker
            # falls back to its own prompt; the row must not stay a question nobody can answer
            log.info("ask %s for %s: not answered: %s", req_id, sid, e)
            self._asks.pop(req_id, None)
            await self._ask_over(sid, before, push=False)
            raise
        finally:
            self._asks.pop(req_id, None)
            self._ask_info.pop(req_id, None)
        if reply.get("badge_needed"):
            # a button answered a badge question: not an approval. Over like a timeout.
            log.info("ask %s for %s: a button is not a badge, not accepted", req_id, sid)
            await self._ask_over(sid, before)
            return reply
        via = reply.pop("via", "")  # answered from the computer side: a remote key, a badge
        label = reply.get("label")
        log.info(
            "ask %s for %s: %s%s",
            req_id,
            sid,
            f"answered {label!r}" if label else "dismissed",
            f" by {via}" if via else "",
        )
        self._after_ask.pop(sid, None)  # an answer makes whatever arrived meanwhile moot
        sess = self._remember(
            sid, agent, project, "running", "Answered" if label else "Dismissed", label or "Back pressed"
        )
        if via:
            # the app did not see a button: the row update takes the question off its screen
            try:
                await self.push({**self._show(sid, sess), "quiet": "1"})
            except Exception as e:
                log.log(_log_level(e), "ask %s for %s: row not updated: %r", req_id, sid, e)
        return reply

    async def _ask_over(self, sid: str, before: dict[str, Any], push: bool = True) -> None:
        """The question is over without an answer from the device: show the message held while
        it was open, else put the row back as it was (quietly). push=False (the link or the app
        went away) only remembers the row; the next push replays it. Never raises."""
        try:
            held = self._after_ask.pop(sid, None)
            if not push:
                self._synced = False
                if held:
                    extra = clean_host_keys({k: v for k, v in held.items() if k in TAB_KEYS})
                    self._remember(
                        sid,
                        held["agent"],
                        held["project"],
                        held["state"],
                        held["title"],
                        held["body"],
                        held["meta"],
                        extra,
                    )
                    return
            if held:
                await self.notify(**held)
            elif before:
                extra = {k: before[k] for k in TAB_KEYS if k in before}
                sess = self._remember(
                    sid,
                    before.get("agent", ""),
                    before.get("project", ""),
                    before.get("state", "running"),
                    before.get("title", ""),
                    before.get("body", ""),
                    before.get("meta", ""),
                    extra,
                )
                if push:
                    await self.push({**self._show(sid, sess), "quiet": "1"})
        except Exception as e:
            log.info("ask over for %s: %r", sid, e)

    async def remove(self, agent: str = "agent", project: str = "", sid: str = "") -> dict[str, Any]:
        sid = sid or self._sid_for(agent, project)
        self.forget(sid)
        try:
            await self.push({"op": "remove", "sid": sid})
        except Exception as e:  # nothing to remove on a device that is not there
            log.info("remove %s: %s", sid, e)
        return {"removed": sid}

    async def reset(self) -> dict[str, Any]:
        """Remove every row, open questions included: from memory, then from the Flipper screen
        (the push `remove` uses). The pause stays as it is. The Flipper is reported as "cleared",
        "paused" (the link is off), "not_reached" (the first push failed; the rest are skipped) or
        "" (there was no row to remove)."""
        sids = list(self.sessions)
        self._fail_asks("reset")  # the askers fall back to their own prompt
        self._ask_info.clear()
        self._after_ask.clear()
        for sid in sids:
            self.forget(sid)
        flipper = "" if not sids else "paused" if self.paused or self.in_use else "cleared"
        if flipper == "cleared":
            for sid in sids:
                try:
                    await self.push({"op": "remove", "sid": sid})
                except Exception as e:  # out of range: the rest would fail the same way
                    log.info("reset: Flipper not reached: %s", e)
                    flipper = "not_reached"
                    break
        return {"removed": len(sids), "flipper": flipper}

    async def subagents(
        self,
        sid: str,
        subs: object,
        subn: object,
        agent: str = "agent",
        project: str = "",
        *,
        subdone: object = None,
        ev: str = "",
    ) -> dict[str, Any]:
        """Set a session's running subagents (the daemon tracks them) and, with subdone, its last
        finished ones, as a quiet row update: state, title and body stay. ev ("subagent" or
        "subagent_done") tells the device which event it is. A session with an open
        question is updated here only; its next message carries the lists. An unknown session gets a
        row only while something runs. Never raises."""
        try:
            extra = clean_host_keys({"subs": subs, "subn": subn, "subdone": subdone})
            prev = self.sessions.get(sid)
            if prev is None:
                if not extra.get("subn"):
                    return {"shown": False, "sid": sid}
                names = str(extra.get("subs", "")).replace("|", ", ")
                sess = self._remember(
                    sid, agent, project, "running", "", names, extra=extra
                )  # no made-up title
            else:
                sess = self._remember(
                    sid, agent, project, prev["state"], prev["title"], prev["body"], extra=extra
                )
                if sess["state"] == "ask":  # a re-sent question would lose its options on the app
                    return {"shown": False, "sid": sid, "deferred": True}
            msg = {**self._show(sid, sess), "quiet": "1"}
            if ev in MSG_EVENTS:
                msg["ev"] = ev
            await self.push(msg)
            return {"shown": not self.paused, "sid": sid, "subn": sess.get("subn", 0)}
        except Exception as e:
            log.log(_log_level(e), "subagents %s: %r", sid, e)
            return {"shown": False, "sid": sid, "error": f"{type(e).__name__}: {e}"}

    async def stats(self, sid: str, **keys: object) -> dict[str, Any]:
        """Quiet update of a known session's Stats keys (ctx_pct, model, plan5h, plan7d, cost, ...):
        state, title and body stay. Nothing is pushed when the keys are already what the row holds
        (the status line reports every few hundred ms), when the session is unknown (no phantom
        rows) or while its question is open (the next message carries them). Never raises."""
        try:
            extra = clean_host_keys(keys)
            prev = self.sessions.get(sid)
            if prev is None or not extra:
                return {"shown": False, "sid": sid, "ignored": True}
            if all(prev.get(k) == v for k, v in extra.items()):
                return {"shown": False, "sid": sid, "unchanged": True}
            sess = self._remember(
                sid, prev["agent"], prev["project"], prev["state"], prev["title"], prev["body"], extra=extra
            )
            if sess["state"] == "ask":
                return {"shown": False, "sid": sid, "deferred": True}
            await self.push({**self._show(sid, sess), "quiet": "1"})
            return {"shown": not self.paused, "sid": sid}
        except Exception as e:
            log.log(_log_level(e), "stats %s: %r", sid, e)
            return {"shown": False, "sid": sid, "error": f"{type(e).__name__}: {e}"}

    def list_sessions(self) -> list[dict[str, Any]]:
        return [{"sid": sid, **sess} for sid, sess in self.sessions.items()]

    def _on_send(self, reply: dict[str, str]) -> None:
        """A canned message picked on the device: `op=send sid=<row> text=<message>`. Handed to
        on_send (the daemon's outbox); dropped, with a log line, when the row is unknown."""
        sid = reply.get("sid", "")
        text = " ".join(_ascii(reply.get("text", "")).split())[:SEND_TEXT_MAX]
        if not sid or not text or sid not in self.sessions:
            log.info("send from the device ignored: sid=%r text=%r", sid, text)
            return
        log.info("send from the device: %s <- %r", sid, text)
        if self.on_send:
            self.on_send(sid, text)

    def open_question(self) -> dict[str, Any] | None:
        """The question on the device's screen: the newest open one (the app holds one at a
        time, a newer question replaces an older one). None when no question is open."""
        for req_id in reversed(self._asks):
            info = self._ask_info.get(req_id)
            if info is not None:
                return {"id": req_id, "sid": self._asks[req_id][2], **info}
        return None

    def answer_open(self, index: int, via: str) -> str | None:
        """Answer the question on the device's screen from the computer side (a learned remote
        key), through the same path as a button press: `index` 0..3 picks that option, -1
        dismisses like Back. Returns the option's label ("" for a dismissal); None when there
        is nothing to answer: no open question, a badge question, or no such option."""
        q = self.open_question()
        if q is None or q["badge"] or not -1 <= index < len(q["options"]):
            return None
        label = q["options"][index] if index >= 0 else ""
        self._resolve_ask({"id": q["id"], "index": str(index), "label": label}, via=via)
        return label

    def badge_question_open(self) -> bool:
        q = self.open_question()
        return bool(q and q["badge"])

    def badge_answer(self, via: str = "badge") -> bool:
        """A registered badge was tapped: answer the badge question on the device's screen with
        its one option (index 0, which the hooks read as allow). False when none is open."""
        q = self.open_question()
        if q is None or not q["badge"]:
            return False
        self._resolve_ask({"id": q["id"], "index": "0", "label": q["options"][0]}, via=via)
        return True

    def _resolve_ask(self, reply: dict[str, str], via: str = "") -> None:
        """via "": the reply came from the app (a button). Otherwise the computer side answers."""
        req_id = reply.get("id", "")
        entry = self._asks.pop(req_id, None)
        if (
            entry is None and not req_id and len(self._asks) == 1
        ):  # app had no id and only one question is open
            req_id, entry = self._asks.popitem()
        if entry is None:
            log.info("unmatched reply %s", reply)
            return
        fut, t0, _sid = entry
        if not fut.done():
            try:
                index = int(reply.get("index", "-1") or -1)
            except ValueError:
                index = -1
            elapsed_ms = int((time.monotonic() - t0) * 1000)
            if not via and index >= 0 and self._ask_info.get(req_id, {}).get("badge"):
                fut.set_result(
                    {
                        "id": req_id,
                        "index": -1,
                        "label": None,
                        "elapsed_ms": elapsed_ms,
                        "timed_out": True,
                        "badge_needed": True,
                    }
                )
                return
            result = {
                "id": req_id,
                "index": index,
                "label": reply.get("label") or None,
                "elapsed_ms": elapsed_ms,
                "timed_out": False,
            }
            if via:
                result["via"] = via
            fut.set_result(result)

    def _fail_asks(self, reason: str) -> None:
        for fut, _, _ in list(self._asks.values()):
            if not fut.done():
                fut.set_exception(RuntimeError(reason))
        self._asks.clear()

    def ask_open(self, sid: str) -> bool:
        """True while a question for sid waits for the device."""
        return any(s == sid for _, _, s in self._asks.values())

    async def ping(self) -> float:
        self.last_used = time.monotonic()
        async with self._lock:
            return await (await self.connect()).ping()

    async def alert(self) -> None:
        self.last_used = time.monotonic()
        async with self._lock:
            await (await self.connect()).alert()

    async def screenshot(self) -> bytes:
        """Raw 1024-byte frame (8 pages x 128 columns)."""
        self.last_used = time.monotonic()
        async with self._lock:
            fz = await self.connect()
            while not self._frames.empty():
                self._frames.get_nowait()
            m = pb.Main()
            m.gui_start_screen_stream_request.SetInParent()
            await fz.request(m)
            try:
                return await asyncio.wait_for(self._frames.get(), 5.0)
            finally:
                m = pb.Main()
                m.gui_stop_screen_stream_request.SetInParent()
                await fz.request(m)

    async def install(self, path: str | None = None) -> dict[str, Any]:
        """Upload the app build to the Flipper through this link."""
        data = Path(path or FAP_LOCAL).read_bytes()
        self.last_used = time.monotonic()
        async with self._lock:
            fz = await self.connect()
            try:  # the device's md5 is one small request: the same build is not written again
                if await fz.storage_md5(FAP_REMOTE) == hashlib.md5(data).hexdigest():
                    return {"installed": FAP_REMOTE, "bytes": len(data), "unchanged": True}
            except rpc.RpcError:
                pass  # no file there yet
            if self.app_running:  # close the old copy so the next push starts the new one
                try:
                    await fz.app_exit()
                    await asyncio.sleep(0.5)
                except rpc.RpcError:
                    pass
                self.app_running = False
            await fz.storage_mkdir("/ext/apps/Tools")
            await fz.storage_write(FAP_REMOTE, data)
            self.app_running = False
            return {"installed": FAP_REMOTE, "bytes": len(data), "md5": await fz.storage_md5(FAP_REMOTE)}

    async def remove_app(self, purge: bool = False) -> dict[str, Any]:
        """Uninstall: close our app and delete it from the SD card (with purge its data folder
        too) over this link, then turn the link off. The daemon does it because it is the
        process macOS lets use Bluetooth; a terminal may have no such permission. The link is
        off afterwards whatever happened, so nothing starts the app again."""
        self.paused = False  # the owner asked: a link that is off or waiting to retry still tries
        self.attempts, self._retry_at = 0, 0.0
        deleted = [FAP_REMOTE]
        try:
            async with self._lock:
                fz = await self.connect()
                self.paused = True  # from here on no push starts the app
                try:
                    await asyncio.wait_for(fz.app_exit(), APP_EXIT_TIMEOUT_S)
                    await asyncio.sleep(APP_GONE_WAIT_S)  # the file is in use until the app is gone
                except (rpc.RpcError, TimeoutError):
                    pass  # no app open
                self.app_running = False
                await fz.storage_delete(FAP_REMOTE)
                if purge:
                    await fz.storage_delete(APP_DATA_DIR, recursive=True)
                    deleted.append(APP_DATA_DIR)
        finally:
            self.paused = True
            await self.disconnect()
        return {"deleted": deleted}

    async def browse_page(self, sid: str, path: str, items: list[str], more: bool) -> None:
        """A folder listing for the device's browser (a directory name ends with '/')."""
        await self.push(
            {"op": "list", "sid": sid, "path": path, "items": "|".join(items), "more": "1" if more else "0"}
        )

    async def browse_file(self, sid: str, path: str, text: str) -> None:
        """The head of a file for the device's browser."""
        await self.push(
            {"op": "file", "sid": sid, "path": path, "text": _escaped_lines(text, BROWSE_TEXT_MAX)}
        )

    async def device_file(self, name: str, text: str | None = None) -> dict[str, Any]:
        """One of the app's files on the SD card (DEVICE_FILES: "settings", "messages"). text=None
        reads it ("" when there is none); a string replaces it and restarts the app, which reads
        its files once at start. The app validates every line itself, so this writes exactly what
        it is given, cut to what the app reads."""
        if name not in DEVICE_FILES:
            raise ValueError(f"unknown device file {name!r}")
        path, max_read = DEVICE_FILES[name]
        self.last_used = time.monotonic()
        async with self._lock:
            fz = await self.connect()
            if text is None:
                data = await _read_if_present(fz, path)
                return {"path": path, "text": data.decode(errors="replace")}
            data = text.encode()[:max_read]
            if self.app_running:  # the app writes its files itself: stop it first
                try:
                    await fz.app_exit()
                    await asyncio.sleep(0.5)
                except rpc.RpcError:
                    pass
                self.app_running = False
            await fz.storage_mkdir("/ext/apps_data/agent_bridge")
            await fz.storage_write(path, data)
            self._synced = False  # the next push starts the app, which reads the new file
            return {"path": path, "bytes": len(data), "restarted": True}

    async def device_settings(self, text: str | None = None) -> dict[str, Any]:
        return await self.device_file("settings", text)

    async def device_log(self, max_bytes: int = 8192, rotated: bool = False) -> str:
        """Tail of the app's own log file on the SD card, read over this link (see read_device_log)."""
        self.last_used = time.monotonic()
        async with self._lock:
            return await read_device_log(await self.connect(), max_bytes, rotated)

    def _no_question(self) -> None:
        """Raises QuestionOpen while a question waits on the device: an injected key or another
        app must never answer it or take it off the screen."""
        if self._asks:
            raise QuestionOpen(QUESTION_OPEN)

    async def press(self, key: str, long: bool = False, count: int = 1) -> None:
        """Inject a button press (the agent's hand on another app): long holds it, count repeats
        it with a short pause between presses. Refused (QuestionOpen) while a question is open,
        also one that opens between two presses: only the person holding the Flipper answers.
        A question cannot reach the screen meanwhile, its push waits for the lock held here."""
        self._no_question()
        self.last_used = time.monotonic()
        async with self._lock:
            self._no_question()  # one that opened while this waited for the lock
            fz = await self.connect()
            for i in range(max(1, min(int(count), 20))):
                if i:
                    await asyncio.sleep(0.25)
                    self._no_question()
                await fz.press(key, long=long)

    async def open_app(self, name: str, args: str = "", minutes: float = 5.0) -> None:
        """Close ours and start the Flipper app `name` (a stock app id such as "Infrared", "NFC",
        "Sub-GHz", "125 kHz RFID", "iButton", "GPIO", or a .fap path) with optional args (a file to
        load). The Flipper is then in use for `minutes` (1 to 30): the rows are held back and ours
        is not restarted until close_app or the time runs out. Refused (QuestionOpen) while a
        question is open: closing ours would take it off the screen."""
        self._no_question()
        self.last_used = time.monotonic()
        async with self._lock:
            self._no_question()
            fz = await self.connect()
            if self.app_running:
                try:
                    await fz.app_exit()
                except rpc.RpcError:
                    pass
                self.app_running = False
                await asyncio.sleep(0.5)
            # in use from here on: the started event of the other app must not count as ours
            self.busy_until = time.monotonic() + max(1.0, min(float(minutes), 30.0)) * 60
            try:
                for attempt in range(6):
                    try:
                        await fz.app_start(name, args)
                        break
                    except rpc.RpcError as e:
                        if e.status == pb.ERROR_INVALID_PARAMETERS:
                            raise RuntimeError(f"no Flipper app called {name!r}") from None
                        if not e.busy or attempt == 5:
                            raise
                        if attempt == 2:  # something else is open: a long Back closes it
                            await fz.press("back", long=True)
                        await asyncio.sleep(1.0)
            except Exception:
                self.busy_until = 0.0
                raise
            self.app_running = False
            self._synced = False
            log.info("app %r opened for an agent (%s min)", name, minutes)

    async def close_app(self) -> None:
        """End the agent's use of another app: close it and bring ours back with its rows.
        Refused (QuestionOpen) while a question is open: ours is on the screen then, and its
        Back would dismiss the question."""
        self._no_question()
        self.last_used = time.monotonic()
        async with self._lock:
            self._no_question()
            self.busy_until = 0.0
            fz = await self.connect()
            try:
                await fz.app_exit()
            except rpc.RpcError:
                pass
            await asyncio.sleep(0.5)
            await _walk_to_desktop(fz)
            self.app_running = False
            log.info("agent's app closed")
        await self.push(None)  # ours comes back and replays every row

    async def storage_list(self, path: str) -> list[dict[str, Any]]:
        """Entries of a folder on the SD card (sd_path): name, size, dir."""
        path = sd_path(path)
        self.last_used = time.monotonic()
        async with self._lock:
            return await (await self.connect()).storage_list(path)

    async def storage_read(self, path: str, max_bytes: int = 65536) -> bytes:
        """The first max_bytes of a file on the SD card (sd_path; not the internal flash, which
        holds the Bluetooth pairing keys)."""
        path = sd_path(path)
        self.last_used = time.monotonic()
        async with self._lock:
            data = await (await self.connect()).storage_read(path)
            return data[: max(1, int(max_bytes))]

    async def storage_write(self, path: str, data: bytes) -> dict[str, Any]:
        """Write a file on the SD card (the folder must exist); returns its md5. Only where
        sd_path(write=True) allows: never an app, this app's own files or an update."""
        path = sd_path(path, write=True)
        self.last_used = time.monotonic()
        async with self._lock:
            fz = await self.connect()
            await fz.storage_write(path, data)
            return {"written": path, "bytes": len(data), "md5": await fz.storage_md5(path)}

    def link_status(self) -> dict[str, Any]:
        """The link, for status: `link` is "up", "idle" (closed on purpose or not needed yet: the
        next message connects) or "down" (dropped or not found: a problem). `down_for_s` and
        `down_since` say since when it is not up, `attempts` and `next_try_in_s` what the
        reconnect is doing, `last_error` why, and `hint` what to check when no Flipper advertises."""
        up = self.connected
        if not up and self._up_since is not None:  # gone, and nothing has used the link since
            self._link_down("link lost")
        now = time.monotonic()
        down = not up and self._down_since is not None and not self._closed
        if self.paused:
            return {
                "link": "paused",
                "up_for_s": None,
                "down_for_s": int(now - self._down_since) if self._down_since is not None else None,
                "down_since": _stamp(self._down_wall),
                "last_connected": _stamp(self.last_connected),
                "attempts": 0,
                "next_try_in_s": None,
                "last_error": None,
                "hint": PAUSED,
            }
        return {
            "link": "up" if up else "down" if down else "idle",
            "up_for_s": int(now - self._up_since) if up and self._up_since is not None else None,
            "down_for_s": int(now - self._down_since) if not up and self._down_since is not None else None,
            "down_since": None if up else _stamp(self._down_wall),
            "last_connected": _stamp(self.last_connected),
            "attempts": self.attempts,
            "next_try_in_s": round(self.retry_in()) if self.away else None,
            "last_error": None if up else self.last_error,
            "hint": rpc.NOT_ADVERTISING_HINT if down and self._not_found else None,
        }

    async def status(self) -> dict[str, Any]:
        return {
            "connected": self.connected,
            "flipper": self.fz.name if self.fz else None,
            "address": self.fz.device.address if self.fz else None,
            "app_running": self.app_running,
            "open_questions": len(self._asks),
            "sessions": self.list_sessions(),
            **self.link_status(),
        }
