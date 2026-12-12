"""bridge.tags: tags.json, the badge rules, taps, learn and wait, badge to approve, the daemon ops,
the MCP tools and `flipper-bridge nfc`. No Bluetooth and no NFC: FakeFlipper is the device. Every UID here is
made up."""

from __future__ import annotations

import asyncio
import json
import logging
import stat
import sys
from pathlib import Path

import pytest
from conftest import FakeFlipper, until, until_pushed
from hardware_fakes import FakeLauncher, Tasks
from test_daemon import connect, serve, sock_path  # noqa: F401 - sock_path is a fixture

from bridge import cli, client, daemon, inputs, launch, mcp_server, tags
from bridge.device import BADGE_OPTION, BridgeDevice

DESK = "04A1B2C3D4E5F6"  # made-up UIDs
BADGE = "0A1B2C3D"
OTHER = "DEADBEEF01"
TABLE = {
    "desk": {"uid": DESK, "action": "launch:Morning review"},
    "badge": {"uid": BADGE, "action": "badge"},
}


def write(home: Path, **data) -> None:
    (home / tags.FILE_NAME).write_text(json.dumps(data))


def tagged(fake: FakeFlipper) -> list[dict[str, str]]:
    return [m for m in fake.pushed if m.get("op") == "tagged"]


# ---- UIDs ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "value,uid",
    [
        ("04a1b2c3", "04A1B2C3"),
        ("04 a1 b2 c3 d4 e5 f6", DESK),
        (" 0a 1b 2c 3d ", BADGE),
        ("AB" * 10, "AB" * 10),
    ],
)
def test_clean_uid(value, uid):
    assert tags.clean_uid(value) == uid


@pytest.mark.parametrize(
    "value", ["", "04A1B2", "04A1B2C", "AB" * 11, "04A1B2CG", "04A1-B2C3", None, 1234567890, "0x04A1B2C3"]
)
def test_clean_uid_rejects_without_repeating_the_value(value):
    with pytest.raises(inputs.InputError) as e:
        tags.clean_uid(value)
    assert str(e.value) == "uid must be 8 to 20 hex characters (whole bytes)"


def test_uid_hash_names_a_tag_without_its_uid():
    h = tags.uid_hash(DESK)
    assert h == tags.uid_hash(DESK.lower()) and h != tags.uid_hash(BADGE)
    assert h.startswith("tag#") and len(h) == 12 and DESK not in h and DESK[:6].lower() not in h


# ---- tags.json -------------------------------------------------------------------------------------


def test_missing_file_is_empty(tmp_path):
    loaded = tags.load(tmp_path / tags.FILE_NAME)
    assert loaded.tags == {} and loaded.rules == [] and loaded.problems == [] and loaded.badges == 0


def test_load_reads_tags_and_rules(tmp_path):
    write(
        tmp_path,
        tags={**TABLE, "lower": {"uid": "de:ad:be:ef:01", "action": "badge"}},
        badge_rules=["git push", "re:rm\\s+-rf"],
    )
    loaded = tags.load(tmp_path / tags.FILE_NAME)
    assert loaded.tags["desk"] == tags.Tag("desk", DESK, "launch:Morning review")
    assert loaded.by_uid(OTHER).name == "lower" and loaded.by_uid("00000000") is None
    assert loaded.badges == 2 and [r.text for r in loaded.rules] == ["git push", "re:rm\\s+-rf"]
    assert loaded.problems == []


@pytest.mark.parametrize(
    "data,says",
    [
        ({"tags": []}, "tags must be an object"),
        ({"tags": {"a": "badge"}}, "tag 'a' skipped: a tag must be an object"),
        ({"tags": {"a": {"uid": "xyz", "action": "badge"}}}, "tag 'a' skipped: uid must be 8 to 20 hex"),
        ({"tags": {"a": {"action": "badge"}}}, "tag 'a' skipped: uid must be"),
        (
            {"tags": {"a": {"uid": OTHER, "action": "open the door"}}},
            "action must be badge or launch:<template>",
        ),
        ({"tags": {"a": {"uid": OTHER, "action": "launch:"}}}, "launch: needs a template name"),
        ({"tags": {"a": {"uid": OTHER, "action": "approve"}}}, "action must be badge or launch"),
        ({"tags": {"x" * 25: {"uid": OTHER, "action": "badge"}}}, "is longer than 24 characters"),
        (
            {"tags": {"a": {"uid": DESK.lower(), "action": "badge"}}},
            "tag 'a' skipped: the same tag as 'desk'",
        ),
        ({"badge_rules": "git push"}, "badge_rules must be a list"),
        ({"badge_rules": ["re:("]}, "badge rule #1 skipped: bad regex"),
        ({"badge_rules": ["re:"]}, "badge rule #1 skipped: re: needs a pattern"),
        ({"badge_rules": [""]}, "badge rule #1 skipped: a rule must be text"),
        ({"badge_rules": [7]}, "badge rule #1 skipped: a rule must be text"),
        ({"badge_rules": ["x" * 201]}, "at most 200 characters"),
    ],
)
def test_a_bad_entry_is_skipped_with_a_reason_and_the_rest_load(tmp_path, caplog, data, says):
    if isinstance(data.get("tags", {}), dict):
        data["tags"] = {**TABLE, **data.get("tags", {})}
    write(tmp_path, **data)
    with caplog.at_level(logging.WARNING, logger="bridge.tags"):
        loaded = tags.load(tmp_path / tags.FILE_NAME)
    assert any(says in p for p in loaded.problems), loaded.problems
    assert any(says in r.getMessage() for r in caplog.records)
    if isinstance(data["tags"], dict):
        assert set(loaded.tags) == {"desk", "badge"}
    assert not any(uid in p for p in loaded.problems for uid in (DESK, BADGE, OTHER))


