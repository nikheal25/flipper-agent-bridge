"""bridge.ir: the .ir file format, ir.json, session events, the rate limit, the clicker, the
daemon ops, the MCP tools and `flipper-bridge ir`. No Bluetooth and no infrared: FakeFlipper is the device."""

from __future__ import annotations

import asyncio
import json
import logging
import stat
import sys
from pathlib import Path

import pytest
from conftest import FakeFlipper, until, until_pushed
from hardware_fakes import FakeLauncher, Tasks, Ticker
from test_daemon import connect, serve, sock_path  # noqa: F401 - sock_path is a fixture

from bridge import cli, client, daemon, inputs, ir, mcp_server, rpc
from bridge.device import BridgeDevice
from bridge.proto import flipper_pb2 as pb

LAMP = """Filetype: IR signals file
Version: 1
#
name: Green
type: parsed
protocol: NEC
address: 00 00 00 00
command: 46 00 00 00
#
name: Red
type: parsed
protocol: NECext
address: 86 02 00 00
command: 15 EA 00 00
#
name: Blue
type: parsed
protocol: NEC
address: 00 00 00 00
command: 47 00 00 00
#
name: Fade
type: raw
frequency: 38000
duty_cycle: 0.330000
data: 9024 4512 579 552 579 552
"""
LAMP_PATH = "/ext/infrared/Lamp.ir"
GREEN = {"op": "ir", "proto": "NEC", "addr": "00", "cmd": "46", "n": "1"}
BLUE = {"op": "ir", "proto": "NEC", "addr": "00", "cmd": "47", "n": "1"}
RED = {"op": "ir", "proto": "NECext", "addr": "0286", "cmd": "EA15", "n": "1"}
OK_KEY = {"proto": "NEC", "addr": "04", "cmd": "08"}


def write(home: Path, **data) -> None:
    (home / ir.FILE_NAME).write_text(json.dumps(data))


def sent(fake: FakeFlipper, op: str = "ir") -> list[dict[str, str]]:
    return [m for m in fake.pushed if m.get("op") == op]


# ---- the .ir file format --------------------------------------------------------------------------


def test_parse_ir_file_reads_parsed_signals_and_names_raw_ones():
    remote = ir.parse_ir_file(LAMP.encode())
    assert remote.buttons == {
        "Green": ir.Signal("NEC", 0x00, 0x46),
        "Red": ir.Signal("NECext", 0x0286, 0xEA15),  # byte lists are least significant first
        "Blue": ir.Signal("NEC", 0x00, 0x47),
    }
    assert remote.unsupported == {"Fade": "raw signal (not decoded), not supported"}
    assert remote.public()["buttons"][1] == {"name": "Red", "proto": "NECext", "addr": "0286", "cmd": "EA15"}


def test_parse_ir_file_takes_windows_line_ends_and_no_header():
    remote = ir.parse_ir_file(
        "name: On\r\ntype: parsed\r\nprotocol: RC5\r\naddress: 05\r\ncommand: 0C 00\r\n"
    )
    assert remote.buttons == {"On": ir.Signal("RC5", 5, 0x0C)}


@pytest.mark.parametrize(
    "block,why",
    [
        ("name: A\nprotocol: NEC\naddress: 00\ncommand: 01\n", "no type line"),
        ("name: A\ntype: weird\n", "unknown signal type 'weird'"),
        ("name: A\ntype: parsed\naddress: 00\ncommand: 01\n", "protocol must be"),
        ("name: A\ntype: parsed\nprotocol: N E C\naddress: 00\ncommand: 01\n", "protocol must be"),
        ("name: A\ntype: parsed\nprotocol: NEC\ncommand: 01\n", "bad address"),
        ("name: A\ntype: parsed\nprotocol: NEC\naddress: 0G\ncommand: 01\n", "bad address"),
        ("name: A\ntype: parsed\nprotocol: NEC\naddress: 00 00 00 00 00\ncommand: 01\n", "bad address"),
        ("name: A\ntype: parsed\nprotocol: NEC\naddress: 00\ncommand: 1\n", "bad command"),
        ("name: A\ntype: parsed\nprotocol: NEC\naddress: 00\ncommand:\n", "bad command"),
    ],
)
def test_a_bad_signal_is_listed_with_the_reason_and_the_rest_load(block, why):
    remote = ir.parse_ir_file(block + "#\nname: B\ntype: parsed\nprotocol: NEC\naddress: 01\ncommand: 02\n")
    assert why in remote.unsupported["A"]
    assert remote.buttons == {"B": ir.Signal("NEC", 1, 2)}


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\x00\xff\xfe" * 1000,
        b"name:\nname: \x01\x02\ntype: parsed\n",
        b":::::\n" * 100,
        b"name: " + b"x" * 5000 + b"\ntype: parsed\n",
        ("name: A\n" + "address: 00\n" * 20000).encode(),
        b"type: parsed\nprotocol: NEC\naddress: 00\ncommand: 01\n",  # no name at all
        "name: café\ntype: parsed\nprotocol: NEC\naddress: 00\ncommand: 01\n".encode(),
    ],
)
def test_hostile_ir_files_never_raise_and_give_no_button(data):
    remote = ir.parse_ir_file(data)
    assert remote.buttons == {}


def test_parse_ir_file_keeps_the_first_of_two_names_and_caps_the_count():
    two = "name: A\ntype: parsed\nprotocol: NEC\naddress: 00\ncommand: 01\n" * 2
    two = two.replace("command: 01", "command: 09", 1)
    assert ir.parse_ir_file(two).buttons == {"A": ir.Signal("NEC", 0, 9)}
    many = "".join(
        f"name: B{i}\ntype: parsed\nprotocol: NEC\naddress: 00\ncommand: 01\n"
        for i in range(ir.SIGNALS_MAX + 50)
    )
    assert len(ir.parse_ir_file(many).buttons) == ir.SIGNALS_MAX


def test_the_file_byte_lists_become_one_hex_number_on_the_wire_and_keys_compare_as_numbers():
    remote = ir.parse_ir_file(
        "name: K\ntype: parsed\nprotocol: NECext\naddress: 04 EF 00 00\ncommand: 46 00 00 00\n"
    )
    wire = remote.buttons["K"].wire()
    assert wire == {"op": "ir", "proto": "NECext", "addr": "EF04", "cmd": "46", "n": "1"}
    assert all(" " not in v and not v.startswith("0x") for v in wire.values())
    # the app reports a key as upper-case hex without leading zeros
    assert ir.parse_signal("NECext", "EF04", "46").ident == remote.buttons["K"].ident
    assert ir.parse_signal("NEC", "4", "8").ident == ir.parse_signal("nec", "0004", "0x08").ident
    assert (
        ir.parse_proto("Samsung32") == "Samsung32" and ir.parse_proto("RC5-X") == "RC5-X"
    )  # sent as written


def test_hex_text_and_the_wire_message():
    assert [ir.hex_text(v) for v in (0, 0x46, 0x286, 0xEA15, 0xFFFFFFFF)] == [
        "00",
        "46",
        "0286",
        "EA15",
        "FFFFFFFF",
    ]
    assert ir.Signal("NEC", 0, 0x46).wire() == GREEN
    assert ir.Signal("NEC", 0, 0x46).wire(9)["n"] == "3" and ir.Signal("NEC", 0, 0x46).wire(0)["n"] == "1"


@pytest.mark.parametrize("value,number", [("46", 0x46), ("0x1F", 0x1F), (" ea15 ", 0xEA15), ("00000000", 0)])
def test_parse_hex(value, number):
    assert ir.parse_hex(value, "command") == number


