"""Launch templates and their schedule: start a new agent session from a named template.

The owner defines templates on the computer, in launch.json in the bridge's config folder:

    {"enabled": true, "max_running": 4, "keep_runs": 20,
     "templates": [{"name": "Morning review", "description": "Risks in yesterday's commits",
                    "cwd": "~/code/my-app",
                    "prompt": "Review yesterday's commits and list risks",
                    "agent": "claude", "mode": "headless", "schedule": "0 9 * * 1-5"}]}

A template is started from the computer (`flipper-bridge launch run`), from the Flipper's Launch screen, by an
agent over MCP, or by its schedule. Whoever asks sends only the template's NAME: the prompt, the
folder and the command always come from launch.json. The started session's own hooks register it,
which is how it gets a row on the Flipper.

Validation is tolerant like bridge/config.py: a bad template is logged and skipped, a bad setting
takes its default, and nothing here ever stops the daemon.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Protocol

from bridge import cron

log = logging.getLogger("bridge.launch")

FILE_NAME = "launch.json"
REAP_INTERVAL_S = 2.0  # how often reap_loop looks at live runs
RUNS_DIR = "runs"
NAME_MAX = 24  # LAUNCH_NAME_LEN on the device
DEVICE_MAX = 8  # templates the device lists
NEXT_MAX = 10
NOTE_MAX = 40
DESC_MAX = 40  # LAUNCH_DESC_LEN on the device
# bytes of one op=launchlist at its limits; an op=file answer is as big (docs/protocol.md)
LIST_BYTES_MAX = 768
PROMPT_MAX = 8000
MODES = ("headless", "terminal")
DAEMON_OPS = ("launch_list", "launch_run", "launch_runs")
OSASCRIPT = "/usr/bin/osascript"

# argv per agent and mode; "{prompt}" is replaced by the template's prompt, the template's `args`
# go right after the program. No entry adds a flag that skips permission prompts: the owner adds
# what they want with `args`. A template-level `command` list replaces the entry.
AGENT_COMMANDS: dict[str, dict[str, list[str]]] = {
    "claude": {"headless": ["claude", "-p", "{prompt}"], "terminal": ["claude", "{prompt}"]},
    "codex": {"headless": ["codex", "exec", "{prompt}"], "terminal": ["codex", "{prompt}"]},
    "gemini": {"headless": ["gemini", "-p", "{prompt}"], "terminal": ["gemini", "-i", "{prompt}"]},
    "cursor-agent": {
        "headless": ["cursor-agent", "-p", "{prompt}"],
        "terminal": ["cursor-agent", "{prompt}"],
    },
}
# folders agent CLIs are usually installed in, relative to the home folder or absolute: a daemon
# started as a login service has a short PATH without them
EXTRA_PATH = (".local/bin", ".claude/local", "bin", ".bun/bin", ".npm-global/bin")
EXTRA_PATH_ABS = ("/opt/homebrew/bin", "/usr/local/bin")
# set by an agent session for its children; a launched session is not a child of that session
ENV_DROP = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SSE_PORT")


@dataclass(frozen=True)
class IntSetting:
    default: int
    lo: int
    hi: int


SETTINGS = {
    "max_running": IntSetting(4, 1, 16),  # runs alive at once, over all templates
    "keep_runs": IntSetting(20, 1, 200),  # run logs kept in runs/, and finished runs remembered
}
TEMPLATE_MAX_RUNNING = IntSetting(1, 1, 8)


class LaunchError(ValueError):
    """A template or a launch.json edit the owner must fix; the message is one plain line."""


@dataclass(frozen=True)
class Template:
    name: str
    cwd: str
    prompt: str
    agent: str = "claude"
    mode: str = "headless"
    schedule: cron.Schedule | None = None
    enabled: bool = True
    args: tuple[str, ...] = ()
    command: tuple[str, ...] = ()
    max_running: int = TEMPLATE_MAX_RUNNING.default
    description: str = ""  # one short line for the device's Launch screen

    def public(self) -> dict[str, Any]:
        """The template as launch.json holds it."""
        out: dict[str, Any] = {
            "name": self.name,
            "cwd": self.cwd,
            "prompt": self.prompt,
            "agent": self.agent,
            "mode": self.mode,
            "enabled": self.enabled,
        }
        if self.description:
            out["description"] = self.description
        if self.schedule:
            out["schedule"] = self.schedule.text
        if self.args:
            out["args"] = list(self.args)
        if self.command:
            out["command"] = list(self.command)
        if self.max_running != TEMPLATE_MAX_RUNNING.default:
            out["max_running"] = self.max_running
        return out


@dataclass
class Loaded:
    enabled: bool = True
    max_running: int = SETTINGS["max_running"].default
    keep_runs: int = SETTINGS["keep_runs"].default
    path: tuple[str, ...] = ()
    templates: list[Template] = field(default_factory=list)
    problems: list[str] = field(
        default_factory=list
    )  # what was skipped and why, for `flipper-bridge launch list`

    def find(self, name: str) -> Template | None:
        return next((t for t in self.templates if t.name == name), None)


# ---- launch.json -----------------------------------------------------------------------------


def clean_name(value: object) -> str:
    """A template name: 1 to NAME_MAX printable ASCII characters without `|`. Raises LaunchError."""
    if not isinstance(value, str) or not value.strip():
        raise LaunchError("name is missing")
    name = value.strip()
    if len(name) > NAME_MAX:
        raise LaunchError(f"name {name!r} is longer than {NAME_MAX} characters")
    if "|" in name or any(not 0x20 <= ord(c) <= 0x7E for c in name):
        raise LaunchError(f"name {name!r} must be printable ASCII without '|'")
    return name


def clean_description(value: object) -> str:
    """A template description: at most DESC_MAX printable ASCII characters without `|`, "" when
    there is none. Raises LaunchError."""
    if value is None:
        return ""
    if not isinstance(value, str):
        raise LaunchError("description must be text")
    text = value.strip()
    if len(text) > DESC_MAX:
        raise LaunchError(f"description is longer than {DESC_MAX} characters")
    if "|" in text or any(not 0x20 <= ord(c) <= 0x7E for c in text):
        raise LaunchError("description must be printable ASCII on one line without '|'")
    return text


def _str_list(value: object, key: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list) or any(not isinstance(x, str) or not x for x in value):
        raise LaunchError(f"{key} must be a list of non-empty strings")
    return tuple(value)


def parse_template(raw: object) -> Template:
    """One template from launch.json, checked. Raises LaunchError (cron.CronError is one too: a
    ValueError) with a message that names the key."""
    if not isinstance(raw, dict):
        raise LaunchError("a template must be an object")
    name = clean_name(raw.get("name"))
    description = clean_description(raw.get("description"))
    cwd = raw.get("cwd")
    if not isinstance(cwd, str) or not cwd.strip():
        raise LaunchError("cwd (the folder to start in) is missing")
    prompt = raw.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip():
        raise LaunchError("prompt is missing")
    if len(prompt) > PROMPT_MAX:
        raise LaunchError(f"prompt is longer than {PROMPT_MAX} characters")
    if prompt.lstrip().startswith("-"):
        raise LaunchError("prompt must not start with '-' (the agent would read it as an option)")
    if "\x00" in prompt:
        raise LaunchError("prompt holds a NUL character")
    command = _str_list(raw.get("command"), "command")
    agent = raw.get("agent", "claude")
    if not isinstance(agent, str) or not agent.strip():
        raise LaunchError("agent must be a name")
    agent = agent.strip()
    if not command and agent not in AGENT_COMMANDS:
        raise LaunchError(
            f"unknown agent {agent!r} (known: {', '.join(AGENT_COMMANDS)}; or give a command list)"
        )
    mode = raw.get("mode", "headless")
    if mode not in MODES:
        raise LaunchError(f"mode must be one of {', '.join(MODES)}")
    schedule = None
    text = raw.get("schedule")
    if text not in (None, ""):
        if not isinstance(text, str):
            raise LaunchError("schedule must be text")
        try:
            schedule = cron.parse(text)
        except cron.CronError as e:
            raise LaunchError(f"schedule: {e}") from None
        if schedule.next_after(datetime(2000, 1, 1)) is None:
            raise LaunchError(f"schedule {text!r} never matches a date")
    enabled = raw.get("enabled", True)
    if not isinstance(enabled, bool):
        raise LaunchError("enabled must be true or false")
    limit = raw.get("max_running", TEMPLATE_MAX_RUNNING.default)
    s = TEMPLATE_MAX_RUNNING
    if isinstance(limit, bool) or not isinstance(limit, int) or not s.lo <= limit <= s.hi:
        raise LaunchError(f"max_running must be a whole number {s.lo}..{s.hi}")
    return Template(
        name,
        cwd.strip(),
        prompt,
        agent,
        mode,
        schedule,
        enabled,
        _str_list(raw.get("args"), "args"),
        command,
        limit,
        description,
    )


def parse_file(data: object) -> Loaded:
    """launch.json's content, checked: bad settings take their default and bad templates are
    skipped, each with a line in `problems` and in the log. Never raises."""
    out = Loaded()
    if not isinstance(data, dict):
        out.problems.append("launch.json must hold an object with a templates list")
        return out
    if "enabled" in data:
        if isinstance(data["enabled"], bool):
            out.enabled = data["enabled"]
        else:
            out.problems.append("enabled ignored (true or false expected)")
    for key, s in SETTINGS.items():
        if key not in data:
            continue
        v = data[key]
        if isinstance(v, bool) or not isinstance(v, int) or not s.lo <= v <= s.hi:
            out.problems.append(
                f"{key}={v!r} ignored (whole number {s.lo}..{s.hi} expected); using {s.default}"
            )
        else:
            setattr(out, key, v)
    try:
        out.path = _str_list(data.get("path"), "path")
    except LaunchError as e:
        out.problems.append(f"{e}; ignored")
    templates = data.get("templates", [])
    if not isinstance(templates, list):
        out.problems.append("templates must be a list")
        templates = []
    for i, raw in enumerate(templates):
        label = raw.get("name") if isinstance(raw, dict) and isinstance(raw.get("name"), str) else f"#{i + 1}"
        try:
            t = parse_template(raw)
            if out.find(t.name):
                raise LaunchError("a template with this name comes earlier in the file")
        except ValueError as e:
            out.problems.append(f"template {label!r} skipped: {e}")
            continue
        out.templates.append(t)
    for p in out.problems:
        log.warning("launch.json: %s", p)
    return out


def read_raw(path: Path) -> dict:
    """launch.json as written, for an edit; {} when there is none. Raises LaunchError when the
    file is there but is not a JSON object, so an edit never overwrites what it cannot read."""
    try:
        text = path.read_text()
    except FileNotFoundError:
        return {}
    except OSError as e:
        raise LaunchError(f"{path}: {e.strerror or e}") from None
    try:
        data = json.loads(text)
    except ValueError as e:
        raise LaunchError(f"{path} is not valid JSON ({e}); fix it by hand first") from None
    if not isinstance(data, dict):
        raise LaunchError(f"{path} must hold a JSON object; fix it by hand first")
    return data


def write_raw(path: Path, data: dict) -> None:
    """Replace launch.json in one step (a reader never sees half a file); owner-only."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.unlink(missing_ok=True)  # one a crashed write left keeps its mode: start a fresh one
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(data, indent=2) + "\n")
    os.replace(tmp, path)


