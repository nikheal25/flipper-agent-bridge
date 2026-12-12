"""Cursor hooks adapter: Cursor agent sessions show up on the Flipper like Claude Code sessions do.

Cursor runs the commands in `hooks.json` as processes, hands them the event JSON on stdin and
reads a JSON answer on stdout. One entry point handles every event:

    python -m bridge.hooks_cursor <event>                        # as a hook; Cursor runs this
    python -m bridge.hooks_cursor install | uninstall | show     # manage ~/.cursor/hooks.json

On the hook path stdout belongs to Cursor: only the decision JSON goes there, everything else to
stderr, and the exit code is always 0. Exit code 2 would deny the action, and for permission
hooks anything on stdout that is not valid JSON blocks it, so a dead Flipper must end in a valid
permissive answer, never in a traceback.

The hooks only watch. They never put a permission question on the Flipper and never decide a
tool call: Cursor asks on the computer, as it does without the bridge. That is why tool calls
come from `postToolUse` and `postToolUseFailure`, which run after the tool and cannot block it,
and not from `preToolUse`: Cursor takes only "allow" or "deny" there and refuses the call on
"ask", so a hook with no opinion has no place in it. `subagentStart` is the one installed event
that must answer; it answers "allow", which is what Cursor does with no hook.

Dependencies: the standard library and `bridge.client` (the daemon socket).
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from bridge import client
from bridge.hooks_pi import _load, _save

AGENT = "cursor"
MARK = "bridge.hooks_cursor"  # module path; also how we recognise our own entries in hooks.json
HOOKS_FILE = Path.home() / ".cursor" / "hooks.json"
NOTIFY_WAIT = 30  # seconds to wait for the daemon on a notify/remove

# Cursor event -> hooks.json timeout in seconds.
HOOK_EVENTS = {
    "sessionStart": 20,
    "beforeSubmitPrompt": 20,
    "postToolUse": 20,
    "postToolUseFailure": 20,
    "subagentStart": 20,
    "subagentStop": 20,
    "afterAgentResponse": 20,
    "preCompact": 20,
    "stop": 20,
    "sessionEnd": 20,
}

ALLOW = {"permission": "allow"}
ASK = {"permission": "ask"}  # Cursor decides and shows its own prompt, as without the bridge
CONTINUE = {"continue": True}

# Events an older hooks.json may still run that this version no longer installs (`setup` takes
# those entries out). They answer at once, without the daemon. The shell and MCP events know
# "ask", which leaves the decision with Cursor. preToolUse and beforeReadFile only know
# allow|deny, and Cursor refuses the call on anything else, so they get allow.
RETIRED: dict[str, dict | None] = {
    "beforeShellExecution": ASK,
    "beforeMCPExecution": ASK,
    "preToolUse": ALLOW,
    "beforeReadFile": ALLOW,
    "afterFileEdit": None,
}

# What the hook prints when it cannot reach the daemon or the Flipper, or when it fails for any
# other reason (exception path): a dead bridge must not block the agent. An event that must
# answer gets the same answer it gets when all is well.
FALLBACK: dict[str, dict] = {
    **{event: answer for event, answer in RETIRED.items() if answer is not None},
    "subagentStart": ALLOW,  # a permission hook: no JSON on stdout would block the subagent
    "beforeSubmitPrompt": CONTINUE,
}

# Where the last agent response of a conversation waits for its stop hook (Cursor's stop payload
# carries no text; afterAgentResponse does): one small file per conversation under the bridge's
# config directory, removed when the turn ends or the session closes.
REPLY_DIR = (
    Path(os.environ.get("FZ_HOME", Path.home() / ".config" / "flipper-agent-bridge")) / "cursor-replies"
)

# stop.status -> (title, state, body)
STOP_TEXT = {
    "completed": ("Done", "done", "Turn finished. Waiting for you."),
    "aborted": ("Stopped", "done", "Aborted. Waiting for you."),
    "error": ("Failed", "failed", "Ended with an error."),
}


def one_line(v: Any, limit: int = 200) -> str:
    """Flatten a value for the 128x64 screen: one line, whitespace folded, at most `limit` chars."""
    if v is None:
        return ""
    s = json.dumps(v) if isinstance(v, dict | list) else str(v)
    return " ".join(s.split())[:limit]


def basename(path: Any) -> str:
    return os.path.basename(str(path or "").rstrip("/")) or str(path or "")


def root_of(data: dict) -> str:
    """The agent's working directory: the first workspace root Cursor names in the payload, else
    its project environment variable, else the hook's own directory."""
    roots = data.get("workspace_roots")
    root = roots[0] if isinstance(roots, list) and roots and isinstance(roots[0], str) and roots[0] else ""
    return root or os.environ.get("CURSOR_PROJECT_DIR") or str(data.get("cwd") or "") or os.getcwd()


