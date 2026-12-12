# MCP HTTP server and security

The daemon serves 20 MCP tools over streamable HTTP on `127.0.0.1:<port>/mcp`, enforcing Host/Origin browser protection and restricting SD-card writes away from protected Flipper paths.

## Sub-features

- `mcp-tools-list` answers MCP `tools/list` on valid loopback `Host`.
- `mcp-origin-block` rejects requests carrying a cross-site `Origin` or non-loopback `Host`.
- `mcp-sd-guard` refuses `flipper_write_file` under `/ext/apps`, `/ext/apps_data/agent_bridge`, `/ext/update`, or `/int`.

## How to get to it (user POV)

- Connect an MCP client to `http://127.0.0.1:<port>/mcp` (default `8420`).
- Call `flipper_status`, `flipper_notify`, or `flipper_write_file`.

## Driving it with harness.py

Preconditions:

- `harness.py start` succeeded and `harness.py doctor "$RUN_DIR"` exited `0`.
- Read `PORT` and `MCP_URL` from `"$RUN_DIR/run.json"`.

- **Reject cross-site Origin.** `curl -sS -o "$EVIDENCE_DIR/mcp-evil-origin.txt" -w "%{http_code}" -X POST "$MCP_URL" -H "Origin: https://evil.example" -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" -d '{}'`. HTTP status is `403` or `421`.
- **Reject non-loopback Host.** `curl -sS -o "$EVIDENCE_DIR/mcp-evil-host.txt" -w "%{http_code}" -X POST "$MCP_URL" -H "Host: evil.example:$PORT" -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" -d '{}'`. HTTP status is `421` or `403`.
- **Call valid MCP tool.** Initialize and call `tools/list` and `flipper_status` against `$MCP_URL` with `Accept: application/json, text/event-stream`; save response to `"$EVIDENCE_DIR/mcp-status.json"`. Response lists all 20 `flipper_*` tools and returns `connected`/`sessions`.
- **Verify SD write protection.** Call `flipper_write_file` with `path="/ext/apps/Tools/agent_bridge.fap"`, `text="pwn"`. Response returns an error; `harness.py frames "$RUN_DIR"` contains zero `storage_write` calls.

## Gotchas

- Streamable-HTTP MCP requires `Accept: application/json, text/event-stream`; omitting it returns `406 Not Acceptable`.
- Never hit port `8420` directly — always read `port` from `"$RUN_DIR/run.json"`.