def load(path: Path) -> Loaded:
    """The checked content of launch.json; empty when the file is missing. Never raises."""
    try:
        return parse_file(read_raw(path)) if path.exists() else Loaded()
    except Exception as e:
        log.warning("launch.json not loaded: %s", e)
        out = Loaded()
        out.problems.append(str(e))
        return out


def _raw_templates(data: dict) -> list:
    templates = data.setdefault("templates", [])
    if not isinstance(templates, list):
        raise LaunchError("templates in launch.json is not a list; fix it by hand first")
    return templates


def _raw_index(templates: list, name: str) -> int:
    for i, t in enumerate(templates):
        if isinstance(t, dict) and t.get("name") == name:
            return i
    return -1


def add_template(path: Path, raw: dict, replace: bool = False) -> Template:
    """Check `raw` and add it to launch.json (or put it in place of the one with its name when
    `replace`). Raises LaunchError; the file is not touched then."""
    t = parse_template(raw)
    data = read_raw(path)
    templates = _raw_templates(data)
    i = _raw_index(templates, t.name)
    if i >= 0 and not replace:
        raise LaunchError(f"template {t.name!r} exists; use --replace to overwrite it")
    if i >= 0:
        templates[i] = t.public()
    else:
        templates.append(t.public())
    write_raw(path, data)
    return t