@pytest.mark.parametrize("value", ["", "0x", "123456789", "4 6", "-1", "zz", None, 70, "46\n47"])
def test_parse_hex_rejects(value):
    with pytest.raises(ir.IrError, match="command must be"):
        ir.parse_hex(value, "command")


def test_split_name():
    assert ir.split_name("Lamp:Green") == ("Lamp", "Green")
    assert ir.split_name(" Living room TV : Vol+ ") == ("Living room TV", "Vol+")
    assert ir.signal_name("Lamp : Green") == "Lamp:Green"
    assert ir.split_name("A:b:c") == ("A", "b:c")
    assert ir.remote_path("Lamp") == LAMP_PATH


@pytest.mark.parametrize(
    "value",
    [
        "",
        "Lamp",
        "Lamp:",
        ":Green",
        "../x:Green",
        "a/b:Green",
        "..:Green",
        "Lamp:Gr\x01een",
        "x" * 40 + ":A",
        None,
        5,
    ],
)
def test_split_name_rejects_what_is_not_a_plain_file_name(value):
    with pytest.raises(ir.IrError):
        ir.split_name(value)


# ---- ir.json ---------------------------------------------------------------------------------------


def test_missing_file_is_empty(tmp_path):
    loaded = ir.load(tmp_path / ir.FILE_NAME)
    assert loaded.on == {} and loaded.keys == {} and loaded.problems == [] and loaded.mapped() == set()


def test_load_reads_events_keys_and_the_allow_list(tmp_path):
    write(
        tmp_path,
        on={"done": "Lamp:Green", "failed": "Lamp : Red"},
        allow=["Lamp:Blue", "Lamp:Blue"],
        keys={
            "ok": {**OK_KEY, "action": "approve"},
            "go": {"proto": "RC5", "addr": "0x05", "cmd": "c", "action": "launch:Run tests"},
        },
    )
    loaded = ir.load(tmp_path / ir.FILE_NAME)
    assert loaded.on == {"done": "Lamp:Green", "failed": "Lamp:Red"}
    assert loaded.allow == ("Lamp:Blue",) and loaded.mapped() == {"Lamp:Green", "Lamp:Red", "Lamp:Blue"}
    assert loaded.keys["ok"] == ir.Key("ok", ir.Signal("NEC", 4, 8), "approve")
    assert loaded.keys["go"].action == "launch:Run tests" and loaded.keys["go"].signal.cmd == 0x0C
    assert loaded.find_key(ir.Signal("nec", 4, 8)).name == "ok"  # protocol names compare without case
    assert loaded.find_key(ir.Signal("NEC", 4, 9)) is None
    assert loaded.problems == []


@pytest.mark.parametrize(
    "data,says",
    [
        ({"on": {"sleeping": "Lamp:Green"}}, "on 'sleeping' skipped: unknown event"),
        ({"on": {"done": "Lamp"}}, "on 'done' skipped: 'Lamp' is not Remote:Button"),
        ({"on": {"done": 5}}, "on 'done' skipped"),
        ({"on": ["done"]}, "on must be an object"),
        ({"allow": "Lamp:Green"}, "allow must be a list"),
        ({"allow": ["../../etc:x"]}, "allow entry skipped"),
        ({"keys": []}, "keys must be an object"),
        ({"keys": {"ok": "approve"}}, "key 'ok' skipped: a key must be an object"),
        ({"keys": {"ok": {**OK_KEY, "action": "explode"}}}, "key 'ok' skipped: unknown action 'explode'"),
        ({"keys": {"ok": {**OK_KEY, "action": "option:5"}}}, "unknown action 'option:5'"),
        ({"keys": {"ok": {**OK_KEY, "action": "launch:"}}}, "launch: needs a template name"),
        ({"keys": {"ok": {**OK_KEY}}}, "key 'ok' skipped: action is missing"),
        ({"keys": {"ok": {"proto": "NEC", "addr": "xx", "cmd": "08", "action": "deny"}}}, "address must be"),
        ({"keys": {"ok": {"proto": "", "addr": "04", "cmd": "08", "action": "deny"}}}, "protocol must be"),
        ({"keys": {"x" * 30: {**OK_KEY, "action": "deny"}}}, "is longer than 24 characters"),
        (
            {"keys": {"a": {**OK_KEY, "action": "deny"}, "b": {**OK_KEY, "action": "approve"}}},
            "key 'b' skipped: the same remote key as 'a'",
        ),
    ],
)
def test_a_bad_entry_is_skipped_with_a_reason_and_the_rest_load(tmp_path, caplog, data, says):
    data.setdefault("on", {})
    if isinstance(data["on"], dict):
        data["on"]["idle"] = "Lamp:Off"
    write(tmp_path, **data)
    with caplog.at_level(logging.WARNING, logger="bridge.ir"):
        loaded = ir.load(tmp_path / ir.FILE_NAME)
    assert any(says in p for p in loaded.problems), loaded.problems
    assert any(says in r.getMessage() for r in caplog.records)
    if isinstance(data["on"], dict):
        assert loaded.on.get("idle") == "Lamp:Off"


@pytest.mark.parametrize(
    "text", ["", "{", "[]", '"x"', "null", "\x00\x01", '{"on": {"done": {"a": [1, 2]}}}']
)
def test_a_broken_file_never_raises(tmp_path, text):
    (tmp_path / ir.FILE_NAME).write_text(text)
    loaded = ir.load(tmp_path / ir.FILE_NAME)
    assert loaded.keys == {} and loaded.problems


def test_edits_write_an_owner_only_file_and_keep_what_they_do_not_know(tmp_path):
    path = tmp_path / ir.FILE_NAME
    path.write_text(json.dumps({"note": "mine", "on": {"idle": "Lamp:Off"}}))
    ir.set_event(path, "done", "Lamp : Green")
    assert ir.set_key(path, ir.Key("ok", ir.Signal("NEC", 4, 8), "approve")) is False
    assert ir.set_key(path, ir.Key("ok", ir.Signal("NEC", 4, 9), "deny")) is True
    data = json.loads(path.read_text())
    assert data == {
        "note": "mine",
        "on": {"idle": "Lamp:Off", "done": "Lamp:Green"},
        "keys": {"ok": {"proto": "NEC", "addr": "04", "cmd": "09", "action": "deny"}},
    }
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    ir.set_event(path, "done", None)
    ir.remove_key(path, "ok")
    assert json.loads(path.read_text()) == {"note": "mine", "on": {"idle": "Lamp:Off"}, "keys": {}}


def test_edits_refuse_what_is_wrong_and_leave_the_file_alone(tmp_path):
    path = tmp_path / ir.FILE_NAME
    ir.set_key(path, ir.Key("ok", ir.Signal("NEC", 4, 8), "approve"))
    before = path.read_text()
    with pytest.raises(ir.IrError, match="already 'ok'"):
        ir.set_key(path, ir.Key("yes", ir.Signal("nec", 4, 8), "approve"))
    with pytest.raises(ir.IrError, match="unknown event"):
        ir.set_event(path, "sleeping", "Lamp:Green")
    with pytest.raises(ir.IrError, match="not Remote:Button"):
        ir.set_event(path, "done", "Green")
    with pytest.raises(ir.IrError, match="no signal is mapped"):
        ir.set_event(path, "done", None)
    with pytest.raises(ir.IrError, match="no key named"):
        ir.remove_key(path, "nope")
    assert path.read_text() == before
    path.write_text("{ not json")
    with pytest.raises(inputs.InputError, match="not valid JSON"):
        ir.set_event(path, "done", "Lamp:Green")
    assert path.read_text() == "{ not json"
    path.write_text(json.dumps({"keys": []}))
    with pytest.raises(inputs.InputError, match="wrong type"):
        ir.set_key(path, ir.Key("ok", ir.Signal("NEC", 4, 8), "approve"))


