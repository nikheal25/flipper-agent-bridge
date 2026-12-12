"""MCP tools for the Flipper. Served two ways:

- inside the daemon over HTTP (http://127.0.0.1:8420/mcp): one always-on endpoint any agent connects to;
- as a stdio process (`python -m bridge.mcp_server`) that proxies to the daemon, for clients that
  can only spawn commands.
"""

from __future__ import annotations

import base64
import functools
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any, Protocol

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.mcpserver.utilities.types import Image
from mcp.shared.exceptions import MCPError

if TYPE_CHECKING:
    from bridge.ir import IrOps
    from bridge.launch import LaunchOps
    from bridge.tags import NfcOps

INSTRUCTIONS = (
    "Tools for the user's Flipper Zero, connected over Bluetooth. The Flipper lists every agent session "
    "(agent + project) with a state badge. Always pass agent (claude, cursor, codex, gemini...) and project "
    "(the working directory's folder name) so your session gets its own row. flipper_notify updates your row "
    "and buzzes; flipper_ask puts a question with up to 4 options on the screen and returns the button the "
    "user pressed. Keep titles under ~30 chars and bodies to one or two sentences; the screen is 128x64 pixels.\n"
    "\n"
    "Driving the Flipper itself: flipper_open_app starts one of its apps (Sub-GHz, '125 kHz RFID', Infrared, "
    "iButton, GPIO, Bad USB, NFC, or a .fap path) and returns its screen; flipper_press presses buttons (up, "
    "down, left, right, ok, back; long=True holds) and returns the screen after; flipper_screenshot shows the "
    "screen, and with wait_s it waits first, which is how to listen or scan without pressing a key; "
    "flipper_close_app brings the agent list back (always call it when done; it also happens by itself after "
    "the minutes you asked for). Read the screen like a person would: menus select with ok, a short back goes "
    "up. The user must hold cards, remotes and tags to the Flipper; tell them what to do and when, with "
    "flipper_ask BEFORE you open an app: while an app is open a question is not shown and returns busy, and "
    "while a question is open flipper_press, flipper_open_app and flipper_close_app are refused: only the "
    "user's buttons answer it. Results are read off the screen; saved "
    "ones are files on the SD card: /ext/subghz, /ext/nfc, /ext/lfrfid, /ext/infrared, /ext/ibutton "
    "(flipper_ls, flipper_read_file). Common flows: Sub-GHz: open 'Sub-GHz', 'Read' is the first menu item, "
    "it lists the signals it decodes (protocol, key) as they come; 'Frequency Analyzer' shows the strongest "
    "carrier. '125 kHz RFID': 'Read' first, the user holds the card, the result screen names the card type "
    "and ID; the right arrow opens More, with Save in it. Infrared: 'Learn New Remote', the user presses a "
    "remote button, the Flipper shows the signal, the right arrow saves it; 'Saved Remotes' sends saved "
    "buttons. NFC: the Flipper's NFC app may not start while the Bluetooth link is up (the tool then returns "
    "an error); flipper_nfc_wait_tap is the bridge's own reader. On a result screen ok can SEND the signal "
    "and More holds Emulate and Write: transmitting (sending a signal, emulating or writing a card) only "
    "when the user asked for exactly that, never on a guess."
)


class Ops(Protocol):
    async def status(self) -> dict: ...
    async def ping(self) -> float: ...
    async def notify(
        self, title: str, body: str, state: str, agent: str, project: str, meta: str = "", **tabs: object
    ) -> dict: ...
    async def ask(
        self, title: str, options: list[str], body: str, agent: str, timeout: float, project: str
    ) -> dict: ...
    async def remove(self, agent: str, project: str) -> dict: ...
    def list_sessions(self) -> list[dict]: ...
    async def alert(self) -> None: ...
    async def screenshot(self) -> bytes: ...
    async def device_log(self, max_bytes: int = 8192, rotated: bool = False) -> str: ...
    async def open_app(self, name: str, args: str, minutes: float) -> None: ...
    async def close_app(self) -> None: ...
    async def press(self, key: str, long: bool, count: int) -> None: ...
    async def storage_list(self, path: str) -> list[dict]: ...
    async def storage_read(self, path: str, max_bytes: int) -> bytes: ...
    async def storage_write(self, path: str, data: bytes) -> dict: ...