def remove_template(path: Path, name: str) -> None:
    data = read_raw(path)
    templates = _raw_templates(data)
    i = _raw_index(templates, name)
    if i < 0:
        raise LaunchError(f"no template named {name!r}")
    del templates[i]
    write_raw(path, data)


def set_enabled(path: Path, name: str, enabled: bool) -> None:
    data = read_raw(path)
    templates = _raw_templates(data)
    i = _raw_index(templates, name)
    if i < 0:
        raise LaunchError(f"no template named {name!r}")
    templates[i]["enabled"] = enabled
    write_raw(path, data)


def set_all_enabled(path: Path, enabled: bool) -> None:
    """The master switch: `"enabled": false` at the top of launch.json stops every start."""
    data = read_raw(path)
    data["enabled"] = enabled
    write_raw(path, data)


# ---- the command a template runs ----------------------------------------------------------------


def expand_prompt(prompt: str, cwd: str, now: datetime) -> str:
    """The prompt with {date} (2025-01-31), {time} (09:00), {project} (the folder's name) and
    {cwd} filled in. Other braces stay as they are."""
    values = {
        "{date}": now.strftime("%Y-%m-%d"),
        "{time}": now.strftime("%H:%M"),
        "{project}": os.path.basename(cwd.rstrip("/")) or cwd,
        "{cwd}": cwd,
    }
    return re.sub(r"\{(?:date|time|project|cwd)\}", lambda m: values[m.group(0)], prompt)