def project_of(data: dict) -> str:
    """Row name on the Flipper: the working directory's folder name."""
    return os.path.basename(root_of(data).rstrip("/")) or "home"


def parent_of(data: dict) -> str:
    """The parent conversation's id when the event fires inside a subagent, else "". Cursor gives a
    subagent its own `conversation_id` and names the conversation that started it in
    `parent_agent_id`; on the parent's own events the two are the same, or the key is missing."""
    parent = data.get("parent_agent_id")
    if isinstance(parent, str) and parent.strip() and parent != data.get("conversation_id"):
        return parent.strip()
    return ""


def sid_of(data: dict, project: str) -> str:
    """Row key: the Cursor conversation (`cursor:1a2b3c4d`), so one conversation keeps one row
    whatever folder it works in; `cursor:<project>` when the payload has no conversation id."""
    cid = parent_of(data) or data.get("conversation_id")  # a subagent's event belongs to its parent's row
    if isinstance(cid, str) and cid.strip():
        return f"{AGENT}:{cid.strip()[:8]}"
    return f"{AGENT}:{project[:24]}"


def tool_call_of(data: dict) -> tuple[str, str]:
    """Title and detail for a tool-call payload: the tool's name as Cursor gives it (Shell, Read,
    Write, Grep, Delete, Task, MCP:<tool>), and what the call is about from `tool_input` (the
    command, the file, the pattern...), through the same describer Claude's hooks use."""
    from bridge.cli import describe_tool  # lazy: bridge.cli pulls in the whole CLI

    ti = data.get("tool_input")
    if isinstance(ti, str):  # Cursor sends tool_input as a JSON string on some events
        try:
            ti = json.loads(ti)
        except ValueError:
            ti = {"command": ti}
    return describe_tool(str(data.get("tool_name") or ""), ti if isinstance(ti, dict) else {})


def model_key(data: dict) -> dict:
    """`model` for the Stats tab, as Cursor names it in every payload; nothing when absent."""
    model = one_line(data.get("model_id") or data.get("model"), 40)
    return {"model": model} if model else {}


def _reply_path(data: dict) -> Path | None:
    cid = data.get("conversation_id")
    if not (isinstance(cid, str) and cid.strip()):
        return None
    safe = "".join(ch for ch in cid.strip()[:36] if ch.isalnum() or ch in "-_")
    return REPLY_DIR / f"{safe}.txt" if safe else None


def remember_reply(data: dict) -> None:
    """afterAgentResponse: keep the text for the stop hook. Never raises."""
    try:
        path = _reply_path(data)
        text = data.get("text")
        if path is None or not isinstance(text, str) or not text.strip():
            return
        if not client.spawn_allowed():
            return  # not set up, or uninstalled: making the folder again would let a daemon start
        REPLY_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # the agent's answer: owner-only
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text[-20000:])
    except OSError:
        pass


def take_reply(data: dict) -> str:
    """The text afterAgentResponse kept for this conversation, tidied for the screen like a Claude
    answer (REPLY_LIMIT chars, line breaks kept); "" when there is none. The file goes."""
    from bridge.cli import REPLY_LIMIT, tidy_reply

    try:
        path = _reply_path(data)
        if path is None or not path.exists():
            return ""
        text = path.read_text(encoding="utf-8", errors="replace")
        path.unlink(missing_ok=True)
        return tidy_reply(text, REPLY_LIMIT, newlines=True).strip()
    except OSError:
        return ""