@pytest.mark.parametrize("text", ["approve", "deny", "option:1", "option:4", "launch:Morning review"])
def test_actions(text):
    assert inputs.parse_action(f" {text} ") == text


@pytest.mark.parametrize(
    "text", ["", "Approve", "option:0", "option:5", "option:x", "launch:", "launch:a|b", "x", None, 3]
)
def test_actions_rejected(text):
    with pytest.raises(inputs.InputError):
        inputs.parse_action(text)


# ---- session events ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "after,sid,old,new,loud,event",
    [
        # the events the Flipper itself signals, by the same rule
        ({"a": "ask"}, "a", "running", "ask", True, "question"),
        ({"a": "ask"}, "a", "", "ask", True, "question"),
        ({"a": "done"}, "a", "running", "done", True, "done"),
        ({"a": "failed"}, "a", "running", "failed", True, "failed"),
        ({"a": "idle"}, "a", "running", "idle", True, "needs_you"),
        ({"a": "done", "b": "running"}, "a", "running", "done", True, "done"),
        ({"a": "done"}, "a", "done", "done", True, "done"),  # a second loud Done is a new event
        # the sessions as a whole
        ({"a": "running"}, "a", "", "running", False, "working"),
        ({"a": "running"}, "a", "idle", "running", False, "working"),
        ({"a": "running"}, "a", "done", "running", False, "working"),
        ({"a": "running"}, "a", "ask", "running", False, "working"),  # the question was answered
        ({"a": "running", "b": "running"}, "b", "", "running", False, None),  # not the first
        ({"a": "ask", "b": "running"}, "b", "", "running", False, None),  # a question still waits
        ({"a": "running", "b": "ask"}, "a", "ask", "running", False, None),
        ({"a": "running", "b": "running"}, "a", "ask", "running", False, "working"),
        ({}, "a", "running", "", False, "idle"),  # the last working row went away
        ({"a": "idle"}, "a", "running", "idle", False, "idle"),
        ({"b": "done"}, "a", "running", "", False, "idle"),
        ({}, "a", "done", "", False, "idle"),  # the last result went away
        ({"a": "idle"}, "a", "done", "idle", False, "idle"),
        ({"b": "failed"}, "a", "done", "", False, None),  # a result is still shown
        ({"b": "running"}, "a", "done", "", False, None),
        ({"a": "done", "b": "idle"}, "b", "", "idle", False, None),  # a session opened: nothing new
        ({}, "a", "idle", "", False, None),
        # no change, no event
        ({"a": "running"}, "a", "running", "running", False, None),  # a tool call
        ({"a": "running"}, "a", "running", "running", True, None),  # an agent's own update
        ({"a": "done"}, "a", "done", "done", False, None),  # a stats refresh
        ({"a": "done"}, "a", "ask", "done", False, "idle"),  # a row put back after a question: no new Done
        ({"a": "idle"}, "a", "", "idle", False, None),  # Session open
    ],
)
def test_derive_event(after, sid, old, new, loud, event):
    assert ir.derive_event(after, sid, old, new, loud) == event


# ---- the rate limit --------------------------------------------------------------------------------


def test_rate_limit_one_per_second_and_the_newest_wins():
    clock = Ticker()
    lim = ir.RateLimiter(clock)
    assert lim.offer("green") == 0.0  # the first goes out at once
    clock.t += 0.2
    assert lim.offer("red") == pytest.approx(0.8)  # held; take() is due in 0.8 s
    clock.t += 0.3
    assert lim.offer("blue") is None and lim.held == "blue"  # the newest takes its place
    assert lim.take() == "blue" and lim.held is None  # (the caller waited)
    assert lim.take() is None


def test_rate_limit_does_not_repeat_the_last_signal_within_ten_seconds():
    clock = Ticker()
    lim = ir.RateLimiter(clock)
    assert lim.offer("green") == 0.0
    clock.t += 5
    assert lim.offer("green") is None  # the lamp is green already
    clock.t += 5.1
    assert lim.offer("green") == 0.0  # 10 s later it may be sent again
    clock.t += 2
    assert lim.offer("red") == 0.0
    clock.t += 2
    assert lim.offer("green") == 0.0  # not the last one sent: the lamp is red


def test_rate_limit_a_held_repeat_is_dropped_and_ends_on_the_newest():
    clock = Ticker()
    lim = ir.RateLimiter(clock)
    assert lim.offer("green") == 0.0
    clock.t += 0.1
    assert lim.offer("red") == pytest.approx(0.9)
    assert lim.offer("green") is None  # newest wins: the lamp is to stay green
    clock.t += 0.9
    assert lim.take() is None  # and green is what was sent last: nothing goes out
    assert lim.ready()


def test_rate_limit_ready_and_sent():
    clock = Ticker()
    lim = ir.RateLimiter(clock)
    assert lim.ready()
    lim.sent("x")
    assert not lim.ready()
    clock.t += 1.0
    assert lim.ready()


# ---- the daemon's Infrared over a FakeFlipper -----------------------------------------------------


class Rig:
    def __init__(self, home: Path, dev: BridgeDevice, fake: FakeFlipper) -> None:
        self.home, self.dev, self.fake = home, dev, fake
        self.launcher = FakeLauncher()
        self.tasks = Tasks()
        self.clock = Ticker()
        self.ir = ir.Infrared(
            home, lambda: dev, lambda: self.launcher, self.tasks, clock=self.clock, sleep=self.clock.sleep
        )
        dev.on_state = self.ir.on_state
        dev.on_irkey = lambda proto, addr, cmd: self.tasks(self.ir.on_key(proto, addr, cmd))
        fake.files[LAMP_PATH] = LAMP.encode()

    def reads(self) -> int:
        return sum(1 for c in self.fake.calls if c[0] == "storage_read")

    async def row(self, state: str, sid: str = "claude:1", quiet: bool = False, title: str = "T") -> None:
        await self.dev.notify(title, "", state, "claude", "api", sid=sid, quiet=quiet)
        await self.tasks.settle()


@pytest.fixture
def rig(tmp_path: Path, dev: BridgeDevice, fake_fz: FakeFlipper) -> Rig:
    return Rig(tmp_path, dev, fake_fz)


EVENTS_ON = {"done": "Lamp:Green", "failed": "Lamp:Red", "question": "Lamp:Blue"}


async def test_without_ir_json_nothing_is_sent_read_or_logged(rig, caplog):
    with caplog.at_level(logging.DEBUG, logger="bridge.ir"):
        await rig.row("running")
        await rig.row("done")
        await rig.row("failed")
        await rig.dev.remove(sid="claude:1")
        rig.fake.emit_reply(op="irkey", **OK_KEY)
        await rig.tasks.settle()
    assert sent(rig.fake) == [] and sent(rig.fake, "irdone") == [] and rig.reads() == 0
    assert [r for r in caplog.records if r.levelno >= logging.INFO] == []
    assert rig.tasks.tasks and not (rig.home / ir.FILE_NAME).exists()
    assert rig.ir.summary() == {"ir_events": 0, "ir_keys": 0}


async def test_an_empty_ir_json_sends_nothing(rig):
    write(rig.home)
    await rig.row("running")
    await rig.row("done")
    assert sent(rig.fake) == [] and rig.reads() == 0
    r = await rig.ir.send("Lamp:Green")
    assert r["ok"] is False and "not in ir.json" in r["note"] and sent(rig.fake) == []


