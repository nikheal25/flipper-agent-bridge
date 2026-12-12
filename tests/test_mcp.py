"""mcp_server.build_server over stub ops, exercised through MCPServer's in-process API."""

from __future__ import annotations

import base64
import json
import struct

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from bridge import mcp_server

EXPECTED_TOOLS = {
    "flipper_status",
    "flipper_ping",
    "flipper_notify",
    "flipper_ask",
    "flipper_end_session",
    "flipper_alert",
    "flipper_screenshot",
    "flipper_device_log",
    "flipper_open_app",
    "flipper_press",
    "flipper_close_app",
    "flipper_ls",
    "flipper_read_file",
    "flipper_write_file",
}


class StubOps:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    async def status(self) -> dict:
        self.calls.append(("status",))
        return {"connected": True, "app_running": False, "sessions": []}

    async def ping(self) -> float:
        self.calls.append(("ping",))
        return 12.345

    async def notify(self, title, body, state, agent, project, meta="") -> dict:
        self.calls.append(("notify", title, body, state, agent, project, meta))
        return {"shown": True, "sid": f"{agent}:{project}"}

    async def ask(self, title, options, body, agent, timeout, project) -> dict:
        self.calls.append(("ask", title, options, body, agent, timeout, project))
        return {"id": "req_1", "index": 1, "label": options[1], "elapsed_ms": 10, "timed_out": False}

    async def remove(self, agent, project) -> dict:
        self.calls.append(("remove", agent, project))
        return {"removed": f"{agent}:{project}"}

    def list_sessions(self) -> list[dict]:
        return []

    async def alert(self) -> None:
        self.calls.append(("alert",))

    async def screenshot(self) -> bytes:
        self.calls.append(("screenshot",))
        data = bytearray(1024)
        data[0] = 0x01  # pixel (0, 0)
        return bytes(data)

    log_text = "     1.000 start mode=rpc\n     1.250 msg op=show sid=claude:api\n"

    async def device_log(self, max_bytes=8192, rotated=False) -> str:
        self.calls.append(("device_log", max_bytes, rotated))
        return self.log_text

    async def open_app(self, name, args, minutes) -> None:
        self.calls.append(("open_app", name, args, minutes))

    async def close_app(self) -> None:
        self.calls.append(("close_app",))

    async def press(self, key, long, count) -> None:
        self.calls.append(("press", key, long, count))

    async def storage_list(self, path) -> list[dict]:
        self.calls.append(("storage_list", path))
        return [{"name": "TV.ir", "size": 120, "dir": False}]

    file_bytes = b"Filetype: IR signals file\nVersion: 1\n"

    async def storage_read(self, path, max_bytes) -> bytes:
        self.calls.append(("storage_read", path, max_bytes))
        return self.file_bytes[:max_bytes]

    async def storage_write(self, path, data) -> dict:
        self.calls.append(("storage_write", path, data))
        return {"written": path, "bytes": len(data), "md5": "x"}


@pytest.fixture
def ops() -> StubOps:
    return StubOps()


@pytest.fixture
def server(ops: StubOps):
    return mcp_server.build_server(ops)


def _json(result) -> dict:
    assert result.is_error is False
    (content,) = result.content
    assert content.type == "text"
    return json.loads(content.text)


async def test_lists_every_tool_with_a_description(server):
    tools = await server.list_tools()
    assert {t.name for t in tools} == EXPECTED_TOOLS
    for t in tools:
        assert t.description and t.description.strip(), f"{t.name} has no description"
    by_name = {t.name: t for t in tools}
    ask = by_name["flipper_ask"].input_schema
    assert set(ask["required"]) == {"title", "options"}
    assert set(ask["properties"]) == {"title", "options", "body", "agent", "project", "timeout_s"}
    notify = by_name["flipper_notify"].input_schema
    assert notify["required"] == ["title"]
    assert notify["properties"]["state"]["default"] == "running"
    assert by_name["flipper_end_session"].input_schema.get("required", []) == []


def test_server_carries_instructions(server):
    assert server.instructions == mcp_server.INSTRUCTIONS
    assert server.name == "flipper"


async def test_flipper_notify(server, ops):
    r = await server.call_tool(
        "flipper_notify", {"title": "Build done", "state": "done", "agent": "claude", "project": "api"}
    )
    assert _json(r) == {"shown": True, "sid": "claude:api"}
    assert ops.calls == [("notify", "Build done", "", "done", "claude", "api", "")]


async def test_flipper_notify_defaults(server, ops):
    await server.call_tool("flipper_notify", {"title": "Hi"})
    assert ops.calls == [("notify", "Hi", "", "running", "agent", "", "")]


async def test_flipper_ask(server, ops):
    r = await server.call_tool(
        "flipper_ask",
        {"title": "Deploy?", "options": ["Yes", "No"], "timeout_s": 30, "agent": "claude", "project": "api"},
    )
    assert _json(r) == {"id": "req_1", "index": 1, "label": "No", "elapsed_ms": 10, "timed_out": False}
    assert ops.calls == [("ask", "Deploy?", ["Yes", "No"], "", "claude", 30.0, "api")]
    assert isinstance(ops.calls[0][5], float)