class DaemonProxy:
    """Ops implementation for the stdio server: forwards every call to the daemon socket."""

    async def status(self) -> dict:
        from bridge import client

        return await client.request("status")

    async def ping(self) -> float:
        from bridge import client

        return (await client.request("ping"))["ms"]

    async def notify(
        self, title: str, body: str, state: str, agent: str, project: str, meta: str = "", **tabs: object
    ) -> dict:
        from bridge import client

        return await client.request(
            "notify", title=title, body=body, state=state, agent=agent, project=project, meta=meta, **tabs
        )

    async def ask(
        self, title: str, options: list[str], body: str, agent: str, timeout: float, project: str
    ) -> dict:
        from bridge import client

        return await client.request(
            "ask",
            wait=timeout + 10,
            title=title,
            options=options,
            body=body,
            agent=agent,
            timeout=timeout,
            project=project,
        )

    async def remove(self, agent: str, project: str) -> dict:
        from bridge import client

        return await client.request("remove", agent=agent, project=project)

    def list_sessions(self) -> list[dict]:
        return []  # stdio proxy: use flipper_status instead

    async def alert(self) -> None:
        from bridge import client

        await client.request("alert")

    async def screenshot(self) -> bytes:
        from bridge import client

        return base64.b64decode((await client.request("screen"))["frame_b64"])

    async def device_log(self, max_bytes: int = 8192, rotated: bool = False) -> str:
        from bridge import client

        return (await client.request("device_log", max_bytes=max_bytes, rotated=rotated))["text"]

    async def open_app(self, name: str, args: str, minutes: float) -> None:
        from bridge import client

        await client.request("app_open", wait=60, name=name, args=args, minutes=minutes)

    async def close_app(self) -> None:
        from bridge import client

        await client.request("app_close", wait=60)

    async def press(self, key: str, long: bool, count: int) -> None:
        from bridge import client

        await client.request("press", wait=30, key=key, long=long, count=count)

    async def storage_list(self, path: str) -> list[dict]:
        from bridge import client

        return await client.request("storage_list", wait=30, path=path)

    async def storage_read(self, path: str, max_bytes: int) -> bytes:
        from bridge import client

        return base64.b64decode(
            (await client.request("storage_read", wait=90, path=path, max_bytes=max_bytes))["data_b64"]
        )

    async def storage_write(self, path: str, data: bytes) -> dict:
        from bridge import client

        return await client.request(
            "storage_write", wait=120, path=path, data_b64=base64.b64encode(data).decode()
        )


