# flipper-agent-bridge verification map

Maintained source for verifying user-facing behavior of `flipper-agent-bridge`. Read this index before driving the app, then follow the matching feature recipe.

## Baseline preconditions

- Start an isolated daemon with `.cursor/skills/verify-flipper-bridge/scripts/harness.py start`.
- Verify health with `harness.py doctor "$RUN_DIR"` before driving any recipe.
- Never point commands at `~/.config/flipper-agent-bridge` or port `8420`.
- Keep all proof artifacts in `$EVIDENCE_DIR` (`/tmp/flipper-verify-evidence/<run_id>/`).

## Driving conventions

- Start every recipe from a fresh `harness.py start` instance unless the recipe explicitly chains steps.
- Run CLI commands through `harness.py cli "$RUN_DIR" -- <subcommand>`.
- Inject physical Flipper responses through `harness.py device "$RUN_DIR" ...`.
- Inspect Flipper wire messages through `harness.py frames "$RUN_DIR"`.
- Run `harness.py stop "$RUN_DIR"` after every run, including failed runs. Confirm proof files remain in `$EVIDENCE_DIR`.

## Proof and skip reporting

- Capture command, stdout, stderr, exit code, and a second read-only view (`status --json`, `frames`, or on-disk file in `$RUN_DIR/home/`).
- Report any entry point not exercised (for example physical BLE radio or real Flipper LCD) explicitly; never count a stand-in run as physical-hardware proof.

## Feature entry contract

Each feature file has an H1 title, a one-paragraph summary, and four H2 sections in order: `Sub-features`, `How to get to it (user POV)`, `Driving it with harness.py`, and `Gotchas`.

## Features

- [Sessions and notifications](./sessions-and-notify.md) — `notify`, `status --json`, `remove`, wire frames, and `sessions.json` persistence.
- [Questions and input guard](./questions-and-guard.md) — `ask`, Flipper button reply, and refusing injected presses while a question is open.
- [Link pause and resume](./link-pause-resume.md) — `disconnect`, `connect`, Flipper-initiated pause, and `paused` file persistence.
- [MCP HTTP server and security](./mcp-http-and-security.md) — streamable-HTTP tool calls, Host/Origin browser protection, and `/ext` write restrictions.
- [Hooks and uninstall guard](./hooks-and-uninstall.md) — Claude Code / Cursor hook stdin->stdout pipeline and `uninstalled` respawn prevention.
