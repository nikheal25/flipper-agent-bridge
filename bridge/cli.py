"""The `flipper-bridge` command line: setup, the daemon, the hooks, and direct device commands."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import logging
import os
import re
import shlex
import signal
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeGuard

from bridge import rpc
from bridge.device import APP_DATA_DIR, APP_GONE_WAIT_S, BODY_MAX, FAP_LOCAL, FAP_REMOTE

log = logging.getLogger("bridge.cli")


PROG = "flipper-bridge"


def _version() -> str:
    """The installed package's version; a clone that was never installed has none."""
    from importlib import metadata

    try:
        return metadata.version("flipper-agent-bridge")
    except metadata.PackageNotFoundError:
        return "(source tree, not installed)"


def _die(msg: str, code: int = 1) -> None:
    print(f"{PROG}: {msg}", file=sys.stderr)
    sys.exit(code)


class HookDeadline(BaseException):
    """A hook ran out of its own time. A BaseException, so no `except Exception` on the way (the
    transcript readers, the stats) swallows it before the hook's own handler sees it."""


def arm_deadline(seconds: float) -> Callable[[], None]:
    """Raise HookDeadline in the main thread after `seconds`; returns the function that disarms it.
    A hook that ends itself before the agent kills it still exits 0 with its own answer on stdout
    (Cursor reads a missing answer to subagentStart as a block). No timer off the main thread or
    without setitimer (Windows): the agent's own hook timeout is the limit there."""
    if (
        seconds <= 0
        or not hasattr(signal, "setitimer")
        or threading.current_thread() is not threading.main_thread()
    ):
        return lambda: None

    def fire(signum, frame) -> None:
        raise HookDeadline(f"no answer from the bridge daemon in {seconds:g}s")

    old = signal.signal(signal.SIGALRM, fire)
    signal.setitimer(signal.ITIMER_REAL, seconds)

    def disarm() -> None:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old)

    return disarm


async def cmd_scan(args) -> None:
    from bleak import BleakScanner

    print("scanning 8s...", flush=True)
    devices = await BleakScanner.discover(timeout=8.0, return_adv=True)
    rows = [(d, adv) for d, adv in devices.values() if d.name and "flipper" in d.name.lower()]
    if not rows:
        _die(f"no Flipper seen. {rpc.NOT_ADVERTISING_HINT}", 5)
    for d, adv in rows:
        print(f"{d.name}  {d.address}  rssi={adv.rssi}")


async def _connected(args):
    from bridge import client
    from bridge.daemon import PAUSE_FILE

    # a paused daemon has let go of the link (`flipper-bridge disconnect`): direct commands may use it
    if client.daemon_running() and not PAUSE_FILE.exists() and not getattr(args, "force", False):
        _die(
            "the bridge daemon holds the Bluetooth link. Use `flipper-bridge notify` / "
            "`flipper-bridge ask`, or run `flipper-bridge disconnect` first.",
            5,
        )
    try:
        return await rpc.Flipper.connect(address=args.address)
    except rpc.NotFound as e:
        _die(str(e), 5)
    except Exception as e:  # bleak errors
        _die(
            f"connect failed: {e!r}\nIf macOS never asked for Bluetooth permission: System Settings > Privacy & Security > Bluetooth > enable your terminal app.",
            5,
        )


async def cmd_ping(args) -> None:
    async with await _connected(args) as fz:
        print(f"connected to {fz.name} ({fz.device.address}), mtu={fz.client.mtu_size}")
        for i in range(args.count):
            ms = await fz.ping()
            print(f"ping {i + 1}: {ms:.0f} ms")


async def cmd_info(args) -> None:
    async with await _connected(args) as fz:
        major, minor = await fz.protobuf_version()
        info = await fz.device_info()
        if args.json:
            print(json.dumps({"protobuf": f"{major}.{minor}", **info}, indent=2))
            return
        print(f"protobuf {major}.{minor}")
        for k in (
            "hardware_name",
            "firmware_version",
            "firmware_branch",
            "firmware_build_date",
            "hardware_model",
            "radio_stack_major",
        ):
            if k in info:
                print(f"{k}: {info[k]}")
        print(f"({len(info)} keys total, --json for all)")


async def cmd_alert(args) -> None:
    async with await _connected(args) as fz:
        await fz.alert()
        print("alert sent (LED + vibro + beep)")


async def cmd_ls(args) -> None:
    async with await _connected(args) as fz:
        for e in await fz.storage_list(args.path):
            print(f"{'d' if e['dir'] else '-'} {e['size']:>8}  {e['name']}")


async def cmd_read(args) -> None:
    async with await _connected(args) as fz:
        data = await fz.storage_read(args.path)
        if args.out:
            Path(args.out).write_bytes(data)
            print(f"{len(data)} bytes -> {args.out}")
        else:
            sys.stdout.buffer.write(data)


async def cmd_write(args) -> None:
    data = Path(args.local).read_bytes()
    async with await _connected(args) as fz:
        parent = args.remote.rsplit("/", 1)[0]
        if parent:
            await fz.storage_mkdir(parent)
        await fz.storage_write(
            args.remote, data, progress=lambda s, t: print(f"\r{s}/{t}", end="", flush=True)
        )
        print(f"\nwrote {len(data)} bytes to {args.remote}, md5 {await fz.storage_md5(args.remote)}")


async def cmd_start(args) -> None:
    async with await _connected(args) as fz:
        try:
            await fz.app_start(args.name, args.args or "")
        except rpc.RpcError as e:
            if e.busy:
                _die("another app is open on the Flipper. Press Back to the desktop and retry.", 4)
            raise
        print(f"started {args.name}")


async def cmd_exit(args) -> None:
    async with await _connected(args) as fz:
        await fz.app_exit()
        print("app exit requested")


# `flipper-bridge --help` lists the commands in these groups, in this order; a command that is in
# no group shows under "Other", so a new one can never be missing from the help
HELP_GROUPS = (
    ("Start here", ("setup", "test", "status", "uninstall", "help")),
    ("The link and the daemon", ("connect", "disconnect", "reset", "log", "daemon")),
    ("Rows on the Flipper", ("notify", "ask", "remove")),
    ("Your agents", ("hooks", "statusline", "pi", "hook")),
    ("Launch, infrared and NFC", ("launch", "ir", "nfc")),
    (
        "The Flipper itself",
        (
            "scan",
            "ping",
            "info",
            "alert",
            "install",
            "send",
            "press",
            "screen",
            "settings",
            "messages",
            "device-log",
            "ls",
            "read",
            "write",
            "start",
            "exit",
        ),
    ),
)
HELP_OPTIONS = (
    ("-h, --help", "show this help"),
    ("--version", "print the version"),
    ("-a, --address ADDRESS", "Bluetooth address of the Flipper (saved after the first success)"),
    ("--force", "connect directly even if the daemon is running"),
)
HELP_NAME_WIDTH = 13  # the widest command name plus the gap before its description


def _help_text(sub) -> str:
    """The top-level help: what the tool is, the commands in groups, and where to read more."""
    import shutil
    import textwrap

    described = {action.dest: action.help or "" for action in sub._choices_actions}
    grouped = {name for _, names in HELP_GROUPS for name in names}
    groups = [*HELP_GROUPS, ("Other", tuple(name for name in described if name not in grouped))]
    width = max(60, min(shutil.get_terminal_size((100, 24)).columns, 100))
    indent = " " * (2 + HELP_NAME_WIDTH)

    def row(name: str, text: str) -> str:
        body = textwrap.fill(text, width, initial_indent=indent, subsequent_indent=indent).lstrip()
        return f"  {_paint(name.ljust(HELP_NAME_WIDTH), COMMAND)}{body}"

    out = [
        f"{_paint(f'{PROG} {_version()}', BOLD)}  ·  see your AI coding agents on a Flipper Zero",
        "",
        _paint("USAGE", BOLD),
        f"  {PROG} <command> [options]",
        f"  {PROG} <command> --help      the options of one command",
    ]
    for title, names in groups:
        rows = [row(name, described[name]) for name in names if name in described]
        if rows:
            out += ["", _paint(title.upper(), BOLD), *rows]
    out += ["", _paint("OPTIONS", BOLD)]
    out += [f"  {_paint(flag.ljust(24), COMMAND)}{text}" for flag, text in HELP_OPTIONS]
    out += [
        "",
        _paint("READ MORE", BOLD),
        f"  Docs       {REPO_URL}#readme",
        f"  Problems   {REPO_URL}#troubleshooting",
        f"  Report     {REPO_URL}/issues",
        "",
    ]
    return "\n".join(out)


def main() -> None:
    p = argparse.ArgumentParser(
        prog=PROG, description="See your AI coding agents on a Flipper Zero, over Bluetooth"
    )
    p.add_argument("--version", action="version", version=f"{PROG} {_version()}")
    p.add_argument("-a", "--address", help="BLE address/UUID (saved after first success)")
    p.add_argument("--force", action="store_true", help="connect directly even if the daemon is running")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("scan", help="list Flippers advertising nearby").set_defaults(fn=cmd_scan)
    sp = sub.add_parser("ping", help="connect and ping")
    sp.add_argument("-n", "--count", type=int, default=3)
    sp.set_defaults(fn=cmd_ping)
    sp = sub.add_parser("info", help="firmware + protobuf version")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(fn=cmd_info)
    sub.add_parser("alert", help="LED + vibrate + beep").set_defaults(fn=cmd_alert)
    sp = sub.add_parser("ls", help="list a directory on the SD card")
    sp.add_argument("path", nargs="?", default="/ext")
    sp.set_defaults(fn=cmd_ls)
    sp = sub.add_parser("read", help="read a file")
    sp.add_argument("path")
    sp.add_argument("-o", "--out")
    sp.set_defaults(fn=cmd_read)
    sp = sub.add_parser("write", help="upload a file")
    sp.add_argument("local")
    sp.add_argument("remote")
    sp.set_defaults(fn=cmd_write)
    sp = sub.add_parser("start", help="start an app (id or /ext/apps/.../x.fap)")
    sp.add_argument("name")
    sp.add_argument("args", nargs="?")
    sp.set_defaults(fn=cmd_start)
    sub.add_parser("exit", help="ask the running app to exit").set_defaults(fn=cmd_exit)
    _add_device_commands(sub)
    _add_daemon_commands(sub)
    from bridge import launch_cli

    launch_cli.add_commands(sub)
    from bridge import ir_cli, tags_cli

    ir_cli.add_commands(sub)
    tags_cli.add_commands(sub)
    sp = sub.add_parser("help", help="show this help")
    sp.set_defaults(fn=lambda a: p.print_help(), sync=True)
    p.format_help = lambda: _help_text(sub)  # the commands in groups, not argparse's one long list
    if len(sys.argv) == 1:  # the bare command: show what it can do
        p.print_help()
        sys.exit(0)
    a = p.parse_args()
    try:
        if getattr(a, "sync", False):
            a.fn(a)
        else:
            asyncio.run(a.fn(a))
    except rpc.Timeout as e:
        _die(f"timed out: {e}", 3)
    except rpc.Disconnected as e:
        _die(f"disconnected: {e}", 5)
    except rpc.RpcError as e:
        _die(f"Flipper said {e.name} ({e.status})", 6)
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as e:
        _die(str(e) or type(e).__name__)


def _content(msg) -> str:
    return msg.WhichOneof("content") or ""


async def _ensure_app(fz: rpc.Flipper, started: asyncio.Event) -> None:
    """Start our app in RPC mode. If something else is open, say so."""
    for attempt in range(8):
        try:
            await fz.app_start(FAP_REMOTE, "RPC")
            break
        except rpc.RpcError as e:
            if e.status == 15:  # INVALID_PARAMETERS: unknown app -> not installed
                _die("app not on the Flipper. Run: flipper-bridge setup", 6)
            if not e.busy:
                raise
            if attempt == 0:
                print("an app is open on the Flipper, waiting for it to close...", flush=True)
            await asyncio.sleep(1.0)
    else:
        _die("another app is open on the Flipper. Press Back to the desktop and retry.", 4)
    try:
        await asyncio.wait_for(started.wait(), 3.0)
    except TimeoutError:
        print("(no started event in 3s, pushing anyway)")