async def test_flipper_ask_requires_options(server, ops):
    with pytest.raises(ToolError):
        await server.call_tool("flipper_ask", {"title": "Deploy?"})
    assert ops.calls == []


async def test_flipper_end_session(server, ops):
    r = await server.call_tool("flipper_end_session", {"agent": "codex", "project": "web"})
    assert _json(r) == {"removed": "codex:web"}
    assert ops.calls == [("remove", "codex", "web")]
    r = await server.call_tool("flipper_end_session", {})
    assert _json(r) == {"removed": "agent:"}


async def test_flipper_ping_and_alert_and_status(server, ops):
    assert _json(await server.call_tool("flipper_ping", {})) == {"ms": 12.3}
    assert _json(await server.call_tool("flipper_alert", {})) == {"alerted": True}
    assert _json(await server.call_tool("flipper_status", {})) == {
        "connected": True,
        "app_running": False,
        "sessions": [],
    }
    assert ops.calls == [("ping",), ("alert",), ("status",)]


async def test_flipper_screenshot_returns_png_image_content(server, ops):
    r = await server.call_tool("flipper_screenshot", {})
    assert r.is_error is False
    (content,) = r.content
    assert content.type == "image"
    assert content.mime_type == "image/png"
    png = base64.b64decode(content.data)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    assert png[12:16] == b"IHDR"
    w, h = struct.unpack(">II", png[16:24])
    assert (w, h) == (128 * 4, 64 * 4)
    assert ops.calls == [("screenshot",)]


async def test_flipper_screenshot_waits_first(server, ops, monkeypatch):
    """wait_s lets an open app listen before the picture; it is clamped to 0..30 seconds."""
    slept: list[float] = []

    async def sleep(s: float) -> None:
        slept.append(s)

    monkeypatch.setattr("asyncio.sleep", sleep)
    for wait_s in (12, 99, -3):
        r = await server.call_tool("flipper_screenshot", {"wait_s": wait_s})
        assert r.is_error is False
    assert slept == [12.0, 30.0, 0.0]


async def test_unknown_tool_raises_tool_error(server):
    with pytest.raises(ToolError):
        await server.call_tool("flipper_teleport", {})


async def test_flipper_notify_accepts_meta(server, ops):
    await server.call_tool(
        "flipper_notify", {"title": "Working", "agent": "claude", "project": "api", "meta": "ctx 48k | opus"}
    )
    assert ops.calls[-1] == ("notify", "Working", "", "running", "claude", "api", "ctx 48k | opus")
    await server.call_tool("flipper_notify", {"title": "Working"})
    assert ops.calls[-1][-1] == ""


def _text(result) -> str:
    assert result.is_error is False
    (content,) = result.content
    assert content.type == "text"
    return content.text


async def test_flipper_device_log_returns_the_text(server, ops):
    assert _text(await server.call_tool("flipper_device_log", {})) == ops.log_text
    # default 8 KB; the rotated file may be used to fill it
    assert ops.calls == [("device_log", 8192, True)]
    tools = {t.name: t for t in await server.list_tools()}
    schema = tools["flipper_device_log"].input_schema
    assert schema.get("required", []) == []
    assert schema["properties"]["max_kb"]["default"] == 8


@pytest.mark.parametrize("max_kb, max_bytes", [(1, 1024), (16, 16384), (0, 1024), (-5, 1024), (500, 32768)])
async def test_flipper_device_log_clamps_max_kb(server, ops, max_kb, max_bytes):
    await server.call_tool("flipper_device_log", {"max_kb": max_kb})
    assert ops.calls == [("device_log", max_bytes, True)]


async def test_flipper_device_log_empty_says_so(server, ops):
    ops.log_text = ""
    text = _text(await server.call_tool("flipper_device_log", {}))
    assert "empty" in text


async def test_daemon_proxy_device_log_forwards_to_the_socket(monkeypatch):
    from bridge import client

    calls = []

    async def fake_request(op, wait=150.0, **params):
        calls.append((op, params))
        return {"text": "line\n"}

    monkeypatch.setattr(client, "request", fake_request)
    assert await mcp_server.DaemonProxy().device_log(4096, True) == "line\n"
    assert calls == [("device_log", {"max_bytes": 4096, "rotated": True})]