def test_rules_without_a_badge_are_a_problem(tmp_path):
    write(tmp_path, tags={"desk": TABLE["desk"]}, badge_rules=["git push"])
    assert "no tag is a badge" in tags.load(tmp_path / tags.FILE_NAME).problems[0]


@pytest.mark.parametrize(
    "text", ["", "{", "[]", '"x"', "null", "\x00\x01", '{"tags": {"a": {"uid": [1], "action": {}}}}']
)
def test_a_broken_file_never_raises(tmp_path, text):
    (tmp_path / tags.FILE_NAME).write_text(text)
    loaded = tags.load(tmp_path / tags.FILE_NAME)
    assert loaded.tags == {} and loaded.problems


def test_many_entries_are_capped(tmp_path):
    many = {f"t{i}": {"uid": f"{i:08X}", "action": "badge"} for i in range(tags.TAGS_MAX + 5)}
    write(tmp_path, tags=many, badge_rules=[f"rule {i}" for i in range(tags.RULES_MAX + 5)])
    loaded = tags.load(tmp_path / tags.FILE_NAME)
    assert len(loaded.tags) == tags.TAGS_MAX and len(loaded.rules) == tags.RULES_MAX
    assert any("ignored" in p for p in loaded.problems)


# ---- the badge rules -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "rule,question,hit",
    [
        ("git push --force", "Allow Bash? git push --force origin main", True),
        ("GIT PUSH", "Allow Bash? git push", True),  # a substring, without case
        ("git push --force", "Allow Bash? git push origin main", False),
        ("Allow Write?", "Allow Write? /etc/hosts", True),  # the tool's name is in the title
        ("re:rm\\s+-rf", "Allow Bash? rm   -rf build", True),
        ("re:RM\\s+-RF", "Allow shell? rm -rf build", True),  # a regex is without case too
        ("re:^Allow (Bash|shell)\\? .*\\bsudo\\b", "Allow shell? sudo make install", True),
        ("re:^Allow (Bash|shell)\\? .*\\bsudo\\b", "Allow Read? sudoers", False),
        ("re:rm\\s+-rf", "Allow Bash? rm build", False),
        ("a.c", "Allow Bash? abc", False),  # plain text is not a pattern
    ],
)
def test_rule_matching(rule, question, hit):
    assert tags.parse_rule(rule).matches(question) is hit


def test_question_text_is_the_title_a_space_and_the_body():
    assert tags.question_text("Allow Bash?", "git push --force") == "Allow Bash? git push --force"
    assert tags.question_text("Allow shell?", "") == "Allow shell?"
    assert tags.question_text(None, None) == ""


# ---- edits -----------------------------------------------------------------------------------------


def test_edits_write_an_owner_only_file_and_keep_what_they_do_not_know(tmp_path):
    path = tmp_path / tags.FILE_NAME
    path.write_text(json.dumps({"note": "mine"}))
    assert tags.set_tag(path, tags.Tag("desk", DESK, "launch:Morning review")) is False
    assert tags.set_tag(path, tags.Tag("desk", DESK, "badge")) is True
    assert tags.add_rule(path, " git push ") == "git push"
    tags.add_rule(path, "re:rm\\s+-rf")
    assert json.loads(path.read_text()) == {
        "note": "mine",
        "tags": {"desk": {"uid": DESK, "action": "badge"}},
        "badge_rules": ["git push", "re:rm\\s+-rf"],
    }
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    tags.remove_rule(path, "git push")
    tags.remove_tag(path, "desk")
    assert json.loads(path.read_text()) == {"note": "mine", "tags": {}, "badge_rules": ["re:rm\\s+-rf"]}


def test_edits_refuse_what_is_wrong_and_leave_the_file_alone(tmp_path):
    path = tmp_path / tags.FILE_NAME
    tags.set_tag(path, tags.Tag("desk", DESK, "badge"))
    tags.add_rule(path, "git push")
    before = path.read_text()
    with pytest.raises(inputs.InputError, match="already 'desk'") as e:
        tags.set_tag(path, tags.Tag("again", DESK, "badge"))
    assert DESK not in str(e.value)
    with pytest.raises(inputs.InputError, match="no tag named"):
        tags.remove_tag(path, "nope")
    with pytest.raises(inputs.InputError, match="already there"):
        tags.add_rule(path, "git push")
    with pytest.raises(inputs.InputError, match="bad regex"):
        tags.add_rule(path, "re:[")
    with pytest.raises(inputs.InputError, match="no rule"):
        tags.remove_rule(path, "nope")
    assert path.read_text() == before
    path.write_text("{ not json")
    with pytest.raises(inputs.InputError, match="not valid JSON"):
        tags.add_rule(path, "x")
    assert path.read_text() == "{ not json"


# ---- taps, over a FakeFlipper ---------------------------------------------------------------------------