async def test_a_done_turn_sends_the_mapped_signal_once_and_reads_the_file_once(rig, caplog):
    write(rig.home, on=EVENTS_ON)
    await rig.row("running")  # `working` is not mapped: nothing
    assert sent(rig.fake) == []
    with caplog.at_level(logging.INFO, logger="bridge.ir"):
        await rig.row("done")
    assert sent(rig.fake) == [GREEN] and rig.reads() == 1
    assert "sent Lamp:Green (done)" in caplog.text
    rig.clock.t += 60
    await rig.row("running")
    await rig.row("failed")
    assert sent(rig.fake) == [GREEN, RED] and rig.reads() == 1  # the remote is kept


async def test_a_burst_of_events_sends_the_first_and_then_only_the_newest(rig):
    write(rig.home, on=EVENTS_ON)
    await rig.dev.notify("T", "", "running", "claude", "api", sid="claude:1")
    await rig.dev.notify("T", "", "running", "claude", "api", sid="claude:2")
    await rig.dev.notify("T", "", "running", "claude", "api", sid="claude:3")
    # three sessions end in the same instant
    await asyncio.gather(
        rig.dev.notify("Done", "", "done", "claude", "api", sid="claude:1"),
        rig.dev.notify("Failed", "", "failed", "claude", "api", sid="claude:2"),
        rig.dev.notify("Done", "", "done", "claude", "api", sid="claude:3"),
    )
    await rig.tasks.settle()
    assert sent(rig.fake) == [GREEN]  # done; failed was held, then the newer done took its place:
    assert rig.clock.sleeps == [1.0]  # one wait, and green again inside 10 s is not repeated


async def test_the_newest_of_a_burst_goes_out_a_second_later(rig):
    write(rig.home, on=EVENTS_ON)
    await rig.dev.notify("T", "", "running", "claude", "api", sid="claude:1")
    await rig.dev.notify("T", "", "running", "claude", "api", sid="claude:2")
    await asyncio.gather(
        rig.dev.notify("Done", "", "done", "claude", "api", sid="claude:1"),
        rig.dev.notify("Failed", "", "failed", "claude", "api", sid="claude:2"),
    )
    await rig.tasks.settle()
    assert sent(rig.fake) == [GREEN, RED] and rig.clock.sleeps == [1.0]


async def test_the_same_signal_is_not_repeated_within_ten_seconds(rig):
    write(rig.home, on=EVENTS_ON)
    await rig.row("done")
    rig.clock.t += 5
    await rig.row("running")
    await rig.row("done")
    assert sent(rig.fake) == [GREEN]
    rig.clock.t += 6
    await rig.row("running")
    await rig.row("done")
    assert sent(rig.fake) == [GREEN, GREEN]


async def test_a_question_and_its_answer_are_events(rig):
    write(rig.home, on={"question": "Lamp:Blue", "working": "Lamp:Green"})
    await rig.row("running")
    assert sent(rig.fake) == [GREEN]
    rig.clock.t += 20
    task = asyncio.ensure_future(
        rig.dev.ask("Deploy?", ["Yes", "No"], agent="claude", project="api", sid="claude:1")
    )
    q = await until_pushed(rig.fake, lambda m: m.get("opts") == "Yes|No")
    await rig.tasks.settle()
    assert sent(rig.fake) == [GREEN, BLUE]
    rig.clock.t += 20
    rig.fake.emit_reply(id=q["id"], index=0, label="Yes")
    await task
    await rig.tasks.settle()
    assert sent(rig.fake) == [GREEN, BLUE, GREEN]  # the question is answered: working again


async def test_idle_and_needs_you(rig):
    write(rig.home, on={"idle": "Lamp:Green", "needs_you": "Lamp:Blue"})
    await rig.row("running")
    await rig.row("idle", title="Needs you")  # loud
    assert sent(rig.fake) == [BLUE]
    rig.clock.t += 20
    await rig.row("running", quiet=True)
    await rig.dev.remove(sid="claude:1")  # the last working row is gone
    await rig.tasks.settle()
    assert sent(rig.fake) == [BLUE, GREEN]


@pytest.mark.parametrize(
    "name,says",
    [
        ("Sofa:Green", "/ext/infrared/Sofa.ir is not on the Flipper"),
        ("Lamp:Purple", "/ext/infrared/Lamp.ir has no button 'Purple' (buttons: Green, Red, Blue)"),
        ("Lamp:Fade", "Lamp:Fade cannot be sent: raw signal (not decoded), not supported"),
    ],
)
async def test_a_signal_that_cannot_be_sent_is_one_warning_not_one_per_event(rig, caplog, name, says):
    write(rig.home, on={"done": name})
    with caplog.at_level(logging.WARNING, logger="bridge.ir"):
        for _ in range(3):
            await rig.row("running")
            await rig.row("done")
            rig.clock.t += 60
    assert sent(rig.fake) == [] and rig.reads() == 1
    warnings = [r.getMessage() for r in caplog.records if r.name == "bridge.ir"]
    assert warnings == [f"ir: {name} is not sent: {says}"]
    # the owner fixes it and asks for a fresh read
    rig.fake.files["/ext/infrared/Sofa.ir"] = LAMP.encode()
    rig.fake.files[LAMP_PATH] = LAMP.replace("Fade", "Fade2").replace("name: Blue", "name: Purple").encode()
    assert rig.ir.forget_remotes() == {"forgotten": 1}
    await rig.row("running")
    await rig.row("done")
    assert len(sent(rig.fake)) == (0 if name == "Lamp:Fade" else 1)


async def test_a_storage_error_is_not_kept_as_a_fact_about_the_file(rig, caplog):
    write(rig.home, on={"done": "Lamp:Green"})
    rig.fake.read_outcomes = [rpc.RpcError(pb.ERROR_STORAGE_INTERNAL, 1)]
    with caplog.at_level(logging.WARNING, logger="bridge.ir"):
        await rig.row("done")
    assert sent(rig.fake) == [] and "the Flipper said" in caplog.text
    rig.clock.t += 60
    await rig.row("running")
    await rig.row("done")
    assert sent(rig.fake) == [GREEN]  # read again, since nothing was learned about the file


async def test_link_down_no_light_changes_and_nothing_is_queued(rig):
    write(rig.home, on=EVENTS_ON)
    await rig.row("running")
    await rig.dev.disconnect()
    connects = rig.fake.connect_calls
    rig.dev._remember("claude:1", "claude", "api", "done", "Done", "", loud=True)  # a row change, no push
    await rig.tasks.settle()
    assert sent(rig.fake) == [] and rig.fake.connect_calls == connects and rig.ir.limiter.held is None
    rig.clock.t += 60
    await rig.row("running")  # the link is back: nothing from before is sent
    assert sent(rig.fake) == []


async def test_the_first_message_after_an_idle_disconnect_still_changes_the_light(rig):
    write(rig.home, on=EVENTS_ON)
    await rig.row("running")
    await rig.dev.disconnect()  # idle: the link is closed on purpose
    await rig.row("done")  # this message brings the link up; its event waits for that
    assert sent(rig.fake) == [GREEN]


async def test_nothing_is_sent_or_learned_while_the_link_is_off(rig):
    """After `flipper-bridge disconnect` a send must not say Sent, and a learn must not wait."""
    write(rig.home, on=EVENTS_ON)
    await rig.row("running")
    await rig.dev.pause()
    r = await rig.ir.send("Lamp:Green")
    assert r["ok"] is False and "flipper-bridge connect" in r["note"] and sent(rig.fake) == []
    with pytest.raises(inputs.InputError, match="flipper-bridge connect"):
        await rig.ir.learn("ok", "approve", 30)


async def test_nothing_is_sent_while_an_agent_drives_another_app(rig):
    write(rig.home, on=EVENTS_ON)
    await rig.row("running")
    await rig.dev.open_app("Infrared")
    await rig.row("done")
    assert sent(rig.fake) == []
    r = await rig.ir.send("Lamp:Green")
    assert r == {"ok": False, "signal": "Lamp:Green", "note": "the Flipper is in use by another app"}