def build_message(args) -> bytes:
    state = "ask" if args.opts else args.state
    lines = [f"state={state}", f"agent={args.agent}", f"title={args.title}"]
    if args.body:
        lines.append("body=" + args.body.replace("\n", "\\n"))
    if args.opts:
        lines.append(f"opts={args.opts}")
    if args.id:
        lines.append(f"id={args.id}")
    return ("\n".join(lines) + "\n").encode()


async def cmd_install(args) -> None:
    from bridge import client

    if client.daemon_running() and not args.force:
        print(json.dumps(await client.request("install", wait=120, path=str(FAP_LOCAL))))
        return
    data = FAP_LOCAL.read_bytes()
    async with await _connected(args) as fz:
        await fz.storage_mkdir("/ext/apps/Tools")
        await fz.storage_write(
            FAP_REMOTE, data, progress=lambda s, t: print(f"\r{s}/{t}", end="", flush=True)
        )
        print(f"\ninstalled {len(data)} bytes -> {FAP_REMOTE}")


def parse_settings_text(text: str) -> dict[str, str]:
    """key -> value of a settings file, last line wins, comments and junk skipped (the app's rules)."""
    out: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line[0] in "#;" or "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key.strip():
            out[key.strip().lower()] = value.strip()
    return out


def format_settings_text(values: dict[str, str]) -> str:
    return "# Agent Bridge settings\n" + "".join(f"{k}={v}\n" for k, v in values.items())


def cmd_messages(args) -> None:
    """The Queue tab's canned messages on the Flipper: `flipper-bridge messages` prints them, `flipper-bridge messages set
    "Continue" "Run the tests" ...` replaces them (up to 8 of 60 characters) and restarts the app."""
    from bridge import client

    texts = list(args.texts)
    if texts and texts[0] == "set":
        texts = texts[1:]
    if not texts:
        print(client.call("device_file", wait=60, name="messages")["text"].rstrip("\n"))
        return
    lines = [" ".join(t.split())[:60] for t in texts if t.strip()][:8]
    body = "# Agent Bridge: one message per line for the Queue tab\n" + "".join(f"{t}\n" for t in lines)
    r = client.call("device_file", wait=60, name="messages", text=body)
    print(json.dumps({**r, "messages": lines}))


def cmd_settings(args) -> None:
    """Device settings from the computer: `flipper-bridge settings` prints the file, `flipper-bridge settings set key=value
    ...` changes lines and restarts the app (it validates them: an unknown key or value is ignored,
    see docs/running.md for the keys)."""
    from bridge import client

    pairs = list(args.pairs)
    if pairs and pairs[0] == "set":
        pairs = pairs[1:]
    current = client.call("device_settings", wait=60)["text"]
    if not pairs:
        print(current.rstrip("\n"))
        return
    values = parse_settings_text(current)
    for pair in pairs:
        if "=" not in pair:
            _die(f"expected key=value, got {pair!r}", 2)
        key, value = pair.split("=", 1)
        values[key.strip().lower()] = value.strip()
    r = client.call("device_settings", wait=60, text=format_settings_text(values))
    print(json.dumps({**r, "settings": values}))


async def cmd_device_log(args) -> None:
    """Print the app's own log from the SD card: the last 8 KB, or with --all both files whole."""
    from bridge import client
    from bridge.device import DEVICE_LOG, read_device_log

    max_bytes, rotated = (0, True) if args.all else (8192, False)
    if client.daemon_running() and not args.force:
        try:
            r = await client.request("device_log", wait=120, max_bytes=max_bytes, rotated=rotated)
        except RuntimeError as e:
            _die(str(e), 5)
        text = r["text"]
    else:
        async with await _connected(args) as fz:
            text = await read_device_log(fz, max_bytes, rotated)
    if not text:
        print(
            f"{PROG}: no device log yet ({DEVICE_LOG}); open the app once with a build that writes it",
            file=sys.stderr,
        )
        return
    sys.stdout.write(text if text.endswith("\n") else text + "\n")


async def cmd_send(args) -> None:
    replies: asyncio.Queue[bytes] = asyncio.Queue()
    started = asyncio.Event()

    frames: asyncio.Queue[bytes] = asyncio.Queue()

    def on_event(msg) -> None:
        c = _content(msg)
        if c == "gui_screen_frame":
            frames.put_nowait(bytes(msg.gui_screen_frame.data))
        elif c == "app_data_exchange_request":
            replies.put_nowait(bytes(msg.app_data_exchange_request.data))
        elif c == "app_state_response":
            state = msg.app_state_response.state
            print(f"[app {'started' if state == 1 else 'closed'}]")
            if state == 1:
                started.set()

    async with await _connected(args) as fz:
        fz.on_event = on_event
        await _ensure_app(fz, started)
        try:
            await fz.app_data_exchange(build_message(args))
        except rpc.RpcError as e:
            if e.status == 21:
                _die("the open app is not ours (or lost its link). Close it on the Flipper and retry.", 4)
            raise
        print("shown on the Flipper")
        for key in [k for k in (args.press or "").split(",") if k]:
            await asyncio.sleep(0.6)
            await fz.press(key)
            print(f"pressed {key}")
        if args.shot:
            await asyncio.sleep(0.4)
            Path(args.shot).write_bytes(frame_png(await _grab_screen(fz, frames)))
            print(f"screenshot -> {args.shot}")
        if args.state == "ask" or args.opts:
            print(f"waiting up to {args.timeout:.0f}s for a button...")
            try:
                data = await asyncio.wait_for(replies.get(), args.timeout)
            except TimeoutError:
                _die("no answer", 3)
            reply = dict(line.split("=", 1) for line in data.decode().splitlines() if "=" in line)
            print(json.dumps(reply))
        elif args.hold:
            print(f"holding the link {args.hold:.0f}s (Ctrl-C to drop)")
            await asyncio.sleep(args.hold)


