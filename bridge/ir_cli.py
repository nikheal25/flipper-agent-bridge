"""`flipper-bridge ir ...`: edit ir.json, and reach the Flipper's infrared through the daemon.

`list`, `off` and `remove` only read or write ir.json; the daemon reads it again when it changed.
`on` asks the daemon to check the signal on the Flipper first. `send`, `learn`, `remotes` and
`reload` go through the daemon, which holds the link; they do not start a daemon that is not
running.
"""

from __future__ import annotations

import json
from pathlib import Path

from bridge import inputs, ir

NOT_RUNNING = "the daemon is not running; start it with `flipper-bridge daemon start`, then try again"


def ir_file() -> Path:
    from bridge.daemon import HOME

    return HOME / ir.FILE_NAME


def _daemon(op: str, wait: float = 60, **params: object) -> dict:
    from bridge import client

    if not client.daemon_running():
        raise ir.IrError(NOT_RUNNING)
    r = client.call(op, wait=wait, **params)
    if not isinstance(r, dict):
        raise ir.IrError("the daemon sent an answer this command does not understand")
    return r


def _result(r: dict) -> None:
    """Print a daemon answer; exit 1 when it says the thing did not happen."""
    print(json.dumps(r))
    if not r.get("ok"):
        raise SystemExit(1)


def cmd_list(args) -> None:
    loaded = ir.load(ir_file())
    if not loaded.on and not loaded.keys and not loaded.allow:
        print(f"nothing mapped in {ir_file()}: no signal is sent and no remote key does anything")
    for event in ir.EVENTS:
        if event in loaded.on:
            print(f"on  {event:<10} {loaded.on[event]}")
    for name in loaded.allow:
        print(f"allow          {name}")
    for key in loaded.keys.values():
        s = key.signal.public()
        print(f"key {key.name:<{inputs.NAME_MAX}} {key.action:<20} {s['proto']} {s['addr']} {s['cmd']}")
    for p in loaded.problems:
        print(f"problem: {p}")


def cmd_on(args) -> None:
    from bridge import client

    if args.event not in ir.EVENTS:
        raise ir.IrError(f"unknown event {args.event!r} (known: {', '.join(ir.EVENTS)})")
    name = ir.signal_name(args.signal)
    checked = False
    if client.daemon_running():
        r = _daemon("ir_check", signal=name)
        if not r.get("ok"):
            raise ir.IrError(f"{r.get('note')}; nothing was mapped")
        checked = True
    ir.set_event(ir_file(), args.event, name)
    out: dict = {"event": args.event, "signal": name, "checked": checked}
    if not checked:
        out["note"] = "not checked on the Flipper: the daemon is not running"
    print(json.dumps(out))


def cmd_off(args) -> None:
    ir.set_event(ir_file(), args.event, None)
    print(json.dumps({"event": args.event, "signal": None}))


def cmd_send(args) -> None:
    _result(_daemon("ir_send", signal=args.signal, n=args.repeat, source="cli"))


def cmd_learn(args) -> None:
    name = inputs.clean_name(args.name, "key name")
    action = args.action
    if action is None:  # `flipper-bridge ir learn approve`: the name says what the key does
        try:
            action = inputs.parse_action(name, launch=False)
        except inputs.InputError:
            raise ir.IrError(
                "give --action approve | deny | option:N | launch:TEMPLATE (only a key named approve, "
                "deny or option:N needs none)"
            ) from None
    action = inputs.parse_action(action)
    wait = inputs.clean_wait(args.timeout)
    print(f"press the key on the remote, pointed at the Flipper (waiting {wait:g} s)...", flush=True)
    _result(_daemon("ir_learn", wait=wait + 10, name=name, action=action, timeout=wait))


def cmd_remove(args) -> None:
    ir.remove_key(ir_file(), args.name)
    print(json.dumps({"removed": args.name}))


def cmd_remotes(args) -> None:
    r = _daemon("ir_remotes", wait=120)
    remotes = r.get("remotes") or {}
    if not remotes:
        print(f"no remotes in {ir.REMOTE_DIR} on the Flipper; save one with its Infrared app")
    for name, remote in remotes.items():
        for b in remote.get("buttons", []):
            print(f"{name}:{b['name']:<{ir.BUTTON_NAME_MAX}} {b['proto']} {b['addr']} {b['cmd']}")
        for b in remote.get("unsupported", []):
            print(f"{name}:{b['name']:<{ir.BUTTON_NAME_MAX}} cannot be sent: {b['why']}")
    for p in r.get("problems") or []:
        print(f"problem: {p}")
    if r.get("more"):
        print(f"only the first {ir.REMOTES_MAX} remotes are listed")


def cmd_reload(args) -> None:
    print(json.dumps(_daemon("ir_reload")))


def cmd_ir(args) -> None:
    args.ir_fn(args)


def add_commands(sub) -> None:
    """Register `flipper-bridge ir` on the main parser's subcommands."""
    sp = sub.add_parser("ir", help="infrared: a lamp that shows agent state, a remote that answers questions")
    sp.set_defaults(fn=cmd_ir, sync=True)
    act = sp.add_subparsers(dest="action_name", required=True)
    act.add_parser("list", help="what ir.json maps: events, signals, remote keys").set_defaults(
        ir_fn=cmd_list
    )
    a = act.add_parser(
        "on", help="send a signal when an event happens, e.g. `flipper-bridge ir on done Lamp:Green`"
    )
    a.add_argument("event", help=" | ".join(ir.EVENTS))
    a.add_argument("signal", help="Remote:Button, a button of /ext/infrared/Remote.ir on the Flipper")
    a.set_defaults(ir_fn=cmd_on)
    a = act.add_parser("off", help="stop sending a signal for an event")
    a.add_argument("event")
    a.set_defaults(ir_fn=cmd_off)
    a = act.add_parser("send", help="send a mapped signal now (a test): an event name or Remote:Button")
    a.add_argument("signal")
    a.add_argument("--repeat", type=int, default=1, help=f"times the signal is sent, 1 to {ir.REPEAT_MAX}")
    a.set_defaults(ir_fn=cmd_send)
    a = act.add_parser("learn", help="store the next remote key the Flipper sees, with what it does")
    a.add_argument("name", help=f"up to {inputs.NAME_MAX} printable ASCII characters")
    a.add_argument("--action", default=None, help="approve | deny | option:N | launch:TEMPLATE")
    a.add_argument("--timeout", type=float, default=inputs.WAIT_DEFAULT_S, help="seconds to wait (1 to 120)")
    a.set_defaults(ir_fn=cmd_learn)
    a = act.add_parser("remove", help="forget a learned key")
    a.add_argument("name")
    a.set_defaults(ir_fn=cmd_remove)
    act.add_parser("remotes", help="the remotes saved on the Flipper and their buttons").set_defaults(
        ir_fn=cmd_remotes
    )
    act.add_parser("reload", help="read the remotes from the Flipper again when next needed").set_defaults(
        ir_fn=cmd_reload
    )