class Rig:
    def __init__(self, home: Path, dev: BridgeDevice, fake: FakeFlipper) -> None:
        self.home, self.dev, self.fake = home, dev, fake
        self.launcher = FakeLauncher()
        self.tasks = Tasks()
        self.tags = tags.Tags(home, lambda: dev, lambda: self.launcher)
        dev.on_tag = lambda uid, kind: self.tasks(self.tags.on_tag(uid, kind))

    async def tap(self, uid: str, kind: str = "ISO14443-3A") -> None:
        self.fake.emit_reply(op="tag", uid=uid, kind=kind)
        await self.tasks.settle()

    async def ask(self, badge: bool = True, timeout: float = 5) -> tuple[asyncio.Task, dict]:
        task = asyncio.ensure_future(
            self.dev.ask(
                "Allow Bash?",
                ["Allow", "Deny"],
                body="git push --force",
                agent="claude",
                project="api",
                timeout=timeout,
                badge=badge,
            )
        )
        seen = self.__dict__.setdefault("seen", [])
        q = await until_pushed(self.fake, lambda m: m.get("state") == "ask" and m.get("id") not in seen)
        seen.append(q["id"])
        return task, q


@pytest.fixture
def rig(tmp_path: Path, dev: BridgeDevice, fake_fz: FakeFlipper) -> Rig:
    return Rig(tmp_path, dev, fake_fz)


async def test_without_tags_json_a_tap_is_an_unknown_tag_and_nothing_else(rig, caplog):
    await rig.dev.notify("T", "", "running", "claude", "api")
    with caplog.at_level(logging.DEBUG):
        await rig.tap(DESK)
    assert tagged(rig.fake) == [{"op": "tagged", "ok": "0", "note": "Unknown tag"}]
    assert rig.launcher.calls == [] and rig.dev._asks == {}
    assert rig.tags.badge_needed("Allow Bash?", "git push --force", ["Allow", "Deny"]) is False
    assert rig.tags.summary() == {"tags": 0, "badges": 0, "badge_rules": 0}
    assert DESK not in caplog.text and DESK.lower() not in caplog.text
    assert f"tap {tags.uid_hash(DESK)}: unknown tag" in caplog.text


async def test_a_known_tag_starts_its_template(rig, caplog):
    write(rig.home, tags=TABLE)
    await rig.dev.notify("T", "", "running", "claude", "api")
    with caplog.at_level(logging.DEBUG):
        await rig.tap(DESK.lower())  # hex compares without case
        rig.launcher.result = {"ok": False, "note": "Already running"}
        await rig.tap("04 a1 b2 c3 d4 e5 f6")
    assert rig.launcher.calls == [("Morning review", "nfc"), ("Morning review", "nfc")]
    assert tagged(rig.fake) == [
        {"op": "tagged", "ok": "1", "note": "Started Morning review"},
        {"op": "tagged", "ok": "0", "note": "Already running"},
    ]
    assert DESK not in caplog.text and DESK.lower() not in caplog.text


async def test_the_launcher_refusal_reaches_the_device(rig):
    write(rig.home, tags=TABLE)
    await rig.dev.notify("T", "", "running", "claude", "api")
    for note in ("Launching is off", "Unknown template", "Start failed: " + "x" * 60):
        rig.launcher.result = {"ok": False, "note": note}
        await rig.tap(DESK)
    assert [m["note"] for m in tagged(rig.fake)] == [
        "Launching is off",
        "Unknown template",
        ("Start failed: " + "x" * 60)[:40],
    ]


async def test_a_badge_with_no_question_and_a_malformed_tap(rig, caplog):
    write(rig.home, tags=TABLE)
    await rig.dev.notify("T", "", "running", "claude", "api")
    with caplog.at_level(logging.WARNING):
        await rig.tap(BADGE)
        await rig.tap("not-a-uid")
        await rig.tap("")
        await rig.tap("AB" * 400)
    assert [m["note"] for m in tagged(rig.fake)] == [
        "Nothing to approve",
        "Unreadable tag",
        "Unreadable tag",
        "Unreadable tag",
    ]
    assert all(m["ok"] == "0" for m in tagged(rig.fake)) and rig.launcher.calls == [] and caplog.records == []


async def test_a_tap_is_never_mistaken_for_a_button_answer(rig):
    """Before `op=tag` was known, any reply without an id answered the one open question."""
    write(rig.home, tags=TABLE)
    task, _ = await rig.ask(badge=False)
    await rig.tap(OTHER)
    await rig.tap(DESK)
    assert not task.done() and len(rig.dev._asks) == 1
    task.cancel()


async def test_a_failing_launcher_never_raises_out_of_the_callback(rig, caplog):
    write(rig.home, tags=TABLE)
    await rig.dev.notify("T", "", "running", "claude", "api")
    rig.launcher.run = lambda name, source: 1 / 0
    with caplog.at_level(logging.WARNING, logger="bridge.tags"):
        await rig.tap(DESK)
    assert "tap from the device dropped" in caplog.text and DESK not in caplog.text


# ---- wait for a tap, learn -----------------------------------------------------------------------------


async def test_wait_tap_names_a_known_tag_and_does_not_run_its_action(rig):
    write(rig.home, tags=TABLE)
    await rig.dev.notify("T", "", "running", "claude", "api")
    wait = asyncio.ensure_future(rig.tags.wait_tap(30))
    await until(lambda: rig.tags.waiters.pending() == 1)
    await rig.tap(DESK, kind="ISO14443-3A")
    r = await asyncio.wait_for(wait, 1)
    assert r == {"tag": "desk", "action": "launch:Morning review", "kind": "ISO14443-3A", "timed_out": False}
    assert rig.launcher.calls == [] and tagged(rig.fake) == [{"op": "tagged", "ok": "1", "note": "desk"}]
    await rig.tap(DESK)  # nobody waits any more: the action runs
    assert rig.launcher.calls == [("Morning review", "nfc")]


