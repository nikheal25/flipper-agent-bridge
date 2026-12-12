"""pi adapter: pi coding agent sessions show up on the Flipper like Claude Code sessions do.

pi has no hook commands; it loads extensions into its own process. The extension is
`bridge/pi/flipper-bridge.ts` (it talks to the daemon socket itself), and this module only tells
pi where it is:

    python -m bridge.hooks_pi install | uninstall | show     # manage pi's settings.json

`install` adds the extension's path to the `extensions` list in `~/.pi/agent/settings.json`
(`PI_CODING_AGENT_DIR` moves that folder) and, when the `pi` command is there, registers the
bridge's MCP server in pi's `mcp.json`. The path points into this repo, so pulling a new version
updates the extension; rerun `install` after moving the repo.

Dependencies: the standard library only.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

EXTENSION = Path(__file__).resolve().parent / "pi" / "flipper-bridge.ts"
MARK = "flipper-bridge.ts"  # how we recognise our own entry in settings.json, wherever the repo was
MCP_NAME = "flipper"
MCP_DESCRIPTION = "The owner's Flipper Zero: ask a question on its screen, notify, drive its apps and radios"
MCP_ADD_TIMEOUT_S = 60
PATHS_NOTE = "The entry points at this clone: run `flipper-bridge setup` again after moving it."


def _from_clone() -> bool:
    """True when this code runs from a clone, whose path the entry then holds; an installed
    package stays where it is."""
    return (Path(__file__).resolve().parent.parent / "pyproject.toml").is_file()


def agent_dir() -> Path:
    """pi's config folder: PI_CODING_AGENT_DIR, else ~/.pi/agent."""
    return Path(os.environ.get("PI_CODING_AGENT_DIR") or Path.home() / ".pi" / "agent")


def settings_file() -> Path:
    return agent_dir() / "settings.json"


def present() -> bool:
    """pi is on this machine: its config folder exists or the command is on PATH."""
    return agent_dir().exists() or shutil.which("pi") is not None


def _is_ours(entry: Any) -> bool:
    return isinstance(entry, str) and entry.rstrip("/").endswith(MARK)