def search_path(extra: tuple[str, ...] = (), env: dict[str, str] | None = None) -> str:
    """PATH for finding and running an agent CLI: the daemon's own, launch.json's `path`, then the
    usual install folders."""
    env = os.environ if env is None else env
    home = Path.home()
    parts = [p for p in env.get("PATH", "").split(os.pathsep) if p]
    parts += [os.path.expanduser(p) for p in extra]
    parts += [str(home / p) for p in EXTRA_PATH] + list(EXTRA_PATH_ABS)
    return os.pathsep.join(dict.fromkeys(parts))


def build_argv(t: Template, cwd: str, now: datetime, path: str | None = None) -> list[str]:
    """The argv list for one run, program resolved to a full path. Raises LaunchError("<program>
    not found") when it is not installed."""
    prompt = expand_prompt(t.prompt, cwd, now)
    if t.mode == "terminal":
        prompt = " ".join(prompt.split())  # typed into a shell line: one line
    base = list(t.command) if t.command else list(AGENT_COMMANDS[t.agent][t.mode])
    program = shutil.which(os.path.expanduser(base[0]), path=path)
    if not program:
        raise LaunchError(f"{os.path.basename(base[0])} not found")
    rest = [prompt if a == "{prompt}" else a for a in base[1:]]
    if "{prompt}" not in base[1:]:
        rest.append(prompt)
    return [program, *t.args, *rest]


def terminal_argv(cwd: str, argv: list[str]) -> list[str]:
    """osascript that opens a Terminal window in `cwd` running `argv`. The shell line is quoted
    with shlex and handed to the script as an argument, so no text is pasted into AppleScript."""
    line = f"cd {shlex.quote(cwd)} && {shlex.join(argv)}"
    script = [
        "on run argv",
        'tell application "Terminal"',
        "activate",
        "do script (item 1 of argv)",
        "end tell",
        "end run",
    ]
    return [OSASCRIPT, *(x for s in script for x in ("-e", s)), line]


def child_env(path: str) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in ENV_DROP}
    env["PATH"] = path
    return env


def spawn(argv: list[str], cwd: str, env: dict[str, str], log_path: Path) -> subprocess.Popen:
    """Start one run detached from the daemon's terminal and session, output appended to its log."""
    fd = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        return subprocess.Popen(  # noqa: S603 - an argv list from the owner's launch.json, no shell
            argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=fd, stderr=fd, start_new_session=True
        )
    finally:
        os.close(fd)


# ---- runs ------------------------------------------------------------------------------------


def note_text(text: str) -> str:
    """A result note for the device: printable ASCII on one line, at most NOTE_MAX characters."""
    return "".join(c if 0x20 <= ord(c) <= 0x7E else " " for c in " ".join(str(text).split()))[:NOTE_MAX]


@dataclass
class Run:
    template: str
    pid: int
    started: float  # time.time()
    source: str  # cli | device | mcp | schedule
    mode: str
    log: str
    proc: Any = None  # has poll(); None once reaped
    exit_code: int | None = None
    ended: float | None = None

    @property
    def alive(self) -> bool:
        return self.proc is not None

    def public(self) -> dict[str, Any]:
        return {
            "template": self.template,
            "pid": self.pid,
            "started": round(self.started, 1),
            "source": self.source,
            "mode": self.mode,
            "log": self.log,
            "alive": self.alive,
            "exit_code": self.exit_code,
            "ended": round(self.ended, 1) if self.ended is not None else None,
        }