async def test_wait_tap_says_unknown_and_never_a_uid(rig):
    await rig.dev.notify("T", "", "running", "claude", "api")
    wait = asyncio.ensure_future(rig.tags.wait_tap(30))
    await until(lambda: rig.tags.waiters.pending() == 1)
    await rig.tap(OTHER, kind="x" * 80)
    r = await asyncio.wait_for(wait, 1)
    assert r == {"tag": "unknown", "action": None, "kind": "x" * 16, "timed_out": False}
    assert OTHER not in json.dumps(r) and tagged(rig.fake)[-1] == {
        "op": "tagged",
        "ok": "1",
        "note": "Tag read",
    }


async def test_wait_tap_times_out(rig, monkeypatch):
    assert (
        inputs.clean_wait(0.01) == 1.0 and inputs.clean_wait(9999) == 120.0 and inputs.clean_wait("x") == 30.0
    )
    monkeypatch.setattr(inputs, "WAIT_MIN_S", 0.01)
    assert await rig.tags.wait_tap(0.01) == {"tag": None, "timed_out": True}
    assert rig.tags.waiters.pending() == 0


async def test_no_wait_for_a_tap_while_the_link_is_off(rig):
    """After `flipper-bridge disconnect` no tap can arrive: the answer comes at once."""
    await rig.dev.pause()
    r = await asyncio.wait_for(rig.tags.wait_tap(120), 1)
    assert r["tag"] is None and r["timed_out"] and r["paused"] and "flipper-bridge connect" in r["note"]
    with pytest.raises(inputs.InputError, match="flipper-bridge connect"):
        await asyncio.wait_for(rig.tags.learn("desk", "launch:Other", 120), 1)
    assert rig.tags.waiters.pending() == 0


async def test_two_waiters_both_get_the_tap(rig):
    write(rig.home, tags=TABLE)
    await rig.dev.notify("T", "", "running", "claude", "api")
    a = asyncio.ensure_future(rig.tags.wait_tap(30))
    b = asyncio.ensure_future(rig.tags.wait_tap(30))
    await until(lambda: rig.tags.waiters.pending() == 2)
    await rig.tap(BADGE)
    ra, rb = await asyncio.wait_for(asyncio.gather(a, b), 1)
    assert ra == rb and ra["tag"] == "badge" and len(tagged(rig.fake)) == 1


async def test_learn_stores_the_tag_and_is_the_one_place_that_shows_the_uid(rig, caplog):
    write(rig.home, tags={"desk": TABLE["desk"]})
    await rig.dev.notify("T", "", "running", "claude", "api")
    learn = asyncio.ensure_future(rig.tags.learn("badge", "badge", 30))
    await until(lambda: rig.tags.waiters.pending(learn=True) == 1)
    with caplog.at_level(logging.DEBUG):
        await rig.tap("0a:1b:2c:3d", kind="ISO14443-3A")
        r = await asyncio.wait_for(learn, 1)
    assert r == {
        "ok": True,
        "name": "badge",
        "action": "badge",
        "replaced": False,
        "uid": BADGE,
        "kind": "ISO14443-3A",
        "note": "Learned",
    }
    path = rig.home / tags.FILE_NAME
    assert json.loads(path.read_text())["tags"] == TABLE and stat.S_IMODE(path.stat().st_mode) == 0o600
    assert tagged(rig.fake) == [{"op": "tagged", "ok": "1", "note": "Learned badge"}]
    assert BADGE not in caplog.text and "tag 'badge' learned as badge" in caplog.text
    assert rig.tags.summary() == {"tags": 2, "badges": 1, "badge_rules": 0}  # read again, no restart


async def test_learn_takes_a_known_tag_instead_of_running_its_action(rig):
    write(rig.home, tags=TABLE)
    await rig.dev.notify("T", "", "running", "claude", "api")
    wait = asyncio.ensure_future(rig.tags.wait_tap(30))
    learn = asyncio.ensure_future(rig.tags.learn("desk", "launch:Other", 30))
    await until(lambda: rig.tags.waiters.pending() == 2)
    await rig.tap(DESK)
    r = await asyncio.wait_for(learn, 1)
    assert r["replaced"] is True and rig.launcher.calls == []
    assert not wait.done()  # the learn took the tap; the plain wait gets the next one
    await rig.tap(DESK)
    assert (await asyncio.wait_for(wait, 1))["action"] == "launch:Other"


async def test_learn_times_out_and_only_one_learn_waits(rig, monkeypatch):
    monkeypatch.setattr(inputs, "WAIT_MIN_S", 0.01)
    r = await rig.tags.learn("desk", "badge", 0.01)
    assert (
        r == {"ok": False, "name": "desk", "note": "No tap in 0.01 s"}
        and not (rig.home / tags.FILE_NAME).exists()
    )
    first = asyncio.ensure_future(rig.tags.learn("desk", "badge", 30))
    await until(lambda: rig.tags.waiters.pending(learn=True) == 1)
    with pytest.raises(inputs.InputError, match="another learn is waiting"):
        await rig.tags.learn("other", "badge", 30)
    for name, action, says in (("", "badge", "tag name is missing"), ("x", "approve", "action must be")):
        with pytest.raises(inputs.InputError, match=says):
            await rig.tags.learn(name, action, 30)
    first.cancel()
    with pytest.raises(asyncio.CancelledError):
        await first
    assert rig.tags.waiters.pending() == 0


async def test_learn_refuses_a_tag_that_already_has_another_name(rig):
    write(rig.home, tags=TABLE)
    await rig.dev.notify("T", "", "running", "claude", "api")
    learn = asyncio.ensure_future(rig.tags.learn("again", "badge", 30))
    await until(lambda: rig.tags.waiters.pending() == 1)
    await rig.tap(DESK)
    with pytest.raises(inputs.InputError, match="already 'desk'"):
        await asyncio.wait_for(learn, 1)
    assert tagged(rig.fake) == [{"op": "tagged", "ok": "0", "note": "Not stored"}]
    assert json.loads((rig.home / tags.FILE_NAME).read_text())["tags"] == TABLE