async def test_a_failing_callback_never_reaches_the_row(rig, caplog, monkeypatch):
    write(rig.home, on=EVENTS_ON)
    monkeypatch.setattr(ir, "derive_event", lambda *a: 1 / 0)
    with caplog.at_level(logging.WARNING, logger="bridge.ir"):
        await rig.row("done")
    assert rig.dev.sessions["claude:1"]["state"] == "done" and "dropped" in caplog.text


# ---- send, check, remotes (the owner's and the agent's calls) -------------------------------------------


async def test_send_only_what_ir_json_names(rig, caplog):
    write(rig.home, on={"done": "Lamp:Green"}, allow=["Lamp:Red"])
    with caplog.at_level(logging.INFO, logger="bridge.ir"):
        r = await rig.ir.send("Lamp:Green", source="mcp")
    assert r == {
        "ok": True,
        "signal": "Lamp:Green",
        "note": "Sent",
        "proto": "NEC",
        "addr": "00",
        "cmd": "46",
    }
    assert "sent Lamp:Green (asked by mcp)" in caplog.text
    rig.clock.t += 2
    assert (await rig.ir.send("done"))["ok"] is True  # an event's name; a hand-sent repeat is allowed
    rig.clock.t += 2
    assert (await rig.ir.send("Lamp : Red", 3))["ok"] is True  # on the allow list
    assert sent(rig.fake) == [GREEN, GREEN, {**RED, "n": "3"}]
    rig.clock.t += 2
    for text, says in (
        ("Lamp:Blue", "Lamp:Blue is not in ir.json"),  # a real button, and not mapped: never sent
        ("failed", "is not Remote:Button"),  # an event with no signal
        ("", "is not Remote:Button"),
        ("../x:y", "must be letters"),
    ):
        r = await rig.ir.send(text)
        assert r["ok"] is False and says in r["note"], r
    assert len(sent(rig.fake)) == 3


async def test_send_says_exactly_what_is_missing_and_reads_again(rig):
    write(rig.home, on={"done": "Lamp:Purple", "failed": "Sofa:On", "idle": "Lamp:Fade"})
    assert (await rig.ir.send("done"))["note"].startswith("/ext/infrared/Lamp.ir has no button 'Purple'")
    assert (await rig.ir.send("failed"))["note"] == "/ext/infrared/Sofa.ir is not on the Flipper"
    assert "raw signal" in (await rig.ir.send("idle"))["note"]
    rig.fake.files[LAMP_PATH] = LAMP.replace("name: Blue", "name: Purple").encode()  # saved since
    assert (await rig.ir.send("done"))["ok"] is True


async def test_send_at_most_one_per_second(rig):
    write(rig.home, on={"done": "Lamp:Green"})
    assert (await rig.ir.send("done"))["ok"] is True
    r = await rig.ir.send("done")
    assert r["ok"] is False and r["note"] == "too soon after the last signal (one per second)"
    assert sent(rig.fake) == [GREEN]


async def test_send_without_a_flipper_is_a_plain_refusal(rig):
    write(rig.home, on={"done": "Lamp:Green"})
    rig.fake.connect_outcomes = [rpc.NotFound("no Flipper"), rpc.NotFound("no Flipper")]
    r = await rig.ir.send("done")
    assert r["ok"] is False and r["note"].startswith("/ext/infrared/Lamp.ir not read:")


async def test_check_never_transmits(rig):
    assert await rig.ir.check("Lamp:Red") == {
        "ok": True,
        "signal": "Lamp:Red",
        "note": "Found",
        "proto": "NECext",
        "addr": "0286",
        "cmd": "EA15",
    }
    assert (await rig.ir.check("Lamp:Nope"))["ok"] is False
    assert (await rig.ir.check("nonsense"))[
        "note"
    ] == "'nonsense' is not Remote:Button (for example Lamp:Green)"
    assert sent(rig.fake) == []


async def test_remotes_lists_the_ir_files_on_the_card(rig):
    rig.fake.files["/ext/infrared/TV.ir"] = (
        b"name: Power\ntype: parsed\nprotocol: SIRC\naddress: 01\ncommand: 15\n"
    )
    r = await rig.ir.remotes()
    assert r == {
        "remotes": {
            "TV": {
                "buttons": [{"name": "Power", "proto": "SIRC", "addr": "01", "cmd": "15"}],
                "unsupported": [],
            }
        },
        "problems": [],
        "more": False,
    }
    del rig.fake.files["/ext/infrared/TV.ir"]
    r = await rig.ir.remotes()
    assert r["remotes"] == {} and r["problems"] == ["TV: /ext/infrared/TV.ir is not on the Flipper"]

    async def broken(path):
        raise rpc.Timeout("no answer")

    rig.fake.storage_list = broken
    r = await rig.ir.remotes()
    assert r["remotes"] == {} and "not listed" in r["problems"][0]


# ---- the clicker -----------------------------------------------------------------------------------


KEYS = {
    "ok": {**OK_KEY, "action": "approve"},
    "no": {"proto": "NEC", "addr": "04", "cmd": "09", "action": "deny"},
    "two": {"proto": "NEC", "addr": "04", "cmd": "02", "action": "option:2"},
    "four": {"proto": "NEC", "addr": "04", "cmd": "0A", "action": "option:4"},
    "go": {"proto": "NEC", "addr": "04", "cmd": "0B", "action": "launch:Run tests"},
}


async def open_ask(rig: Rig, options=("Allow", "Deny"), **kw) -> tuple[asyncio.Task, dict]:
    task = asyncio.ensure_future(
        rig.dev.ask(
            "Allow Bash?", list(options), body="make test", agent="claude", project="api", timeout=5, **kw
        )
    )
    q = await until_pushed(
        rig.fake, lambda m: m.get("state") == "ask" and m.get("id") not in rig.__dict__.get("seen", ())
    )
    rig.__dict__.setdefault("seen", []).append(q["id"])
    return task, q


async def key(rig: Rig, name: str, **over) -> None:
    k = {**KEYS[name], **over}
    rig.clock.t += 5  # not a held key
    rig.fake.emit_reply(op="irkey", proto=k["proto"], addr=k["addr"], cmd=k["cmd"])
    await rig.tasks.settle()


async def test_a_learned_key_approves_like_the_button(rig, caplog):
    write(rig.home, keys=KEYS)
    task, q = await open_ask(rig)
    with caplog.at_level(logging.INFO):
        await key(rig, "ok")
        by_key = await asyncio.wait_for(task, 1)
    assert by_key["index"] == 0 and by_key["label"] == "Allow" and by_key["timed_out"] is False
    assert "answered 'Allow' by ir" in caplog.text and "key 'ok' (approve): Approved" in caplog.text
    assert sent(rig.fake, "irdone") == [{"op": "irdone", "ok": "1", "note": "Approved"}]
    # the app saw no button: a quiet row update takes the question off its screen
    row = rig.fake.pushed[-2] if rig.fake.pushed[-1].get("op") == "irdone" else rig.fake.pushed[-1]
    assert (
        row["state"] == "running" and row["title"] == "Answered" and row["quiet"] == "1" and "opts" not in row
    )
    assert rig.dev._asks == {} and rig.dev._ask_info == {}

    task, q = await open_ask(rig)
    rig.fake.emit_reply(id=q["id"], index=0, label="Allow")
    by_button = await asyncio.wait_for(task, 1)
    assert set(by_key) == set(by_button)  # the same answer, key for key
    assert {**by_key, "id": "", "elapsed_ms": 0} == {**by_button, "id": "", "elapsed_ms": 0}


