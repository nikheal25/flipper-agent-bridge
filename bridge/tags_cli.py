"""`flipper-bridge nfc ...`: edit tags.json, and learn a tag through the daemon.

`list`, `remove` and `rules` only read or write tags.json; the daemon reads it again when it
changed. `learn` goes through the daemon, which holds the link and sees the tap; it does not start
a daemon that is not running. `learn` is the one command that prints a tag's UID.
"""

from __future__ import annotations

import json
from pathlib import Path

from bridge import inputs, launch, tags

NOT_RUNNING = "the daemon is not running; start it with `flipper-bridge daemon start`, then try again"


def tags_file() -> Path:
    from bridge.daemon import HOME

    return HOME / tags.FILE_NAME


def _daemon(op: str, wait: float = 60, **params: object) -> dict:
    from bridge import client

    if not client.daemon_running():
        raise inputs.InputError(NOT_RUNNING)
    r = client.call(op, wait=wait, **params)
    if not isinstance(r, dict):
        raise inputs.InputError("the daemon sent an answer this command does not understand")
    return r


def cmd_list(args) -> None:
    loaded = tags.load(tags_file())
    if not loaded.tags:
        print(
            f"no tags in {tags_file()}; add one with `flipper-bridge nfc learn NAME --launch TEMPLATE` or `--badge`"
        )
    for t in loaded.tags.values():
        print(f"{t.name:<{inputs.NAME_MAX}}  {t.action}")
    for r in loaded.rules:
        print(f"badge rule: {r.text}")
    for p in loaded.problems:
        print(f"problem: {p}")


def cmd_learn(args) -> None:
    from bridge.daemon import HOME

    name = inputs.clean_name(args.name, "tag name")
    if args.badge:
        action = tags.BADGE
    else:
        action = tags.parse_tag_action(f"launch:{args.launch}")
        template = action[len("launch:") :]
        loaded = launch.load(HOME / launch.FILE_NAME)
        if loaded.find(template) is None:
            known = ", ".join(t.name for t in loaded.templates) or "none defined"
            raise inputs.InputError(f"no template named {template!r} (templates: {known})")
    wait = inputs.clean_wait(args.timeout)
    print(f"tap the tag on the back of the Flipper (waiting {wait:g} s)...", flush=True)
    r = _daemon("nfc_learn", wait=wait + 10, name=name, action=action, timeout=wait)
    print(json.dumps(r))
    if not r.get("ok"):
        raise SystemExit(1)


def cmd_remove(args) -> None:
    tags.remove_tag(tags_file(), args.name)
    print(json.dumps({"removed": args.name}))


def cmd_rules(args) -> None:
    if args.rule_action == "add":
        print(json.dumps({"added": tags.add_rule(tags_file(), args.pattern)}))
    elif args.rule_action == "remove":
        tags.remove_rule(tags_file(), args.pattern)
        print(json.dumps({"removed": args.pattern.strip()}))
    else:
        loaded = tags.load(tags_file())
        if not loaded.rules:
            print("no badge rules: every permission question is answered with a button")
        for r in loaded.rules:
            print(r.text)
        for p in loaded.problems:
            print(f"problem: {p}")


def cmd_nfc(args) -> None:
    args.nfc_fn(args)


def add_commands(sub) -> None:
    """Register `flipper-bridge nfc` on the main parser's subcommands."""
    sp = sub.add_parser(
        "nfc", help="NFC: a tag that starts a template, a badge that approves a risky command"
    )
    sp.set_defaults(fn=cmd_nfc, sync=True)
    act = sp.add_subparsers(dest="action_name", required=True)
    act.add_parser("list", help="the tags in tags.json (names and actions) and the badge rules").set_defaults(
        nfc_fn=cmd_list
    )
    a = act.add_parser("learn", help="store the next tag tapped on the Flipper")
    a.add_argument("name", help=f"up to {inputs.NAME_MAX} printable ASCII characters")
    what = a.add_mutually_exclusive_group(required=True)
    what.add_argument("--launch", metavar="TEMPLATE", help="the tag starts this launch template")
    what.add_argument("--badge", action="store_true", help="the tag approves badge questions")
    a.add_argument("--timeout", type=float, default=inputs.WAIT_DEFAULT_S, help="seconds to wait (1 to 120)")
    a.set_defaults(nfc_fn=cmd_learn)
    a = act.add_parser("remove", help="forget a tag")
    a.add_argument("name")
    a.set_defaults(nfc_fn=cmd_remove)
    rules = act.add_parser("rules", help="which permission questions need the badge")
    rules.set_defaults(nfc_fn=cmd_rules)
    ract = rules.add_subparsers(dest="rule_action", required=True)
    ract.add_parser("list", help="the badge rules")
    for word, text in (
        ("add", "add a rule: text (case-insensitive substring) or re:REGEX"),
        ("remove", "remove a rule, given exactly as `rules list` prints it"),
    ):
        a = ract.add_parser(word, help=text)
        a.add_argument("pattern")
