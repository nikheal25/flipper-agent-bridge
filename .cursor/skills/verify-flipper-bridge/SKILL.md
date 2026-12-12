---
name: verify-flipper-bridge
description: "Drive the real flipper-agent-bridge daemon, CLI, hooks, and HTTP MCP server in an isolated sandbox and capture proof artifacts. Use when proving behavior changes to bridge/, CLI subcommands, hooks, MCP tools, or daemon state."
---

# Verify flipper-agent-bridge

Drives the real `bridge.daemon.Daemon` (Unix socket `bridge.sock`, streamable-HTTP MCP server with Host/Origin middleware, `sessions.json`, `paused`, `daemon.log`), real `./flipper-bridge` CLI subprocesses, real hook entry points, and real HTTP MCP calls inside a disposable `FZ_HOME` and ephemeral `FZ_MCP_PORT`. Only the BLE radio boundary (`rpc.Flipper.connect`) is stood in by a recording Flipper that logs every `App.DataExchange` frame and accepts simulated Flipper button/pause events.

**Never** drive the user's live `~/.config/flipper-agent-bridge`, port `8420`, `~/Library/LaunchAgents/com.flipper-agent-bridge.daemon.plist`, `~/.claude/settings.json`, or `~/.cursor/hooks.json` during verification. Two verification runs can safely run side by side because each run gets its own `/tmp/flipper-verify-run/<run_id>` and free loopback port.

Read [`features/README.md`](features/README.md) before driving a feature.

## Launch

Start an isolated daemon instance (prints JSON with `run_dir`, `home`, `port`, `mcp_url`, `evidence_dir`, `pid`):

```sh
RUN_META=$(.cursor/skills/verify-flipper-bridge/scripts/harness.py start)
RUN_DIR=$(echo "$RUN_META" | python3 -c "import sys,json; print(json.load(sys.stdin)['run_dir'])")
EVIDENCE_DIR=$(echo "$RUN_META" | python3 -c "import sys,json; print(json.load(sys.stdin)['evidence_dir'])")
MCP_URL=$(echo "$RUN_META" | python3 -c "import sys,json; print(json.load(sys.stdin)['mcp_url'])")
```

Readiness is confirmed by `harness.py start` before returning: `bridge.sock` exists, `daemon.pid` is written, and the HTTP MCP port accepts TCP connections. Also verify the C host tests when `fap/` changed:

```sh
fap/tests/run.sh
```

## Doctor

Run this read-only check before driving any feature and whenever anything looks off:

```sh
.cursor/skills/verify-flipper-bridge/scripts/harness.py doctor "$RUN_DIR"
```

Doctor exits `0` only when all seven checks pass: daemon PID alive, `daemon.pid` matches recorded PID, `FZ_HOME` mode is `0700`, `bridge.sock` mode is `0600`, `./flipper-bridge status --json` exits `0` and reports the same PID, and the HTTP MCP server rejects an unauthorized browser `Origin` (`403` / `421`).

## Drive

Run any CLI command through the harness (automatically injects `FZ_HOME`, `FZ_CONFIG`, `FZ_MCP_PORT`):

```sh
.cursor/skills/verify-flipper-bridge/scripts/harness.py cli "$RUN_DIR" -- notify "Build done" --state done --agent claude --project demo
.cursor/skills/verify-flipper-bridge/scripts/harness.py cli "$RUN_DIR" -- status --json
```

Simulate physical Flipper events (answering an open question, confirming Disconnect on the Flipper, or closing the Flipper app):

```sh
.cursor/skills/verify-flipper-bridge/scripts/harness.py device "$RUN_DIR" reply --field id=req_123456 --field index=0 --field label=Yes
.cursor/skills/verify-flipper-bridge/scripts/harness.py device "$RUN_DIR" pause
.cursor/skills/verify-flipper-bridge/scripts/harness.py device "$RUN_DIR" app-closed
```

Inspect every wire frame the daemon sent across the BLE boundary:

```sh
.cursor/skills/verify-flipper-bridge/scripts/harness.py frames "$RUN_DIR"
```

For raw HTTP MCP or hook stdin/stdout calls, load `FZ_HOME`, `FZ_CONFIG`, `FZ_MCP_PORT`, and `MCP_URL` from `"$RUN_DIR/run.json"` (never hardcode port `8420`).

## Evidence

Save all proof artifacts under `$EVIDENCE_DIR` (`/tmp/flipper-verify-evidence/<run_id>/`), which is separate from `$RUN_DIR` and **survives cleanup**.

Proof standards:
- Exercise the real user entry point (`./flipper-bridge ...`, `curl` to `$MCP_URL`, or piping real JSON into `python -m bridge.hooks_cursor` / `./flipper-bridge hook`), never internal Python setters.
- Capture both the action and the resulting observable state: CLI stdout/stderr + exit code, second read-only view (`status --json`), on-disk side effects (`$RUN_DIR/home/sessions.json`, `$RUN_DIR/home/paused`, `$RUN_DIR/home/daemon.log`), and recorded Flipper wire frames (`harness.py frames "$RUN_DIR"`).
- Record the feature ID and entry point in each saved artifact file.
- When proving with the BLE boundary stand-in, state clearly that BLE radio pairing/advertising and physical Flipper display rendering were not exercised.

## Cleanup

Always tear down after every run (including failed runs):

```sh
.cursor/skills/verify-flipper-bridge/scripts/harness.py stop "$RUN_DIR"
```

`stop` sends `SIGTERM` (then `SIGKILL` after 5s) **only** to the daemon PID recorded in `"$RUN_DIR/run.json"` — never by process name — removes `"$RUN_DIR"`, and preserves `"$EVIDENCE_DIR"`.

## Helpers

- `.cursor/skills/verify-flipper-bridge/scripts/harness.py` (executable):
  - `harness.py start [--run-id ID] [--port PORT]`
  - `harness.py doctor <run_dir>`
  - `harness.py cli <run_dir> -- <flipper-bridge args...>`
  - `harness.py device <run_dir> reply --field k=v ... | pause | app-closed`
  - `harness.py frames <run_dir> [--tail N]`
  - `harness.py stop <run_dir>`
