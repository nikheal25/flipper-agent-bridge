"""Background process that owns the Bluetooth link. Clients talk JSON lines over a Unix socket.

Request:  {"op": "notify", "title": "...", ...}\n
Response: {"ok": true, "result": {...}}\n  or  {"ok": false, "error": "..."}\n
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import fcntl
import json
import logging
import os
import re
import sys
import time
from collections import deque
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from bridge import config, ir, launch, rpc, tags
from bridge.device import (
    BODY_MAX,
    BROWSE_MAX,
    BROWSE_NAME_MAX,
    HOST_KEYS,
    SESSIONS_MAX,
    STATES,
    SUBDONE_MAX,
    SUBS_MAX,
    TAB_KEYS,
    TITLE_MAX,
    BridgeDevice,
    clean_host_keys,
    clean_subdone_entry,
    cut_utf8,
)

HOME = Path(os.environ.get("FZ_HOME", Path.home() / ".config" / "flipper-agent-bridge"))
SOCKET = HOME / "bridge.sock"
LOG = HOME / "daemon.log"
PIDFILE = HOME / "daemon.pid"
LOCKFILE = HOME / "daemon.lock"
SESSIONS_FILE = HOME / "sessions.json"  # the rows, so a restart keeps their folder and feed
# exists while the owner has the link turned off (`flipper-bridge disconnect`, or Disconnect on
# the Flipper): a file, so the pause outlives the daemon and a restart of the computer
PAUSE_FILE = HOME / "paused"
PAUSED_BY_APP = "the Flipper"  # who paused, for the log: Disconnect in the app's settings
# written by `flipper-bridge uninstall`: no daemon starts while it exists, so the hooks of agent
# sessions that are still open cannot bring one back. Setup, `daemon start` and `connect` delete it.
UNINSTALLED_NAME = "uninstalled"
WATCH_INTERVAL_S = 30  # how often idle_watch looks at the link and the session rows
LINE_MAX = 4 * 1024 * 1024  # one JSON line on the socket: a file read or written in base64 fits
MCP_HOST = "127.0.0.1"
MCP_PORT = int(os.environ.get("FZ_MCP_PORT", "8420"))
MCP_URL = f"http://{MCP_HOST}:{MCP_PORT}/mcp"
SUBAGENT_TTL_S = 3600  # a subagent whose SubagentStop never came stops counting after an hour
ACTIVITY_KEEP = 4  # tool calls listed on a session's Feed tab while it works, newest first
ACTIVITY_ENTRY_MAX = 80  # one tool call, as the hook describes it (4 x 82 fits BODY_MAX)
ACTIVITY_SESSIONS_MAX = 16  # feeds kept; the device holds 8 sessions


VCS_TIMEOUT_S = 8
VCS_TOOL = "git"
# a GIT_DIR or GIT_INDEX_FILE inherited from whatever started the daemon (a git hook) would point
# every Diff tab at that one repository: the tool gets none of the GIT_* variables
_VCS_ENV = {"GIT_OPTIONAL_LOCKS": "0", "GIT_PAGER": "cat", "GIT_LITERAL_PATHSPECS": "1"}
# never run a program a repository's own config names (fsmonitor) just to list its changes
_VCS_CONFIG = ("-c", "core.fsmonitor=false", "-c", "core.quotePath=false")


def _vcs(base: str, *args: str) -> tuple[int, str]:
    """Run one read-only version-control command in base; (returncode, stdout). (-1, "") when
    the tool is missing or too slow."""
    import subprocess

    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        r = subprocess.run(
            [VCS_TOOL, *_VCS_CONFIG, *args],
            cwd=base,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=VCS_TIMEOUT_S,
            env={**env, **_VCS_ENV},
        )
    except (OSError, subprocess.TimeoutExpired):
        return -1, ""
    return r.returncode, r.stdout


def _inside(base: str, path: str) -> bool:
    """True when path, symlinks resolved, is base or below it (base is already resolved)."""
    target = os.path.realpath(path)
    return target == base or target.startswith(base.rstrip(os.sep) + os.sep)


def vcs_changes(base: str, rel: str, staged_side: bool = False) -> tuple[list[str], str]:
    """(items, text) for the Diff tab, see Daemon._diff. Only the changes under base are listed,
    named relative to it, also when base is a folder inside the repository. text is for a
    one-file page: "" when rel is empty. Never raises."""

    def note(line: str) -> tuple[list[str], str]:
        return [line], line if rel else ""

    try:
        base = os.path.realpath(base)  # /var and /private/var: one folder, one spelling
        code, prefix = _vcs(base, "rev-parse", "--show-prefix")
        if code == -1:
            return note("(no version control tool)")
        if code != 0:
            return note("(not a repository)")
        prefix = prefix.strip()
        code, out = _vcs(base, "status", "--porcelain", "-z", "--untracked-files=all", "--", ".")
        if code != 0:
            return note("(not a repository)" if code != -1 else "(no version control tool)")
        staged: list[tuple[str, str]] = []  # (status letter, name)
        work: list[tuple[str, str]] = []
        entries = iter(out.split("\0"))
        for line in entries:
            if len(line) < 4:
                continue
            x, y, name = line[0], line[1], line[3:]
            if "R" in (x, y) or "C" in (x, y):
                next(entries, None)  # -z: a rename's old name follows as its own entry
            if not name.startswith(prefix):
                continue
            name = name[len(prefix) :]
            if x == "?":  # untracked: git's own "?", so it never reads as "U", unmerged
                work.append(("?", name))
                continue
            if "U" in (x, y) or x == y in ("A", "D"):  # a merge conflict: once, with the work tree
                work.append(("U", name))
                continue
            if x != " ":
                staged.append((x, name))
            if y != " ":
                work.append((y, name))
        width = BROWSE_NAME_MAX - 2
        items: list[str] = []
        if staged:
            items.append("#Staged")
            items += [f"{s} {n[-width:]}" for s, n in staged]
        if work:
            items.append("#Changes")
            items += [f"{s} {n[-width:]}" for s, n in work]
        if not rel:
            return items or ["(clean: nothing changed)"], ""
        # one file: a name cut on the device matches the end of the real path
        side = staged if staged_side else work
        match = next((n for _, n in side if n == rel or n.endswith(rel)), rel)
        if any(s == "?" and n == match for s, n in work) and not staged_side:
            path = os.path.join(base, match)
            if not _inside(base, path):  # an untracked symlink to a file outside the folder
                return items, "(new file, outside the folder)"
            try:
                with open(path, "rb") as f:
                    return items, "(new file)\n" + f.read(4096).decode("utf-8", errors="replace")
            except OSError:
                return items, "(new file, unreadable)"
        extra = ("--cached",) if staged_side else ()
        code, out = _vcs(base, "diff", "--no-color", "--no-ext-diff", "--no-textconv", *extra, "--", match)
        return items, diff_for_device(out) if code == 0 and out.strip() else "(no diff)"
    except Exception as e:  # a surprising tool output must not take the daemon down
        log.warning("changes in %s: %r", base, e)
        return note("(changes unavailable)")


def diff_for_device(out: str) -> str:
    """A unified diff cut down for a 21-character-wide screen: the file header lines go, a hunk
    header becomes "@@ <line>" (the line in the new file), and the indentation after the +, -
    or space marker goes so the code itself is what fits. The markers stay: the device draws
    added lines inverted and removed lines plain."""
    lines: list[str] = []
    for ln in out.splitlines():
        if ln.startswith(
            ("diff --", "index ", "--- ", "+++ ", "new file", "deleted file", "similarity", "rename ")
        ):
            continue
        if ln.startswith("@@"):
            m = re.search(r"\+(\d+)", ln)
            lines.append(f"@@ {m.group(1)}" if m else "@@")
            continue
        if ln and ln[0] in "+- ":
            lines.append(ln[0] + ln[1:].lstrip())
        elif ln.startswith("\\"):
            continue  # "\ No newline at end of file"
        else:
            lines.append(ln)
    return "\n".join(lines)


def activity_body(entries: Sequence[str]) -> str:
    """The Feed body while an agent works: its last tool calls in order, the newest last like a
    terminal, one "> ..." line each. At most ACTIVITY_KEEP entries of ACTIVITY_ENTRY_MAX chars, so
    it always fits the device body. An entry that already starts with "< " (the owner's own
    message) or "> " (a queued message a hook hands to its agent) keeps its mark: no "> > "."""
    lines = []
    for e in list(entries)[-ACTIVITY_KEEP:]:
        e = e[:ACTIVITY_ENTRY_MAX]
        lines.append(e if e.startswith(("<", "> ")) else f"> {e}")
    return "\n".join(lines)


SUBAGENTS_PER_SESSION_MAX = 99
WAIT_OPS = (*ir.WAIT_OPS, *tags.WAIT_OPS)  # they wait for the owner's tap or key, like an ask
SUBAGENT_SESSIONS_MAX = 16

log = logging.getLogger("bridge.daemon")


class Daemon:
    def __init__(self) -> None:
        self.dev = BridgeDevice()
        self.stop = asyncio.Event()
        self._tasks: set[asyncio.Task] = set()
        self.exit_code = 0
        self.clock = time.monotonic  # tests swap it to age subagent entries
        self.settings = config.load()  # idle_disconnect_s, session_ttl_s, ... (see bridge/config.py)
        self.dev.night = lambda: config.is_night(self.settings, datetime.now().hour)
        # sid -> agent_id -> (name, started): Claude Code subagents running, from SubagentStart/Stop hooks
        self.running_subagents: dict[str, dict[str, tuple[str, float]]] = {}
        self._subs_dirty: set[str] = set()  # sids whose list changed (expiry) and was not pushed yet
        # sid -> [(entry, finished)], newest first, <= SUBDONE_MAX: "<type>: <final text>" from SubagentStop
        self.finished_subagents: dict[str, list[tuple[str, float]]] = {}
        self._done_dirty: set[str] = set()  # sids whose finished list expired and was not pushed yet
        # sid -> the session's last tool calls (PreToolUse hooks); any other message starts it over
        self.activity: dict[str, deque[str]] = {}
        self._saved_sessions = ""  # the last snapshot written to SESSIONS_FILE
        # sid -> the session's folder exactly as its hooks sent it (`cwd`), for the Files and Diff tabs
        self.roots: dict[str, str] = {}
        # sid -> messages picked on the device's Queue tab, oldest first; the session's next Stop
        # hook takes one and hands it to the agent as its next instruction
        self.outbox: dict[str, deque[str]] = {}
        self.dev.on_send = self._queue_message
        self.dev.on_browse = self._browse
        self.dev.paused = PAUSE_FILE.exists()
        self.dev.on_pause = lambda: self._background(self.pause(PAUSED_BY_APP))
        # launch templates and their schedule (bridge/launch.py); the device's Launch screen asks here
        self.launcher = launch.Launcher(HOME)
        self.dev.on_launch = lambda op, name: self._background(self.launcher.answer(self.dev.push, op, name))
        self.launcher.on_end = lambda run: self._background(self._show_run_end(run))
        # the Flipper's own hardware as input and output (docs/hardware.md): an infrared lamp that
        # follows the session events, remote keys and NFC tags that answer or launch. Both read
        # their table (ir.json, tags.json) when it changes and do nothing without one.
        self.infrared = ir.Infrared(HOME, lambda: self.dev, lambda: self.launcher, self._background)
        self.tags = tags.Tags(HOME, lambda: self.dev, lambda: self.launcher)
        self.dev.on_state = self.infrared.on_state
        self.dev.on_irkey = lambda proto, addr, cmd: self._background(self.infrared.on_key(proto, addr, cmd))
        self.dev.on_tag = lambda uid, kind: self._background(self.tags.on_tag(uid, kind))

    async def handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            while line := await reader.readline():
                try:
                    req = json.loads(line)
                    if req.get("op") == "ask" or req.get("op") in WAIT_OPS:
                        result = await self._dispatch_until_gone(req, reader)
                    else:
                        result = await self.dispatch(req)
                    out = {"ok": True, "result": result}
                except Exception as e:  # report, keep serving
                    log.warning("op %s failed: %r", line[:60], e)
                    out = {"ok": False, "error": f"{type(e).__name__}: {e}"}
                writer.write((json.dumps(out) + "\n").encode())
                await writer.drain()
        except Exception as e:  # one bad client must not take the daemon down
            log.info("client dropped: %r", e)
        finally:
            writer.close()

    async def _dispatch_until_gone(self, req: dict, reader: asyncio.StreamReader) -> object:
        """A question waits as long as its asker: when the client closes the socket meanwhile
        (Claude Code kills the PermissionRequest hook once the terminal's prompt is answered),
        the ask is cancelled and the device's buttons come off the screen. The same for a learn
        or a wait for a tap (WAIT_OPS): one whose asker is gone must not take the next input."""
        work = asyncio.ensure_future(self.dispatch(req))
        gone = asyncio.ensure_future(reader.read(1))  # EOF: the client hung up
        try:
            done, _ = await asyncio.wait({work, gone}, return_when=asyncio.FIRST_COMPLETED)
            if work in done:
                return work.result()
            work.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await work
            raise ConnectionError("asker gone")
        finally:
            if not gone.done():  # the EOF watch must be gone before the next readline()
                gone.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await gone

    async def dispatch(self, req: dict) -> object:
        op = req.get("op")
        d = self.dev
        if op == "status":
            return {
                **(await d.status()),
                "mcp_url": MCP_URL,
                "pid": os.getpid(),
                "settings": dict(self.settings),
                "inputs": self._inputs(),
            }
        if op == "ping":
            return {"ms": round(await d.ping(), 1)}
        if op == "alert":
            await d.alert()
            return {"alerted": True}
        if op == "notify":
            extra = {k: req[k] for k in HOST_KEYS if k in req}  # tab keys; the device sanitises them
            extra.update(self._subagent_keys(str(req.get("sid") or ""), bool(req.get("subagents_idle"))))
            sid_ = str(req.get("sid") or "")
            self._note_root(sid_, req.get("cwd"))
            body = self._activity_body(sid_, str(req.get("body") or ""), bool(req.get("activity")))
            coro = d.notify(
                req.get("title", ""),
                body,
                req.get("state", "running"),
                req.get("agent", "agent"),
                req.get("project", ""),
                req.get("sid", ""),
                bool(req.get("quiet")),
                str(req.get("meta") or ""),
                ev=str(req.get("ev") or ""),
                **extra,
            )
            if req.get("fire"):  # hooks must not slow the agent down: answer now, push in the background
                self._background(coro)
                return {"queued": True}
            return await coro
        if op == "ask":
            options = req.get("options") or ["OK"]
            # a permission question that matches a badge rule (tags.json) needs the badge
            badge = self.tags.badge_needed(req.get("title", ""), req.get("body", ""), options)
            return await d.ask(
                req.get("title", ""),
                options,
                req.get("body", ""),
                req.get("agent", "agent"),
                float(req.get("timeout", 120)),
                req.get("project", ""),
                req.get("sid", ""),
                **({"badge": True} if badge else {}),
            )
        if op == "remove":
            r = await d.remove(req.get("agent", "agent"), req.get("project", ""), req.get("sid", ""))
            removed = str((r or {}).get("removed") or req.get("sid") or "")
            self._forget_subagents(removed)
            self.activity.pop(removed, None)
            self.outbox.pop(removed, None)
            self.roots.pop(removed, None)
            return r
        if op == "subagent":
            keys = self._track_subagent(req)
            if keys is None:  # nothing changed (or nothing to track): no push
                return {"ignored": True}
            coro = d.subagents(
                keys["sid"],
                keys["subs"],
                keys["subn"],
                str(req.get("agent") or "agent"),
                str(req.get("project") or ""),
                ev="subagent_done" if req.get("event") == "stop" else "subagent",
                **({"subdone": keys["subdone"]} if "subdone" in keys else {}),
            )
            if req.get("fire"):
                self._background(coro)
                return {"queued": True, "subn": keys["subn"]}
            return await coro
        if op == "stats":  # the Claude Code status line: plan usage, cost, context, model
            keys = {k: req[k] for k in HOST_KEYS if k in req}
            coro = d.stats(str(req.get("sid") or ""), **keys)
            if req.get("fire"):
                self._background(coro)
                return {"queued": True}
            return await coro
        if op == "sessions":
            return d.list_sessions()
        if op == "screen":
            return {"frame_b64": base64.b64encode(await d.screenshot()).decode()}
        if op == "install":
            return await d.install(req.get("path"))
        if op == "remove_app":  # `flipper-bridge uninstall`; the link is off afterwards
            return await d.remove_app(bool(req.get("purge")))
        if op == "device_settings":
            text = req.get("text")
            return await d.device_settings(str(text) if text is not None else None)
        if op == "device_file":
            text = req.get("text")
            return await d.device_file(str(req.get("name") or ""), str(text) if text is not None else None)
        if op == "outbox_pop":  # the Stop hook: the oldest message the owner sent to this session
            sid = str(req.get("sid") or "")
            queue = self.outbox.get(sid)
            if not queue:
                return {"text": None}
            text = queue.popleft()
            if not queue:
                del self.outbox[sid]
            log.info("outbox %s -> agent: %r (%d left)", sid, text, len(queue))
            return {"text": text, "left": len(queue)}
        if op == "outbox":
            return {sid: list(q) for sid, q in self.outbox.items()}
        if op == "device_log":
            text = await d.device_log(int(req.get("max_bytes", 8192)), bool(req.get("rotated")))
            return {"text": text}
        if op == "press":
            await d.press(req.get("key", "ok"), bool(req.get("long")), int(req.get("count") or 1))
            return {"pressed": req.get("key", "ok")}
        if op == "app_open":
            await d.open_app(
                str(req.get("name") or ""), str(req.get("args") or ""), float(req.get("minutes") or 5)
            )
            return {"opened": req.get("name"), "in_use": True}
        if op == "app_close":
            await d.close_app()
            return {"closed": True, "in_use": False}
        if op == "storage_list":
            return await d.storage_list(str(req.get("path") or "/ext"))
        if op == "storage_read":
            data = await d.storage_read(str(req.get("path") or ""), int(req.get("max_bytes") or 65536))
            return {"data_b64": base64.b64encode(data).decode(), "bytes": len(data)}
        if op == "storage_write":
            return await d.storage_write(
                str(req.get("path") or ""), base64.b64decode(str(req.get("data_b64") or ""))
            )
        if op == "disconnect":
            await d.disconnect()
            return {"disconnected": True}
        if op == "pause":
            return await self.pause("the command line")
        if op == "resume":
            return await self.resume()
        if op == "stop":
            self.stop.set()
            return {"stopping": True}
        if op in launch.DAEMON_OPS:  # launch_list, launch_run, launch_runs
            return self.launcher.dispatch(op, req)
        if op in ir.DAEMON_OPS:  # ir_send, ir_remotes, ir_check, ir_reload, ir_learn
            return await self.infrared.dispatch(op, req)
        if op in tags.DAEMON_OPS:  # nfc_tags, nfc_wait, nfc_learn
            return await self.tags.dispatch(op, req)
        raise ValueError(f"unknown op {op!r}")

    def _inputs(self) -> dict[str, int]:
        """How much of the Flipper's hardware is mapped (tags, badges, remote keys, lamp events):
        counts only. Never raises."""
        try:
            return {**self.tags.summary(), **self.infrared.summary()}
        except Exception as e:
            log.warning("inputs summary failed: %r", e)
            return {}

    # ---- messages from the device to an agent (the Queue tab) ----------------------------------

    OUTBOX_KEEP = 8

    def _queue_message(self, sid: str, text: str) -> None:
        """A canned message from the device joins the session's outbox and shows on its feed as
        "< text"; the next Stop hook of that session delivers it."""
        queue = self.outbox.setdefault(sid, deque(maxlen=self.OUTBOX_KEEP))
        queue.append(text)
        while len(self.outbox) > ACTIVITY_SESSIONS_MAX:
            del self.outbox[next(iter(self.outbox))]
        sess = self.dev.sessions.get(sid)
        if sess:
            # the feed says what happens next: a working agent takes the message when its turn
            # ends; an idle one at the end of its next turn (hooks cannot wake an idle session)
            when = "queued" if sess.get("state") == "running" else "queued for its next turn"
            if sess.get("agent") == "pi":  # its extension polls the outbox: steers or starts a turn
                when = "sending"
            body = self._activity_body(sid, f"< {text} ({when})", True)
            self._background(
                self.dev.notify(sess["title"], body, sess["state"], sess["agent"], sess["project"], sid, True)
            )

    # ---- the device's file browser --------------------------------------------------------------

    def _note_root(self, sid: str, cwd: object) -> None:
        """Remember a session's folder (an absolute path) for browse(), for the newest
        ACTIVITY_SESSIONS_MAX sessions."""
        if not sid or not isinstance(cwd, str) or not os.path.isabs(cwd) or "\0" in cwd:
            return
        self.roots.pop(sid, None)
        self.roots[sid] = cwd
        while len(self.roots) > ACTIVITY_SESSIONS_MAX:
            del self.roots[next(iter(self.roots))]

    def _browse(self, sid: str, op: str, path: str, part: str = "") -> None:
        self._background(self.browse(sid, op, path, part))

    async def browse(self, sid: str, op: str, path: str, part: str = "") -> None:
        """Answer the device's Files and Diff tabs: list a folder (op "ls"), send a file's head
        (op "cat"), or the folder's version-control changes (op "diff": the changed files, or with
        a path one file's diff; part "staged" picks the staged side), always inside the session's
        working directory (the `cwd` the hooks sent). A path that leaves it, a missing folder or
        an unreadable file gives an empty page rather than an error."""
        sess = self.dev.sessions.get(sid) or {}
        # the folder as the hook sent it; the row's `cwd` is cut to 96 ASCII characters for the screen
        root = self.roots.get(sid) or str(sess.get("cwd") or "")
        rel = path.strip().lstrip("/")
        if not root or not os.path.isabs(root):
            await self.dev.browse_page(sid, rel, [], False)
            return
        base = os.path.realpath(root)
        target = os.path.realpath(os.path.join(base, rel))
        if not _inside(base, target):
            log.warning("browse %s: %r leaves the session folder", sid, path)
            await self.dev.browse_page(sid, "", [], False)
            return
        if op == "diff":
            await self._diff(sid, base, rel, part)
            return
        try:
            if op == "cat":
                with open(target, "rb") as f:
                    head = f.read(4096).decode("utf-8", errors="replace")
                await self.dev.browse_file(sid, rel, head)
                return
            names = sorted(  # folders first, hidden entries (.git, .venv, ...) last, then by name
                os.listdir(target),
                key=lambda n: (n.startswith("."), not os.path.isdir(os.path.join(target, n)), n.lower()),
            )
        except OSError as e:
            log.info("browse %s %s %r: %s", sid, op, rel, e)
            await self.dev.browse_page(sid, rel, [], False)
            return
        items = []
        for n in names:
            label = (
                n[: BROWSE_NAME_MAX - 1] + "/"
                if os.path.isdir(os.path.join(target, n))
                else n[:BROWSE_NAME_MAX]
            )
            items.append(label)
        await self.dev.browse_page(sid, rel, items[:BROWSE_MAX], len(items) > BROWSE_MAX)

    async def _diff(self, sid: str, base: str, rel: str, part: str) -> None:
        """The Diff tab: with no path, the changed files under "#Staged" and "#Changes" headings
        (status letter, then the name: M modified, A added, D deleted, R renamed, ? untracked,
        U unmerged); with a path, that file's diff on the side `part` names ("staged", else the
        work tree), or an untracked file's head. A folder that is not a repository, or a missing tool, gives
        one line saying so."""
        items, text = await asyncio.get_running_loop().run_in_executor(
            None, vcs_changes, base, rel, part == "staged"
        )
        if rel:
            await self.dev.browse_file(sid, rel, text)
        else:
            await self.dev.browse_page(sid, "", items[:BROWSE_MAX], len(items) > BROWSE_MAX)

    # ---- activity feed per session (PreToolUse hooks) ---------------------------------------

    def _activity_body(self, sid: str, body: str, activity: bool) -> str:
        """The body to show. A tool call (activity=True) joins the session's feed and the body
        becomes the feed, newest first; any other message (a new task, the answer, a note) is shown
        as it is and starts the feed over."""
        if not sid:
            return body
        if not activity:
            self.activity.pop(sid, None)
            return body
        feed = self.activity.get(sid)
        if feed is None:
            while len(self.activity) >= ACTIVITY_SESSIONS_MAX:
                del self.activity[next(iter(self.activity))]
            feed = self.activity[sid] = deque(maxlen=ACTIVITY_KEEP)
        entry = " ".join(body.split())[:ACTIVITY_ENTRY_MAX]
        if entry:
            feed.append(entry)
        return activity_body(feed) if feed else body

    # ---- running subagents per session (SubagentStart / SubagentStop hooks) -----------------

    def _expire_subagents(self) -> None:
        """Drop entries older than SUBAGENT_TTL_S (their SubagentStop was lost), and finished entries
        that long after they finished; runs on every touch."""
        now = self.clock()
        for sid, running in list(self.running_subagents.items()):
            for agent_id, (_, started) in list(running.items()):
                if now - started > SUBAGENT_TTL_S:
                    del running[agent_id]
                    self._subs_dirty.add(sid)
            if not running:
                del self.running_subagents[sid]
        for sid, done in list(self.finished_subagents.items()):
            kept = [(entry, at) for entry, at in done if now - at <= SUBAGENT_TTL_S]
            if len(kept) != len(done):
                self._done_dirty.add(sid)
            if kept:
                self.finished_subagents[sid] = kept
            else:
                del self.finished_subagents[sid]

    def _subdone(self, sid: str) -> list[str]:
        """`subdone` for one session: its finished entries, newest first."""
        return [entry for entry, _ in self.finished_subagents.get(sid, [])]

    def _add_finished(self, sid: str, name: str, result: object) -> bool:
        """Record a finished subagent's final text (`result`, from SubagentStop) for the Subs tab;
        False when there is no text to show."""
        entry = clean_subdone_entry(f"{name}: {result}") if isinstance(result, str) and result.strip() else ""
        if not entry:
            return False
        done = self.finished_subagents.setdefault(sid, [])
        done.insert(0, (entry, self.clock()))
        del done[SUBDONE_MAX:]
        while len(self.finished_subagents) > SUBAGENT_SESSIONS_MAX:
            oldest = next(iter(self.finished_subagents))
            del self.finished_subagents[oldest]
            self._done_dirty.discard(oldest)
        self._done_dirty.discard(sid)
        return True

    def _subs_keys(self, sid: str) -> dict:
        """`subs` (first SUBS_MAX names, in start order) and `subn` (all of them) for one session."""
        running = self.running_subagents.get(sid, {})
        return {"subs": [name for name, _ in running.values()][:SUBS_MAX], "subn": len(running)}

    def _subagent_keys(self, sid: str, idle: bool) -> dict:
        """subs/subn to ride along on a notify: when an expiry changed this session's list, or a Stop
        reported no subagent in flight (`subagents_idle`) while some were still listed."""
        try:
            self._expire_subagents()
            if sid and idle and self.running_subagents.pop(sid, None):
                self._subs_dirty.add(sid)
            out: dict = {}
            if sid and sid in self._subs_dirty:
                self._subs_dirty.discard(sid)
                out.update(self._subs_keys(sid))
            if sid and sid in self._done_dirty:
                self._done_dirty.discard(sid)
                out["subdone"] = self._subdone(sid)
            return out
        except Exception as e:
            log.warning("subagent bookkeeping for %s failed: %r", sid, e)
        return {}

    def _track_subagent(self, req: dict) -> dict | None:
        """Apply one SubagentStart (`event: start`) or SubagentStop (`event: stop`); return the
        session's new keys, or None when the list did not change (repeat start, unknown stop). A stop
        of a tracked subagent with a `result` text also adds it to the finished list (`subdone`)."""
        try:
            agent = str(req.get("agent") or "agent")
            sid = str(req.get("sid") or "") or BridgeDevice.make_sid(agent, str(req.get("project") or ""))
            agent_id = str(req.get("agent_id") or "").strip()[:64]
            event = req.get("event")
            if not agent_id or event not in ("start", "stop"):
                log.info("subagent event %r for %s without agent_id: ignored", event, sid)
                return None
            self._expire_subagents()
            changed = sid in self._subs_dirty
            done_changed = sid in self._done_dirty
            if event == "start":
                name = str(req.get("name") or "agent")[:40]
                running = self.running_subagents.setdefault(sid, {})
                old = running.get(agent_id)
                running[agent_id] = (name, self.clock())  # a repeat start (resume) refreshes the age
                changed = changed or old is None or old[0] != name
                while len(running) > SUBAGENTS_PER_SESSION_MAX:
                    del running[next(iter(running))]
                while len(self.running_subagents) > SUBAGENT_SESSIONS_MAX:
                    self._forget_subagents(next(iter(self.running_subagents)))
            else:
                running = self.running_subagents.get(sid, {})
                stopped = running.pop(agent_id, None)
                changed = stopped is not None or changed
                if not running:
                    self.running_subagents.pop(sid, None)
                if stopped is not None:  # internal agents (never started) leave no finished entry
                    name = str(req.get("name") or stopped[0] or "agent")[:40]
                    done_changed = self._add_finished(sid, name, req.get("result")) or done_changed
            if not changed and not done_changed:
                return None
            self._subs_dirty.discard(sid)
            keys = {"sid": sid, **self._subs_keys(sid)}
            if done_changed:
                self._done_dirty.discard(sid)
                keys["subdone"] = self._subdone(sid)
            return keys
        except Exception as e:
            log.warning("subagent event dropped: %r", e)
            return None

    def _forget_subagents(self, sid: str) -> None:
        self.running_subagents.pop(sid, None)
        self._subs_dirty.discard(sid)
        self.finished_subagents.pop(sid, None)
        self._done_dirty.discard(sid)

    async def pause(self, source: str) -> dict:
        """Turn the Bluetooth link off and keep it off, also across restarts (PAUSE_FILE)."""
        try:
            rpc.write_private(PAUSE_FILE, "")
        except OSError as e:  # the pause still holds until this daemon ends
            log.warning("pause not saved to %s: %s", PAUSE_FILE, e)
        log.info("paused from %s: the link stays off until `flipper-bridge connect`", source)
        await self.dev.pause(close_app=source != PAUSED_BY_APP)  # the app closes itself
        return {"paused": True}

    async def resume(self) -> dict:
        """Turn the link on again and connect now. The answer is the status: `link` says whether
        the Flipper was there."""
        PAUSE_FILE.unlink(missing_ok=True)
        log.info("resumed: connecting")
        try:
            await self.dev.resume()
        except Exception as e:  # away, or the phone app holds it: the status says which
            log.info("resume: not connected: %r", e)
        return await self.dev.status()

    def _background(self, coro) -> None:
        task = asyncio.create_task(coro)
        self._tasks.add(task)

        def done(t: asyncio.Task) -> None:
            self._tasks.discard(t)
            if not t.cancelled() and t.exception():
                # a Flipper that is away fails every push at once: the device logs the outage, not each push
                level = logging.DEBUG if isinstance(t.exception(), rpc.NotFound) else logging.WARNING
                log.log(level, "background push failed: %r", t.exception())

        task.add_done_callback(done)

    # ---- the rows survive a daemon restart --------------------------------------------------

    def save_sessions(self) -> None:
        """The remembered rows (title, body, state, folder, stats keys) with their age, to
        SESSIONS_FILE, so a restarted daemon (an update, a reboot) knows the rows the Flipper still
        shows: their folder for the Files and Diff tabs, their feed. Written only when something
        changed. Never raises."""
        try:
            now = time.monotonic()
            snapshot = {
                sid: {
                    **sess,
                    "_age": round(now - self.dev.updated.get(sid, now), 1),
                    **({"_cwd": self.roots[sid]} if sid in self.roots else {}),
                }
                for sid, sess in self.dev.sessions.items()
            }
            text = json.dumps(snapshot, sort_keys=True)
            if text == self._saved_sessions:
                return
            rpc.write_private(SESSIONS_FILE, text)  # what the user typed: owner-only
            self._saved_sessions = text
        except Exception as e:
            log.warning("sessions not saved: %r", e)

    def load_sessions(self) -> None:
        """The rows SESSIONS_FILE holds, aged as they were: a fresh daemon starts where the last one
        stopped. Rows older than session_ttl_s are not loaded, nor rows that are not what
        save_sessions writes (the text fields strings, a known state); the tab keys are cleaned
        again. Never raises."""
        try:
            if not SESSIONS_FILE.exists():
                return
            raw = json.loads(SESSIONS_FILE.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return
            ttl = self.settings["session_ttl_s"]
            now = time.monotonic()
            n = 0
            for sid, sess in list(raw.items())[-SESSIONS_MAX:]:
                if not isinstance(sid, str) or not sid or not isinstance(sess, dict):
                    continue
                row = {k: sess.get(k, "") for k in ("agent", "project", "state", "title", "body")}
                if not all(isinstance(v, str) for v in row.values()) or row["state"] not in STATES:
                    continue
                age = sess.get("_age", 0)
                age = float(age) if isinstance(age, int | float) and 0 <= age < float("inf") else 0.0
                if age > ttl:
                    continue
                row = {
                    "agent": row["agent"][:12],
                    "project": row["project"][:24],
                    "state": "running" if row["state"] == "ask" else row["state"],
                    "title": cut_utf8(row["title"], TITLE_MAX),
                    "body": cut_utf8(row["body"], BODY_MAX),
                }
                meta = BridgeDevice.clean_meta(sess.get("meta"))
                if meta:
                    row["meta"] = meta
                row.update(clean_host_keys({k: sess[k] for k in TAB_KEYS if k in sess}))
                self.dev.sessions[sid] = row
                self.dev.updated[sid] = now - age
                self._note_root(sid, sess.get("_cwd"))
                n += 1
            if n:
                log.info("restored %d session row(s) from %s", n, SESSIONS_FILE.name)
        except Exception as e:
            log.warning("sessions not restored: %r", e)

    async def expire_sessions(self) -> None:
        """Remove rows that had no update for session_ttl_s: a session whose SessionEnd never came
        (a killed terminal, a demo). Over the link when it is up; from memory otherwise, which is
        what the app gets replayed from when the link comes back."""
        ttl = self.settings["session_ttl_s"]
        now = time.monotonic()
        for sid, updated in list(self.dev.updated.items()):
            if now - updated <= ttl:
                continue
            log.info("session %s had no update for %ds: removing it", sid, ttl)
            if self.dev.connected:
                await self.dev.remove(sid=sid)
            else:
                self.dev.forget(sid)
            self._forget_subagents(sid)
            self.activity.pop(sid, None)
            self.roots.pop(sid, None)

    async def _show_run_end(self, run: launch.Run) -> None:
        """A headless launch ended: keep its result on the Flipper as a row of its own. The run's
        own session row is removed by its SessionEnd hook, so without this the answer is gone a
        second after it arrives. One row per template (`launch:<name>`), replaced by the next run."""
        if run.mode != "headless":
            return  # a terminal run is the owner's own window; its session keeps its own row
        ok = run.exit_code == 0
        t = self.launcher.loaded.find(run.template)
        body = self.launcher.run_output(run) or ("No output." if ok else f"No output. Log: {run.log}")
        await self.dev.notify(
            "Done" if ok else f"Failed (exit {run.exit_code})",
            body,
            state="done" if ok else "failed",
            agent=t.agent if t else "agent",
            project=run.template,
            sid=f"launch:{run.template}",
        )

    async def idle_watch(self) -> None:
        """Every WATCH_INTERVAL_S: expire old rows, then mind the link. idle_disconnect_s > 0 drops
        the link after that much silence; 0 means always connected, which link_watch looks after."""
        idle_after = self.settings["idle_disconnect_s"]
        keep = idle_after == 0
        while not self.stop.is_set():
            await asyncio.sleep(WATCH_INTERVAL_S)
            try:
                await self.expire_sessions()
            except Exception as e:  # a failed removal must not kill the watcher; the next pass retries
                log.warning("session expiry failed: %r", e)
            self.save_sessions()
            if keep:
                continue
            try:
                if (
                    self.dev.connected
                    and not self.dev._asks
                    and time.monotonic() - self.dev.last_used > idle_after
                ):
                    log.info("idle for %ds: dropping the link", idle_after)
                    await self.dev.disconnect()
            except Exception as e:  # a failed drop must not kill the watcher; the next pass retries
                log.warning("idle disconnect failed: %r", e)

    async def link_watch(self) -> None:
        """Always connected (idle_disconnect_s == 0): the one loop that keeps the link. It brings
        the link and the app up at start, again at once when the link drops, and while the
        Flipper is away at the device's retry delay (2 s growing to 30 s). Pushes never retry
        on their own while the Flipper is away. With idle_disconnect_s > 0 it does nothing: the
        next message connects."""
        if self.settings["idle_disconnect_s"] != 0:
            return
        while not self.stop.is_set():
            await self._keep_link()
            if self.dev.connected:  # a drop sets link_lost and wakes this at once
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self.dev.link_lost.wait(), WATCH_INTERVAL_S)
            else:
                await asyncio.sleep(self.dev.retry_in() or WATCH_INTERVAL_S)

    async def _keep_link(self) -> None:
        """Bring the link and the app up when they are down and replay the rows. The device logs
        a Flipper that is away (first attempt, then ever less often, and the recovery); any other
        failure is logged here once until it is over. Never raises."""
        if self.dev.connected and (self.dev.app_running or self.dev.in_use):
            self._link_down_logged = False
            return
        try:
            await self.dev.push(None)
            if self.dev.connected and self.dev.app_running:
                log.info("link kept: connected, app running")
            self._link_down_logged = False
        except rpc.NotFound:
            pass
        except Exception as e:
            if not getattr(self, "_link_down_logged", False):
                log.info("link not kept, retrying: %r", e)
                self._link_down_logged = True

    async def serve_mcp(self) -> None:
        """The MCP endpoint every agent connects to; tools talk to the device in-process."""
        from bridge.mcp_server import build_server

        mcp = build_server(
            self.dev, launch.LocalLaunch(self.launcher), ir.LocalIr(self.infrared), tags.LocalNfc(self.tags)
        )
        log.info("MCP endpoint at %s", MCP_URL)
        try:
            await mcp.run_streamable_http_async(
                host=MCP_HOST,
                port=MCP_PORT,
                stateless_http=True,
                json_response=True,
                transport_security=mcp_security(),
            )
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("MCP endpoint failed")
        if not self.stop.is_set():  # uvicorn returns without raising when the port is taken: that is fatal
            log.error(
                "MCP endpoint is down (port %d busy?); stopping so the supervisor restarts us", MCP_PORT
            )
            self.exit_code = 3
            self.stop.set()

    async def run(self) -> None:
        private_home()
        # one daemon at a time: a second copy (launchd + an auto-spawned one) waits here until the
        # first exits, instead of fighting over the socket and the MCP port
        self._lock_fd = os.open(LOCKFILE, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(self._lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            log.info("another daemon holds %s; waiting for it to exit", LOCKFILE)
            await asyncio.get_running_loop().run_in_executor(None, fcntl.flock, self._lock_fd, fcntl.LOCK_EX)
            log.info("lock acquired, taking over")
        self.dev.paused = PAUSE_FILE.exists()  # again: the owner may have paused during the wait
        SOCKET.unlink(missing_ok=True)  # also a stale link, which exists() calls missing
        # the socket is born 0600 (umask), not chmod'ed after: no moment with a wider mode. The
        # 0700 folder alone would keep other users out too. Nothing else runs yet to see the umask.
        umask = os.umask(0o177)
        try:
            server = await asyncio.start_unix_server(self.handle, path=str(SOCKET), limit=LINE_MAX)
        finally:
            os.umask(umask)
        os.chmod(SOCKET, 0o600)
        PIDFILE.write_text(str(os.getpid()))
        log.info("listening on %s (pid %d)", SOCKET, os.getpid())
        log.info("settings %s", " ".join(f"{k}={v}" for k, v in self.settings.items()))
        self.load_sessions()
        watcher = asyncio.create_task(self.idle_watch())
        link = asyncio.create_task(self.link_watch())
        http = asyncio.create_task(self.serve_mcp())
        schedule = asyncio.create_task(self.launcher.schedule_loop(self.stop))
        reaper = asyncio.create_task(self.launcher.reap_loop(self.stop))
        try:
            await self.stop.wait()
        finally:
            watcher.cancel()
            link.cancel()
            http.cancel()
            schedule.cancel()
            reaper.cancel()
            server.close()
            if hasattr(server, "close_clients"):
                server.close_clients()  # a lingering client must not hold the shutdown (Python 3.13 waits for them)
            try:
                await asyncio.wait_for(server.wait_closed(), 3)
            except TimeoutError:
                log.warning("socket server did not close in time")
        self.save_sessions()
        await self.dev.disconnect()
        SOCKET.unlink(missing_ok=True)
        PIDFILE.unlink(missing_ok=True)
        log.info("stopped")


def mcp_security():
    """The MCP endpoint answers only requests addressed to it by its loopback name and port (a
    DNS rebinding page sends its own host name) and no web page of any other origin, so a page in
    the user's browser cannot call the tools. Agents send no Origin header."""
    from mcp.server.transport_security import TransportSecuritySettings

    hosts = [f"{MCP_HOST}:{MCP_PORT}", f"localhost:{MCP_PORT}"]
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=hosts,
        allowed_origins=[f"http://{h}" for h in hosts],
    )