def _load(path: Path) -> dict:
    """A JSON settings file for an edit: {} when it is missing or empty. Raises ValueError (one
    line) when it cannot be read or is not a JSON object, so an edit never overwrites it.
    bridge.cli and bridge.hooks_cursor edit their agents' settings files with these two as well."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeError) as e:
        raise ValueError(f"{path} not read ({e}); nothing was changed") from None
    if not text.strip():
        return {}
    try:
        cfg = json.loads(text)
    except (ValueError, RecursionError) as e:
        raise ValueError(
            f"{path} is not valid JSON ({e}); fix or remove it first, nothing was changed"
        ) from None
    if not isinstance(cfg, dict):
        raise ValueError(f"{path} must hold a JSON object; fix it first, nothing was changed")
    return cfg


def _save(path: Path, cfg: dict) -> None:
    """Keep the old file as <name>.bak, then replace it in one step (a crash or a full disk never
    leaves half a file). A symlinked file (dotfiles) is written where the link points, and keeps
    its permissions."""
    real = Path(os.path.realpath(path))
    real.parent.mkdir(parents=True, exist_ok=True)
    mode = real.stat().st_mode & 0o7777 if real.exists() else None
    if mode is not None:
        shutil.copy2(real, path.with_name(path.name + ".bak"))
    tmp = real.with_name(f".{real.name}.{os.getpid()}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(json.dumps(cfg, indent=2) + "\n")
        if mode is not None:
            os.chmod(tmp, mode)
        os.replace(tmp, real)
    finally:
        tmp.unlink(missing_ok=True)


def _others(cfg: dict, path: Path) -> list:
    entries = cfg.get("extensions")
    if entries is None:
        return []
    if not isinstance(entries, list):  # not ours to replace: pi reads a list there
        raise ValueError(f"extensions in {path} is not a list; fix it first, nothing was changed")
    return [e for e in entries if not _is_ours(e)]


def install(path: Path | None = None) -> dict:
    """Add the extension's path to settings.json (created if missing). Other entries are kept; an
    older path of ours is replaced."""
    path = path or settings_file()
    cfg = _load(path)
    cfg["extensions"] = [*_others(cfg, path), str(EXTENSION)]
    _save(path, cfg)
    return cfg


def uninstall(path: Path | None = None) -> dict:
    """Remove our entry; keep everything else. No file is created."""
    path = path or settings_file()
    if not path.exists():
        return {}
    cfg = _load(path)
    rest = _others(cfg, path)
    if rest:
        cfg["extensions"] = rest
    else:
        cfg.pop("extensions", None)
    _save(path, cfg)
    return cfg


def mcp_registered(url: str = "") -> bool:
    """A server named like the bridge's is in pi's user-level mcp.json. With url: and it is the
    bridge's (uninstall removes no one else's server that happens to share the name)."""
    try:
        servers = json.loads((agent_dir() / "mcp.json").read_text()).get("mcpServers")
    except (OSError, ValueError, AttributeError):
        return False
    if not isinstance(servers, dict) or MCP_NAME not in servers:
        return False
    return not url or url in json.dumps(servers[MCP_NAME])


def register_mcp(url: str) -> str:
    """Register the MCP server with pi (`pi mcp add`); returns what happened, raises on failure."""
    if mcp_registered():
        return "MCP server already registered with pi"
    if not shutil.which("pi"):
        return "MCP server skipped: no pi command on PATH"
    subprocess.run(
        ["pi", "mcp", "add", MCP_NAME, "--url", url, "--description", MCP_DESCRIPTION],
        check=True,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,  # a pi that asks something must not hang the install
        timeout=MCP_ADD_TIMEOUT_S,
    )
    return "MCP server registered with pi (pi mcp add)"


def unregister_mcp(url: str) -> str:
    """Take the bridge's MCP server (the entry with our name and this url) out of pi's mcp.json;
    every other server is kept."""
    path = agent_dir() / "mcp.json"
    if not mcp_registered(url):
        return "MCP server not registered with pi"
    cfg = _load(path)
    del cfg["mcpServers"][MCP_NAME]
    _save(path, cfg)
    return f"MCP server removed from {path} (backup: {path.name}.bak)"


def _manage(action: str, path: Path | None = None, mcp_url: str | None = None) -> int:
    """install | uninstall | show. mcp_url: also register the MCP server on install ("" = no)."""
    path = path or settings_file()
    if action == "show":
        print(json.dumps({"extensions": [str(EXTENSION)]}, indent=2))
        return 0
    try:
        install(path) if action == "install" else uninstall(path)
    except (ValueError, OSError) as e:
        print(f"flipper pi: {e}", file=sys.stderr)
        return 1
    print(
        f"{action}ed the Flipper extension in {path} (backup: {path.name}.bak). "
        "New pi sessions pick it up; a running one after /reload."
        + (f" {PATHS_NOTE}" if action == "install" and _from_clone() else "")
    )
    if action == "install" and mcp_url:
        try:
            print(register_mcp(mcp_url))
        except (OSError, subprocess.SubprocessError) as e:
            stderr = getattr(e, "stderr", None)
            detail = (stderr if isinstance(stderr, str) and stderr.strip() else str(e)).strip()
            print(f"flipper pi: MCP server not registered: {detail}", file=sys.stderr)
            return 1
    return 0


USAGE = "usage: python -m bridge.hooks_pi install | uninstall | show"


def main(argv: list[str] | None = None) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv in (["-h"], ["--help"]):
        print(USAGE)
        sys.exit(0)
    if len(argv) != 1 or argv[0] not in ("install", "uninstall", "show"):
        print(USAGE, file=sys.stderr)
        sys.exit(2)
    from bridge.daemon import MCP_URL

    sys.exit(_manage(argv[0], mcp_url=MCP_URL))


if __name__ == "__main__":
    main()