def decode_frame(data: bytes, width: int = 128, height: int = 64) -> list[list[int]]:
    """Flipper screen frame: 8 pages of 128 bytes, bit b of byte (page*128+x) is pixel (x, page*8+b)."""
    px = [[0] * width for _ in range(height)]
    for y in range(height):
        for x in range(width):
            i = (y // 8) * width + x
            if i < len(data) and (data[i] >> (y % 8)) & 1:
                px[y][x] = 1
    return px


def frame_png(px: list[list[int]], scale: int = 4) -> bytes:
    import struct
    import zlib

    h, w = len(px), len(px[0])
    rows = []
    for y in range(h):
        row = bytearray()
        for x in range(w):
            row += (b"\x00\x00\x00" if px[y][x] else b"\xff\x82\x00") * scale  # Flipper orange
        rows.extend([bytes(row)] * scale)

    def chunk(tag, body):
        return (
            struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body) & 0xFFFFFFFF)
        )

    raw = b"".join(b"\x00" + r for r in rows)
    ihdr = struct.pack(">IIBBBBB", w * scale, h * scale, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


async def _grab_screen(fz: rpc.Flipper, frames: asyncio.Queue[bytes]) -> list[list[int]]:
    """Start the screen stream, take one frame, stop. `frames` is fed by the caller's on_event."""
    from bridge.proto import flipper_pb2 as pb

    m = pb.Main()
    m.gui_start_screen_stream_request.SetInParent()
    await fz.request(m)
    try:
        data = await asyncio.wait_for(frames.get(), 5.0)
    finally:
        m = pb.Main()
        m.gui_stop_screen_stream_request.SetInParent()
        await fz.request(m)
    return decode_frame(data)


async def cmd_screen(args) -> None:
    frames: asyncio.Queue[bytes] = asyncio.Queue()

    def on_event(msg) -> None:
        if _content(msg) == "gui_screen_frame":
            frames.put_nowait(bytes(msg.gui_screen_frame.data))

    async with await _connected(args) as fz:
        fz.on_event = on_event
        px = await _grab_screen(fz, frames)
    if args.out:
        Path(args.out).write_bytes(frame_png(px))
        print(f"saved {args.out}")
    else:
        for row in px:
            print("".join("#" if v else "." for v in row))


async def cmd_press(args) -> None:
    async with await _connected(args) as fz:
        await fz.press(args.key, long=args.long)
        print(f"pressed {args.key}")


def _add_device_commands(sub) -> None:
    sub.add_parser("install", help="upload the Agent Bridge app to the Flipper").set_defaults(fn=cmd_install)
    sp = sub.add_parser("send", help="show a message on the Flipper (starts the app if needed)")
    sp.add_argument("title")
    sp.add_argument("body", nargs="?", default="")
    sp.add_argument("--state", choices=["idle", "running", "ask", "done", "failed"], default="running")
    sp.add_argument("--agent", default="agent", help="short name under the icon (<=12 chars)")
    sp.add_argument("--opts", help="pipe-separated options, e.g. 'Allow|Deny' (implies --state ask)")
    sp.add_argument("--id", default="")
    sp.add_argument("--timeout", type=float, default=120.0, help="seconds to wait for a button on ask")
    sp.add_argument("--hold", type=float, default=0.0, help="keep the link open this long after sending")
    sp.add_argument("--shot", help="also save a screenshot PNG of the result")
    sp.add_argument("--press", help="then inject button presses, e.g. 'down,ok' (testing without hands)")
    sp.set_defaults(fn=cmd_send)
    sp = sub.add_parser("press", help="inject a button press: up/down/left/right/ok/back")
    sp.add_argument("key")
    sp.add_argument("--long", action="store_true")
    sp.set_defaults(fn=cmd_press)
    sp = sub.add_parser("screen", help="grab the Flipper screen (ASCII, or -o file.png)")
    sp.add_argument("-o", "--out")
    sp.set_defaults(fn=cmd_screen)
    sp = sub.add_parser(
        "settings",
        help="show the app's settings file on the Flipper, or `set key=value ...` and restart the app",
    )
    sp.add_argument(
        "pairs", nargs="*", metavar="key=value", help="after `set`: lines to change, e.g. ev_tool=off"
    )
    sp.set_defaults(fn=cmd_settings, sync=True)
    sp = sub.add_parser(
        "messages",
        help='show the Queue tab\'s canned messages on the Flipper, or `set "text" ...` and restart the app',
    )
    sp.add_argument(
        "texts", nargs="*", metavar="text", help="after `set`: the messages, up to 8 of 60 characters"
    )
    sp.set_defaults(fn=cmd_messages, sync=True)
    sp = sub.add_parser("device-log", help="print the app's own log from the Flipper SD card (last 8 KB)")
    sp.add_argument("--all", action="store_true", help="the whole log, the rotated log.1.txt first")
    sp.set_defaults(fn=cmd_device_log)


def cmd_notify(args) -> None:
    from bridge import client

    print(
        json.dumps(
            client.call(
                "notify",
                title=args.title,
                body=args.body,
                state=args.state,
                agent=args.agent,
                project=args.project,
            )
        )
    )


def cmd_remove(args) -> None:
    """Take a row off the Flipper: the session of --sid, else the newest row of --agent in --project."""
    from bridge import client

    print(json.dumps(client.call("remove", agent=args.agent, project=args.project, sid=args.sid)))


TEST_SHOW_S = 6.0  # seconds the row of `flipper-bridge test` stays on the Flipper
TEST_ROW = {"agent": "test", "project": "hello"}


def cmd_test(args) -> None:
    """Check the whole path once: show "Hello" on the Flipper, then take the row off again, so the
    check leaves nothing on the screen."""
    from bridge import client

    r = client.call("notify", title="Hello", body="flipper-agent-bridge works.", state="done", **TEST_ROW)
    shown = bool(r.get("shown"))
    if shown:
        time.sleep(TEST_SHOW_S)
    client.call("remove", sid=r.get("sid", ""), **TEST_ROW)
    if shown:
        print('ok: the Flipper showed "Hello". The test row is gone.')
    elif r.get("paused"):
        _die("not shown: the link is off. Run `flipper-bridge connect`, then try again.", 3)
    else:
        why = r.get("error") or "the Flipper is busy or away"
        _die(f"not shown: {why}. Check `flipper-bridge status`.", 3)


def cmd_ask(args) -> None:
    from bridge import client

    opts = [o.strip() for o in args.opts.split("|") if o.strip()]
    r = client.call(
        "ask",
        wait=args.timeout + 10,
        title=args.title,
        body=args.body,
        options=opts,
        agent=args.agent,
        project=args.project,
        timeout=args.timeout,
    )
    print(json.dumps(r))
    sys.exit(0 if not r.get("timed_out") and r.get("index", -1) >= 0 else 3)


LAUNCH_AGENT = Path.home() / "Library" / "LaunchAgents" / "com.flipper-agent-bridge.daemon.plist"


def _launch_agent_plist() -> str:
    import plistlib

    from bridge.daemon import HOME

    log = HOME / "launchd.log"
    plist: dict = {
        "Label": "com.flipper-agent-bridge.daemon",
        # installed: -P keeps the working directory (the home folder) off the import path
        "ProgramArguments": [sys.executable, *([] if source_tree() else ["-P"]), "-m", "bridge.daemon"],
        # from a clone the daemon imports `bridge` from its working directory; installed, any folder
        "WorkingDirectory": str(source_tree() or Path.home()),
        "RunAtLoad": True,
        "KeepAlive": True,
        "StandardOutPath": str(log),
        "StandardErrorPath": str(log),
    }
    if os.environ.get("FZ_HOME"):
        # launchd passes no environment: without this the service would use ~/.config while the
        # clients, started with FZ_HOME, look for its socket in FZ_HOME and never find it
        plist["EnvironmentVariables"] = {"FZ_HOME": str(HOME)}
    # plistlib escapes the paths: a repo under a folder with & or < in its name stays valid XML
    return plistlib.dumps(plist, sort_keys=False).decode()


# the daemon's own command line (`python -m bridge.daemon`), as pkill -f reads it: a bare
# `bridge.daemon` also matched an editor or a pager open on bridge/daemon.py, and `start` kills with -9
DAEMON_PROCESS = r"[-]m bridge[.]daemon"


def source_tree() -> Path | None:
    """The clone this code runs from; None when it is installed as a package (`uv tool install`)."""
    root = Path(__file__).resolve().parent.parent
    return root if (root / "pyproject.toml").is_file() else None


def python_cmd(module: str) -> str:
    """The shell command that runs one of our modules with this interpreter, for a hook entry:
    the interpreter directly, no launcher startup per event. From a clone also PYTHONPATH, because
    hooks run from the agent's working directory and macOS can hide the venv's .pth files."""
    tree = source_tree()
    prefix = f"PYTHONPATH={sh_quote(str(tree))} " if tree else ""
    # -P: the working directory stays off the import path, so a project with its own `bridge`
    # folder cannot shadow this package
    return f"{prefix}{sh_quote(sys.executable)} -P -m {module}"


def paths_note() -> str:
    """What to do after moving the code: only a clone has that problem."""
    if source_tree() is None:
        return ""
    return f"The entries point at this clone: run `{PROG} setup` again after moving it."


def cmd_daemon(args) -> None:
    import shutil
    import subprocess

    from bridge import client
    from bridge.daemon import LOG, MCP_URL, PIDFILE, SOCKET

    uid = os.getuid()
    if args.action in ("install", "uninstall") and not shutil.which("launchctl"):
        _die(
            "the login service needs macOS (launchctl). Elsewhere the daemon starts on demand; "
            "`flipper-bridge daemon start` starts it now.",
            2,
        )
    if args.action == "install":
        client.allow_spawn()
        if client.daemon_running():
            try:
                client.call("stop", wait=5)
            except Exception:
                pass
        subprocess.run(["pkill", "-f", DAEMON_PROCESS], capture_output=True)  # strays from auto-spawn
        time.sleep(1.5)
        LAUNCH_AGENT.parent.mkdir(parents=True, exist_ok=True)
        LAUNCH_AGENT.write_text(_launch_agent_plist())
        subprocess.run(["launchctl", "bootout", f"gui/{uid}", str(LAUNCH_AGENT)], capture_output=True)
        r = subprocess.run(
            ["launchctl", "bootstrap", f"gui/{uid}", str(LAUNCH_AGENT)], capture_output=True, text=True
        )
        if r.returncode:
            _die(f"launchctl bootstrap failed: {r.stderr.strip()}")
        print(f"installed login service {LAUNCH_AGENT.name}; MCP endpoint {MCP_URL}. {paths_note()}".rstrip())
        print(f"daemon running (pid {client.call('status').get('pid')}); it starts by itself at every login")
        return
    if args.action == "uninstall":
        subprocess.run(["launchctl", "bootout", f"gui/{uid}", str(LAUNCH_AGENT)], capture_output=True)
        LAUNCH_AGENT.unlink(missing_ok=True)
        print("login service removed")
        return
    if args.action == "status":
        managed = "login service" if LAUNCH_AGENT.exists() else "started on demand"
        if not client.daemon_running():
            print(f"daemon: not running ({managed})")
            return
        print(json.dumps({"managed_by": managed, **client.call("status")}, indent=2))
    elif args.action == "start":
        # automation runs this too (the pi extension of a session that is still open), so it
        # does not end an uninstall: setup, `connect` and `daemon install` do, the owner types those
        if not client.spawn_allowed():
            _die(client.NOT_SET_UP, 5)
        if not client.daemon_running():
            # processes without a socket are wrecks (wedged shutdown, waiting on a dead lock holder)
            subprocess.run(["pkill", "-9", "-f", DAEMON_PROCESS], capture_output=True)
            SOCKET.unlink(missing_ok=True)
            time.sleep(0.5)
        print(json.dumps(client.call("status")))
    elif args.action == "stop":
        if client.daemon_running():
            try:
                client.call("stop", wait=5)
            except Exception:
                pass
            print("daemon: stopped")
        else:
            print("daemon: not running")
        SOCKET.unlink(missing_ok=True)
        PIDFILE.unlink(missing_ok=True)
    elif args.action == "log":
        print(LOG.read_text(errors="replace")[-4000:] if LOG.exists() else "(no log yet)")


def _read_tail(path: str, tail_bytes: int) -> str:
    """Last `tail_bytes` of a file as text; empty string when it cannot be read."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - tail_bytes))
            return f.read().decode("utf-8", errors="replace")
    except (OSError, ValueError, TypeError):
        return ""


REPLY_LIMIT = BODY_MAX  # characters of the last answer shown as the Done body (BODY_LEN on the device)


def tidy_reply(text: object, limit: int = REPLY_LIMIT, newlines: bool = False) -> str:
    """An agent reply made readable on a 128x64 screen: code blocks dropped, markdown marks (bold,
    code ticks, table pipes, heading and quote markers) removed, spaces collapsed. newlines=True keeps
    the line breaks (blank lines dropped); otherwise it is one line. '' for anything but a string."""
    if not isinstance(text, str):
        return ""
    text = re.sub(r"```.*?```", " ", text, flags=re.S)  # code blocks are unreadable at this size
    text = re.sub(r"(?m)^[ \t]*(?:#{1,6}|>+)[ \t]*", "", text)
    text = re.sub(r"[`*]+|__+", "", text).replace("|", " ")
    if newlines:
        lines = (" ".join(line.split()) for line in text.splitlines())
        return "\n".join(line for line in lines if line)[:limit]
    return " ".join(text.split())[:limit]


def _last_assistant_raw(transcript_path: str, tail_bytes: int, sep: str = " ") -> str:
    """Text of the last main-thread assistant entry with text in the transcript's tail, unprocessed."""
    text = ""
    for line in _read_tail(transcript_path, tail_bytes).splitlines():
        try:
            d = json.loads(line)
        except (ValueError, RecursionError):  # a corrupt line or one nested too deep
            continue
        if not isinstance(d, dict) or d.get("type") != "assistant" or d.get("isSidechain"):
            continue
        msg = d.get("message")
        content = msg.get("content") if isinstance(msg, dict) else None
        if not isinstance(content, list):
            continue
        parts = [b.get("text") for b in content if isinstance(b, dict) and b.get("type") == "text"]
        joined = sep.join(x for x in parts if isinstance(x, str) and x).strip()
        if joined:
            text = joined
    return text


def last_assistant_text(
    transcript_path: str, limit: int = REPLY_LIMIT, tail_bytes: int = 256 * 1024, newlines: bool = False
) -> str:
    """The agent's last reply from a Claude Code transcript (JSONL), tidied for a 128x64 screen."""
    raw = _last_assistant_raw(transcript_path, tail_bytes, "\n" if newlines else " ")
    return tidy_reply(raw, limit, newlines)


META_MAX = 32  # the device shows at most this many characters bottom-left of the detail screen


def _safe_int(v: object) -> int | None:
    """An int in [0, 10**9], or None for anything missing, odd or absurd."""
    if isinstance(v, bool) or not isinstance(v, int | float | str):
        return None
    try:
        n = int(v)
    except (ValueError, TypeError, OverflowError):
        return None
    return n if 0 <= n <= 10**9 else None


def _short_model(name: object) -> str:
    """'claude-opus-4-1-20250805' -> 'opus'; anything unrecognisable -> ''."""
    if not isinstance(name, str):
        return ""
    m = re.match(r"(?:.*?claude-)?([a-z]+)", name.strip().lower())
    return m.group(1)[:10] if m else ""


TRANSCRIPT_TAIL = 1024 * 1024  # bytes of the transcript read per hook: enough for a long turn


def session_stats(transcript_path: str, tail_bytes: int = TRANSCRIPT_TAIL) -> dict:
    """Usage of the last assistant turn in a Claude Code transcript: ctx, out (tokens), model (short
    name), model_id (as written), turn_out (output tokens since the last prompt, only when that
    prompt is inside the tail: a count is exact or absent). Subagent sidechain and
    synthetic entries do not count.

    Keys are present only when the value is known and sane; never raises."""
    stats: dict = {}
    try:
        chunk = _read_tail(transcript_path, tail_bytes)
        last_usage: object = None
        last_model: object = None
        turn_out: int | None = None  # output tokens since the last prompt (what the terminal counts up)
        for line in chunk.splitlines():
            try:
                d = json.loads(line)
            except (ValueError, RecursionError):
                continue
            if not isinstance(d, dict) or d.get("isSidechain"):
                continue
            msg = d.get("message")
            if _is_prompt(d):
                turn_out = 0
                continue
            if d.get("type") != "assistant":
                continue
            if not isinstance(msg, dict) or msg.get("model") == "<synthetic>":
                continue
            if isinstance(msg.get("usage"), dict):
                last_usage = msg["usage"]
                out = _safe_int(msg["usage"].get("output_tokens"))
                if out is not None and turn_out is not None:
                    turn_out += out
            if msg.get("model"):
                last_model = msg["model"]
        if isinstance(last_usage, dict):
            parts = [
                _safe_int(last_usage.get(k))
                for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
            ]
            if any(x is not None for x in parts):
                stats["ctx"] = sum(x or 0 for x in parts)
            out = _safe_int(last_usage.get("output_tokens"))
            if out is not None:
                stats["out"] = out
        if turn_out is not None:
            stats["turn_out"] = turn_out
        model = _short_model(last_model)
        if model:
            stats["model"] = model
        if isinstance(last_model, str) and last_model.strip():
            stats["model_id"] = last_model.strip()[:80]
    except Exception:  # a stats line is a nicety; never let it break a hook
        return {}
    return stats


CTX_WINDOW = 200_000  # tokens, Claude models
CTX_WINDOW_1M = 1_000_000  # model ids containing "1m" (claude-sonnet-4-5[1m])


def context_window(model: object) -> int | None:
    """Context window in tokens for a model id: 1M when it contains '1m' (or '[1m]'), 200k for any
    other Claude id, None for an unknown family (then no percentage is sent)."""
    if not isinstance(model, str):
        return None
    s = model.strip().lower()
    if "claude-" not in s:
        return None
    return CTX_WINDOW_1M if "1m" in s else CTX_WINDOW


def context_pct(ctx: object, model: object) -> int | None:
    """Share of the context window in use, 0..100; None when the count or the model family is unknown.
    The transcript names the API model without the [1m] alias, so a count above 200k is read as the
    1M variant (a 200k model cannot hold it)."""
    window = context_window(model)
    n = _safe_int(ctx)
    if window is None or n is None:
        return None
    if n > window:
        window = CTX_WINDOW_1M
    return min(100, (n * 100 + window // 2) // window)


def model_label(model: object) -> str:
    """Model name for the Stats tab, <= 12 chars: 'claude-opus-4-1-20250805' -> 'opus 4.1',
    'claude-3-5-sonnet-20241022' -> 'sonnet 3.5'; '' for anything that is not a Claude model id."""
    if not isinstance(model, str):
        return ""
    m = re.search(r"claude-([a-z0-9._@\[\]-]+)", model.strip().lower())
    if not m:
        return ""
    parts = [p for p in re.split(r"[-_.@\[\]]+", m.group(1)) if p]
    family = next((p for p in parts if p.isalpha()), "")
    if not family:
        return ""
    version = ".".join([p for p in parts if p.isdigit() and len(p) <= 2][:2])  # dates are 8 digits
    return f"{family} {version}".strip()[:12]


TURNS_MAX = 9999
TURNS_FILE_MAX = 64 * 1024 * 1024  # a transcript bigger than this is not scanned for the turn count


def _is_prompt(d: object) -> bool:
    """A transcript entry the user typed: not a tool result, meta entry, slash command output,
    interruption notice, compaction summary or subagent sidechain."""
    if not isinstance(d, dict) or d.get("type") != "user":
        return False
    if d.get("isMeta") or d.get("isSidechain") or d.get("isCompactSummary"):
        return False
    msg = d.get("message")
    content = msg.get("content") if isinstance(msg, dict) else None
    if isinstance(content, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
            return False
        texts = [b.get("text") for b in content if isinstance(b, dict) and b.get("type") == "text"]
        content = next((t for t in texts if isinstance(t, str)), None)
    if not isinstance(content, str):
        return False
    text = content.lstrip()
    return bool(text) and not text.startswith(("<", "[Request interrupted"))


def count_turns(transcript_path: str, max_bytes: int = TURNS_FILE_MAX) -> int | None:
    """Prompts the user gave in a Claude Code transcript, capped at TURNS_MAX. Reads the whole file,
    so the hook asks for it on Stop only; None when the file is missing, unreadable or over max_bytes."""
    try:
        if os.path.getsize(transcript_path) > max_bytes:
            return None
        n = 0
        with open(transcript_path, "rb") as f:
            for line in f:
                if b'"user"' not in line or b'"tool_result"' in line:
                    continue  # cheap filter: most lines are assistant entries or tool output
                try:
                    if _is_prompt(json.loads(line)):
                        n += 1
                except (ValueError, RecursionError):
                    continue
        return min(n, TURNS_MAX)
    except (OSError, ValueError, TypeError):
        return None


def _fmt_tokens(n: int) -> str:
    if n < 1000:
        return str(n)
    if n < 1_000_000:
        return f"{round(n / 1000)}k"
    return f"{n / 1_000_000:.1f}M"


def format_meta(stats: dict) -> str:
    """The context size as a short token count ("719k"): the input tokens of the last assistant
    message, cache included, exactly as the transcript records them. '' when unknown."""
    try:
        ctx = _safe_int(stats.get("ctx"))
        if ctx is None:
            return ""
        return "".join(c for c in _fmt_tokens(ctx) if 0x20 <= ord(c) <= 0x7E)[:META_MAX]
    except Exception:
        return ""


def _hook_meta(data: dict, turns: bool = False) -> dict:
    """Stats keys for a notify call, from the transcript: `meta` (the stats line), `ctx_pct`, `model`,
    and with turns=True `turns`. Only what is known and sane; {} on any trouble."""
    try:
        path = data.get("transcript_path")
        if not path:
            return {}
        stats = session_stats(str(path))
        out: dict = {}
        meta = format_meta(stats)
        if meta:
            out["meta"] = meta
        pct = context_pct(stats.get("ctx"), stats.get("model_id"))
        if pct is not None:
            out["ctx_pct"] = pct
        label = model_label(stats.get("model_id"))
        if label:
            out["model"] = label
        turn_out = _safe_int(stats.get("turn_out"))
        if turn_out is not None:  # output tokens of this turn, as the terminal shows them
            out["tok"] = _fmt_tokens(turn_out)
        if turns:
            n = count_turns(str(path))
            if n is not None:
                out["turns"] = n
        return out
    except Exception as e:
        log.warning("flipper-bridge hook: transcript stats skipped: %r", e)
        return {}


def time_left(resets_at: object, now: float) -> str:
    """How long until a Unix time (seconds) as short text: "3d4h", "2h13m", "45m", "<1m"; "" when
    it is not a number or already past."""
    if isinstance(resets_at, bool) or not isinstance(resets_at, int | float):
        return ""
    left = int(resets_at - now)
    if left <= 0:
        return ""
    days, rest = divmod(left, 86400)
    hours, rest = divmod(rest, 3600)
    minutes = rest // 60
    if days:
        return f"{days}d{hours}h"
    if hours:
        return f"{hours}h{minutes:02d}m"
    return f"{minutes}m" if minutes else "<1m"


def statusline_keys(data: dict, now: float | None = None) -> dict:
    """Stats keys from a Claude Code status line payload (the JSON Claude Code gives a statusLine
    command): plan5h / plan7d (rate_limits.*.used_percentage, subscribers only), cost
    (cost.total_cost_usd as "$1.23"), ctx_pct (context_window.used_percentage), model
    (model.display_name) and reset5h / reset7d (time until rate_limits.*.resets_at, as "2h13m").
    Only what is present and sane; never raises."""
    out: dict = {}
    if now is None:
        now = time.time()
    try:
        limits = data.get("rate_limits") or {}
        for key, window in (("plan5h", "five_hour"), ("plan7d", "seven_day")):
            pct = (limits.get(window) or {}).get("used_percentage")
            if isinstance(pct, int | float) and not isinstance(pct, bool) and 0 <= pct <= 100:
                out[key] = int(round(pct))
            left = time_left((limits.get(window) or {}).get("resets_at"), now)
            if left:
                out["reset" + key[4:]] = left  # reset5h / reset7d
        usd = (data.get("cost") or {}).get("total_cost_usd")
        if isinstance(usd, int | float) and not isinstance(usd, bool) and 0 <= usd < 10_000:
            out["cost"] = f"${usd:.2f}"
        pct = (data.get("context_window") or {}).get("used_percentage")
        if isinstance(pct, int | float) and not isinstance(pct, bool) and 0 <= pct <= 100:
            out["ctx_pct"] = int(round(pct))
        name = (data.get("model") or {}).get("display_name")
        if isinstance(name, str) and name.strip():
            out["model"] = name.strip()[:12]
    except Exception as e:
        log.warning("flipper-bridge statusline: payload skipped: %r", e)
    return out


def statusline_text(keys: dict) -> str:
    """The line Claude Code shows when no other status line is wrapped: what the Flipper got."""
    parts = []
    if keys.get("model"):
        parts.append(str(keys["model"]))
    if "ctx_pct" in keys:
        parts.append(f"ctx {keys['ctx_pct']}%")
    if "plan5h" in keys:
        parts.append(f"5h {keys['plan5h']}%")
    if "plan7d" in keys:
        parts.append(f"wk {keys['plan7d']}%")
    if keys.get("cost"):
        parts.append(str(keys["cost"]))
    return " | ".join(parts)


STATUSLINE_DEADLINE_S = 3.0  # seconds the status line waits for the daemon before printing anyway


def cmd_statusline(args) -> None:
    """Claude Code statusLine command: forwards plan usage, cost, context and model to the Flipper
    (quiet, deduplicated by the daemon) and prints the status line: the wrapped command's output
    when one was there before, else a short summary. Never fails Claude Code."""
    import subprocess

    from bridge import client

    raw = sys.stdin.read()
    try:
        data = json.loads(raw)
    except Exception:
        data = {}
    if not isinstance(data, dict):
        data = {}
    keys = statusline_keys(data)
    disarm = arm_deadline(STATUSLINE_DEADLINE_S)  # a slow daemon must not blank the line
    try:
        cwd = (data.get("workspace") or {}).get("current_dir") or data.get("cwd") or os.getcwd()
        project = os.path.basename(str(cwd).rstrip("/")) or "home"
        if keys:
            client.call(
                "stats", wait=10, sid=hook_sid(args.agent, data.get("session_id"), project), fire=True, **keys
            )
    except (Exception, HookDeadline) as e:  # a dead Flipper must never break the status line
        print(f"flipper-bridge statusline: {e}", file=sys.stderr)
    finally:
        disarm()
    if args.wrap:
        try:
            r = subprocess.run(args.wrap, shell=True, input=raw, capture_output=True, text=True, timeout=5)
            sys.stdout.write(r.stdout)
        except Exception as e:
            print(f"flipper-bridge statusline: wrapped command failed: {e}", file=sys.stderr)
            print(statusline_text(keys))
    else:
        print(statusline_text(keys))
    sys.exit(0)


def subagent_name(agent_type: object) -> str:
    """A subagent's name for the Agents tab: its type ('Explore', 'general-purpose', a custom agent's
    frontmatter name) without a plugin scope ('my-plugin:reviewer' -> 'reviewer'); 'agent' if unnamed."""
    if not isinstance(agent_type, str):
        return "agent"
    return agent_type.strip().rsplit(":", 1)[-1].strip()[:40] or "agent"


SUBAGENT_TASK_TYPES = ("subagent", "teammate")  # background_tasks types that are agents
SUBAGENT_RESULT_LIMIT = 120  # characters of a finished subagent's final text (Agents tab)


def _subagent_stop_keys(data: dict) -> dict:
    """Extras for the SubagentStop call: `result`, the subagent's final text (`last_assistant_message`)
    tidied like the reply, line breaks kept, first SUBAGENT_RESULT_LIMIT chars. Never raises."""
    try:
        result = tidy_reply(data.get("last_assistant_message"), SUBAGENT_RESULT_LIMIT, newlines=True).rstrip()
        return {"result": result} if result else {}
    except Exception as e:
        log.warning("flipper-bridge hook: subagent result skipped: %r", e)
        return {}


STOP_BODY_FALLBACK = "Turn finished. Waiting for you."


def stop_body(data: dict) -> str:
    """The Done body: the turn's answer (the payload's last_assistant_message, else the transcript),
    tidied to REPLY_LIMIT chars with its line breaks; STOP_BODY_FALLBACK when there is none. Never
    raises."""
    try:
        reply = tidy_reply(data.get("last_assistant_message"), REPLY_LIMIT, newlines=True)
        if not reply and data.get("transcript_path"):
            reply = last_assistant_text(str(data["transcript_path"]), REPLY_LIMIT, newlines=True)
        return reply or STOP_BODY_FALLBACK
    except Exception as e:
        log.warning("flipper-bridge hook: reply skipped: %r", e)
        return STOP_BODY_FALLBACK


def _stop_keys(data: dict) -> dict:
    """Extras for the Stop notify: `subagents_idle` when the payload's background_tasks lists no
    agent in flight. Never raises."""
    out: dict = {}
    try:
        tasks = data.get("background_tasks")
        if isinstance(tasks, list) and not any(
            isinstance(t, dict) and t.get("type") in SUBAGENT_TASK_TYPES for t in tasks
        ):
            out["subagents_idle"] = True
    except Exception as e:
        log.warning("flipper-bridge hook: reply skipped: %r", e)
    return out


ACTIVITY_ENTRY_LIMIT = 80  # characters of one tool call on the Feed tab
_CD_PREFIX = re.compile(r'^\s*cd\s+(?:"[^"]*"|\'[^\']*\'|\S+)\s*(?:&&|;)\s*')


def plain_command(cmd: str) -> str:
    """A shell command as one line, without the leading `cd <dir> &&` an agent puts in front of
    most commands: on a 128 px screen that prefix hid what the command does."""
    cmd = " ".join(str(cmd or "").split())
    return _CD_PREFIX.sub("", cmd, count=1) or cmd


def tool_label(tool: object) -> str:
    """The tool's name as the agent gave it, for the title: an MCP tool (`mcp__server__name`)
    is shown as its own name. Nothing is renamed; "tool" when the payload has none."""
    name = " ".join(str(tool or "").split())
    if name.startswith("mcp__"):
        parts = [p for p in name.split("__") if p]
        name = parts[-1] if len(parts) > 1 else name
    return name[:40]  # empty when the payload names no tool: the device shows the state instead


def describe_tool(tool: str, ti: dict) -> tuple[str, str]:
    """Title + one-line detail for a tool call. The title is the tool's name as the agent sent
    it (tool_label); the detail (<= ACTIVITY_ENTRY_LIMIT chars) is what the call is about, taken
    from the payload: the tool's own description when it has one, else its main argument (the
    command without a leading `cd <dir> &&`, the file name, the pattern, the query)."""

    def short_path(v: str) -> str:
        return v.rsplit("/", 1)[-1] if "/" in v else v

    def cut(v: object) -> str:
        return " ".join(str(v or "").split())[:ACTIVITY_ENTRY_LIMIT]

    description = cut(ti.get("description"))
    path = short_path(str(ti.get("file_path") or ti.get("path") or ""))
    command = plain_command(str(ti.get("command") or ""))
    detail = (
        description
        or cut(command)
        or cut(path)
        or cut(ti.get("pattern"))
        or cut(ti.get("url") or ti.get("query") or ti.get("prompt"))
    )
    return tool_label(tool), detail


def hook_sid(agent: str, session_id: object, project: str) -> str:
    """Row key for a hook call: the agent session (`claude:1a2b3c4d`), so a session that changes
    directory keeps one row; `agent:project` when the payload carries no session id."""
    if isinstance(session_id, str) and session_id.strip():
        return f"{agent[:12]}:{session_id.strip()[:8]}"
    return f"{agent[:12]}:{project[:24]}"


# Hook events that matter even when fired inside a subagent (`agent_id` set): the subagent list,
# its tool calls and failures, and anything that needs the owner. Everything else is the main
# conversation's. A subagent's PermissionRequest is here so that its row says what is waiting:
# the hook sends the Needs you note and returns at once, and Claude Code asks by itself.
SUBAGENT_EVENTS = (
    "SubagentStart",
    "SubagentStop",
    "PreToolUse",
    "PostToolUseFailure",
    "PermissionRequest",
    "Notification",
)


def canonical_hook_event(name: object) -> str:
    """Claude spells events `PreToolUse`; Cursor runs this same command with `preToolUse`.

    Match case-insensitively so a tool call stays the quiet row update. An unknown spelling
    is returned unchanged (the caller then sends a quiet note, not a screen takeover).
    """
    if not isinstance(name, str):
        return ""
    key = name.strip()
    known = (
        "SessionStart",
        "SessionEnd",
        "UserPromptSubmit",
        "PreToolUse",
        "PostToolUse",
        "PostToolUseFailure",
        "Stop",
        "Notification",
        "PermissionRequest",
        "SubagentStart",
        "SubagentStop",
        "PreCompact",
        "StopFailure",
    )
    folded = {n.lower(): n for n in known}
    return folded.get(key.lower(), key)


HOOK_DEADLINE_S = 15.0  # seconds a hook (but a permission question) may take; Claude Code's limit is 20
# bytes of a permission question's detail, JSON-encoded, that go to the Flipper whole (the daemon's
# socket takes lines up to 64 KiB); a longer one is left to the terminal
PERMISSION_TEXT_MAX = 48 * 1024


def permission_detail(ti: object) -> str:
    """What a permission question is about, for its body and the badge rules: the command, else
    the file, else the tool's description, else its whole input as JSON. Never cut here."""
    ti = ti or {}
    if not isinstance(ti, dict):
        return str(ti)
    return str(ti.get("command") or ti.get("file_path") or ti.get("description") or json.dumps(ti))


# The tools Claude Code documents as "require user interaction": their permission request is a
# question or a plan, not a yes or no, and a bare "allow" does not answer it. The Flipper puts no
# Allow / Deny for them. The computer asks, and the Notification hook shows the Needs you alert.
INTERACTIVE_TOOLS = ("AskUserQuestion", "ExitPlanMode")


def cmd_hook(args) -> None:
    """Claude Code hook entry point: reads the hook JSON on stdin, never fails the hook."""
    from bridge import client

    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}
    if not isinstance(data, dict):  # valid JSON but not an object: treat as empty
        data = {}
    if "cursor_version" in data or os.environ.get("CURSOR_VERSION"):
        # Cursor runs the hooks in ~/.claude/settings.json as well as its own: this call is a
        # Cursor session, and its own hooks (bridge.hooks_cursor) already feed its row. A second
        # row named after Cursor's working directory would be the same session twice.
        sys.exit(0)
    event = canonical_hook_event(data.get("hook_event_name") or args.event)
    # the hook ends itself before Claude Code's timeout (`flipper-bridge hooks install` writes 20 s, and the
    # permission wait + 30 s for PermissionRequest), so a slow daemon costs the agent less
    asking = event == "PermissionRequest" and args.timeout > 0 and not data.get("agent_id")
    disarm = arm_deadline(args.timeout + 25 if asking else HOOK_DEADLINE_S)
    try:
        cwd = data.get("cwd")
        cwd = cwd if isinstance(cwd, str) and cwd else os.getcwd()  # raises when cwd was deleted
        project = os.path.basename(cwd.rstrip("/")) or "home"
        agent = args.agent
        common = {
            "sid": hook_sid(agent, data.get("session_id"), project),
            "agent": agent,
            "project": project,
            "cwd": cwd,  # on every call: a restarted daemon relearns the folder at the next event
        }
        stats_events = ("UserPromptSubmit", "PreToolUse", "Stop", "Notification")
        stats = _hook_meta(data, turns=event == "Stop") if event in stats_events else {}
        if data.get("agent_id") and event not in SUBAGENT_EVENTS:
            pass  # fired inside a subagent: the main row is about the main conversation only
        elif event == "SessionStart":
            client.call(
                "notify",
                wait=30,
                title="Session open",
                body="Waiting for a task",
                state="idle",
                quiet=True,
                fire=True,
                ev="session",
                **common,
            )
        elif event == "UserPromptSubmit":
            prompt = (data.get("prompt") or "").strip().replace("\n", " ")[:120]
            client.call(
                "notify",
                wait=30,
                title="New task",
                body=prompt,
                state="running",
                quiet=True,
                fire=True,
                ev="task",
                **common,
                **stats,
            )
        elif event == "PreToolUse" and data.get("agent_id"):
            # a tool call inside a subagent: it keeps that subagent listed as running on the Agents
            # tab and never touches the main row (the main turn may already be over)
            client.call(
                "subagent",
                wait=30,
                event="start",
                agent_id=str(data.get("agent_id") or ""),
                name=subagent_name(data.get("agent_type")),
                quiet=True,
                fire=True,
                **common,
            )
        elif event == "PreToolUse":
            title, detail = describe_tool(data.get("tool_name") or "", data.get("tool_input") or {})
            client.call(
                "notify",
                wait=30,
                title=title,
                body=detail,
                state="running",
                quiet=True,
                fire=True,
                activity=True,  # the daemon adds it to the session's feed, newest first
                ev="tool",
                **common,
                **stats,
            )
        elif event == "PostToolUse":
            pass  # PreToolUse already said what is running; the next event says what happens next
        elif event == "PostToolUseFailure":
            tool = tool_label(data.get("tool_name") or "")
            error = " ".join(str(data.get("error") or "").split())
            client.call(
                "notify",
                wait=30,
                title=tool,
                body=f"x {tool}: {error}"[:ACTIVITY_ENTRY_LIMIT] if error else f"x {tool}",
                state="running",
                quiet=True,
                fire=True,
                activity=True,
                ev="tool",
                **common,
            )
        elif event == "StopFailure":
            # the turn ended on an API error (rate_limit, overloaded, ...): the Failed row, with the
            # error name Claude Code gives
            client.call(
                "notify",
                wait=30,
                title=str(data.get("error") or "Failed")[:40],
                body=" ".join(str(data.get("last_assistant_message") or "").split())[:BODY_MAX],
                state="failed",
                fire=True,
                **common,
            )
        elif event == "Stop":
            # a message the owner picked on the Flipper's Queue tab becomes the agent's next
            # instruction: the hook "blocks" the stop with it (Claude Code's own continue mechanism)
            try:
                queued = client.call("outbox_pop", wait=10, **common).get("text")
            except Exception:  # an older daemon without the op: the Done row still goes out
                queued = None
            if queued:
                print(json.dumps({"decision": "block", "reason": str(queued)}))
                client.call(
                    "notify",
                    wait=30,
                    title="Message",
                    body=str(queued),  # a Feed entry: the daemon puts the "> " in front
                    state="running",
                    quiet=True,
                    fire=True,
                    activity=True,
                    ev="task",  # the device's New task event: the message reached the agent
                    **common,
                )
                sys.exit(0)
            client.call(
                "notify",
                wait=30,
                title="Done",
                body=stop_body(data),
                state="done",
                fire=True,
                **common,
                **stats,
                **_stop_keys(data),
            )
        elif event in ("SubagentStart", "SubagentStop"):
            client.call(
                "subagent",
                wait=30,
                event="start" if event == "SubagentStart" else "stop",
                agent_id=str(data.get("agent_id") or ""),
                name=subagent_name(data.get("agent_type")),
                quiet=True,
                fire=True,
                **common,
                **(_subagent_stop_keys(data) if event == "SubagentStop" else {}),
            )
        elif event == "SessionEnd":
            client.call("remove", wait=30, **common)
        elif event == "Notification" and data.get("notification_type") == "idle_prompt":
            # Claude Code fires this a minute after the turn ended: the row already shows "Done" and
            # the answer, and replacing them with "Waiting for you" threw the answer away
            pass
        elif event == "Notification":
            kind = data.get("notification_type", "")
            msg = (data.get("message", "") or data.get("title", "")).replace("\n", " ")
            title = {
                "permission_prompt": "Needs you",
                "elicitation_dialog": "Has a question",
            }.get(kind, "Note")
            client.call(
                "notify",
                wait=30,
                title=title,
                body=msg[:BODY_MAX] or "Check the terminal",
                state="idle",
                **common,
                **stats,
            )
        elif event == "PermissionRequest" and data.get("tool_name") in INTERACTIVE_TOOLS:
            pass  # not a yes or no: the computer asks, the Notification hook shows Needs you
        elif event == "PermissionRequest" and (
            args.timeout <= 0
            or data.get("agent_id")
            or len(json.dumps(permission_detail(data.get("tool_input")))) > PERMISSION_TEXT_MAX
        ):
            # permission_wait_s = 0: the terminal asks; the row just says what is waiting (the
            # Needs you event: yellow blink, buzz and sound by default). So does a request too long
            # to send whole: the badge rules could not see all of it. So does a subagent's request:
            # the hook must not hold it, because no terminal prompt shows while this hook waits
            client.call(
                "notify",
                wait=30,
                title=f"Allow {data.get('tool_name') or ''}?",
                body=permission_detail(data.get("tool_input"))[:BODY_MAX],
                state="idle",
                fire=True,
                **common,
            )
        elif event == "PermissionRequest":
            r = client.call(
                "ask",
                wait=args.timeout + 10,
                title=f"Allow {data.get('tool_name') or ''}?",
                # whole, not cut to the screen's BODY_MAX: the daemon matches the badge rules
                # (tags.json) against it, and padding must not push a risky part out of sight
                body=permission_detail(data.get("tool_input")),
                options=["Allow", "Deny"],
                timeout=args.timeout,
                **common,
            )
            if r.get("index") == 0:
                print(
                    json.dumps(
                        {
                            "hookSpecificOutput": {
                                "hookEventName": "PermissionRequest",
                                "decision": {"behavior": "allow"},
                            }
                        }
                    )
                )
            elif r.get("index") == 1:
                print(
                    json.dumps(
                        {
                            "hookSpecificOutput": {
                                "hookEventName": "PermissionRequest",
                                "decision": {"behavior": "deny", "message": "Denied from the Flipper"},
                            }
                        }
                    )
                )
            # dismissed / timed out: print nothing -> Claude Code shows its normal prompt
        else:
            # quiet: an event we do not recognise must not buzz or pull the screen forward.
            # Cursor fires one of these on every tool call; a loud one traps the Flipper in the app.
            client.call(
                "notify",
                wait=30,
                title=(event or "Event")[:40],
                body="",
                state="idle",
                quiet=True,
                fire=True,
                **common,
            )
    except (Exception, HookDeadline) as e:  # a dead Flipper must never block the agent
        print(f"flipper-bridge hook: {e}", file=sys.stderr)
    finally:
        disarm()
    sys.exit(0)


HOOK_EVENTS = {
    "SessionStart": 20,
    "UserPromptSubmit": 20,
    "PreToolUse": 20,
    "Stop": 20,
    "SessionEnd": 20,
    "Notification": 20,
    "PostToolUseFailure": 20,
    "StopFailure": 20,
    "PermissionRequest": 300,
    "SubagentStart": 20,
    "SubagentStop": 20,
}
CLAUDE_SETTINGS = Path.home() / ".claude" / "settings.json"


def _hook_entries(permission_wait: int | None = None) -> dict:
    """The hook entries for ~/.claude/settings.json. permission_wait: seconds the Flipper gets a
    permission question before the terminal does; None reads config.json (permission_wait_s)."""
    from bridge import config

    if permission_wait is None:
        permission_wait = config.load()["permission_wait_s"]
    cmd = python_cmd("bridge.cli hook")
    lo, hi = config.SETTINGS["permission_wait_s"].lo, config.SETTINGS["permission_wait_s"].hi
    permission_wait = max(lo, min(int(permission_wait), hi))  # an explicit value is pulled into range
    entries = {}
    for event, timeout in HOOK_EVENTS.items():
        command = cmd
        if event == "PermissionRequest":
            # Claude Code shows its own terminal prompt while this hook runs: the question is on
            # both at once, and an answer on either ends it (the daemon drops the Flipper's
            # question when Claude Code kills the hook). The wait is how long the Flipper asks
            command = f"{cmd} --timeout {permission_wait}"
            timeout = permission_wait + 30  # with 0 the hook only sends a note and returns at once
        entries[event] = [{"hooks": [{"type": "command", "command": command, "timeout": timeout}]}]
    return entries


def sh_quote(text: str) -> str:
    """`text` as one shell word: in double quotes when nothing in it is special there (the form
    the docs show, and then also a JSON string with the same value), else in single quotes. JSON
    quoting alone was wrong: the shell ran `$(...)` and backticks in it, and \\uXXXX reached the
    command as six characters."""
    if text and not any(c in '"$`\\!' or ord(c) < 0x20 or ord(c) == 0x7F for c in text):
        return f'"{text}"'
    return shlex.quote(text)


def _statusline_command(wrap: str = "") -> str:
    cmd = python_cmd("bridge.cli statusline")
    if wrap:
        cmd += " --wrap " + sh_quote(wrap)
    return cmd


def _is_our_statusline(entry: object) -> TypeGuard[dict[str, Any]]:
    return isinstance(entry, dict) and "bridge.cli statusline" in str(entry.get("command") or "")


def _wrapped_statusline(entry: object) -> str:
    """The command an earlier `flipper-bridge statusline install` wrapped, or ''."""
    if not _is_our_statusline(entry):
        return ""
    cmd = str(entry.get("command") or "")
    marker = " --wrap "
    if marker not in cmd:
        return ""
    quoted = cmd.split(marker, 1)[1]
    if quoted.startswith('"'):
        try:  # double quotes: sh_quote's plain form, or JSON as an earlier version wrote it
            return str(json.loads(quoted))
        except ValueError:
            pass
    try:
        words = shlex.split(quoted)
    except ValueError:
        return ""
    return words[0] if len(words) == 1 else ""


def cmd_statusline_setup(args) -> None:
    """install | uninstall | show: Claude Code's statusLine command feeds the Flipper's Stats tab
    with the plan usage, the cost and the context size. An existing status line is kept: ours runs
    it and prints its output."""
    from bridge.hooks_pi import _load, _save

    settings = _load(CLAUDE_SETTINGS)
    current = settings.get("statusLine")
    if args.action == "show":
        print(json.dumps({"statusLine": current}, indent=2))
        return
    if args.action == "install":
        if _is_our_statusline(current):
            wrap = _wrapped_statusline(current)
        else:
            wrap = str(current.get("command") or "") if isinstance(current, dict) else ""
        settings["statusLine"] = {"type": "command", "command": _statusline_command(wrap)}
        what = "installed the Flipper status line" + (" (wrapping the one you had)" if wrap else "")
    else:
        if not _is_our_statusline(current):
            print("no Flipper status line installed; nothing changed")
            return
        wrap = _wrapped_statusline(current)
        if wrap:
            settings["statusLine"] = {"type": "command", "command": wrap}
        else:
            settings.pop("statusLine", None)
        what = "removed the Flipper status line" + (" (restored the one you had)" if wrap else "")
    _save(CLAUDE_SETTINGS, settings)
    note = f" {paths_note()}".rstrip() if args.action == "install" else ""
    print(
        f"{what} in {CLAUDE_SETTINGS} (backup: settings.json.bak). New Claude Code sessions pick it up.{note}"
    )


def cmd_hooks(args) -> None:
    """Register every Claude Code session with the Flipper automatically (global settings)."""
    from bridge.hooks_pi import _load, _save

    entries = _hook_entries(getattr(args, "permission_wait", None))
    if args.action == "show":
        print(json.dumps({"hooks": entries}, indent=2))
        return
    settings = _load(CLAUDE_SETTINGS)
    hooks = settings.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise ValueError(f"hooks in {CLAUDE_SETTINGS} is not an object; fix it first, nothing was changed")
    for event in HOOK_EVENTS:
        if not isinstance(hooks.get(event, []), list):
            raise ValueError(
                f"hooks.{event} in {CLAUDE_SETTINGS} is not a list; fix it first, nothing was changed"
            )

    def is_ours(x: object) -> bool:
        return isinstance(x, dict) and "bridge.cli hook" in str(x.get("command") or "")

    def without_ours(group: object) -> object:
        """A matcher group with our commands taken out; None when nothing else was in it."""
        if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
            return group  # not a shape we write: never ours
        rest = [x for x in group["hooks"] if not is_ours(x)]
        if len(rest) == len(group["hooks"]):
            return group
        return {**group, "hooks": rest} if rest else None

    for event in HOOK_EVENTS:
        kept = [without_ours(g) for g in hooks.get(event, [])]
        hooks[event] = [g for g in kept if g is not None]
        if args.action == "install":
            hooks[event].extend(entries[event])
        if not hooks[event]:
            del hooks[event]
    _save(CLAUDE_SETTINGS, settings)
    note = f" {paths_note()}".rstrip() if args.action == "install" else ""
    print(
        f"{args.action}ed Flipper hooks in {CLAUDE_SETTINGS} (backup: settings.json.bak). "
        f"New Claude Code sessions pick them up.{note}"
    )


def cmd_pi(args) -> None:
    """install | uninstall | show: the pi extension (bridge/pi/flipper-bridge.ts) in pi's
    settings.json, and on install the MCP server in pi's mcp.json."""
    from bridge import hooks_pi
    from bridge.daemon import MCP_URL

    sys.exit(hooks_pi._manage(args.action, mcp_url="" if args.no_mcp else MCP_URL))


SETUP_INSTALL_TRIES = 3  # the app upload over Bluetooth can drop mid-write; it is retried
SETUP_CLAUDE_TIMEOUT_S = 60  # `claude mcp get` checks the server; it must not hang the setup
REPO_URL = "https://github.com/nikheal25/flipper-agent-bridge"
BOLD, DIM, RED, GREEN, CYAN, COMMAND = "1", "2", "1;31", "1;32", "36", "1;36"  # ANSI codes for _paint
SPINNER_FRAMES = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
SPINNER_TICK_S = 0.1
# the command's name as a text logo (figlet, font "standard")
BANNER = r"""
   __ _ _                         _          _     _
  / _| (_)_ __  _ __   ___ _ __  | |__  _ __(_) __| | __ _  ___
 | |_| | | '_ \| '_ \ / _ \ '__| | '_ \| '__| |/ _` |/ _` |/ _ \
 |  _| | | |_) | |_) |  __/ |    | |_) | |  | | (_| | (_| |  __/
 |_| |_|_| .__/| .__/ \___|_|    |_.__/|_|  |_|\__,_|\__, |\___|
         |_|   |_|                                   |___/"""
# The guides below are plain text with two marks, turned into bold by _guide: a line that starts
# with "# " is a heading, a line that starts with "> " is a command the user can copy as it is.
GUIDE_TROUBLE = """
# If something is wrong
  Is the daemon running, and is the Flipper linked?

> {prog} status

  What did the daemon do?

> {prog} log

  Nothing on the Flipper? Turn Bluetooth on in the Flipper's settings, close the
  Flipper app on your phone, keep the Flipper near, then run setup again:

> {prog} setup

# More
  Every command, with a line about each:

> {prog} --help

  Remove everything that setup installed:

> {prog} uninstall

  Docs       {repo}#readme
  Problems   {repo}#troubleshooting
  Report     {repo}/issues"""
GUIDE_DONE = (
    """
# How it works
  Each agent session reports to a small daemon on this computer. The daemon shows
  it on the Flipper over Bluetooth, one row per session. The bridge only shows:
  your agents run exactly as before.

# Test it now
  The Flipper buzzes and shows "Hello" for 6 seconds:

> {prog} test

# Use it
  Open a NEW Claude Code, Cursor or pi session. Its row appears on the Flipper.
  A session that was open before this setup does not report.
"""
    + GUIDE_TROUBLE
)


def _guide(text: str) -> str:
    """Render a guide: headings in bold capitals, commands alone on a line in bold."""
    lines = []
    for line in text.format(prog=PROG, repo=REPO_URL).splitlines():
        if line.startswith("# "):
            lines.append(_paint(line[2:].upper(), BOLD))
        elif line.startswith("> "):
            lines.append("      " + _paint(line[2:], COMMAND))
        else:
            lines.append(line)
    return "\n".join(lines)


def _styled() -> bool:
    """Colour and animation only on a real terminal, and never when NO_COLOR is set."""
    return sys.stdout.isatty() and not os.environ.get("NO_COLOR") and os.environ.get("TERM") != "dumb"


def _paint(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _styled() else text


class _Indented:
    """A stdout that indents every line a step prints, so the step's header stands out."""

    def __init__(self, out) -> None:
        self.out, self.line_start = out, True

    def write(self, text: str) -> int:
        for part in text.splitlines(keepends=True):
            if self.line_start and part.strip() and not part[0].isspace():
                self.out.write("   ")
            self.out.write(part)
            self.line_start = part.endswith(("\n", "\033[K"))  # a wiped spinner line is a fresh line
        return len(text)

    def flush(self) -> None:
        self.out.flush()

    def isatty(self) -> bool:
        return self.out.isatty()


@contextlib.contextmanager
def _spinner(text: str):
    """Show that a slow step is alive: a spinner with the seconds so far. Nothing off a terminal."""
    if not _styled():
        yield
        return
    out, stop, start = sys.stdout, threading.Event(), time.monotonic()

    def spin() -> None:
        i = 0
        while not stop.wait(SPINNER_TICK_S):
            frame = SPINNER_FRAMES[i % len(SPINNER_FRAMES)]
            out.write(f"\r   {frame} {text}  {int(time.monotonic() - start)}s")
            out.flush()
            i += 1

    thread = threading.Thread(target=spin, daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join()
        out.write("\r\033[K")  # wipe the spinner's line
        out.flush()


def cmd_setup(args) -> None:
    """One command for a first install and for every update after pulling a new version: the
    Claude Code hooks and status line, the Cursor hooks and the pi extension (when Cursor or pi
    is installed), the daemon as
    a login service (restarted, so it runs the new code), the app on the Flipper, and the MCP
    server registered with Claude Code. Every step reports and a failing step never stops the
    next; the summary names what to do by hand."""
    import shutil
    import subprocess
    from types import SimpleNamespace

    from bridge import client, hooks_cursor, hooks_pi
    from bridge.daemon import MCP_URL, PAUSE_FILE

    with_mcp = not args.no_mcp and bool(shutil.which("claude"))
    total = 7 if with_mcp else 6
    results: list[tuple[str, str]] = []  # (step name, "ok" | "skipped" | "failed"), in order

    def step(name: str, fn=None, skip: str = "") -> None:
        """Run one step under its header. `skip` is the reason a step does not apply here."""
        n = len(results) + 1
        bar = "█" * n + "░" * (total - n)
        print(f"\n{_paint(f'[{bar}] {n}/{total}', DIM)}  {_paint(name, BOLD)}")
        if fn is None:
            results.append((name, "skipped"))
            print(f"   skipped: {skip}")
            return
        try:
            with contextlib.redirect_stdout(_Indented(sys.stdout)):
                fn()
            results.append((name, "ok"))
        except SystemExit as e:  # _die inside a step
            results.append((name, "failed"))
            print(f"   {_paint('failed', RED)} (exit {e.code})")
        except Exception as e:
            results.append((name, "failed"))
            print(f"   {_paint('failed', RED)}: {type(e).__name__}: {e}")

    print(_paint(BANNER, CYAN))
    print(f"\n {_paint(f'{PROG} {_version()}', BOLD)}  ·  see your AI coding agents on a Flipper Zero")
    print(f" Setup connects your agents, starts the daemon and puts the app on the Flipper: {total} steps.")
    client.allow_spawn()  # an uninstall from before is over
    PAUSE_FILE.unlink(missing_ok=True)  # a setup connects: a `disconnect` from before is over
    step("Claude Code hooks", lambda: cmd_hooks(SimpleNamespace(action="install", permission_wait=None)))
    step("Claude Code status line", lambda: cmd_statusline_setup(SimpleNamespace(action="install")))
    if hooks_cursor.HOOKS_FILE.parent.exists():  # Cursor is on this machine
        step("Cursor hooks", lambda: hooks_cursor._manage("install", hooks_cursor.HOOKS_FILE))
    else:
        step("Cursor hooks", skip="no ~/.cursor folder (install Cursor, then run this again)")
    if hooks_pi.present():  # pi is on this machine

        def pi_extension() -> None:
            if hooks_pi._manage("install", mcp_url="" if args.no_mcp else MCP_URL):
                raise RuntimeError("see the message above")

        step("pi extension", pi_extension)
    else:
        step("pi extension", skip="no pi found (install pi, then run this again)")
    if shutil.which("launchctl"):
        step("Daemon login service (restarted)", lambda: cmd_daemon(SimpleNamespace(action="install")))
    else:

        def restart() -> None:
            cmd_daemon(SimpleNamespace(action="stop"))
            cmd_daemon(SimpleNamespace(action="start"))

        step("Daemon restart", restart)

    def install_app() -> None:
        last = ""
        print("   connecting to the Flipper (up to a minute; the Flipper may show its launcher meanwhile)")
        for attempt in range(1, SETUP_INSTALL_TRIES + 1):
            try:
                with _spinner("talking to the Flipper over Bluetooth"):
                    r = client.call("install", wait=120, path=str(FAP_LOCAL))
                done = "already this build" if r.get("unchanged") else f"installed ({r.get('bytes')} bytes)"
                print(f"   {done}: Apps > Tools > Agent Bridge")
                return
            except Exception as e:
                last = f"{type(e).__name__}: {e}"
                print(f"   attempt {attempt} of {SETUP_INSTALL_TRIES}: {last}")
                time.sleep(8)
        raise RuntimeError(last or "no answer")

    step("App on the Flipper", install_app)
    if with_mcp:

        def mcp_server() -> None:
            run = {"capture_output": True, "text": True, "stdin": subprocess.DEVNULL}
            try:
                r = subprocess.run(["claude", "mcp", "get", "flipper"], timeout=SETUP_CLAUDE_TIMEOUT_S, **run)
                registered = r.returncode == 0
            except (OSError, subprocess.SubprocessError):
                registered = False  # the add below reports what is wrong
            if registered:
                print("already registered with Claude Code")
                return
            r = subprocess.run(
                ["claude", "mcp", "add", "--transport", "http", "--scope", "user", "flipper", MCP_URL],
                timeout=SETUP_CLAUDE_TIMEOUT_S,
                **run,
            )
            if r.returncode:
                raise RuntimeError((r.stderr or r.stdout or "").strip()[:300] or f"exit {r.returncode}")
            print(f"registered with Claude Code: {MCP_URL}")

        step("MCP server (Claude Code)", mcp_server)
    marks = {"ok": _paint("✔", GREEN), "skipped": _paint("–", DIM), "failed": _paint("✖", RED)}
    print(f"\n{_paint('WHAT HAPPENED', BOLD)}")
    for name, state in results:
        print(f"  {marks[state]} {name}" + ("" if state == "ok" else f"  ({state})"))
    failed = [name for name, state in results if state == "failed"]
    if failed:
        print(f"\n{_paint('✖ Setup is done with failures: ' + ', '.join(failed), RED)}")
        if "App on the Flipper" in failed:
            print(f"  {rpc.NOT_ADVERTISING_HINT}")
        print("  Fix what the failed step says, then run setup again. It is safe to repeat.")
        print(_guide(GUIDE_TROUBLE))
        sys.exit(1)
    print(f"\n{_paint('✔ Setup complete. You are done.', GREEN)}")
    print(_guide(GUIDE_DONE))


UNINSTALL_FLIPPER_TRIES = 3  # the Flipper advertises again a few seconds after the daemon lets go
UNINSTALL_RETRY_PAUSE_S = 4
REMOVE_APP_WAIT_S = 90  # the daemon's answer: two scans, the app's exit, the deletes
DIRECT_LINK_LIMIT_S = 40.0  # a terminal macOS has not allowed waits for Bluetooth without end
DAEMON_GONE_TRIES = 10  # half a second each: how long uninstall waits for the daemon to be gone
# every file the bridge writes in its folder (bridge.daemon.HOME); --purge deletes these and no other
HOME_FILES = (
    "bridge.sock",
    "daemon.pid",
    "daemon.lock",
    "daemon.log",
    "launchd.log",
    "sessions.json",
    "paused",
    "launch.json",
    "ir.json",
    "tags.json",
)
HOME_FOLDERS = (("runs", "*.log"), ("cursor-replies", "*.txt"))  # folder, the files of ours in it


def _purge_home() -> list[str]:
    """Delete the bridge's own files on this computer: the known names only, never a whole
    folder. Returns what is left in the folder (files the bridge did not write)."""
    from bridge.daemon import HOME, UNINSTALLED_NAME

    paths = [HOME / name for name in HOME_FILES] + [rpc.CONFIG_PATH]
    # with the copies an edit leaves (.bak) and the ones a killed write leaves (.tmp)
    paths += [p.with_name(p.name + end) for p in paths for end in (".bak", ".tmp")]
    for path in paths:
        path.unlink(missing_ok=True)
    for folder, pattern in HOME_FOLDERS:
        if (HOME / folder).is_dir():
            for path in (HOME / folder).glob(pattern):
                path.unlink(missing_ok=True)
            try:
                (HOME / folder).rmdir()
            except OSError:  # something else is in it: it stays
                pass
    if not HOME.is_dir():
        return []
    # the uninstall marker goes with the folder; while something else keeps the folder, it
    # stays, so that no daemon is started for a bridge that is gone
    left = sorted(p.name for p in HOME.iterdir() if p.name != UNINSTALLED_NAME)
    if not left:
        (HOME / UNINSTALLED_NAME).unlink(missing_ok=True)
        HOME.rmdir()
    return left


async def _remove_from_flipper(purge: bool) -> list[str]:
    """Close the app, delete it from the SD card and, with purge, its data folder too, over a
    direct link: for a machine where no daemon runs. Returns what was deleted."""
    async with await rpc.Flipper.connect(scan_timeout=15.0, remember=False) as fz:
        try:
            await fz.app_exit()
            await asyncio.sleep(APP_GONE_WAIT_S)  # the file is in use until the app is gone
        except Exception:
            pass  # no app open
        await fz.storage_delete(FAP_REMOTE)
        if purge:
            await fz.storage_delete(APP_DATA_DIR, recursive=True)
        return [FAP_REMOTE, APP_DATA_DIR] if purge else [FAP_REMOTE]


def cmd_uninstall(args) -> None:
    """The reverse of setup: the Claude Code hooks and status line, the Cursor hooks, the pi
    extension, the MCP server entries, the login service, the daemon and the app on the Flipper.
    Settings stay unless --purge. Every step reports and a failing step never stops the next."""
    import shutil
    import subprocess
    from types import SimpleNamespace

    from bridge import client, hooks_cursor, hooks_pi
    from bridge.daemon import HOME, MCP_URL, PAUSE_FILE, PIDFILE, SOCKET, UNINSTALLED_NAME

    failed: list[str] = []

    def step(name: str, fn) -> None:
        print(f"== {name}")
        try:
            fn()
        except SystemExit as e:  # _die inside a step
            failed.append(name)
            print(f"   failed (exit {e.code})")
        except Exception as e:
            failed.append(name)
            print(f"   failed: {type(e).__name__}: {e}")

    def nothing(name: str) -> None:
        print(f"== {name}\n   nothing installed")

    def holds(path: Path, mark: str) -> bool:
        """The file has an entry of ours. One without is not opened for writing: no rewrite, no
        new backup over the owner's."""
        try:
            return mark in path.read_text(errors="replace")
        except OSError:
            return False

    if holds(CLAUDE_SETTINGS, "bridge.cli hook"):
        step(
            "Claude Code hooks", lambda: cmd_hooks(SimpleNamespace(action="uninstall", permission_wait=None))
        )
    else:
        nothing("Claude Code hooks")
    if holds(CLAUDE_SETTINGS, "bridge.cli statusline"):
        step("Claude Code status line", lambda: cmd_statusline_setup(SimpleNamespace(action="uninstall")))
    else:
        nothing("Claude Code status line")
    if holds(hooks_cursor.HOOKS_FILE, hooks_cursor.MARK):

        def cursor_hooks() -> None:
            if hooks_cursor._manage("uninstall", hooks_cursor.HOOKS_FILE):
                raise RuntimeError("see the message above")

        step("Cursor hooks", cursor_hooks)
    else:
        nothing("Cursor hooks")
    pi_extension_set = holds(hooks_pi.settings_file(), hooks_pi.EXTENSION.name)
    if pi_extension_set or hooks_pi.mcp_registered(MCP_URL):

        def pi_extension() -> None:
            if pi_extension_set and hooks_pi._manage("uninstall"):
                raise RuntimeError("see the message above")
            print(f"   {hooks_pi.unregister_mcp(MCP_URL)}")

        step("pi extension", pi_extension)
    else:
        nothing("pi extension")

    def claude_mcp() -> None:
        if not shutil.which("claude"):
            print("   skipped: no claude command on PATH")
            return
        run = dict(capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=SETUP_CLAUDE_TIMEOUT_S)
        got = subprocess.run(["claude", "mcp", "get", "flipper"], **run)
        if got.returncode:
            print("   not registered")
            return
        if MCP_URL not in f"{got.stdout}{got.stderr}":
            print("   a server named flipper is registered, but it is not the bridge's: left alone")
            return
        r = subprocess.run(["claude", "mcp", "remove", "--scope", "user", "flipper"], **run)
        if r.returncode:
            raise RuntimeError((r.stderr or r.stdout).strip() or f"claude mcp remove: exit {r.returncode}")
        print("   removed from Claude Code")

    step("MCP server (Claude Code)", claude_mcp)

    def stop_daemon() -> None:
        if client.daemon_running():
            try:  # closes our app (when it was kept) and the link: no link-lost screen
                client.call("pause", wait=15)
            except Exception:
                pass
        if shutil.which("launchctl"):
            cmd_daemon(SimpleNamespace(action="uninstall"))  # before the stop: it would restart it
        if client.daemon_running():
            try:
                client.call("stop", wait=5)
            except Exception:
                pass
        for _ in range(DAEMON_GONE_TRIES):  # also one started on demand, and one that is wedged
            subprocess.run(["pkill", "-f", DAEMON_PROCESS], capture_output=True)
            time.sleep(0.5)
            if subprocess.run(["pgrep", "-f", DAEMON_PROCESS], capture_output=True).returncode:
                break
        else:
            raise RuntimeError("a bridge daemon is still running: see `pgrep -fl bridge.daemon`")
        for path in (SOCKET, PIDFILE, PAUSE_FILE):
            path.unlink(missing_ok=True)
        print("   daemon stopped")

    if HOME.is_dir():
        # from here on no client starts a daemon, so the hooks of agent sessions that are still
        # open cannot bring one back while this runs or after it
        rpc.write_private(HOME / UNINSTALLED_NAME, "")
    if args.keep_app:
        print("== App on the Flipper\n   kept (--keep-app)")
    else:

        def remove_app() -> None:
            """Through the daemon while it runs: it holds the link, and it is the process macOS
            lets use Bluetooth. Without a daemon, a direct link with a time limit: a terminal
            that macOS has not allowed waits for Bluetooth without end."""
            last = ""
            print("   connecting to the Flipper (keep it on and near; close the phone app)")
            via_daemon = client.daemon_running()
            if via_daemon:
                try:
                    client.call("status", wait=5)
                except Exception:  # a socket file that no daemon answers
                    via_daemon = False
            for attempt in range(1, UNINSTALL_FLIPPER_TRIES + 1):
                try:
                    if via_daemon:
                        r = client.call("remove_app", wait=REMOVE_APP_WAIT_S, purge=args.purge)
                        deleted = r["deleted"]
                    else:
                        direct = asyncio.wait_for(_remove_from_flipper(args.purge), DIRECT_LINK_LIMIT_S)
                        deleted = asyncio.run(direct)
                    for path in deleted:
                        print(f"   deleted {path}")
                    return
                except TimeoutError:
                    last = (
                        f"no Bluetooth link in {DIRECT_LINK_LIMIT_S:.0f} s "
                        "(has macOS allowed this terminal to use Bluetooth?)"
                    )
                except Exception as e:
                    last = f"{type(e).__name__}: {e}"
                print(f"   attempt {attempt} of {UNINSTALL_FLIPPER_TRIES}: {last}")
                if attempt < UNINSTALL_FLIPPER_TRIES:
                    time.sleep(UNINSTALL_RETRY_PAUSE_S)
            raise RuntimeError(last or "no answer")

        step("App on the Flipper", remove_app)
    step("Daemon and login service", stop_daemon)
    if args.purge:

        def purge() -> None:
            left = _purge_home()
            print(f"   deleted the bridge's files in {HOME}")
            if left:
                print(f"   kept (not the bridge's): {', '.join(left)}")

        step("Settings and logs on this computer", purge)
    else:
        print(f"== Settings and logs\n   kept in {HOME} and on the SD card (delete them with --purge)")
    last = (
        f"delete the clone to finish: {source_tree()}"
        if source_tree()
        else "last step, the command itself: uv tool uninstall flipper-agent-bridge"
    )
    if failed:
        print("== done with failures: " + ", ".join(failed))
        if "App on the Flipper" in failed:
            print(f"   no Flipper near? `{PROG} uninstall --keep-app` leaves the app on it")
        print(f"   fix what the step says and run `{PROG} uninstall` again; then {last}")
        sys.exit(1)
    print(
        "== done\n   agent sessions that are open keep their hooks until you restart them: they do nothing now"
    )
    print(f"   {last}")


LINK_WAIT_S = 90  # a first connection scans, connects and starts the app


def _print_status(status: dict, managed: str = "") -> None:
    """The daemon's status in a few lines a person reads; `--json` prints all of it."""
    link = status.get("link")
    name = status.get("flipper") or "Flipper"
    if link == "up":
        print(f"link: up ({name}, app {'running' if status.get('app_running') else 'not running'})")
    elif link == "paused":
        print(f"link: off (disconnected by you). Turn it on: {PROG} connect")
    elif link == "idle":
        print("link: idle (the next message connects)")
    else:
        why = status.get("last_error") or "not connected"
        retry = status.get("next_try_in_s")
        print(f"link: down ({why})" + (f", next try in {retry}s" if retry is not None else ""))
        if status.get("hint"):
            print(f"      {status['hint']}")
    sessions = status.get("sessions") or []
    print(f"rows: {len(sessions)}" + (f", open questions: {status['open_questions']}" if sessions else ""))
    if managed:
        print(f"daemon: running ({managed})")


def cmd_status(args) -> None:
    """Is the daemon running, is the Flipper linked, how many rows."""
    from bridge import client

    managed = "login service" if LAUNCH_AGENT.exists() else "started on demand"
    if not client.daemon_running():
        if args.json:
            print(json.dumps({"managed_by": managed, "daemon": "not running"}, indent=2))
        elif client.spawn_allowed():
            print(f"daemon: not running ({managed}). Start it: {PROG} connect")
        else:
            print(f"daemon: not running. {client.NOT_SET_UP}")
        return
    status = client.call("status")
    if args.json:
        print(json.dumps({"managed_by": managed, **status}, indent=2))
    else:
        _print_status(status, managed)


def cmd_log(args) -> None:
    """The end of the daemon's log; --follow keeps printing."""
    from bridge.daemon import LOG

    if not LOG.exists():
        print("(no log yet)")
        return
    if args.follow:
        os.execvp("tail", ["tail", "-n", str(args.lines), "-f", str(LOG)])
    lines = LOG.read_text(errors="replace").splitlines()
    if last := lines[len(lines) - max(args.lines, 0) :]:
        print("\n".join(last))


def cmd_disconnect(args) -> None:
    """Turn the Bluetooth link off and keep it off: also after a restart, until `connect`."""
    from bridge import client
    from bridge.daemon import PAUSE_FILE

    if client.daemon_running():
        client.call("pause", wait=30)
    else:  # no daemon to tell: the file alone keeps the next one off the link
        rpc.write_private(PAUSE_FILE, "")
    print(f"link: off. Hooks stay quiet and questions go to the terminal. Turn it on: {PROG} connect")


def cmd_reset(args) -> None:
    """Remove every row (memory, the saved rows, the Flipper screen), then restart the daemon.
    The link stays as it is: a `disconnect` stays in force."""
    from types import SimpleNamespace

    from bridge import client
    from bridge.daemon import SESSIONS_FILE

    if client.daemon_running():
        try:
            r = client.call("reset", wait=LINK_WAIT_S)
        except RuntimeError as e:
            _die(str(e), 5)
        print(f"rows removed: {r.get('removed', 0)}")
        print(
            {
                "cleared": "Flipper: cleared",
                "paused": f"Flipper: not touched, the link is off. The rows are gone on this computer. Turn it on: {PROG} connect",
                "not_reached": "Flipper: not reached (out of range?). The rows are gone on this computer.",
            }.get(r.get("flipper"), "Flipper: no rows to clear")
        )
        cmd_daemon(SimpleNamespace(action="stop"))
    else:
        try:
            saved = json.loads(SESSIONS_FILE.read_text(encoding="utf-8"))
            n = len(saved) if isinstance(saved, dict) else 0
        except (OSError, ValueError):
            n = 0
        SESSIONS_FILE.unlink(missing_ok=True)
        print(f"rows removed: {n} (saved rows)")
        print("daemon: was not running")
        print("Flipper: not touched. A row it still shows goes at the next connection.")
    print(f"Check: {PROG} status")


def cmd_connect(args) -> None:
    """Turn the link on again and connect now (starts the daemon if needed)."""
    from bridge import client

    client.allow_spawn()
    try:
        status = client.call("resume", wait=LINK_WAIT_S)
    except RuntimeError as e:
        _die(str(e), 5)
    _print_status(status)
    if status.get("link") != "up":
        sys.exit(1)


def _add_daemon_commands(sub) -> None:
    sp = sub.add_parser(
        "uninstall",
        help="remove everything that setup installed",
    )
    sp.add_argument(
        "--purge",
        action="store_true",
        help="also delete settings and logs: here, and on the SD card unless --keep-app",
    )
    sp.add_argument("--keep-app", action="store_true", help="leave the app on the Flipper")
    sp.set_defaults(fn=cmd_uninstall, sync=True)
    sp = sub.add_parser("status", help="is the daemon running, is the Flipper linked")
    sp.add_argument("--json", action="store_true", help="everything the daemon reports, as JSON")
    sp.set_defaults(fn=cmd_status, sync=True)
    sp = sub.add_parser("log", help="the end of the daemon's log")
    sp.add_argument("-n", "--lines", type=int, default=40)
    sp.add_argument("-f", "--follow", action="store_true", help="keep printing new lines")
    sp.set_defaults(fn=cmd_log, sync=True)
    sp = sub.add_parser("disconnect", help="turn the Bluetooth link off and keep it off, until `connect`")
    sp.set_defaults(fn=cmd_disconnect, sync=True)
    sp = sub.add_parser("reset", help="remove every row (also the saved ones), then restart the daemon")
    sp.set_defaults(fn=cmd_reset, sync=True)
    sp = sub.add_parser("connect", help="turn the Bluetooth link on again and connect now")
    sp.set_defaults(fn=cmd_connect, sync=True)
    sp = sub.add_parser(
        "setup",
        help="install or update everything; safe to repeat",
    )
    sp.add_argument(
        "--no-mcp", action="store_true", help="do not register the MCP server with Claude Code and pi"
    )
    sp.set_defaults(fn=cmd_setup, sync=True)
    sp = sub.add_parser(
        "pi", help="install | uninstall | show: the pi extension so every pi session registers itself"
    )
    sp.add_argument("action", choices=["install", "uninstall", "show"])
    sp.add_argument("--no-mcp", action="store_true", help="do not register the MCP server with pi")
    sp.set_defaults(fn=cmd_pi, sync=True)
    sp = sub.add_parser(
        "hooks", help="install | uninstall | show: Claude Code hooks so every session registers itself"
    )
    sp.add_argument("action", choices=["install", "uninstall", "show"])
    sp.add_argument(
        "--permission-wait",
        type=int,
        default=None,
        help="seconds a permission question stays open on the Flipper; Claude Code shows its terminal "
        "prompt at the same time and an answer on either ends it "
        "(0-600, 0 = the terminal asks and the Flipper only shows Needs you; "
        "default: permission_wait_s in config.json, else 600)",
    )
    sp.set_defaults(fn=cmd_hooks, sync=True)
    sp = sub.add_parser(
        "statusline",
        help="Claude Code statusLine command (reads its JSON on stdin), or install | uninstall | show",
    )
    sp.add_argument("action", nargs="?", choices=["install", "uninstall", "show"])
    sp.add_argument("--agent", default="claude")
    sp.add_argument(
        "--wrap", default="", help="an existing status line command to run and print after forwarding"
    )
    sp.set_defaults(fn=lambda a: cmd_statusline_setup(a) if a.action else cmd_statusline(a), sync=True)
    sp = sub.add_parser("notify", help="show a status via the daemon (keeps the link open)")
    sp.add_argument("title")
    sp.add_argument("body", nargs="?", default="")
    sp.add_argument("--state", choices=["idle", "running", "done", "failed"], default="running")
    sp.add_argument("--agent", default="claude")
    sp.add_argument("--project", default="")
    sp.set_defaults(fn=cmd_notify, sync=True)
    sp = sub.add_parser("remove", help="take a session's row off the Flipper (e.g. after a demo)")
    sp.add_argument("--agent", default="claude")
    sp.add_argument("--project", default="")
    sp.add_argument("--sid", default="", help="exact row key, e.g. claude:1a2b3c4d; overrides agent/project")
    sp.set_defaults(fn=cmd_remove, sync=True)
    sp = sub.add_parser("test", help='show "Hello" on the Flipper, then take the row off again')
    sp.set_defaults(fn=cmd_test, sync=True)
    sp = sub.add_parser("ask", help="ask a question via the daemon; prints the answer JSON")
    sp.add_argument("title")
    sp.add_argument("--opts", default="Yes|No", help="pipe-separated, up to 4")
    sp.add_argument("--body", default="")
    sp.add_argument("--agent", default="claude")
    sp.add_argument("--project", default="")
    sp.add_argument("--timeout", type=float, default=120.0)
    sp.set_defaults(fn=cmd_ask, sync=True)
    sp = sub.add_parser("daemon", help="status | start | stop | log | install (login service) | uninstall")
    sp.add_argument("action", choices=["status", "start", "stop", "log", "install", "uninstall"])
    sp.set_defaults(fn=cmd_daemon, sync=True)
    sp = sub.add_parser("hook", help="Claude Code hook entry: reads hook JSON on stdin")
    sp.add_argument("event", nargs="?", default="")
    sp.add_argument("--agent", default="claude")
    sp.add_argument("--timeout", type=float, default=240.0)
    sp.set_defaults(fn=cmd_hook, sync=True)


if __name__ == "__main__":
    main()