# ---- badge to approve ------------------------------------------------------------------------------


async def test_a_badge_question_goes_out_with_one_option_and_the_badge_key(rig):
    task, q = await rig.ask()
    assert q["badge"] == "1" and q["opts"] == BADGE_OPTION == "Tap badge"
    assert q["title"] == "Allow Bash?" and q["body"] == "git push --force" and q["state"] == "ask"
    assert rig.dev.badge_question_open() and rig.dev.open_question()["options"] == ["Tap badge"]
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert rig.dev._ask_info == {} and not rig.dev.badge_question_open()


async def test_a_plain_question_carries_no_badge_key(rig):
    task, q = await rig.ask(badge=False)
    assert "badge" not in q and q["opts"] == "Allow|Deny"
    task.cancel()


async def test_the_badge_approves_and_the_hooks_read_it_as_allow(rig, caplog):
    write(rig.home, tags=TABLE)
    task, q = await rig.ask()
    with caplog.at_level(logging.DEBUG):
        await rig.tap(BADGE)
        r = await asyncio.wait_for(task, 1)
    assert r["index"] == 0 and r["label"] == "Tap badge" and r["timed_out"] is False and r["id"] == q["id"]
    assert set(r) == {"id", "index", "label", "elapsed_ms", "timed_out"}
    assert tagged(rig.fake) == [{"op": "tagged", "ok": "1", "note": "Approved"}]
    rows = [m for m in rig.fake.pushed if m.get("title") == "Answered"]
    assert (
        rows and rows[-1]["quiet"] == "1" and rows[-1]["state"] == "running"
    )  # the question leaves the screen
    assert "tap 'badge': badge question approved" in caplog.text and "by badge" in caplog.text
    assert BADGE not in caplog.text


async def test_a_wrong_tag_does_not_approve_and_the_question_stays(rig):
    write(rig.home, tags=TABLE)
    task, _ = await rig.ask()
    await rig.tap(OTHER)  # an unknown tag
    await rig.tap(DESK)  # a known tag that is not a badge: it does not launch either
    assert not task.done() and rig.dev.badge_question_open() and rig.launcher.calls == []
    assert tagged(rig.fake) == [{"op": "tagged", "ok": "0", "note": "Wrong badge"}] * 2
    await rig.tap(BADGE)
    assert (await asyncio.wait_for(task, 1))["index"] == 0


async def test_a_button_answer_from_an_app_that_does_not_know_badge_is_not_an_approval(rig, caplog):
    write(rig.home, tags=TABLE)
    await rig.dev.notify("Bash", "> make", "running", "claude", "api")
    task, q = await rig.ask()
    with caplog.at_level(logging.INFO, logger="bridge.device"):
        rig.fake.emit_reply(id=q["id"], index=0, label="Tap badge")  # OK on the one option
        r = await asyncio.wait_for(task, 1)
    assert r["index"] == -1 and r["label"] is None and r["timed_out"] is True and r["badge_needed"] is True
    assert "a button is not a badge" in caplog.text
    # like an unanswered question: the row goes back to what it showed, the computer asks
    assert (
        rig.dev.sessions["claude:api"]["title"] == "Bash"
        and rig.dev.sessions["claude:api"]["state"] == "running"
    )
    assert rig.dev._asks == {} and not rig.dev.badge_question_open()
    await rig.tap(BADGE)
    assert tagged(rig.fake)[-1]["note"] == "Nothing to approve"


async def test_a_button_answer_without_an_id_is_not_an_approval_either(rig):
    task, _ = await rig.ask()
    rig.fake.emit_reply(index=0, label="Tap badge")
    r = await asyncio.wait_for(task, 1)
    assert r["index"] == -1 and r["timed_out"] is True


async def test_back_dismisses_a_badge_question(rig):
    task, q = await rig.ask()
    rig.fake.emit_reply(id=q["id"], index=-1)
    r = await asyncio.wait_for(task, 1)
    assert r["index"] == -1 and r["label"] is None and r["timed_out"] is False


async def test_no_badge_in_time_falls_back_like_an_unanswered_question(rig):
    write(rig.home, tags=TABLE)
    await rig.dev.notify("Bash", "> make", "running", "claude", "api")
    task, _ = await rig.ask(timeout=0.05)
    r = await asyncio.wait_for(task, 1)
    assert r["index"] == -1 and r["timed_out"] is True and "badge_needed" not in r
    assert rig.dev.sessions["claude:api"]["title"] == "Bash"
    await rig.tap(BADGE)  # too late
    assert tagged(rig.fake) == [{"op": "tagged", "ok": "0", "note": "Nothing to approve"}]


async def test_the_badge_answers_only_the_question_on_screen(rig):
    write(rig.home, tags=TABLE)
    badge_q, _ = await rig.ask()
    plain = asyncio.ensure_future(
        rig.dev.ask("Deploy?", ["Yes", "No"], agent="claude", project="web", timeout=5)
    )
    await until_pushed(rig.fake, lambda m: m.get("title") == "Deploy?")
    await rig.tap(BADGE)  # the newer, plain question is on screen: a badge is not a button
    assert not plain.done() and not badge_q.done()
    assert tagged(rig.fake) == [{"op": "tagged", "ok": "0", "note": "Nothing to approve"}]
    for t in (plain, badge_q):
        t.cancel()


