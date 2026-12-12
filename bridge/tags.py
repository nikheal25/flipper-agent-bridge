"""NFC: a tag that starts a launch template, and a badge that approves a risky command.

The owner maps things on the computer, in tags.json in the bridge's config folder:

    {"tags": {"desk": {"uid": "04A1B2C3D4E5F6", "action": "launch:Morning review"},
              "badge": {"uid": "0A1B2C3D", "action": "badge"}},
     "badge_rules": ["git push --force", "re:rm\\s+-rf"]}

The app reads a tag's UID and sends it (`op=tag`); it knows nothing else. The daemon looks the UID
up here and answers `op=tagged` with a short note for the screen. A permission question that
matches a badge rule goes to the Flipper as a badge question: no button approves it, only the tap
of a tag registered as `badge`.

A UID is never written to the log: a tag is named there by its name, or by a short hash while it
has none. Validation is tolerant like launch.json: a bad entry is skipped with a line in
`problems`, and nothing here stops the daemon or raises out of a callback.
"""

from __future__ import annotations

import hashlib
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from bridge import inputs
from bridge.inputs import InputError

log = logging.getLogger("bridge.tags")

FILE_NAME = "tags.json"
DAEMON_OPS = ("nfc_tags", "nfc_wait", "nfc_learn")
WAIT_OPS = ("nfc_wait", "nfc_learn")  # ops that wait for the owner: dropped when their client hangs up
BADGE = "badge"
UID_MIN, UID_MAX = 8, 20  # hex characters: 4 to 10 bytes
TAGS_MAX = 64
RULES_MAX = 32
RULE_MAX = 200  # characters of one rule
KIND_MAX = 16
PERMISSION_OPTIONS = ["Allow", "Deny"]  # what the hooks ask a permission question with
_HEX = re.compile(r"[0-9A-F]+")


def clean_uid(value: object) -> str:
    """A tag's UID as upper-case hex, UID_MIN to UID_MAX characters; spaces and colons between
    the bytes are dropped. Raises InputError (the message does not repeat the UID)."""
    text = re.sub(r"[\s:]", "", value).upper() if isinstance(value, str) else ""
    if not UID_MIN <= len(text) <= UID_MAX or len(text) % 2 or not _HEX.fullmatch(text):
        raise InputError(f"uid must be {UID_MIN} to {UID_MAX} hex characters (whole bytes)")
    return text


def uid_hash(uid: str) -> str:
    """A tag without a name, for the log: eight characters that say "the same tag again" and
    nothing about the UID."""
    return "tag#" + hashlib.sha256(uid.upper().encode()).hexdigest()[:8]


def parse_tag_action(value: object) -> str:
    """`badge` or `launch:<template>`. Raises InputError."""
    text = value.strip() if isinstance(value, str) else ""
    if text == BADGE:
        return text
    if text.startswith("launch:"):
        return "launch:" + inputs.template_name(text[len("launch:") :])
    raise InputError("action must be badge or launch:<template>")


@dataclass(frozen=True)
class Tag:
    name: str
    uid: str
    action: str


@dataclass(frozen=True)
class Rule:
    """One badge rule: plain text is a case-insensitive substring, `re:` in front a regex
    (case-insensitive too)."""

    text: str
    regex: re.Pattern[str] | None = None

    def matches(self, question: str) -> bool:
        if self.regex is not None:
            return self.regex.search(question) is not None
        return self.text.lower() in question.lower()


def parse_rule(value: object) -> Rule:
    """One entry of `badge_rules`, checked. Raises InputError."""
    if not isinstance(value, str) or not value.strip():
        raise InputError("a rule must be text")
    text = value.strip()
    if len(text) > RULE_MAX:
        raise InputError(f"a rule is at most {RULE_MAX} characters")
    if not text.startswith("re:"):
        return Rule(text)
    pattern = text[len("re:") :]
    if not pattern:
        raise InputError("re: needs a pattern")
    try:
        return Rule(text, re.compile(pattern, re.IGNORECASE))
    except (re.error, RecursionError, OverflowError) as e:
        raise InputError(f"bad regex ({e})") from None


def question_text(title: object, body: object) -> str:
    """What the badge rules are matched against: the question's title, a space, and its body, as
    the hooks send them. Claude Code's PermissionRequest hook: `Allow Bash? git push --force` (the
    tool's name in the title, then the command, the file path, the tool's own description or its
    input as JSON). The Cursor and pi adapters put no permission question on the Flipper; an
    agent's own flipper_ask matches only when its options are exactly Allow and Deny."""
    return f"{title or ''} {body or ''}".strip()


