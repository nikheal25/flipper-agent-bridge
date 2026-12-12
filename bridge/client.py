"""Talk to the daemon; start it if it is not running."""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from bridge.daemon import HOME, LINE_MAX, LOG, SOCKET, UNINSTALLED_NAME

LAUNCH_AGENT = Path.home() / "Library" / "LaunchAgents" / "com.flipper-agent-bridge.daemon.plist"
NOT_SET_UP = "the bridge is not set up on this computer: run `flipper-bridge setup`"


def launchd_managed() -> bool:
    return LAUNCH_AGENT.exists()


def allow_spawn() -> None:
    """The owner asked for a daemon (setup, `daemon install`, `connect`): from now on a client
    may start one. Makes the bridge's folder and ends an uninstall."""
    HOME.mkdir(parents=True, exist_ok=True, mode=0o700)
    (HOME / UNINSTALLED_NAME).unlink(missing_ok=True)


def spawn_allowed() -> bool:
    """False before the first setup and after an uninstall: a hook of an agent session that is
    still open must not bring a daemon back, nor make the bridge's folder again."""
    return HOME.is_dir() and not (HOME / UNINSTALLED_NAME).exists()


def spawn_daemon() -> None:
    if not spawn_allowed():
        raise _down(NOT_SET_UP)
    if launchd_managed():
        return  # launchd starts and restarts it; a second copy would only wait on the lock
    HOME.mkdir(parents=True, exist_ok=True, mode=0o700)
    with open(os.open(LOG, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "ab") as logf:
        subprocess.Popen(
            [sys.executable, "-m", "bridge.daemon"],
            stdin=subprocess.DEVNULL,
            stdout=logf,
            stderr=logf,
            start_new_session=True,
            cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        )


def _down(msg: str) -> RuntimeError:
    """A socket failure as one line. Callers print it; they must not see a traceback."""
    return RuntimeError(msg)


async def _open(timeout: float = 20.0):
    deadline = time.monotonic() + timeout
    spawned = False
    while True:
        try:
            return await asyncio.open_unix_connection(str(SOCKET), limit=LINE_MAX)
        except (FileNotFoundError, ConnectionRefusedError):
            if not spawned:
                spawn_daemon()
                spawned = True
            if time.monotonic() > deadline:
                raise _down(f"bridge daemon did not come up; see {LOG}") from None
            await asyncio.sleep(0.25)
        except OSError as e:
            raise _down(f"bridge socket {SOCKET}: {e.strerror or e}") from None


async def request(op: str, wait: float = 150.0, **params: Any) -> Any:
    reader, writer = await _open()
    try:
        try:
            writer.write((json.dumps({"op": op, **params}) + "\n").encode())
            await writer.drain()
            line = await asyncio.wait_for(reader.readline(), wait)
        except TimeoutError:
            raise _down(f"bridge daemon did not answer in {wait:g}s") from None
        except OSError as e:
            raise _down(f"bridge daemon socket: {e.strerror or e}") from None
        except ValueError:  # a reply line longer than LINE_MAX
            raise _down("bridge daemon sent a reply that is too long") from None
    finally:
        writer.close()
    if not line:
        raise _down("daemon closed the connection")
    try:
        resp = json.loads(line)
    except ValueError:
        raise _down("bridge daemon sent a corrupt reply") from None
    if not isinstance(resp, dict):
        raise _down("bridge daemon sent a corrupt reply")
    if not resp.get("ok"):
        raise _down(str(resp.get("error") or "unknown error"))
    if "result" not in resp:
        raise _down("bridge daemon sent a corrupt reply")
    return resp["result"]


def call(op: str, wait: float = 150.0, **params: Any) -> Any:
    return asyncio.run(request(op, wait, **params))


def daemon_running() -> bool:
    return SOCKET.exists()