async def test_a_learn_takes_the_tap_even_while_a_badge_question_is_open(rig):
    write(rig.home, tags={"desk": TABLE["desk"]})
    task, _ = await rig.ask()
    learn = asyncio.ensure_future(rig.tags.learn("badge", "badge", 30))
    await until(lambda: rig.tags.waiters.pending() == 1)
    await rig.tap(BADGE)
    assert (await asyncio.wait_for(learn, 1))["ok"] is True and not task.done()
    # the app closes a badge question on `ok=1`: only an accepted badge may get that
    assert tagged(rig.fake) == [{"op": "tagged", "ok": "0", "note": "Learned badge"}]
    await rig.tap(BADGE)  # now it is a badge
    assert (await asyncio.wait_for(task, 1))["index"] == 0
    assert tagged(rig.fake)[-1] == {"op": "tagged", "ok": "1", "note": "Approved"}


async def test_while_a_badge_question_is_open_only_the_badge_gets_ok_1(rig):
    write(rig.home, tags=TABLE)
    task, _ = await rig.ask()
    wait = asyncio.ensure_future(rig.tags.wait_tap(30))
    await until(lambda: rig.tags.waiters.pending() == 1)
    for uid in (OTHER, DESK, "not-a-uid"):
        await rig.tap(uid)
    assert [m["ok"] for m in tagged(rig.fake)] == ["0", "0", "0"]
    assert not task.done() and not wait.done() and rig.launcher.calls == []
    await rig.tap(BADGE)
    assert tagged(rig.fake)[-1]["ok"] == "1" and (await asyncio.wait_for(task, 1))["index"] == 0
    wait.cancel()


async def test_a_wait_for_a_tap_does_not_swallow_the_badge(rig):
    write(rig.home, tags=TABLE)
    task, _ = await rig.ask()
    wait = asyncio.ensure_future(rig.tags.wait_tap(30))
    await until(lambda: rig.tags.waiters.pending() == 1)
    await rig.tap(BADGE)
    assert (await asyncio.wait_for(task, 1))["index"] == 0 and not wait.done()
    wait.cancel()


def test_badge_needed_is_for_permission_questions_that_match_a_rule(rig):
    write(rig.home, tags=TABLE, badge_rules=["git push --force", "re:rm\\s+-rf"])
    perm = ["Allow", "Deny"]
    assert rig.tags.badge_needed("Allow Bash?", "git push --force origin main", perm) is True
    assert rig.tags.badge_needed("Allow shell?", "rm -rf build", perm) is True
    assert rig.tags.badge_needed("Allow Bash?", "git status", perm) is False
    # an agent's own question, whatever it says, keeps its buttons
    assert rig.tags.badge_needed("git push --force?", "", ["Yes", "No"]) is False
    assert rig.tags.badge_needed("Allow Bash?", "git push --force", ["Allow"]) is False
    assert rig.tags.badge_needed(None, None, None) is False


def test_badge_needed_never_raises(rig, monkeypatch, caplog):
    write(rig.home, tags=TABLE, badge_rules=["x"])
    monkeypatch.setattr(tags, "question_text", lambda *a: 1 / 0)
    with caplog.at_level(logging.WARNING, logger="bridge.tags"):
        assert rig.tags.badge_needed("Allow Bash?", "x", ["Allow", "Deny"]) is False
    assert "badge rules not checked" in caplog.text


# ---- the daemon ------------------------------------------------------------------------------------


@pytest.fixture
def d(monkeypatch, tmp_path, fake_fz) -> daemon.Daemon:
    monkeypatch.setattr(daemon.config.rpc, "load_config", lambda: {})
    monkeypatch.setattr(daemon, "HOME", tmp_path)
    dm = daemon.Daemon()
    dm.launcher = FakeLauncher()  # type: ignore[assignment]
    return dm


PERM = {
    "op": "ask",
    "title": "Allow Bash?",
    "options": ["Allow", "Deny"],
    "agent": "claude",
    "project": "api",
    "sid": "claude:1",
}


async def test_daemon_asks_for_the_badge_when_a_rule_matches(d, tmp_path, fake_fz):
    write(tmp_path, tags=TABLE, badge_rules=["git push --force"])
    assert (await d.dispatch({"op": "status"}))["inputs"] == {
        "tags": 2,
        "badges": 1,
        "badge_rules": 1,
        "ir_events": 0,
        "ir_keys": 0,
    }
    ask = asyncio.ensure_future(d.dispatch({**PERM, "body": "git push --force origin main", "timeout": 5}))
    q = await until_pushed(fake_fz, lambda m: m.get("state") == "ask")
    assert q["badge"] == "1" and q["opts"] == "Tap badge"
    fake_fz.emit_reply(op="tag", uid=OTHER, kind="ISO14443-3A")
    await until_pushed(fake_fz, lambda m: m == {"op": "tagged", "ok": "0", "note": "Wrong badge"})
    assert not ask.done()
    fake_fz.emit_reply(op="tag", uid=BADGE, kind="ISO14443-3A")
    r = await asyncio.wait_for(ask, 1)
    assert (
        r["index"] == 0 and r["timed_out"] is False
    )  # `flipper-bridge hook` and the Cursor adapter read index 0 as allow
    await until_pushed(fake_fz, lambda m: m == {"op": "tagged", "ok": "1", "note": "Approved"})
    await asyncio.gather(*d._tasks)