class Launcher:
    """Owns the templates (reloaded when launch.json changes), the runs it started, and the
    schedule. Every method is safe to call at any time; none raises for a bad file or template."""

    def __init__(
        self,
        home: Path,
        spawner: Callable[[list[str], str, dict[str, str], Path], Any] = spawn,
        now: Callable[[], datetime] = datetime.now,
    ) -> None:
        self.file = Path(home) / FILE_NAME
        self.runs_dir = Path(home) / RUNS_DIR
        self.spawner = spawner
        self.now = now
        self.loaded = Loaded()
        self._stamp: tuple[int, int] | None = None  # launch.json's (mtime_ns, size) when last read
        self.runs: list[Run] = []  # oldest first; finished ones are trimmed to keep_runs
        # called with each run when its exit code is collected (the daemon shows it as a row)
        self.on_end: Callable[[Run], None] | None = None
        self._last_tick: datetime | None = None

    # -- templates

    def reload(self) -> Loaded:
        """Read launch.json again when it changed on disk (or appeared, or went away)."""
        try:
            st = self.file.stat()
            stamp: tuple[int, int] | None = (st.st_mtime_ns, st.st_size)
        except OSError:
            stamp = None
        if stamp != self._stamp:
            self._stamp = stamp
            self.loaded = load(self.file) if stamp else Loaded()
            log.info(
                "launch.json: %d template(s), %d scheduled%s",
                len(self.loaded.templates),
                sum(1 for t in self.loaded.templates if t.schedule),
                "" if self.loaded.enabled else ", launching is off",
            )
        return self.loaded

    def next_run(self, t: Template, now: datetime | None = None) -> datetime | None:
        """When the schedule starts `t` next; None when it has none or cannot start."""
        if not (self.loaded.enabled and t.enabled and t.schedule):
            return None
        return t.schedule.next_after(now or self.now())

    # -- runs

    def reap(self) -> None:
        """Collect the exit code of runs that ended (no zombies), and forget old finished runs."""
        for r in self.runs:
            if r.proc is None:
                continue
            try:
                code = r.proc.poll()
            except Exception as e:  # a broken handle counts as ended
                log.warning("launch: run %d of %r lost: %r", r.pid, r.template, e)
                code = -1
            if code is not None:
                r.proc, r.exit_code, r.ended = None, code, time.time()
                log.info("launch: %r (pid %d) ended with exit code %d", r.template, r.pid, code)
                if self.on_end:
                    try:
                        self.on_end(r)
                    except Exception as e:  # a failed note must not stop the reaping
                        log.warning("launch: end note for %r failed: %r", r.template, e)
        done = [r for r in self.runs if not r.alive]
        for r in done[: max(0, len(done) - self.loaded.keep_runs)]:
            self.runs.remove(r)

    async def reap_loop(self, stop: asyncio.Event, every: float = REAP_INTERVAL_S) -> None:
        """Collect ended runs soon after they end, so `on_end` and the running marks are current.
        Idle (no poll) while nothing runs. Never raises."""
        while not stop.is_set():
            await asyncio.sleep(every)
            if any(r.alive for r in self.runs):
                try:
                    self.reap()
                except Exception as e:
                    log.warning("launch: reap failed: %r", e)

    def run_output(self, run: Run, limit: int = 600) -> str:
        """The end of a run's log without its header line; "" when it cannot be read."""
        try:
            with open(run.log, "rb") as f:
                f.seek(0, 2)
                f.seek(max(0, f.tell() - 4 * limit))
                text = f.read().decode("utf-8", "replace")
        except OSError:
            return ""
        lines = [ln for ln in text.splitlines() if not ln.startswith("# ")]
        return "\n".join(lines).strip()[-limit:]

    def alive(self, name: str | None = None) -> int:
        return sum(1 for r in self.runs if r.alive and (name is None or r.template == name))

    def _log_path(self, t: Template, now: datetime) -> Path:
        self.runs_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        slug = re.sub(r"[^A-Za-z0-9]+", "-", t.name).strip("-").lower() or "run"
        path = self.runs_dir / f"{now:%Y%m%d-%H%M%S}-{slug}.log"
        n = 1
        while path.exists():
            n += 1
            path = self.runs_dir / f"{now:%Y%m%d-%H%M%S}-{slug}-{n}.log"
        return path

    def _prune_logs(self) -> None:
        """Keep the newest keep_runs logs in runs/; a log an alive run writes to always stays."""
        try:
            busy = {r.log for r in self.runs if r.alive}
            logs = sorted(p for p in self.runs_dir.glob("*.log") if str(p) not in busy)
            for p in logs[: max(0, len(logs) - self.loaded.keep_runs)]:
                p.unlink(missing_ok=True)
        except OSError as e:
            log.info("launch: run logs not pruned: %s", e)

    def run(self, name: str, source: str = "cli") -> dict[str, Any]:
        """Start the template `name`. Returns {"ok", "name", "note"} and, when started, "pid" and
        "log". Never raises: every refusal is ok=False with a short note."""
        try:
            result = self._run(str(name), source)
        except Exception as e:
            log.exception("launch: %r failed to start", name)
            result = {"ok": False, "note": f"Start failed: {e}"}
        result = {"name": str(name), **result, "note": note_text(result["note"])}
        if result["ok"]:
            log.info(
                "launch: %r started by %s (pid %s, log %s)",
                name,
                source,
                result.get("pid"),
                result.get("log"),
            )
        else:
            log.warning("launch: %r asked by %s not started: %s", name, source, result["note"])
        return result

    def _run(self, name: str, source: str) -> dict[str, Any]:
        loaded = self.reload()
        self.reap()
        t = loaded.find(name)
        if t is None:
            return {"ok": False, "note": "Unknown template"}
        if not loaded.enabled:
            return {"ok": False, "note": "Launching is off"}
        if not t.enabled:
            return {"ok": False, "note": "Disabled"}
        if self.alive(t.name) >= t.max_running:
            return {"ok": False, "note": "Already running"}
        if self.alive() >= loaded.max_running:
            return {"ok": False, "note": "Too many runs"}
        cwd = os.path.abspath(os.path.expanduser(t.cwd))
        if not os.path.isdir(cwd):
            return {"ok": False, "note": "Folder missing"}
        if t.mode == "terminal" and sys.platform != "darwin":
            return {"ok": False, "note": "Terminal mode needs macOS"}
        now = self.now()
        path = search_path(loaded.path)
        try:
            argv = build_argv(t, cwd, now, path)
        except LaunchError as e:
            return {"ok": False, "note": str(e)}
        log_path = self._log_path(t, now)
        fd = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # owner-only from the start
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(
                f"# {now:%Y-%m-%d %H:%M:%S} template={t.name!r} source={source} mode={t.mode} cwd={cwd}\n"
            )
        if t.mode == "terminal":
            argv = terminal_argv(cwd, argv)
        try:
            proc = self.spawner(argv, cwd, child_env(path), log_path)
        except OSError as e:
            log_path.unlink(missing_ok=True)
            return {"ok": False, "note": f"Start failed: {e.strerror or e}"}
        self.runs.append(Run(t.name, int(proc.pid), time.time(), source, t.mode, str(log_path), proc))
        self._prune_logs()
        note = "Started" if t.mode == "headless" else "Opened in Terminal"
        return {"ok": True, "note": note, "pid": int(proc.pid), "log": str(log_path)}

    # -- views

    def list(self) -> dict[str, Any]:
        """Every template with its next run and whether a run of it is alive (the daemon op and
        the MCP tool; the prompt stays out of it)."""
        loaded = self.reload()
        self.reap()
        now = self.now()
        rows = []
        for t in loaded.templates:
            nxt = self.next_run(t, now)
            rows.append(
                {
                    "name": t.name,
                    "description": t.description,
                    "cwd": t.cwd,
                    "agent": t.agent,
                    "mode": t.mode,
                    "schedule": t.schedule.text if t.schedule else "",
                    "enabled": t.enabled,
                    "next_run": nxt.strftime("%Y-%m-%d %H:%M") if nxt else None,
                    "next": cron.short_when(nxt, now),
                    "running": self.alive(t.name),
                }
            )
        return {"enabled": loaded.enabled, "templates": rows, "problems": list(loaded.problems)}

    def list_runs(self) -> list[dict[str, Any]]:
        self.reap()
        return [r.public() for r in reversed(self.runs)]  # newest first

    def dispatch(self, op: str, req: dict) -> object:
        """The daemon socket ops in DAEMON_OPS."""
        if op == "launch_list":
            return self.list()
        if op == "launch_run":
            # the source goes into the run log's header line and the log: a short word, nothing else
            source = "".join(
                c for c in str(req.get("source") or "") if c.isascii() and (c.isalnum() or c in "-_")
            )
            return self.run(str(req.get("name") or ""), source[:16] or "cli")
        if op == "launch_runs":
            return self.list_runs()
        raise ValueError(f"unknown op {op!r}")

    # -- the device's Launch screen (wire contract in docs/protocol.md)

    def wire_list(self) -> dict[str, Any]:
        """`op=launchlist`: the first DEVICE_MAX templates. The values are lists so an empty one
        is still sent as `items=` (device.encode_message drops an empty string). `desc` has an
        empty entry for a template without a description."""
        rows = self.list()["templates"][:DEVICE_MAX]
        return {
            "op": "launchlist",
            "items": [r["name"] for r in rows],
            "next": [r["next"][:NEXT_MAX] for r in rows],
            "run": ["1" if r["running"] else "0" for r in rows],
            "desc": [r["description"] for r in rows],
        }

    def wire_launch(self, name: str) -> dict[str, Any]:
        """Start the template the device named; the `op=launched` answer."""
        name = "".join(c for c in str(name) if 0x20 <= ord(c) <= 0x7E).strip()[:NAME_MAX]
        r = self.run(name, "device")
        return {
            "op": "launched",
            "name": name.replace("|", "/"),
            "ok": "1" if r["ok"] else "0",
            "note": r["note"],
        }

    async def answer(self, push: Callable[[dict[str, Any]], Any], op: str, name: str = "") -> None:
        """Answer one request of the device's Launch screen through `push` (BridgeDevice.push):
        "launches" gets the list, "launch" starts `name` and gets the result."""
        await push(self.wire_launch(name) if op == "launch" else self.wire_list())

    # -- the schedule

    def tick(self, now: datetime | None = None) -> list[dict[str, Any]]:
        """Start every template whose schedule matches this minute; call it once a minute. A
        minute is handled at most once. Minutes that passed without a tick (the computer slept)
        are not caught up: one log line says how many runs were missed. Returns the run results."""
        minute = (now or self.now()).replace(second=0, microsecond=0)
        last = self._last_tick
        loaded = self.reload()
        self.reap()
        if last is not None and last - timedelta(hours=2) <= minute <= last:
            return []  # the same minute again, or the clock stepped back a little (end of DST)
        self._last_tick = minute
        if not loaded.enabled:
            return []
        due = [t for t in loaded.templates if t.enabled and t.schedule]
        if last is not None and last < minute - timedelta(minutes=1):
            missed = sum(t.schedule.count_between(last, minute) for t in due)  # type: ignore[union-attr]
            if missed:
                log.info(
                    "schedule: %d run(s) missed between %s and %s (asleep?); not catching up",
                    missed,
                    f"{last:%Y-%m-%d %H:%M}",
                    f"{minute:%Y-%m-%d %H:%M}",
                )
        return [self.run(t.name, "schedule") for t in due if t.schedule.matches(minute)]  # type: ignore[union-attr]

    async def schedule_loop(self, stop: asyncio.Event) -> None:
        """Tick at the start of every minute until `stop` is set. Never raises."""
        while not stop.is_set():
            now = self.now()
            await asyncio.sleep(60 - now.second - now.microsecond / 1e6 + 0.05)
            try:
                self.tick()
            except Exception as e:  # the next minute tries again
                log.warning("schedule tick failed: %r", e)


# ---- what the MCP tools call --------------------------------------------------------------------


class LaunchOps(Protocol):
    async def launch_list(self) -> dict: ...
    async def launch_run(self, name: str) -> dict: ...


class LocalLaunch:
    """LaunchOps inside the daemon."""

    def __init__(self, launcher: Launcher) -> None:
        self.launcher = launcher

    async def launch_list(self) -> dict:
        return self.launcher.list()

    async def launch_run(self, name: str) -> dict:
        return self.launcher.run(name, "mcp")


class DaemonLaunch:
    """LaunchOps for the stdio MCP server: forwards to the daemon socket."""

    async def launch_list(self) -> dict:
        from bridge import client

        return await client.request("launch_list", wait=30)

    async def launch_run(self, name: str) -> dict:
        from bridge import client

        return await client.request("launch_run", wait=30, name=name, source="mcp")