async def test_deny_dismisses_and_option_n_picks(rig):
    write(rig.home, keys=KEYS)
    task, _ = await open_ask(rig)
    await key(rig, "no")
    r = await asyncio.wait_for(task, 1)
    assert r["index"] == -1 and r["label"] is None and r["timed_out"] is False
    assert rig.dev.sessions["claude:api"]["title"] == "Dismissed"
    task, _ = await open_ask(rig, ("One", "Two", "Three"))
    await key(rig, "four")  # the question has three options: nothing happens
    assert not task.done()
    await key(rig, "two")
    r = await asyncio.wait_for(task, 1)
    assert r["index"] == 1 and r["label"] == "Two"
    assert [m["note"] for m in sent(rig.fake, "irdone")] == ["Dismissed", "No option 4 to pick", "Picked Two"]
    assert [m["ok"] for m in sent(rig.fake, "irdone")] == ["1", "0", "1"]


async def test_nothing_to_approve(rig):
    write(rig.home, keys=KEYS)
    await rig.row("running")
    await key(rig, "ok")
    await key(rig, "no")
    assert sent(rig.fake, "irdone") == [
        {"op": "irdone", "ok": "0", "note": "Nothing to approve"},
        {"op": "irdone", "ok": "0", "note": "No open question"},
    ]


async def test_a_key_never_approves_a_badge_question(rig):
    write(rig.home, keys=KEYS)
    task, _ = await open_ask(rig, badge=True)
    await key(rig, "ok")
    await key(rig, "no")
    await key(rig, "two")
    assert not task.done() and rig.dev.badge_question_open()
    assert {m["note"] for m in sent(rig.fake, "irdone")} == {
        "Nothing to approve",
        "No open question",
        "No option 2 to pick",
    }
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def test_the_newest_question_is_the_one_on_screen(rig):
    write(rig.home, keys=KEYS)
    first = asyncio.ensure_future(rig.dev.ask("Q1", ["A", "B"], agent="claude", project="one", timeout=5))
    await until_pushed(rig.fake, lambda m: m.get("title") == "Q1")
    second = asyncio.ensure_future(rig.dev.ask("Q2", ["C", "D"], agent="claude", project="two", timeout=5))
    await until_pushed(rig.fake, lambda m: m.get("title") == "Q2")
    await key(rig, "ok")
    assert (await asyncio.wait_for(second, 1))["label"] == "C" and not first.done()
    await key(rig, "ok")
    assert (await asyncio.wait_for(first, 1))["label"] == "A"


async def test_a_key_starts_a_template(rig):
    write(rig.home, keys=KEYS)
    await rig.row("running")
    await key(rig, "go")
    rig.launcher.result = {"ok": False, "note": "Already running"}
    await key(rig, "go")
    assert rig.launcher.calls == [("Run tests", "ir"), ("Run tests", "ir")]
    assert sent(rig.fake, "irdone") == [
        {"op": "irdone", "ok": "1", "note": "Started Run tests"},
        {"op": "irdone", "ok": "0", "note": "Already running"},
    ]


async def test_unknown_and_malformed_keys_are_ignored_silently(rig, caplog):
    write(rig.home, keys=KEYS)
    task, _ = await open_ask(rig)
    n = len(rig.fake.pushed)
    with caplog.at_level(logging.WARNING):
        rig.fake.emit_reply(op="irkey", proto="NEC", addr="04", cmd="77")  # not in the table
        rig.fake.emit_reply(op="irkey", proto="NEC", addr="zz", cmd="08")
        rig.fake.emit_reply(op="irkey", proto="NEC")
        rig.fake.emit_reply(op="irkey", proto="N" * 300, addr="04", cmd="08")
        rig.fake.emit_reply(op="irkey")
        await rig.tasks.settle()
    assert len(rig.fake.pushed) == n and not task.done() and caplog.records == []
    assert len(rig.dev._asks) == 1  # a key is never mistaken for a button answer
    task.cancel()


async def test_a_held_key_counts_once_per_one_and_a_half_seconds(rig):
    write(rig.home, keys=KEYS)
    await rig.row("running")
    k = KEYS["go"]
    for step in (0.0, 0.1, 0.1, 0.1, 1.3, 0.2, 1.4):  # repeat frames while the key is held
        rig.clock.t += step
        rig.fake.emit_reply(op="irkey", proto=k["proto"], addr=k["addr"], cmd=k["cmd"])
        await rig.tasks.settle()
    assert len(rig.launcher.calls) == 3  # at 0.0, 1.6 and 3.2; never twice inside 1.5 s
    await key(rig, "ok", cmd="0B")  # the same key again, after a pause
    assert len(rig.launcher.calls) == 4


async def test_another_key_is_not_a_repeat(rig):
    write(rig.home, keys=KEYS)
    await rig.row("running")
    rig.fake.emit_reply(op="irkey", **{k: KEYS["go"][k] for k in ("proto", "addr", "cmd")})
    rig.fake.emit_reply(op="irkey", **OK_KEY)
    await rig.tasks.settle()
    assert len(rig.launcher.calls) == 1 and sent(rig.fake, "irdone")[-1]["note"] == "Nothing to approve"


# ---- learn -----------------------------------------------------------------------------------------


async def test_learn_stores_the_next_key_and_does_not_run_it(rig, caplog):
    write(rig.home, keys={"go": KEYS["go"]})
    await rig.row("running")
    learn = asyncio.ensure_future(rig.ir.learn("ok", "approve", 30))
    await until(lambda: rig.ir.learners.pending() == 1)
    with caplog.at_level(logging.INFO, logger="bridge.ir"):
        rig.fake.emit_reply(op="irkey", proto="NEC", addr="0x04", cmd="8")
        r = await asyncio.wait_for(learn, 1)
    assert r == {
        "ok": True,
        "name": "ok",
        "action": "approve",
        "replaced": False,
        "proto": "NEC",
        "addr": "04",
        "cmd": "08",
        "note": "Learned",
    }
    data = json.loads((rig.home / ir.FILE_NAME).read_text())
    assert data["keys"]["ok"] == {**OK_KEY, "action": "approve"} and "go" in data["keys"]
    assert stat.S_IMODE((rig.home / ir.FILE_NAME).stat().st_mode) == 0o600
    assert sent(rig.fake, "irdone") == [{"op": "irdone", "ok": "1", "note": "Learned ok"}]
    assert "key 'ok' learned as approve" in caplog.text
    # the key works at once (the file is read again), after the held-key pause
    task, _ = await open_ask(rig)
    await key(rig, "ok")
    assert (await asyncio.wait_for(task, 1))["label"] == "Allow"


async def test_learn_takes_a_known_key_instead_of_running_its_action(rig):
    write(rig.home, keys={"go": KEYS["go"]})
    await rig.row("running")
    learn = asyncio.ensure_future(rig.ir.learn("go", "launch:Other", 30))
    await until(lambda: rig.ir.learners.pending() == 1)
    await key(rig, "go")
    r = await asyncio.wait_for(learn, 1)
    assert r["replaced"] is True and rig.launcher.calls == []
    rig.fake.emit_reply(op="irkey", **{k: KEYS["go"][k] for k in ("proto", "addr", "cmd")})  # still held
    await rig.tasks.settle()
    assert rig.launcher.calls == []


async def test_learn_times_out_with_a_plain_answer(rig, monkeypatch):
    monkeypatch.setattr(inputs, "WAIT_MIN_S", 0.01)
    r = await rig.ir.learn("ok", "approve", 0.01)
    assert r == {"ok": False, "name": "ok", "note": "No key in 0.01 s"}
    assert rig.ir.learners.pending() == 0 and not (rig.home / ir.FILE_NAME).exists()