async def test_driving_tools_reach_ops_and_return_screens(server, ops, monkeypatch):
    import asyncio

    monkeypatch.setattr(asyncio, "sleep", _no_sleep)
    r = await server.call_tool("flipper_open_app", {"name": "Infrared", "minutes": 99})
    assert ops.calls[0] == ("open_app", "Infrared", "", 30.0)  # clamped to 30 minutes
    assert r.content[0].type == "image"
    ops.calls.clear()
    r = await server.call_tool("flipper_press", {"key": "down", "count": 3, "wait_s": 0})
    assert ops.calls[0] == ("press", "down", False, 3) and r.content[0].type == "image"
    r = await server.call_tool("flipper_close_app", {})
    assert ("close_app",) in ops.calls and _json(r) == {"closed": True}
    r = await server.call_tool("flipper_ls", {"path": "/ext/infrared"})
    assert ("storage_list", "/ext/infrared") in ops.calls
    assert [json.loads(c.text) for c in r.content] == [{"name": "TV.ir", "size": 120, "dir": False}]
    r = await server.call_tool("flipper_read_file", {"path": "/ext/infrared/TV.ir", "max_kb": 1})
    assert ("storage_read", "/ext/infrared/TV.ir", 1024) in ops.calls
    assert r.content[0].text == "Filetype: IR signals file\nVersion: 1\n"
    ops.file_bytes = b"\xff\xfe\x00binary"
    r = await server.call_tool("flipper_read_file", {"path": "/ext/x.bin"})
    assert r.content[0].text.startswith("base64:")
    r = await server.call_tool("flipper_write_file", {"path": "/ext/infrared/New.ir", "text": "Filetype: IR"})
    assert ("storage_write", "/ext/infrared/New.ir", b"Filetype: IR") in ops.calls


async def _no_sleep(_s):
    return None


def test_http_server_writes_no_access_line_per_call(server):
    assert server.settings.log_level == "WARNING"


async def test_a_tool_cannot_answer_a_question_or_rewrite_the_app(dev, fake_fz, monkeypatch):
    """flipper_press, flipper_open_app and flipper_close_app are refused while a question is open
    on the device (only its buttons answer), and flipper_write_file never replaces the app or its
    settings."""
    import asyncio

    from conftest import until_pushed

    real = mcp_server.build_server(dev)
    ask = asyncio.create_task(dev.ask("Run rm?", ["Allow", "Deny"], agent="claude", project="api"))
    msg = await until_pushed(fake_fz, lambda m: "opts" in m)
    for tool, args in (
        ("flipper_press", {"key": "ok"}),
        ("flipper_open_app", {"name": "Infrared"}),
        ("flipper_close_app", {}),
    ):
        with pytest.raises(ToolError, match="a question is open on the Flipper"):
            await real.call_tool(tool, args)
    assert not [c for c in fake_fz.calls if c[0] in ("press", "app_exit")]
    for path in ("/ext/apps/Tools/agent_bridge.fap", "/ext/apps_data/agent_bridge/settings.txt"):
        with pytest.raises(ToolError, match="protected"):
            await real.call_tool("flipper_write_file", {"path": path, "text": "x"})
    with pytest.raises(ToolError, match="not a path on the SD card"):
        await real.call_tool("flipper_read_file", {"path": "/int/.bt.keys"})
    assert not [c for c in fake_fz.calls if c[0] in ("storage_write", "storage_read")]
    fake_fz.emit_reply(id=msg["id"], index=1, label="Deny")
    assert (await asyncio.wait_for(ask, 1))["label"] == "Deny"


async def test_a_failed_tool_tells_the_agent_why(server, ops):
    async def away() -> float:
        raise RuntimeError("Flipper away for 2m (3 failed attempts)")

    ops.ping = away  # type: ignore[method-assign]
    with pytest.raises(ToolError, match="Flipper away for 2m"):
        await server.call_tool("flipper_ping", {})


async def test_daemon_proxy_uses_the_daemons_op_names(monkeypatch):
    """The stdio server forwards every tool to the daemon socket; an op name the daemon does not
    know would fail only at run time."""
    from bridge import client, daemon

    calls: list = []

    async def fake_request(op, wait=150.0, **params):
        calls.append(op)
        return {
            "ms": 1.0,
            "frame_b64": base64.b64encode(bytes(1024)).decode(),
            "text": "",
            "data_b64": "eA==",
        }

    monkeypatch.setattr(client, "request", fake_request)
    p = mcp_server.DaemonProxy()
    await p.status()
    assert await p.ping() == 1.0
    await p.notify("t", "b", "done", "claude", "api", meta="m", ctx_pct=5)
    await p.ask("Q?", ["A"], "", "claude", 5.0, "api")
    await p.remove("claude", "api")
    await p.alert()
    assert len(await p.screenshot()) == 1024
    await p.device_log()
    await p.open_app("Infrared", "", 5.0)
    await p.close_app()
    await p.press("ok", False, 1)
    await p.storage_list("/ext")
    assert await p.storage_read("/ext/a", 10) == b"x"
    await p.storage_write("/ext/a", b"x")
    assert p.list_sessions() == []
    stub = type("D", (), {})()
    d = daemon.Daemon.__new__(daemon.Daemon)
    d.dev = stub  # type: ignore[assignment]
    for op in calls:  # every op reaches a branch of dispatch, not "unknown op"
        try:
            await d.dispatch({"op": op})
        except ValueError as e:
            assert "unknown op" not in str(e), op
        except Exception:
            pass
