"""`flipper-bridge launch ...`: edit launch.json, and start templates through the daemon.

The editing commands (add, remove, enable, disable, on, off) write launch.json themselves; the
daemon reads it again when it changed. `run` and `runs` go through the daemon socket, because the
daemon owns the started processes; they do not start a daemon that is not running.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime
from pathlib import Path

from bridge import launch

NOT_RUNNING = "the daemon is not running; start it with `flipper-bridge daemon start`, then try again"


def launch_file() -> Path:
    from bridge.daemon import HOME

    return HOME / launch.FILE_NAME


def _daemon(op: str, **params: object) -> object:
    from bridge import client

    if not client.daemon_running():
        raise launch.LaunchError(NOT_RUNNING)
    return client.call(op, wait=30, **params)


def _find(loaded: launch.Loaded, name: str) -> launch.Template:
    t = loaded.find(name)
    if t is None:
        known = ", ".join(x.name for x in loaded.templates) or "none defined"
        raise launch.LaunchError(f"no template named {name!r} (templates: {known})")
    return t


def cmd_list(args) -> None:
    loaded = launch.load(launch_file())
    now = datetime.now()
    if not loaded.enabled:
        print("launching is off (`flipper-bridge launch on` turns it on)")
    if not loaded.templates:
        print(
            f"no templates in {launch_file()}; add one with `flipper-bridge launch add NAME --cwd DIR --prompt TEXT`"
        )
    for i, t in enumerate(loaded.templates):
        nxt = t.schedule.next_after(now) if t.schedule and t.enabled and loaded.enabled else None
        when = (
            f"{t.schedule.text}  next {nxt:%Y-%m-%d %H:%M}"
            if nxt
            else (t.schedule.text if t.schedule else "-")
        )
        flags = ("" if t.enabled else "  disabled") + (
            "" if i < launch.DEVICE_MAX else "  (not on the device)"
        )
        print(f"{t.name:<{launch.NAME_MAX}}  {t.agent:<12} {t.mode:<8}  {when}{flags}")
        print(f"{'':<{launch.NAME_MAX}}  {t.cwd}")
        if t.description:
            print(f"{'':<{launch.NAME_MAX}}  {t.description}")
    for p in loaded.problems:
        print(f"problem: {p}")


def cmd_show(args) -> None:
    print(json.dumps(_find(launch.load(launch_file()), args.name).public(), indent=2))


def cmd_add(args) -> None:
    cwd = os.path.abspath(os.path.expanduser(args.cwd))
    if not os.path.isdir(cwd):
        raise launch.LaunchError(f"folder {args.cwd!r} does not exist")
    raw: dict = {
        "name": args.name,
        "cwd": args.cwd if args.cwd.startswith("~") else cwd,
        "prompt": args.prompt,
    }
    raw.update(agent=args.agent, mode=args.mode)
    if args.description:
        raw["description"] = args.description
    if args.schedule:
        raw["schedule"] = args.schedule
    if args.arg:
        raw["args"] = list(args.arg)
    if args.max_running is not None:
        raw["max_running"] = args.max_running
    t = launch.add_template(launch_file(), raw, replace=args.replace)
    print(json.dumps({"added": t.name, **t.public()}))


def cmd_remove(args) -> None:
    launch.remove_template(launch_file(), args.name)
    print(json.dumps({"removed": args.name}))


def cmd_enable(args) -> None:
    enabled = args.action == "enable"
    launch.set_enabled(launch_file(), args.name, enabled)
    print(json.dumps({"name": args.name, "enabled": enabled}))


def cmd_switch(args) -> None:
    enabled = args.action == "on"
    launch.set_all_enabled(launch_file(), enabled)
    print(json.dumps({"launching": "on" if enabled else "off"}))


def cmd_run(args) -> None:
    _find(launch.load(launch_file()), args.name)  # an unknown name fails here, with the known ones
    r = _daemon("launch_run", name=args.name, source="cli")
    print(json.dumps(r))
    if not (isinstance(r, dict) and r.get("ok")):
        raise SystemExit(1)


def cmd_runs(args) -> None:
    runs = _daemon("launch_runs")
    if not isinstance(runs, list) or not runs:
        print("no runs since the daemon started")
        return
    for r in runs:
        started = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(r["started"]))
        state = "running" if r["alive"] else f"exit {r['exit_code']}"
        print(
            f"{started}  {r['template']:<{launch.NAME_MAX}}  pid {r['pid']:<7} {state:<9} {r['source']:<8} {r['log']}"
        )


def cmd_launch(args) -> None:
    args.launch_fn(args)


def add_commands(sub) -> None:
    """Register `flipper-bridge launch` on the main parser's subcommands."""
    sp = sub.add_parser(
        "launch", help="launch templates: start an agent session in a folder, by hand or on a schedule"
    )
    sp.set_defaults(fn=cmd_launch, sync=True)
    act = sp.add_subparsers(dest="action", required=True)
    act.add_parser("list", help="the templates in launch.json and when each runs next").set_defaults(
        launch_fn=cmd_list
    )
    a = act.add_parser("show", help="one template as JSON")
    a.add_argument("name")
    a.set_defaults(launch_fn=cmd_show)
    a = act.add_parser("add", help="add a template to launch.json")
    a.add_argument("name", help=f"up to {launch.NAME_MAX} printable ASCII characters")
    a.add_argument("--cwd", required=True, help="the folder the session starts in")
    a.add_argument(
        "--prompt", required=True, help="what the agent is asked; {date} {time} {project} {cwd} are filled in"
    )
    a.add_argument(
        "--description",
        default="",
        help=f"what it does, shown on the Flipper: up to {launch.DESC_MAX} printable ASCII characters",
    )
    a.add_argument("--agent", default="claude", help=" | ".join(launch.AGENT_COMMANDS))
    a.add_argument("--mode", choices=launch.MODES, default="headless")
    a.add_argument(
        "--schedule", default="", help='cron "minute hour day month weekday", or @hourly @daily @weekdays'
    )
    a.add_argument(
        "--arg", action="append", default=[], help="an extra argument for the agent command; repeatable"
    )
    a.add_argument(
        "--max-running", type=int, default=None, help="runs of this template alive at once (default 1)"
    )
    a.add_argument("--replace", action="store_true", help="overwrite the template with this name")
    a.set_defaults(launch_fn=cmd_add)
    a = act.add_parser("remove", help="delete a template from launch.json")
    a.add_argument("name")
    a.set_defaults(launch_fn=cmd_remove)
    a = act.add_parser("run", help="start a template now (through the daemon)")
    a.add_argument("name")
    a.set_defaults(launch_fn=cmd_run)
    act.add_parser("runs", help="the runs the daemon started: time, pid, state, log file").set_defaults(
        launch_fn=cmd_runs
    )
    for word, text in (
        ("enable", "let a template start again"),
        ("disable", "keep a template from starting"),
    ):
        a = act.add_parser(word, help=text)
        a.add_argument("name")
        a.set_defaults(launch_fn=cmd_enable)
    for word, text in (
        ("on", "turn launching on"),
        ("off", "turn every start off: schedule, device, MCP, run"),
    ):
        act.add_parser(word, help=text).set_defaults(launch_fn=cmd_switch)