async def test_only_one_learn_waits_and_bad_input_fails_before_waiting(rig):
    first = asyncio.ensure_future(rig.ir.learn("ok", "approve", 30))
    await until(lambda: rig.ir.learners.pending() == 1)
    with pytest.raises(inputs.InputError, match="another learn is waiting"):
        await rig.ir.learn("no", "deny", 30)
    for name, action, says in (("", "approve", "key name is missing"), ("ok", "explode", "unknown action")):
        with pytest.raises(inputs.InputError, match=says):
            await rig.ir.learn(name, action, 30)
    assert rig.ir.learners.pending() == 1
    first.cancel()
    with pytest.raises(asyncio.CancelledError):
        await first
    assert rig.ir.learners.pending() == 0  # a learn whose asker is gone takes no key


async def test_learn_refuses_a_key_that_is_already_another_name(rig):
    write(rig.home, keys={"go": KEYS["go"]})
    await rig.row("running")
    learn = asyncio.ensure_future(rig.ir.learn("again", "approve", 30))
    await until(lambda: rig.ir.learners.pending() == 1)
    await key(rig, "go")
    with pytest.raises(ir.IrError, match="already 'go'"):
        await asyncio.wait_for(learn, 1)
    assert sent(rig.fake, "irdone") == [{"op": "irdone", "ok": "0", "note": "Not stored"}]
    assert list(json.loads((rig.home / ir.FILE_NAME).read_text())["keys"]) == ["go"]


# ---- the daemon ------------------------------------------------------------------------------------


@pytest.fixture
def d(monkeypatch, tmp_path, fake_fz) -> daemon.Daemon:
    monkeypatch.setattr(daemon.config.rpc, "load_config", lambda: {})
    monkeypatch.setattr(daemon, "HOME", tmp_path)
    fake_fz.files[LAMP_PATH] = LAMP.encode()
    return daemon.Daemon()


async def test_daemon_wires_events_keys_and_ops(d, tmp_path, fake_fz):
    write(tmp_path, on={"done": "Lamp:Green"}, keys={"ok": {**OK_KEY, "action": "approve"}})
    assert (await d.dispatch({"op": "status"}))["inputs"] == {
        "tags": 0,
        "badges": 0,
        "badge_rules": 0,
        "ir_events": 1,
        "ir_keys": 1,
    }
    await d.dispatch({"op": "notify", "title": "Done", "state": "done", "agent": "claude", "project": "api"})
    assert await until_pushed(fake_fz, lambda m: m.get("op") == "ir") == GREEN
    ask = asyncio.ensure_future(
        d.dispatch(
            {
                "op": "ask",
                "title": "Allow Bash?",
                "options": ["Allow", "Deny"],
                "agent": "claude",
                "project": "api",
            }
        )
    )
    await until_pushed(fake_fz, lambda m: m.get("opts") == "Allow|Deny")
    fake_fz.emit_reply(op="irkey", **OK_KEY)
    assert (await asyncio.wait_for(ask, 1))["label"] == "Allow"
    await until_pushed(fake_fz, lambda m: m == {"op": "irdone", "ok": "1", "note": "Approved"})

    assert (await d.dispatch({"op": "ir_check", "signal": "Lamp:Red"}))["ok"] is True
    assert (await d.dispatch({"op": "ir_send", "signal": "Lamp:Red"}))["ok"] is False  # not mapped
    await asyncio.sleep(0)
    d.infrared.limiter = ir.RateLimiter()
    r = await d.dispatch({"op": "ir_send", "signal": "done", "n": 2, "source": "cli"})
    assert r["ok"] is True and sent(fake_fz)[-1] == {**GREEN, "n": "2"}
    assert (await d.dispatch({"op": "ir_send", "signal": "done", "n": "x"}))["ok"] is False  # too soon
    assert "TV.ir is not" in (await d.dispatch({"op": "ir_remotes"}))["problems"][0]  # listed, not readable
    assert (await d.dispatch({"op": "ir_reload"})) == {"forgotten": 2}
    json.dumps(await d.dispatch({"op": "ir_remotes"}))
    await asyncio.gather(*d._tasks)


async def test_daemon_without_ir_json_sends_no_new_message(d, fake_fz, caplog):
    with caplog.at_level(logging.INFO):
        await d.dispatch(
            {"op": "notify", "title": "T", "state": "running", "agent": "claude", "project": "api"}
        )
        await d.dispatch(
            {"op": "notify", "title": "Done", "state": "done", "agent": "claude", "project": "api"}
        )
        await d.dispatch({"op": "remove", "agent": "claude", "project": "api"})
        await asyncio.gather(*d._tasks)
    assert {m.get("op") for m in fake_fz.pushed} == {"show", "remove"}
    assert not any(r.name in ("bridge.ir", "bridge.tags") for r in caplog.records)
    assert all("badge" not in m for m in fake_fz.pushed)


async def test_a_learn_whose_client_hangs_up_takes_no_key(d, tmp_path, sock_path, fake_fz):  # noqa: F811
    async with serve(d, sock_path):
        async with connect(sock_path) as (reader, writer):
            writer.write(b'{"op": "ir_learn", "name": "ok", "action": "approve", "timeout": 30}\n')
            await writer.drain()
            await until(lambda: d.infrared.learners.pending() == 1)
        await until(lambda: d.infrared.learners.pending() == 0)  # Ctrl-C on `flipper-bridge ir learn`
        async with connect(sock_path) as (reader, writer):
            writer.write(b'{"op": "ir_learn", "name": "", "action": "approve"}\n')
            await writer.drain()
            resp = json.loads(await reader.readline())
            assert resp == {"ok": False, "error": "InputError: key name is missing"}
            writer.write(b'{"op": "ir_learn", "name": "ok", "action": "approve", "timeout": 30}\n')
            await writer.drain()
            await until(lambda: d.infrared.learners.pending() == 1)
            await d.infrared.on_key("NEC", "04", "08")
            resp = json.loads(await reader.readline())
            assert resp["ok"] is True and resp["result"]["note"] == "Learned"
    assert "ok" in json.loads((tmp_path / ir.FILE_NAME).read_text())["keys"]


# ---- MCP -------------------------------------------------------------------------------------------


async def test_mcp_ir_tools(rig):
    write(rig.home, on={"done": "Lamp:Green"})
    server = mcp_server.build_server(object(), ir=ir.LocalIr(rig.ir))  # type: ignore[arg-type]
    tools = {t.name: t for t in await server.list_tools()}
    assert {"flipper_ir_send", "flipper_ir_remotes"} <= set(tools)
    assert tools["flipper_ir_send"].input_schema["required"] == ["signal"]
    assert "only what the user asked for" in tools["flipper_ir_send"].description
    r = await server.call_tool("flipper_ir_send", {"signal": "done"})
    assert json.loads(r.content[0].text)["ok"] is True and sent(rig.fake) == [GREEN]
    r = await server.call_tool("flipper_ir_send", {"signal": "Lamp:Red"})
    assert json.loads(r.content[0].text)["ok"] is False and len(sent(rig.fake)) == 1
    r = await server.call_tool("flipper_ir_remotes", {})
    assert set(json.loads(r.content[0].text)) == {"remotes", "problems", "more"}


async def test_mcp_without_ir_has_no_ir_tools():
    server = mcp_server.build_server(object())  # type: ignore[arg-type]
    assert not any(t.name.startswith("flipper_ir") for t in await server.list_tools())


async def test_stdio_proxy_forwards_to_the_daemon(monkeypatch):
    calls: list[tuple] = []

    async def request(op, wait=150.0, **params):
        calls.append((op, params))
        return {"ok": True}

    monkeypatch.setattr(client, "request", request)
    proxy = ir.DaemonIr()
    await proxy.ir_send("Lamp:Green")
    await proxy.ir_remotes()
    assert calls == [("ir_send", {"signal": "Lamp:Green", "source": "mcp"}), ("ir_remotes", {})]