def _with_reason(fn: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
    """A tool whose failure reaches the agent with its reason ("Flipper away for 2m...", "a
    question is open on the Flipper..."): the SDK reports any other exception as a bare "Error
    executing tool" and logs a traceback for it."""

    @functools.wraps(fn)
    async def tool(*args: Any, **kwargs: Any) -> Any:
        try:
            return await fn(*args, **kwargs)
        except (ToolError, MCPError):
            raise
        except Exception as e:
            raise ToolError(str(e) or type(e).__name__) from e

    return tool


def build_server(
    ops: Ops, launch: LaunchOps | None = None, ir: IrOps | None = None, nfc: NfcOps | None = None
) -> MCPServer:
    # WARNING: the HTTP server must not write an access line to the daemon's log per tool call
    mcp = MCPServer("flipper", instructions=INSTRUCTIONS, log_level="WARNING")

    def tool() -> Callable[[Callable[..., Awaitable[Any]]], Any]:
        return lambda fn: mcp.tool()(_with_reason(fn))

    @tool()
    async def flipper_status() -> dict:
        """Is the Flipper connected over Bluetooth and is the bridge app running on it? `link` is
        "up", "idle" (closed on purpose; the next message connects), "down" (dropped or not
        found) or "paused" (the owner turned it off: only `flipper-bridge connect` on the
        computer turns it on); when it is down, `down_for_s`, `attempts`, `last_error` and `hint`
        say since when and what the owner should check on the Flipper."""
        return await ops.status()

    @tool()
    async def flipper_ping() -> dict:
        """Round-trip time to the Flipper in ms. Connects if needed."""
        return {"ms": round(await ops.ping(), 1)}

    @tool()
    async def flipper_notify(
        title: str,
        body: str = "",
        state: str = "running",
        agent: str = "agent",
        project: str = "",
        meta: str = "",
        ctx_pct: int | None = None,
        model: str = "",
    ) -> dict:
        """Update this session's row on the Flipper and buzz. state: idle | running (heartbeat) | done (green, short buzz) | failed (red, long buzz).
        agent: claude | cursor | codex | gemini | other short name. project: folder name of the working directory.
        meta: short stats line, <= 32 chars, e.g. 'ctx 48k out 2k'; the Stats tab's Context tokens row, kept until replaced.
        Optional, each kept until replaced: ctx_pct: share of your context window in use, 0-100 (Stats tab bar);
        model: short model name, <= 12 chars, e.g. 'opus 4.1'. When your turn is over, send state done with your
        answer (<= 600 chars) as the body: the Feed tab shows it."""
        tabs: dict[str, object] = {}
        if ctx_pct is not None:
            tabs["ctx_pct"] = ctx_pct
        if model:
            tabs["model"] = model
        # by keyword: BridgeDevice.notify's sixth positional parameter is sid, not meta
        return await ops.notify(title, body, state, agent, project, meta=meta, **tabs)

    @tool()
    async def flipper_ask(
        title: str,
        options: list[str],
        body: str = "",
        agent: str = "agent",
        project: str = "",
        timeout_s: int = 120,
    ) -> dict:
        """Ask the user a question on the Flipper and wait for a button. options: 1 to 4 short labels.
        Returns {id, index, label, elapsed_ms, timed_out}; index -1 means dismissed with Back.
        timed_out with `paused` or `busy`: not shown (the link is off, or another app is open on
        the Flipper); ask in the conversation instead."""
        return await ops.ask(title, options, body, agent, float(timeout_s), project)

    @tool()
    async def flipper_end_session(agent: str = "agent", project: str = "") -> dict:
        """Remove this session's row from the Flipper (call when your work is over)."""
        return await ops.remove(agent, project)

    @tool()
    async def flipper_alert() -> dict:
        """Stock LED + vibration + beep without changing the screen."""
        await ops.alert()
        return {"alerted": True}

    @tool()
    async def flipper_screenshot(wait_s: float = 0) -> Image:
        """Current Flipper screen as a PNG (4x scale). wait_s: wait this long first (0 to 30), to
        let an open app listen or scan without pressing a key."""
        import asyncio

        await asyncio.sleep(max(0.0, min(float(wait_s), 30.0)))
        return await _screen()

    async def _screen() -> Image:
        from bridge.cli import decode_frame, frame_png

        return Image(data=frame_png(decode_frame(await ops.screenshot())), format="png")

    @tool()
    async def flipper_open_app(name: str, args: str = "", minutes: int = 5) -> Image:
        """Start one of the Flipper's own apps and return its screen. name: Sub-GHz | 125 kHz RFID | Infrared |
        iButton | GPIO | Bad USB | NFC (may fail to start over Bluetooth), or a .fap path. args: optional, a file on the SD card to load
        (e.g. /ext/infrared/TV.ir). The agent list leaves the screen until flipper_close_app, or until
        `minutes` (1 to 30) pass. Then drive it with flipper_press and read the screen it returns."""
        await ops.open_app(name, args, float(max(1, min(int(minutes), 30))))
        import asyncio

        await asyncio.sleep(1.5)
        return await _screen()

    @tool()
    async def flipper_press(key: str, long: bool = False, count: int = 1, wait_s: float = 0.6) -> Image:
        """Press a Flipper button (up | down | left | right | ok | back) and return the screen after it.
        long=True holds the button. count repeats the press (1 to 20). Refused while a question is open
        on the Flipper: only the user's own buttons answer one.
        wait_s: how long to let the screen settle before the picture (0 to 30; longer for a scan)."""
        await ops.press(key, bool(long), int(count))
        import asyncio

        await asyncio.sleep(max(0.0, min(float(wait_s), 30.0)))
        return await _screen()

    @tool()
    async def flipper_close_app() -> dict:
        """End driving another app: close it and bring the agent list back. Always call it when done."""
        await ops.close_app()
        return {"closed": True}

    @tool()
    async def flipper_ls(path: str = "/ext") -> list[dict]:
        """List a folder on the Flipper's SD card (a path under /ext): name, size, dir. Captures live under /ext/subghz,
        /ext/nfc, /ext/lfrfid, /ext/infrared, /ext/ibutton."""
        return await ops.storage_list(path)

    @tool()
    async def flipper_read_file(path: str, max_kb: int = 64) -> str:
        """A file from the SD card as text (Flipper capture files are text: key/value lines). Binary
        content comes back as base64 with a 'base64:' prefix. max_kb: 1 to 512."""
        data = await ops.storage_read(path, max(1, min(int(max_kb), 512)) * 1024)
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError:
            return "base64:" + base64.b64encode(data).decode()

    @tool()
    async def flipper_write_file(path: str, text: str) -> dict:
        """Write a text file on the SD card (an ASCII path under /ext; the folder must exist), e.g. a .ir
        or .sub file you composed. /ext/apps, /ext/apps_data/agent_bridge and /ext/update are protected.
        Returns the path, size and md5."""
        return await ops.storage_write(path, text.encode("utf-8"))

    @tool()
    async def flipper_device_log(max_kb: int = 8) -> str:
        """The Agent Bridge app's own log from the Flipper's SD card, oldest line first: app start, every
        message it received (op, sid, state, field lengths, quiet, ignored lines), questions opened and
        answered, link drops, rejected input and why the app exited. Each line starts with seconds since
        boot. max_kb: how much of the end to return, 1 to 32; reaches into the rotated file when needed.
        Use it to debug what the device saw."""
        max_kb = min(max(int(max_kb), 1), 32)
        text = await ops.device_log(max_kb * 1024, True)
        return text or "The device log is empty: no run of a build with logging yet."

    if launch is not None:

        @tool()
        async def flipper_launch_list() -> dict:
            """The owner's launch templates (name, description, folder, agent, mode, schedule, next run,
            running). description is the owner's short line about what the template does, "" when there is
            none. A template starts a new agent session in a folder with a fixed prompt; it then gets its
            own row."""
            return await launch.launch_list()

        @tool()
        async def flipper_launch_run(name: str) -> dict:
            """Start a new agent session from the launch template `name` (see flipper_launch_list). Returns
            {ok, note}; ok false with the reason when it did not start (unknown, already running, disabled).
            Only when the user asked for it."""
            return await launch.launch_run(name)

    if ir is not None:

        @tool()
        async def flipper_ir_send(signal: str) -> dict:
            """Send one infrared signal from the Flipper, for example to switch the user's lamp. signal: an
            event the user mapped in ir.json (question, done, failed, needs_you, working, idle) or a
            `Remote:Button` name that ir.json names (see flipper_ir_remotes). Returns {ok, signal, note}; ok
            false with the reason when it was not sent (not mapped, file or button missing, a raw signal, no
            link). A signal the user did not map is never sent. Send only what the user asked for."""
            return await ir.ir_send(signal)

        @tool()
        async def flipper_ir_remotes() -> dict:
            """The infrared remotes saved on the Flipper (/ext/infrared/*.ir) and their buttons: {remotes:
            {name: {buttons: [{name, proto, addr, cmd}], unsupported: [{name, why}]}}, problems, more}.
            Reads the SD card over Bluetooth, so it takes a few seconds. It sends nothing."""
            return await ir.ir_remotes()

    if nfc is not None:

        @tool()
        async def flipper_nfc_wait_tap(timeout_s: int = 30) -> dict:
            """Wait until the user taps an NFC tag on the Flipper (1 to 120 seconds). Returns {tag, action,
            kind, timed_out}: tag is the name the user gave a known tag, or "unknown"; never the tag's UID.
            The tag's own action does not run for this tap. The Flipper's NFC setting must be On and its home
            list on screen; tell the user to tap."""
            return await nfc.nfc_wait_tap(float(timeout_s))

        @tool()
        async def flipper_tags() -> dict:
            """The user's NFC tags by name with their action (`launch:<template>` or `badge`), and the badge
            rules: {tags: [{name, action}], badge_rules, problems}. No UIDs."""
            return await nfc.nfc_tags()

    return mcp


def main() -> None:
    from bridge.ir import DaemonIr
    from bridge.launch import DaemonLaunch
    from bridge.tags import DaemonNfc

    build_server(DaemonProxy(), DaemonLaunch(), DaemonIr(), DaemonNfc()).run()


if __name__ == "__main__":
    main()
