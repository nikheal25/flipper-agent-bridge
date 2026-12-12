#!/usr/bin/env python3
"""Isolated verification harness for flipper-agent-bridge.

Starts a real bridge.daemon.Daemon (real Unix socket, real HTTP MCP server with
Host/Origin middleware, real sessions.json / paused / daemon.log persistence) inside a
disposable FZ_HOME and free FZ_MCP_PORT, standing in only at the BLE hardware boundary
(rpc.Flipper.connect) so agents can drive the real CLI, hooks, and MCP endpoints without
touching ~/.config/flipper-agent-bridge, port 8420, or a paired Flipper Zero.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
EVIDENCE_ROOT = Path("/tmp/flipper-verify-evidence")
RUN_ROOT = Path("/tmp/flipper-verify-run")


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _load_meta(run_dir: Path) -> dict[str, Any]:
    meta_path = run_dir / "run.json"
    if not meta_path.exists():
        raise SystemExit(f"missing {meta_path}; start a run first with: harness.py start")
    return json.loads(meta_path.read_text(encoding="utf-8"))


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _child_env(meta: dict[str, Any]) -> dict[str, str]:
    env = dict(os.environ)
    env["FZ_HOME"] = meta["home"]
    env["FZ_CONFIG"] = meta["config"]
    env["FZ_MCP_PORT"] = str(meta["port"])
    env["PYTHONPATH"] = str(REPO_ROOT)
    return env


def _run_daemon_worker(run_dir: Path) -> None:
    """Entrypoint run inside the background daemon subprocess."""
    sys.path.insert(0, str(REPO_ROOT))
    meta = _load_meta(run_dir)
    frames_path = Path(meta["frames_log"])
    cmd_dir = Path(meta["device_cmd_dir"])
    cmd_dir.mkdir(parents=True, exist_ok=True)

    from bridge import daemon, device, rpc
    from bridge.proto import flipper_pb2 as pb

    class RecordingFlipper:
        """Boundary stand-in for rpc.Flipper: speaks real protobuf events and logs every frame."""

        name = "Flipper Verify"
        address = "00:11:22:33:44:55"

        def __init__(self) -> None:
            self.client = SimpleNamespace(is_connected=True)
            self.device = SimpleNamespace(name=self.name, address=self.address)
            self.on_event = None
            self.on_disconnect = None
            self.files: dict[str, bytes] = {
                device.DEVICE_SETTINGS: b"profile=Normal\nsilence=off\n",
                device.DEVICE_MESSAGES: b"Continue\nRun tests\n",
                device.DEVICE_LOG: b"1000 start\n",
            }

        def _record(self, kind: str, payload: dict[str, Any]) -> None:
            rec = {"ts": round(time.time(), 3), "kind": kind, **payload}
            with frames_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")

        async def close(self) -> None:
            self.client.is_connected = False
            self._record("close", {})

        async def ping(self) -> float:
            self._record("ping", {})
            return 1.0

        async def alert(self) -> None:
            self._record("alert", {})

        async def app_start(self, name: str, args: str = "") -> None:
            self._record("app_start", {"name": name, "args": args})
            if self.on_event and name == device.FAP_REMOTE:
                m = pb.Main()
                m.app_state_response.state = 1
                self.on_event(m)

        async def app_exit(self) -> None:
            self._record("app_exit", {})
            if self.on_event:
                m = pb.Main()
                m.app_state_response.state = 0
                self.on_event(m)

        async def app_data_exchange(self, data: bytes) -> None:
            fields = device.decode_reply(data)
            self._record("app_data_exchange", {"fields": fields, "raw": data.decode("utf-8", "replace")})

        async def press(self, key: str, long: bool = False) -> None:
            self._record("press", {"key": key, "long": long})

        async def storage_mkdir(self, path: str) -> None:
            self._record("storage_mkdir", {"path": path})

        async def storage_list(self, path: str) -> list[dict[str, Any]]:
            self._record("storage_list", {"path": path})
            return [{"name": "agent_bridge", "type": "DIR", "size": 0}]

        async def storage_read(self, path: str, max_bytes: int = 65536) -> bytes:
            self._record("storage_read", {"path": path})
            if path not in self.files:
                raise rpc.RpcError(pb.ERROR_STORAGE_NOT_EXIST, 1)
            return self.files[path][:max_bytes]

        async def storage_write(self, path: str, data: bytes) -> None:
            self._record("storage_write", {"path": path, "bytes": len(data)})
            self.files[path] = data

        async def storage_delete(self, path: str, recursive: bool = False) -> None:
            self._record("storage_delete", {"path": path, "recursive": recursive})
            self.files.pop(path, None)

        async def storage_md5(self, path: str) -> str:
            import hashlib

            if path not in self.files:
                raise rpc.RpcError(pb.ERROR_STORAGE_NOT_EXIST, 1)
            return hashlib.md5(self.files[path]).hexdigest()

        async def request(self, msg: pb.Main, timeout: float = 10.0) -> pb.Main:
            content = msg.WhichOneof("content")
            self._record("request", {"content": content})
            if content == "gui_start_screen_stream_request" and self.on_event:
                frame = pb.Main()
                frame.gui_screen_frame.data = b"\x00" * 1024
                self.on_event(frame)
            resp = pb.Main()
            resp.command_id = 1
            resp.command_status = pb.OK
            resp.empty.SetInParent()
            return resp

        def inject_reply(self, fields: dict[str, str]) -> None:
            raw = "\n".join(f"{k}={v}" for k, v in fields.items()) + "\n"
            self._record("device_event", {"fields": fields})
            if self.on_event:
                m = pb.Main()
                m.app_data_exchange_request.data = raw.encode("utf-8")
                self.on_event(m)

        def inject_app_closed(self) -> None:
            self._record("device_app_closed", {})
            if self.on_event:
                m = pb.Main()
                m.app_state_response.state = 0
                self.on_event(m)

    active: dict[str, RecordingFlipper | None] = {"fz": None}

    async def fake_connect(*_a: Any, **_kw: Any) -> RecordingFlipper:
        fz = RecordingFlipper()
        active["fz"] = fz
        return fz

    rpc.Flipper.connect = staticmethod(fake_connect)  # type: ignore[assignment]

    daemon.private_home()
    os.close(os.open(daemon.LOG, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600))
    import logging

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(daemon.LOG)],
    )

    d = daemon.Daemon()

    async def watch_device_cmds() -> None:
        while not d.stop.is_set():
            for p in sorted(cmd_dir.glob("*.json")):
                try:
                    cmd = json.loads(p.read_text(encoding="utf-8"))
                except Exception:
                    p.unlink(missing_ok=True)
                    continue
                p.unlink(missing_ok=True)
                fz = active.get("fz")
                if fz is None:
                    continue
                kind = cmd.get("kind")
                if kind == "reply":
                    fz.inject_reply(cmd.get("fields") or {})
                elif kind == "app_closed":
                    fz.inject_app_closed()
            await asyncio.sleep(0.05)

    async def run_all() -> None:
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, d.stop.set)
        watcher = asyncio.create_task(watch_device_cmds())
        try:
            await d.run()
        finally:
            watcher.cancel()

    asyncio.run(run_all())


def cmd_start(args: argparse.Namespace) -> None:
    run_id = args.run_id or f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    run_dir = RUN_ROOT / run_id
    home = run_dir / "home"
    evidence_dir = EVIDENCE_ROOT / run_id
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(home, 0o700)
    evidence_dir.mkdir(parents=True, exist_ok=True)

    port = args.port or _free_port()
    config_path = home / "config.json"
    config_path.write_text(
        json.dumps({"idle_disconnect_s": 900, "permission_wait_s": 30}, indent=2),
        encoding="utf-8",
    )
    os.chmod(config_path, 0o600)

    frames_log = run_dir / "frames.jsonl"
    frames_log.touch()
    device_cmd_dir = run_dir / "device_cmds"
    device_cmd_dir.mkdir(exist_ok=True)

    meta: dict[str, Any] = {
        "run_id": run_id,
        "run_dir": str(run_dir),
        "home": str(home),
        "config": str(config_path),
        "socket": str(home / "bridge.sock"),
        "port": port,
        "mcp_url": f"http://127.0.0.1:{port}/mcp",
        "evidence_dir": str(evidence_dir),
        "frames_log": str(frames_log),
        "device_cmd_dir": str(device_cmd_dir),
        "pid": None,
    }
    (run_dir / "run.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    env = _child_env(meta)
    stderr_log = open(run_dir / "worker.stderr.log", "wb")
    proc = subprocess.Popen(
        ["uv", "run", "--project", str(REPO_ROOT), "python", str(Path(__file__).resolve()), "_worker", str(run_dir)],
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=stderr_log,
        stderr=stderr_log,
        start_new_session=True,
    )
    stderr_log.close()

    deadline = time.monotonic() + 20.0
    sock_path = Path(meta["socket"])
    pid_path = home / "daemon.pid"
    ready = False
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            err = (run_dir / "worker.stderr.log").read_text(encoding="utf-8", errors="replace")
            raise SystemExit(f"daemon exited early ({proc.returncode}):\n{err}")
        if sock_path.exists() and pid_path.exists():
            # verify HTTP MCP port is actually accepting connections
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                    ready = True
                    break
            except OSError:
                pass
        time.sleep(0.1)

    if not ready:
        proc.terminate()
        raise SystemExit(f"daemon did not become ready in 20s; see {run_dir / 'worker.stderr.log'}")

    daemon_pid = int(pid_path.read_text(encoding="utf-8").strip())
    meta["pid"] = daemon_pid
    meta["launcher_pid"] = proc.pid
    (run_dir / "run.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps(meta, indent=2))


def cmd_doctor(args: argparse.Namespace) -> None:
    meta = _load_meta(Path(args.run_dir))
    checks: dict[str, Any] = {}
    ok = True

    pid = int(meta["pid"])
    pid_file = Path(meta["home"]) / "daemon.pid"
    sock = Path(meta["socket"])
    home = Path(meta["home"])

    checks["pid_alive"] = _pid_alive(pid)
    checks["pid_matches_file"] = pid_file.exists() and pid_file.read_text().strip() == str(pid)
    checks["home_mode_0700"] = home.exists() and (home.stat().st_mode & 0o777) == 0o700
    checks["socket_mode_0600"] = sock.exists() and (sock.stat().st_mode & 0o777) == 0o600

    # Real CLI status check against isolated daemon
    r = subprocess.run(
        [str(REPO_ROOT / "flipper-bridge"), "status", "--json"],
        env=_child_env(meta),
        capture_output=True,
        text=True,
        timeout=10,
    )
    checks["cli_status_exit_0"] = r.returncode == 0
    if r.returncode == 0:
        try:
            st = json.loads(r.stdout)
            checks["status_pid_matches"] = st.get("pid") == pid
        except json.JSONDecodeError:
            checks["status_pid_matches"] = False
    else:
        checks["status_pid_matches"] = False
        checks["cli_stderr"] = r.stderr.strip()

    # MCP HTTP endpoint reachable AND rejects evil browser Origin
    req_bad = urllib.request.Request(
        meta["mcp_url"],
        data=b"{}",
        headers={
            "Host": f"127.0.0.1:{meta['port']}",
            "Origin": "https://evil.example",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
        method="POST",
    )
    try:
        urllib.request.urlopen(req_bad, timeout=5)
        checks["mcp_rejects_evil_origin"] = False
    except urllib.error.HTTPError as e:
        checks["mcp_rejects_evil_origin"] = e.code in (403, 421)
        checks["mcp_evil_origin_status"] = e.code
    except Exception as e:
        checks["mcp_rejects_evil_origin"] = False
        checks["mcp_error"] = str(e)

    ok = all(
        checks.get(k) is True
        for k in (
            "pid_alive",
            "pid_matches_file",
            "home_mode_0700",
            "socket_mode_0600",
            "cli_status_exit_0",
            "status_pid_matches",
            "mcp_rejects_evil_origin",
        )
    )
    out = {"ok": ok, "run_id": meta["run_id"], "pid": pid, "mcp_url": meta["mcp_url"], "checks": checks}
    print(json.dumps(out, indent=2))
    if not ok:
        sys.exit(1)


def cmd_cli(args: argparse.Namespace) -> None:
    meta = _load_meta(Path(args.run_dir))
    cli_args = args.cli_args
    if cli_args and cli_args[0] == "--":
        cli_args = cli_args[1:]
    r = subprocess.run(
        [str(REPO_ROOT / "flipper-bridge"), *cli_args],
        env=_child_env(meta),
        text=True,
    )
    sys.exit(r.returncode)


def cmd_device(args: argparse.Namespace) -> None:
    meta = _load_meta(Path(args.run_dir))
    cmd_dir = Path(meta["device_cmd_dir"])
    if args.action == "reply":
        fields = dict(item.split("=", 1) for item in args.field)
        payload = {"kind": "reply", "fields": fields}
    elif args.action == "pause":
        payload = {"kind": "reply", "fields": {"op": "pause"}}
    elif args.action == "app-closed":
        payload = {"kind": "app_closed"}
    else:
        raise SystemExit(f"unknown device action: {args.action}")
    dest = cmd_dir / f"{time.time_ns()}-{uuid.uuid4().hex[:6]}.json"
    dest.write_text(json.dumps(payload), encoding="utf-8")
    print(json.dumps({"queued": str(dest), "payload": payload}))


def cmd_frames(args: argparse.Namespace) -> None:
    meta = _load_meta(Path(args.run_dir))
    p = Path(meta["frames_log"])
    lines = [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
    if args.tail:
        lines = lines[-args.tail :]
    print(json.dumps(lines, indent=2))


def cmd_stop(args: argparse.Namespace) -> None:
    run_dir = Path(args.run_dir)
    meta = _load_meta(run_dir)
    pid = int(meta["pid"]) if meta.get("pid") else None
    killed = False
    if pid and _pid_alive(pid):
        # Kill only the PID we recorded in run.json (never by process name)
        os.kill(pid, signal.SIGTERM)
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline and _pid_alive(pid):
            time.sleep(0.1)
        if _pid_alive(pid):
            os.kill(pid, signal.SIGKILL)
        killed = True

    import shutil

    shutil.rmtree(run_dir, ignore_errors=True)
    evidence_exists = Path(meta["evidence_dir"]).exists()
    print(
        json.dumps(
            {
                "stopped_pid": pid,
                "killed": killed,
                "removed_run_dir": not run_dir.exists(),
                "evidence_dir": meta["evidence_dir"],
                "evidence_preserved": evidence_exists,
            },
            indent=2,
        )
    )


def main() -> None:
    p = argparse.ArgumentParser(description="Isolated verification harness for flipper-agent-bridge")
    sub = p.add_subparsers(dest="cmd", required=True)

    s_start = sub.add_parser("start", help="Launch isolated daemon + recording Flipper boundary")
    s_start.add_argument("--run-id", default="")
    s_start.add_argument("--port", type=int, default=0)

    s_doc = sub.add_parser("doctor", help="Read-only health check of a running harness instance")
    s_doc.add_argument("run_dir")

    s_cli = sub.add_parser("cli", help="Run ./flipper-bridge against the isolated instance")
    s_cli.add_argument("run_dir")
    s_cli.add_argument("cli_args", nargs=argparse.REMAINDER)

    s_dev = sub.add_parser("device", help="Inject a Flipper device event (reply, pause, app-closed)")
    s_dev.add_argument("run_dir")
    s_dev.add_argument("action", choices=["reply", "pause", "app-closed"])
    s_dev.add_argument("--field", action="append", default=[], help="key=value for reply")

    s_frames = sub.add_parser("frames", help="Print Flipper wire frames recorded by the boundary")
    s_frames.add_argument("run_dir")
    s_frames.add_argument("--tail", type=int, default=0)

    s_stop = sub.add_parser("stop", help="Stop only this run's daemon PID and remove its run dir")
    s_stop.add_argument("run_dir")

    s_worker = sub.add_parser("_worker", help=argparse.SUPPRESS)
    s_worker.add_argument("run_dir")

    args = p.parse_args()
    if args.cmd == "_worker":
        _run_daemon_worker(Path(args.run_dir))
    elif args.cmd == "start":
        cmd_start(args)
    elif args.cmd == "doctor":
        cmd_doctor(args)
    elif args.cmd == "cli":
        cmd_cli(args)
    elif args.cmd == "device":
        cmd_device(args)
    elif args.cmd == "frames":
        cmd_frames(args)
    elif args.cmd == "stop":
        cmd_stop(args)


if __name__ == "__main__":
    main()