@dataclass
class Loaded:
    tags: dict[str, Tag] = field(default_factory=dict)
    rules: list[Rule] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)

    def by_uid(self, uid: str) -> Tag | None:
        return next((t for t in self.tags.values() if t.uid == uid), None)

    @property
    def badges(self) -> int:
        return sum(1 for t in self.tags.values() if t.action == BADGE)

    def rule_for(self, question: str) -> Rule | None:
        return next((r for r in self.rules if r.matches(question)), None)


def parse_tag(name: object, raw: object) -> Tag:
    name = inputs.clean_name(name, "tag name")
    if not isinstance(raw, dict):
        raise InputError("a tag must be an object with uid and action")
    return Tag(name, clean_uid(raw.get("uid")), parse_tag_action(raw.get("action")))


def parse_file(data: object) -> Loaded:
    """tags.json's content, checked: bad entries are skipped, each with a line in `problems` and
    in the log. Never raises."""
    out = Loaded()
    if not isinstance(data, dict):
        out.problems.append("tags.json must hold an object")
        return _logged(out)
    tags = data.get("tags", {})
    if not isinstance(tags, dict):
        out.problems.append("tags must be an object (name -> uid, action)")
        tags = {}
    for name, raw in tags.items():
        try:
            if len(out.tags) >= TAGS_MAX:
                raise InputError(f"more than {TAGS_MAX} tags")
            tag = parse_tag(name, raw)
            same = out.by_uid(tag.uid)
            if same is not None:
                raise InputError(f"the same tag as {same.name!r}")
            out.tags[tag.name] = tag
        except InputError as e:
            out.problems.append(f"tag {str(name)[:24]!r} skipped: {e}")
    rules = data.get("badge_rules", [])
    if not isinstance(rules, list):
        out.problems.append("badge_rules must be a list of patterns")
        rules = []
    for i, raw in enumerate(rules[:RULES_MAX]):
        try:
            out.rules.append(parse_rule(raw))
        except InputError as e:
            out.problems.append(f"badge rule #{i + 1} skipped: {e}")
    if len(rules) > RULES_MAX:
        out.problems.append(f"badge rules after the first {RULES_MAX} ignored")
    if out.rules and not out.badges:
        out.problems.append(
            "badge_rules are set but no tag is a badge: a matching question can only be answered on the computer"
        )
    return _logged(out)


def _logged(out: Loaded) -> Loaded:
    for p in out.problems:
        log.warning("tags.json: %s", p)
    return out


def load(path: Path) -> Loaded:
    """The checked content of tags.json; empty when the file is missing. Never raises."""
    try:
        return parse_file(inputs.read_raw(path)) if path.exists() else Loaded()
    except Exception as e:
        log.warning("tags.json not loaded: %s", e)
        out = Loaded()
        out.problems.append(str(e))
        return out


def set_tag(path: Path, tag: Tag) -> bool:
    """Store a tag under its name. True when it replaced a tag of that name. Raises InputError
    (the same UID under another name included); the file is not touched then."""
    data = inputs.read_raw(path)
    tags = inputs.raw_section(data, "tags", dict, FILE_NAME)
    for name, raw in tags.items():
        if name == tag.name:
            continue
        try:
            other = parse_tag(name, raw)
        except InputError:
            continue
        if other.uid == tag.uid:
            raise InputError(f"this tag is already {name!r}; remove that first")
    replaced = tag.name in tags
    tags[tag.name] = {"uid": tag.uid, "action": tag.action}
    inputs.write_raw(path, data)
    return replaced


def remove_tag(path: Path, name: str) -> None:
    data = inputs.read_raw(path)
    tags = inputs.raw_section(data, "tags", dict, FILE_NAME)
    if name not in tags:
        raise InputError(f"no tag named {name!r}")
    del tags[name]
    inputs.write_raw(path, data)


def add_rule(path: Path, text: str) -> str:
    rule = parse_rule(text)
    data = inputs.read_raw(path)
    rules = inputs.raw_section(data, "badge_rules", list, FILE_NAME)
    if rule.text in rules:
        raise InputError(f"rule {rule.text!r} is already there")
    if len(rules) >= RULES_MAX:
        raise InputError(f"at most {RULES_MAX} rules")
    rules.append(rule.text)
    inputs.write_raw(path, data)
    return rule.text