# ---- flipper-bridge ir -----------------------------------------------------------------------


@pytest.fixture
def fz(monkeypatch, tmp_path, capsys):
    """Run `flipper-bridge ir ...` against a temporary config folder; daemon calls are recorded."""
    monkeypatch.setattr(daemon, "HOME", tmp_path)
    state = {"running": True, "calls": [], "result": {"ok": True, "note": "Found"}}
    monkeypatch.setattr(client, "daemon_running", lambda: state["running"])

    def call(op, wait=150.0, **params):
        state["calls"].append((op, wait, params))
        return state["result"]

    monkeypatch.setattr(client, "call", call)

    def run(*argv: str) -> tuple[int, str, str]:
        monkeypatch.setattr(sys, "argv", ["flipper-bridge", "ir", *argv])
        code = 0
        try:
            cli.main()
        except SystemExit as e:
            code = int(e.code or 0)
        out = capsys.readouterr()
        return code, out.out, out.err

    run.state = state  # type: ignore[attr-defined]
    return run


def test_cli_on_checks_the_signal_then_writes(fz, tmp_path):
    code, out, _ = fz("on", "done", "Lamp : Green")
    assert code == 0 and json.loads(out) == {"event": "done", "signal": "Lamp:Green", "checked": True}
    assert fz.state["calls"] == [("ir_check", 60, {"signal": "Lamp:Green"})]
    assert json.loads((tmp_path / ir.FILE_NAME).read_text()) == {"on": {"done": "Lamp:Green"}}
    code, out, _ = fz("off", "done")
    assert code == 0 and json.loads((tmp_path / ir.FILE_NAME).read_text()) == {"on": {}}
    code, _, err = fz("off", "done")
    assert code == 1 and "no signal is mapped to 'done'" in err


def test_cli_on_says_exactly_what_is_wrong_and_maps_nothing(fz, tmp_path):
    fz.state["result"] = {
        "ok": False,
        "note": "/ext/infrared/Lamp.ir has no button 'Purple' (buttons: Green)",
    }
    code, _, err = fz("on", "done", "Lamp:Purple")
    assert code == 1 and "has no button 'Purple'" in err and "nothing was mapped" in err
    code, _, err = fz("on", "sleeping", "Lamp:Green")
    assert code == 1 and "unknown event 'sleeping'" in err
    code, _, err = fz("on", "done", "Green")
    assert code == 1 and "not Remote:Button" in err
    assert not (tmp_path / ir.FILE_NAME).exists()


def test_cli_on_without_a_daemon_writes_unchecked(fz, tmp_path):
    fz.state["running"] = False
    code, out, _ = fz("on", "failed", "Lamp:Red")
    assert code == 0 and json.loads(out)["checked"] is False and "not checked" in json.loads(out)["note"]
    assert fz.state["calls"] == []
    for argv in (("send", "failed"), ("remotes",), ("reload",), ("learn", "approve")):
        code, _, err = fz(*argv)
        assert code == 1 and "daemon is not running" in err
    assert fz.state["calls"] == []


def test_cli_send_and_reload(fz):
    fz.state["result"] = {"ok": True, "signal": "Lamp:Green", "note": "Sent"}
    code, out, _ = fz("send", "Lamp:Green", "--repeat", "2")
    assert code == 0 and json.loads(out)["note"] == "Sent"
    assert fz.state["calls"] == [("ir_send", 60, {"signal": "Lamp:Green", "n": 2, "source": "cli"})]
    fz.state["result"] = {"ok": False, "signal": "Lamp:Blue", "note": "Lamp:Blue is not in ir.json"}
    code, out, _ = fz("send", "Lamp:Blue")
    assert code == 1 and "not in ir.json" in out
    fz.state["result"] = {"forgotten": 2}
    assert fz("reload")[0] == 0


def test_cli_learn(fz):
    fz.state["result"] = {"ok": True, "name": "approve", "note": "Learned"}
    code, out, _ = fz("learn", "approve")  # the name says what the key does
    assert code == 0 and "press the key" in out
    code, out, _ = fz("learn", "play", "--action", "launch:Run tests", "--timeout", "500")
    assert code == 0
    assert fz.state["calls"] == [
        ("ir_learn", 40.0, {"name": "approve", "action": "approve", "timeout": 30.0}),
        ("ir_learn", 130.0, {"name": "play", "action": "launch:Run tests", "timeout": 120.0}),
    ]
    code, _, err = fz("learn", "play")
    assert code == 1 and "give --action" in err
    code, _, err = fz("learn", "play", "--action", "explode")
    assert code == 1 and "unknown action" in err
    fz.state["result"] = {"ok": False, "name": "ok", "note": "No key in 30 s"}
    code, out, _ = fz("learn", "ok", "--action", "approve")
    assert code == 1 and "No key in 30 s" in out
    assert len(fz.state["calls"]) == 3


def test_cli_list_and_remove(fz, tmp_path):
    code, out, _ = fz("list")
    assert code == 0 and "nothing mapped" in out
    write(
        tmp_path,
        on={"done": "Lamp:Green", "bogus": "x"},
        allow=["Lamp:Red"],
        keys={"ok": {**OK_KEY, "action": "approve"}},
    )
    code, out, _ = fz("list")
    assert "on  done       Lamp:Green" in out and "Lamp:Red" in out
    assert "approve" in out and "NEC 04 08" in out and "problem: on 'bogus' skipped" in out
    code, out, _ = fz("remove", "ok")
    assert code == 0 and json.loads((tmp_path / ir.FILE_NAME).read_text())["keys"] == {}
    code, _, err = fz("remove", "ok")
    assert code == 1 and "no key named 'ok'" in err


def test_cli_remotes(fz):
    fz.state["result"] = {
        "remotes": {
            "Lamp": {
                "buttons": [{"name": "Green", "proto": "NEC", "addr": "00", "cmd": "46"}],
                "unsupported": [{"name": "Fade", "why": "raw signal (not decoded), not supported"}],
            }
        },
        "problems": ["Old: /ext/infrared/Old.ir is not on the Flipper"],
        "more": True,
    }
    code, out, _ = fz("remotes")
    assert code == 0 and "Lamp:Green" in out and "NEC 00 46" in out
    assert "Lamp:Fade" in out and "cannot be sent: raw signal" in out
    assert "problem: Old:" in out and "only the first" in out
    fz.state["result"] = {"remotes": {}, "problems": [], "more": False}
    assert "no remotes" in fz("remotes")[1]


def test_allow_entries_past_the_limit_are_a_problem_line_not_dropped_silently():
    names = [f"Lamp:B{i}" for i in range(ir.KEYS_MAX + 3)]
    loaded = ir.parse_file({"allow": names})
    assert len(loaded.allow) == ir.KEYS_MAX
    assert any(f"after the first {ir.KEYS_MAX}" in p for p in loaded.problems)
    assert not ir.parse_file({"allow": names[: ir.KEYS_MAX]}).problems


@pytest.mark.parametrize(
    "data",
    [
        b"\xff\xfe\x00name: \xff\ntype: parsed\nprotocol: NEC\naddress: 04 00 00 00\ncommand: 08 00 00 00\n",
        b"name: A\ntype: parsed\nprotocol: NEC\naddress: zz\ncommand: 08\n" * 1000,
        b"name:" + b"x" * 100_000 + b"\n",
        bytes(range(256)) * 64,
    ],
)
def test_a_hostile_ir_file_never_raises(data):
    remote = ir.parse_ir_file(data)
    assert len(remote.buttons) + len(remote.unsupported) <= ir.SIGNALS_MAX