def private_home() -> None:
    """The bridge's folder owner-only (0700), and the files in it that hold what the user typed
    or which Flipper they own owner-only (0600), also when an older version made them wider:
    the log, the rows, config.json (rpc.CONFIG_PATH, which FZ_CONFIG moves and FZ_HOME does
    not). Nothing else in the folder is touched, nor anything another user owns. Never raises."""
    HOME.mkdir(parents=True, exist_ok=True, mode=0o700)
    for path, mode in ((HOME, 0o700), (LOG, 0o600), (SESSIONS_FILE, 0o600), (rpc.CONFIG_PATH, 0o600)):
        try:
            st = os.stat(path, follow_symlinks=False)
            if st.st_uid == os.getuid() and not os.path.islink(path) and st.st_mode & 0o777 != mode:
                os.chmod(path, mode)
        except FileNotFoundError:
            pass
        except OSError as e:
            log.warning("%s not made owner-only: %s", path, e)


def main() -> None:
    if (HOME / UNINSTALLED_NAME).exists():
        print(
            f"the bridge is uninstalled ({HOME / UNINSTALLED_NAME}): run `flipper-bridge setup`",
            file=sys.stderr,
        )
        sys.exit(0)
    private_home()
    os.close(os.open(LOG, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600))
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(LOG),
            *([logging.StreamHandler(sys.stderr)] if sys.stderr.isatty() else []),
        ],
    )
    d = Daemon()
    try:
        asyncio.run(d.run())
    except KeyboardInterrupt:
        pass
    sys.exit(d.exit_code)


if __name__ == "__main__":
    main()