async def test_daemon_asks_plainly_when_no_rule_matches_or_it_is_no_permission_question(d, tmp_path, fake_fz):
    write(tmp_path, tags=TABLE, badge_rules=["git push --force"])
    for req in (
        {**PERM, "body": "git status", "timeout": 5},
        {**PERM, "title": "git push --force?", "options": ["Yes", "No"], "timeout": 5},
    ):
        n = len(fake_fz.pushed)
        ask = asyncio.ensure_future(d.dispatch(req))
        q = await until(lambda n=n: next((m for m in fake_fz.pushed[n:] if m.get("state") == "ask"), None))
        assert "badge" not in q and q["opts"] == "|".join(req["options"])
        fake_fz.emit_reply(id=q["id"], index=0, label=req["options"][0])
        assert (await asyncio.wait_for(ask, 1))["index"] == 0


async def test_daemon_without_tags_json_asks_exactly_as_before(d, fake_fz, caplog):
    with caplog.at_level(logging.INFO):
        ask = asyncio.ensure_future(d.dispatch({**PERM, "body": "git push --force", "timeout": 5}))
        q = await until_pushed(fake_fz, lambda m: m.get("state") == "ask")
        assert set(q) == {"op", "sid", "agent", "project", "state", "title", "body", "opts", "id"}
        fake_fz.emit_reply(id=q["id"], index=0, label="Allow")
        r = await asyncio.wait_for(ask, 1)
    assert set(r) == {"id", "index", "label", "elapsed_ms", "timed_out"} and r["label"] == "Allow"
    assert not any(r.name in ("bridge.ir", "bridge.tags") for r in caplog.records)
    assert [m.get("op") for m in fake_fz.pushed] == ["show"]  # the answer came from a button: no extra push


async def test_daemon_taps_and_ops(d, tmp_path, fake_fz):
    write(tmp_path, tags=TABLE, badge_rules=["git push"])
    await d.dispatch({"op": "notify", "title": "T", "state": "running", "agent": "claude", "project": "api"})
    fake_fz.emit_reply(op="tag", uid=DESK, kind="ISO14443-3A")
    await until_pushed(fake_fz, lambda m: m == {"op": "tagged", "ok": "1", "note": "Started Morning review"})
    assert d.launcher.calls == [("Morning review", "nfc")]
    listing = await d.dispatch({"op": "nfc_tags"})
    assert listing == {
        "tags": [{"name": "desk", "action": "launch:Morning review"}, {"name": "badge", "action": "badge"}],
        "badge_rules": ["git push"],
        "problems": [],
    }
    assert DESK not in json.dumps(listing) and DESK not in json.dumps(await d.dispatch({"op": "status"}))
    wait = asyncio.ensure_future(d.dispatch({"op": "nfc_wait", "timeout": 30}))
    await until(lambda: d.tags.waiters.pending() == 1)
    fake_fz.emit_reply(op="tag", uid=BADGE)
    assert (await asyncio.wait_for(wait, 1))["tag"] == "badge"
    learn = asyncio.ensure_future(
        d.dispatch({"op": "nfc_learn", "name": "door", "action": "launch:Run tests", "timeout": 30})
    )
    await until(lambda: d.tags.waiters.pending(learn=True) == 1)
    fake_fz.emit_reply(op="tag", uid=OTHER, kind="ISO15693")
    r = await asyncio.wait_for(learn, 1)
    assert r["uid"] == OTHER and r["kind"] == "ISO15693"
    assert json.loads((tmp_path / tags.FILE_NAME).read_text())["tags"]["door"] == {
        "uid": OTHER,
        "action": "launch:Run tests",
    }
    await asyncio.gather(*d._tasks)


async def test_a_learn_whose_client_hangs_up_takes_no_tap(d, tmp_path, sock_path, fake_fz):  # noqa: F811
    write(tmp_path, tags=TABLE)
    async with serve(d, sock_path):
        async with connect(sock_path) as (reader, writer):
            writer.write(b'{"op": "nfc_learn", "name": "door", "action": "badge", "timeout": 30}\n')
            await writer.drain()
            await until(lambda: d.tags.waiters.pending() == 1)
        await until(lambda: d.tags.waiters.pending() == 0)  # Ctrl-C on `flipper-bridge nfc learn`
        await d.tags.on_tag(DESK, "")
        assert d.launcher.calls == [("Morning review", "nfc")]  # the tap ran its action
        async with connect(sock_path) as (reader, writer):
            writer.write(b'{"op": "nfc_learn", "name": "door", "action": "explode"}\n')
            await writer.drain()
            resp = json.loads(await reader.readline())
            assert resp == {"ok": False, "error": "InputError: action must be badge or launch:<template>"}
    assert "door" not in json.loads((tmp_path / tags.FILE_NAME).read_text())["tags"]


# ---- MCP -------------------------------------------------------------------------------------------


async def test_mcp_nfc_tools(rig):
    write(rig.home, tags=TABLE, badge_rules=["git push"])
    await rig.dev.notify("T", "", "running", "claude", "api")
    server = mcp_server.build_server(object(), nfc=tags.LocalNfc(rig.tags))  # type: ignore[arg-type]
    tools = {t.name: t for t in await server.list_tools()}
    assert {"flipper_nfc_wait_tap", "flipper_tags"} <= set(tools)
    assert all(tools[n].description.strip() for n in ("flipper_nfc_wait_tap", "flipper_tags"))
    r = await server.call_tool("flipper_tags", {})
    listing = json.loads(r.content[0].text)
    assert listing["tags"][0] == {"name": "desk", "action": "launch:Morning review"}
    assert DESK not in r.content[0].text and BADGE not in r.content[0].text
    call = asyncio.ensure_future(server.call_tool("flipper_nfc_wait_tap", {"timeout_s": 20}))
    await until(lambda: rig.tags.waiters.pending() == 1)
    await rig.tap(OTHER)
    r = await asyncio.wait_for(call, 1)
    assert json.loads(r.content[0].text)["tag"] == "unknown" and OTHER not in r.content[0].text