def handle(event: str, data: dict) -> dict | None:
    """Turn one Cursor event into daemon calls. Returns the JSON for stdout, or None for nothing.

    Daemon errors propagate; main() turns them into the permissive FALLBACK for the event.
    """
    if event in RETIRED:
        return RETIRED[event]
    if parent_of(data) and event not in ("subagentStart", "subagentStop"):
        # fired inside a subagent (its tool calls, mostly): the row is about the main conversation
        # only, and the subagent is on the Subs tab from subagentStart until subagentStop
        return FALLBACK.get(event)
    project = project_of(data)
    common = {"sid": sid_of(data, project), "agent": AGENT, "project": project, "cwd": root_of(data)}

    model = model_key(data)

    def quiet(title: str, body: str = "", state: str = "running", ev: str = "tool", **keys: Any) -> None:
        # quiet + fire: the row changes, nothing buzzes, and the daemon answers before pushing;
        # ev names the device event (its alert level is off by default) so Cursor signals like Claude;
        # keys are tab keys (model on every call, activity for the feed)
        client.call(
            "notify",
            wait=NOTIFY_WAIT,
            title=title,
            body=body,
            state=state,
            quiet=True,
            fire=True,
            ev=ev,
            **model,
            **keys,
            **common,
        )

    if event == "sessionStart":
        quiet("Session open", "Waiting for a task", state="idle", ev="session")
        return None
    if event == "beforeSubmitPrompt":
        client.call(
            "notify",
            wait=NOTIFY_WAIT,
            title="New task",
            body=one_line(data.get("prompt"), 120),
            state="running",
            quiet=True,
            fire=True,
            ev="task",
            **model,
            **common,
        )
        return CONTINUE
    if event == "postToolUse":
        # every tool call that ran: the tool's name is the title, the call joins the Feed. It
        # runs after the tool, so there is nothing to decide and nothing to print.
        title, detail = tool_call_of(data)
        quiet(title, detail, activity=True)
        return None
    if event == "postToolUseFailure":
        title, _ = tool_call_of(data)
        error = one_line(data.get("error_message"), 120)
        quiet(title, f"x {title}: {error}" if error else f"x {title}", activity=True)
        return None
    if event in ("subagentStart", "subagentStop"):
        stop = event == "subagentStop"
        # Cursor often sends no summary; the short description then says what the subagent was for
        summary = one_line(data.get("summary") or data.get("description"), 200) if stop else ""
        client.call(
            "subagent",
            wait=NOTIFY_WAIT,
            event="stop" if stop else "start",
            agent_id=str(data.get("subagent_id") or data.get("tool_call_id") or "")[:64],
            name=str(data.get("subagent_type") or "agent")[:40],
            quiet=True,
            fire=True,
            **({"result": summary} if summary else {}),
            **common,
        )
        return None if stop else ALLOW  # subagentStart can block: it must answer, and it allows
    if event == "afterAgentResponse":
        remember_reply(data)  # shown as the Done body when the turn ends
        return None
    if event == "preCompact":
        pct = data.get("context_usage_percent")
        ok = isinstance(pct, int | float) and not isinstance(pct, bool) and 0 <= pct <= 100  # NaN fails too
        keys = {"ctx_pct": int(round(pct))} if ok else {}
        client.call("stats", wait=NOTIFY_WAIT, fire=True, **model, **keys, **common)
        return None
    if event == "stop":
        # a message the owner picked on the Flipper's Queue tab becomes Cursor's follow-up prompt
        queued = client.call("outbox_pop", wait=10, **common).get("text")
        if queued:
            quiet("Message", f"> {queued}", ev="task")
            return {"followup_message": str(queued)}
        status = str(data.get("status") or "")
        title, state, body = STOP_TEXT.get(
            status, ("Done", "done", status or "Turn finished. Waiting for you.")
        )
        body = take_reply(data) or body  # the agent's answer (afterAgentResponse), when it gave one
        client.call(
            "notify", wait=NOTIFY_WAIT, title=title, body=body, state=state, fire=True, **model, **common
        )
        return None
    if event == "sessionEnd":
        take_reply(data)  # nothing left behind
        client.call("remove", wait=NOTIFY_WAIT, **common)
        return None
    quiet((event or "Event")[:40], state="idle", ev="")  # like Claude's unknown events: no device event
    return None