def remove_rule(path: Path, text: str) -> None:
    data = inputs.read_raw(path)
    rules = inputs.raw_section(data, "badge_rules", list, FILE_NAME)
    if text.strip() not in rules:
        raise InputError(f"no rule {text.strip()!r}")
    rules.remove(text.strip())
    inputs.write_raw(path, data)


# ---- the daemon's side ----------------------------------------------------------------------------


class Tags:
    """Owns tags.json (read again when it changes) and the calls that wait for a tap. Every
    method is safe to call at any time; on_tag never raises."""

    def __init__(self, home: Path, dev: Callable[[], Any], launcher: Callable[[], Any]) -> None:
        self.path = Path(home) / FILE_NAME
        self._file = inputs.JsonFile(self.path)
        self._dev, self._launcher = dev, launcher
        self.loaded = Loaded()
        self.waiters = inputs.Waiters()

    def reload(self) -> Loaded:
        if self._file.changed():
            self.loaded = load(self.path) if self._file.exists else Loaded()
            log.info(
                "tags.json: %d tag(s), %d badge(s), %d badge rule(s)%s",
                len(self.loaded.tags),
                self.loaded.badges,
                len(self.loaded.rules),
                f", {len(self.loaded.problems)} problem(s)" if self.loaded.problems else "",
            )
        return self.loaded

    def summary(self) -> dict[str, int]:
        """For the daemon's status: how much is mapped, never a UID."""
        loaded = self.reload()
        return {"tags": len(loaded.tags), "badges": loaded.badges, "badge_rules": len(loaded.rules)}

    def list(self) -> dict[str, Any]:
        """Names and actions, no UIDs (the daemon op and the MCP tool)."""
        loaded = self.reload()
        return {
            "tags": [{"name": t.name, "action": t.action} for t in loaded.tags.values()],
            "badge_rules": [r.text for r in loaded.rules],
            "problems": list(loaded.problems),
        }

    # -- badge to approve

    def badge_needed(self, title: object, body: object, options: object) -> bool:
        """True when this question must be approved with a badge: it is a permission question
        (its options are exactly Allow and Deny, what the hooks send) and a badge rule matches
        its text (question_text). Never raises; False without tags.json."""
        try:
            loaded = self.reload()
            if not loaded.rules or options != PERMISSION_OPTIONS:
                return False
            rule = loaded.rule_for(question_text(title, body))
            if rule is not None:
                log.info("badge rule %r matches %r: a badge is needed", rule.text, str(title)[:60])
            return rule is not None
        except Exception as e:
            log.warning("badge rules not checked: %r", e)
            return False

    # -- a tap

    async def on_tag(self, uid: str, kind: str = "") -> None:
        """`op=tag` from the app. In this order: a learn takes the tap; a badge question is
        answered by a badge and by nothing else; a wait for a tap takes it; else the tag's action
        runs. Every tap is answered with `op=tagged`. Never raises."""
        try:
            try:
                uid = clean_uid(uid)
            except InputError:
                log.info("malformed tag from the device ignored (%d characters)", len(str(uid)))
                await self._tagged(False, "Unreadable tag")
                return
            kind = inputs.note_text(kind)[:KIND_MAX]
            tag = self.reload().by_uid(uid)
            who = repr(tag.name) if tag else uid_hash(uid)
            if self.waiters.deliver({"uid": uid, "kind": kind}, learn=True):
                log.info("tap %s: taken by a learn", who)
                return  # the learn answers the device when the tag is stored
            dev = self._dev()
            if dev.badge_question_open():
                if tag is not None and tag.action == BADGE and dev.badge_answer():
                    log.info("tap %s: badge question approved", who)
                    await self._tagged(True, "Approved")
                else:
                    log.info("tap %s: not a badge, the question stays", who)
                    await self._tagged(False, "Wrong badge")
                return
            if self.waiters.deliver({"uid": uid, "kind": kind}, learn=False):
                log.info("tap %s: taken by a wait", who)
                await self._tagged(True, tag.name if tag else "Tag read")
                return
            if tag is None:
                log.info("tap %s: unknown tag", who)
                await self._tagged(False, "Unknown tag")
            elif tag.action == BADGE:
                log.info("tap %s: a badge, and no badge question is open", who)
                await self._tagged(False, "Nothing to approve")
            else:
                name = tag.action[len("launch:") :]
                r = self._launcher().run(name, "nfc")
                await self._tagged(bool(r["ok"]), f"Started {name}" if r["ok"] else str(r["note"]))
        except Exception as e:
            log.warning("tap from the device dropped: %r", e)

    async def _tagged(self, ok: bool, note: str) -> None:
        """`op=tagged`: what a tap did, for the device to show. Best effort."""
        try:
            await self._dev().push({"op": "tagged", "ok": "1" if ok else "0", "note": inputs.note_text(note)})
        except Exception as e:
            log.debug("tagged %r not shown: %r", note, e)

    async def wait_tap(self, timeout: object = None) -> dict[str, Any]:
        """Wait for the next tap. {"tag": <name of a known tag> | "unknown", "action", "kind",
        "timed_out": False}, or {"tag": None, "timed_out": True}. Never a UID."""
        if inputs.link_off(self._dev()):
            return {"tag": None, "timed_out": True, "paused": True, "note": inputs.LINK_OFF}
        tap = await self.waiters.wait(inputs.clean_wait(timeout))
        if tap is None:
            return {"tag": None, "timed_out": True}
        tag = self.reload().by_uid(tap["uid"])
        return {
            "tag": tag.name if tag else "unknown",
            "action": tag.action if tag else None,
            "kind": tap["kind"],
            "timed_out": False,
        }

    async def learn(self, name: object, action: object, timeout: object = None) -> dict[str, Any]:
        """Wait for the next tap and store that tag in tags.json as `name` with `action`. The
        answer carries the UID: it is for `flipper-bridge nfc learn`, the one place that shows it. Raises
        InputError for a bad name or action, a second learn, or a tag that cannot be stored;
        returns {"ok": False, "note": "No tap ..."} when none came in time."""
        tag_name = inputs.clean_name(name, "tag name")
        action_text = parse_tag_action(action)
        wait = inputs.clean_wait(timeout)
        if inputs.link_off(self._dev()):
            raise inputs.InputError(inputs.LINK_OFF)
        tap = await self.waiters.wait(wait, learn=True)
        if tap is None:
            return {"ok": False, "name": tag_name, "note": f"No tap in {wait:g} s"}
        try:
            replaced = set_tag(self.path, Tag(tag_name, tap["uid"], action_text))
        except InputError as e:
            await self._tagged(False, "Not stored")
            raise e
        log.info("tag %r learned as %s", tag_name, action_text)
        # the app closes an open badge question on `ok=1`: while one is open only an accepted
        # badge may get that, so the learn's own answer is `ok=0` then (the tag is stored all the same)
        await self._tagged(not self._dev().badge_question_open(), f"Learned {tag_name}")
        return {
            "ok": True,
            "name": tag_name,
            "action": action_text,
            "replaced": replaced,
            "uid": tap["uid"],
            "kind": tap["kind"],
            "note": "Learned",
        }

    async def dispatch(self, op: str, req: dict) -> object:
        """The daemon socket ops in DAEMON_OPS."""
        if op == "nfc_tags":
            return self.list()
        if op == "nfc_wait":
            return await self.wait_tap(req.get("timeout"))
        if op == "nfc_learn":
            return await self.learn(req.get("name"), req.get("action"), req.get("timeout"))
        raise ValueError(f"unknown op {op!r}")


# ---- what the MCP tools call --------------------------------------------------------------------


class NfcOps(Protocol):
    async def nfc_wait_tap(self, timeout_s: float) -> dict: ...
    async def nfc_tags(self) -> dict: ...


class LocalNfc:
    """NfcOps inside the daemon."""

    def __init__(self, tags: Tags) -> None:
        self.tags = tags

    async def nfc_wait_tap(self, timeout_s: float) -> dict:
        return await self.tags.wait_tap(timeout_s)

    async def nfc_tags(self) -> dict:
        return self.tags.list()


class DaemonNfc:
    """NfcOps for the stdio MCP server: forwards to the daemon socket."""

    async def nfc_wait_tap(self, timeout_s: float) -> dict:
        from bridge import client

        timeout = inputs.clean_wait(timeout_s)
        return await client.request("nfc_wait", wait=timeout + 10, timeout=timeout)

    async def nfc_tags(self) -> dict:
        from bridge import client

        return await client.request("nfc_tags", wait=30)