async def test_mcp_without_nfc_has_no_nfc_tools():
    server = mcp_server.build_server(object())  # type: ignore[arg-type]
    names = {t.name for t in await server.list_tools()}
    assert "flipper_tags" not in names and "flipper_nfc_wait_tap" not in names


async def test_stdio_proxy_forwards_to_the_daemon(monkeypatch):
    calls: list[tuple] = []

    async def request(op, wait=150.0, **params):
        calls.append((op, wait, params))
        return {"ok": True}

    monkeypatch.setattr(client, "request", request)
    proxy = tags.DaemonNfc()
    await proxy.nfc_wait_tap(20)
    await proxy.nfc_wait_tap(9999)
    await proxy.nfc_tags()
    assert calls == [
        ("nfc_wait", 30.0, {"timeout": 20.0}),
        ("nfc_wait", 130.0, {"timeout": 120.0}),
        ("nfc_tags", 30, {}),
    ]


# ---- flipper-bridge nfc ----------------------------------------------------------------------


@pytest.fixture
def fz(monkeypatch, tmp_path, capsys):
    """Run `flipper-bridge nfc ...` against a temporary config folder; daemon calls are recorded."""
    monkeypatch.setattr(daemon, "HOME", tmp_path)
    state = {
        "running": True,
        "calls": [],
        "result": {"ok": True, "name": "desk", "uid": DESK, "note": "Learned"},
    }
    monkeypatch.setattr(client, "daemon_running", lambda: state["running"])

    def call(op, wait=150.0, **params):
        state["calls"].append((op, wait, params))
        return state["result"]

    monkeypatch.setattr(client, "call", call)

    def run(*argv: str) -> tuple[int, str, str]:
        monkeypatch.setattr(sys, "argv", ["flipper-bridge", "nfc", *argv])
        code = 0
        try:
            cli.main()
        except SystemExit as e:
            code = int(e.code or 0)
        out = capsys.readouterr()
        return code, out.out, out.err

    run.state = state  # type: ignore[attr-defined]
    return run


def test_cli_learn_a_launch_tag_and_a_badge(fz, tmp_path):
    (tmp_path / launch.FILE_NAME).write_text(
        json.dumps({"templates": [{"name": "Morning review", "cwd": str(tmp_path), "prompt": "Review"}]})
    )
    code, out, _ = fz("learn", "desk", "--launch", "Morning review")
    assert code == 0 and "tap the tag" in out and DESK in out  # learn shows the UID
    code, out, _ = fz("learn", "badge", "--badge", "--timeout", "10")
    assert code == 0
    assert fz.state["calls"] == [
        ("nfc_learn", 40.0, {"name": "desk", "action": "launch:Morning review", "timeout": 30.0}),
        ("nfc_learn", 20.0, {"name": "badge", "action": "badge", "timeout": 10.0}),
    ]
    fz.state["result"] = {"ok": False, "name": "x", "note": "No tap in 30 s"}
    code, out, _ = fz("learn", "x", "--badge")
    assert code == 1 and "No tap in 30 s" in out


def test_cli_learn_refuses_before_it_waits(fz, tmp_path):
    code, _, err = fz("learn", "desk", "--launch", "Nope")
    assert code == 1 and "no template named 'Nope' (templates: none defined)" in err
    code, _, err = fz("learn", "x" * 30, "--badge")
    assert code == 1 and "longer than 24" in err
    assert fz("learn", "desk")[0] == 2 and fz("learn", "desk", "--badge", "--launch", "X")[0] == 2
    fz.state["running"] = False
    code, _, err = fz("learn", "badge", "--badge")
    assert code == 1 and "daemon is not running" in err
    assert fz.state["calls"] == []


def test_cli_list_shows_names_and_actions_and_no_uid(fz, tmp_path):
    assert "no tags" in fz("list")[1]
    write(tmp_path, tags={**TABLE, "bad": {"uid": "zz", "action": "badge"}}, badge_rules=["git push"])
    code, out, _ = fz("list")
    assert code == 0 and "desk" in out and "launch:Morning review" in out and "badge rule: git push" in out
    assert "problem: tag 'bad' skipped" in out and DESK not in out and BADGE not in out
    code, out, _ = fz("remove", "desk")
    assert code == 0 and "desk" not in json.loads((tmp_path / tags.FILE_NAME).read_text())["tags"]
    code, _, err = fz("remove", "desk")
    assert code == 1 and "no tag named 'desk'" in err


def test_cli_rules(fz, tmp_path):
    assert "no badge rules" in fz("rules", "list")[1]
    assert json.loads(fz("rules", "add", "git push --force")[1]) == {"added": "git push --force"}
    assert fz("rules", "add", "re:rm\\s+-rf")[0] == 0
    code, _, err = fz("rules", "add", "re:(")
    assert code == 1 and "bad regex" in err
    code, out, _ = fz("rules", "list")
    assert out.splitlines()[:2] == ["git push --force", "re:rm\\s+-rf"] and "no tag is a badge" in out
    assert fz("rules", "remove", "git push --force")[0] == 0
    code, _, err = fz("rules", "remove", "git push --force")
    assert code == 1 and "no rule" in err
    assert json.loads((tmp_path / tags.FILE_NAME).read_text()) == {"badge_rules": ["re:rm\\s+-rf"]}
    assert fz.state["calls"] == []