def _read_stdin() -> dict:
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _parse(argv: list[str]) -> str:
    """The event name from `<event> [flags]`, by hand: argparse would exit 2 on a flag it does not
    know, and 2 means deny. An older hooks.json passes `--timeout N`; the flag and its value are
    skipped."""
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--timeout":
            i += 2
            continue
        if not a.startswith("-"):
            return a
        i += 1
    return ""


HOOK_DEADLINE_S = 15.0  # the hook answers by itself before Cursor's 20 s timeout kills it
USAGE = """usage: python -m bridge.hooks_cursor <event>                     (Cursor runs this; JSON on stdin)
       python -m bridge.hooks_cursor install | uninstall | show  (~/.cursor/hooks.json)"""


def main(argv: list[str] | None = None) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("install", "uninstall", "show"):
        sys.exit(_manage(argv[0], HOOKS_FILE))
    if argv and argv[0] in ("-h", "--help"):  # not a hook call: no stdin, no daemon
        print(USAGE)
        sys.exit(0)
    from bridge.cli import HookDeadline, arm_deadline

    event, out = "", None
    disarm = arm_deadline(HOOK_DEADLINE_S)
    try:
        event = _parse(argv)
        data = _read_stdin()
        event = str(data.get("hook_event_name") or event)  # Cursor names the event in the payload too
        out = handle(event, data)
    except (Exception, HookDeadline) as e:  # a dead or slow Flipper must never block Cursor
        print(f"flipper hook: {e}", file=sys.stderr)
        out = FALLBACK.get(event)
    finally:
        disarm()
    if out is not None:
        print(json.dumps(out))
    sys.exit(0)


def entries() -> dict[str, list[dict]]:
    """Our hooks.json entries: this interpreter directly, no launcher startup per event."""
    from bridge.cli import python_cmd

    cmd = python_cmd(MARK)
    return {
        event: [{"command": f"{cmd} {event}", "timeout": timeout}] for event, timeout in HOOK_EVENTS.items()
    }


def _is_ours(h: Any) -> bool:
    return isinstance(h, dict) and MARK in str(h.get("command") or "")


def _as_list(v: Any) -> list:
    return v if isinstance(v, list) else ([] if v is None else [v])


def install(path: Path = HOOKS_FILE) -> dict:
    """Merge our entries into hooks.json (created if missing). Other tools' hooks are kept; an
    older copy of ours is replaced, so rerun after moving the repo or recreating .venv."""
    cfg = _load(path)
    cfg.setdefault("version", 1)
    hooks = cfg.get("hooks")
    if not isinstance(hooks, dict):
        hooks = cfg["hooks"] = {}
    for event in list(hooks):  # ours under an event we no longer install (an older version) go
        if event not in HOOK_EVENTS:
            hooks[event] = [h for h in _as_list(hooks.get(event)) if not _is_ours(h)]
            if not hooks[event]:
                del hooks[event]
    for event, ours in entries().items():
        hooks[event] = [h for h in _as_list(hooks.get(event)) if not _is_ours(h)] + ours
    _save(path, cfg)
    return cfg


def uninstall(path: Path = HOOKS_FILE) -> dict:
    """Remove our entries under every event; keep everything else. No file is created."""
    if not path.exists():
        return {}
    cfg = _load(path)
    hooks = cfg.get("hooks")
    if isinstance(hooks, dict):
        for event in list(hooks):
            hooks[event] = [h for h in _as_list(hooks.get(event)) if not _is_ours(h)]
            if not hooks[event]:
                del hooks[event]
    _save(path, cfg)
    return cfg


def _manage(action: str, path: Path) -> int:
    if action == "show":
        print(json.dumps({"version": 1, "hooks": entries()}, indent=2))
        return 0
    try:
        cfg = install(path) if action == "install" else uninstall(path)
    except (ValueError, OSError) as e:
        print(f"flipper hooks: {e}", file=sys.stderr)
        return 1
    n = sum(1 for hs in (cfg.get("hooks") or {}).values() for h in _as_list(hs) if _is_ours(h))
    from bridge.cli import paths_note

    note = f" {paths_note()}".rstrip() if action == "install" else ""
    print(
        f"{action}ed Flipper hooks in {path} ({n} of ours now; backup: {path.name}.bak). "
        f"New Cursor agent sessions pick them up.{note}"
    )
    return 0


if __name__ == "__main__":
    main()
