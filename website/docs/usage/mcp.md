---
title: MCP
sidebar_label: MCP
description: Connect Claude Code, Cursor, Codex, or any MCP client to the daemon.
---

# MCP

The daemon is an MCP server. The two transports, and the fact that HTTP calls `BridgeDevice` in-process, are in [MCP server](../architecture/mcp.md).

The daemon serves MCP over streamable HTTP at `http://127.0.0.1:8420/mcp` while it is running. Any number of clients can connect. There is no authentication.

It listens on `127.0.0.1` only. Change the port with `FZ_MCP_PORT` in the daemon's environment, and use that port in the client config.

The tools are `flipper_status`, `flipper_ping`, `flipper_notify`, `flipper_ask`, `flipper_end_session`, `flipper_alert`, `flipper_screenshot`, `flipper_open_app`, `flipper_press`, `flipper_close_app`, `flipper_ls`, `flipper_read_file`, `flipper_write_file`, `flipper_device_log`, `flipper_launch_list`, `flipper_launch_run`, `flipper_ir_send`, `flipper_ir_remotes`, `flipper_nfc_wait_tap`, and `flipper_tags`. Arguments and return values: [MCP tools](../reference/mcp-tools.md).

Pass `agent` (the product name) and `project` (the folder name) on every call. The tools send no session id, so that pair picks the row: the newest row with the same agent and project, otherwise a row named `agent:project`.

`flipper_notify` from MCP is never quiet. It may open the session screen (by default only when the Flipper shows the home list), and it signals at the device's alert level for its state.

The launch, infrared, and NFC tools exist on both transports.

While the link is off ([`flipper-bridge disconnect`](daemon.md#turn-the-link-off-and-on)), the tools that need the Flipper answer with an error that says `the link is off: run flipper-bridge connect`.

## Claude Code

`flipper-bridge setup` registers the server with Claude Code, unless you pass `--no-mcp`. To do it by hand:

```sh
claude mcp add --transport http --scope user flipper http://127.0.0.1:8420/mcp
claude mcp list
```

Expect a line starting `flipper:` with `http://127.0.0.1:8420/mcp`. Restart Claude Code and ask it to call `flipper_ping`. Expect `{"ms": ...}`.

The hooks do not need this MCP server. They talk to the daemon directly. Add MCP when you want the agent to call `flipper_notify` or `flipper_ask` itself.

## Cursor

Add to `~/.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "flipper": {"url": "http://127.0.0.1:8420/mcp"}
  }
}
```

Cursor's own hooks are separate. [Cursor](cursor.md). The hooks never put a permission question on the Flipper, for this server or any other.

Cursor decides on the computer whether a tool call may run. Each MCP call still shows on the row and in the Feed.

## pi

`flipper-bridge pi install` registers the server with pi (`pi mcp add flipper --url http://127.0.0.1:8420/mcp`), unless you pass `--no-mcp`. [pi](pi.md).

## Codex

Add to `~/.codex/config.toml`:

```toml
[mcp_servers.flipper]
url = "http://127.0.0.1:8420/mcp"
```

The table name and the key for HTTP servers differ between Codex versions. Check the Codex MCP documentation for the version you run. There is no Codex hook adapter yet.

MCP is the way a Codex session gets a row. Use `agent` `codex` so the row shows the Codex mark.

## Any other HTTP client

Point it at `http://127.0.0.1:8420/mcp`, transport "streamable HTTP", no authentication.

## Stdio fallback

For a client that can only spawn a command, the `uv tool` install puts `flipper-bridge-mcp` on your PATH. It proxies every tool call over the Unix socket and starts the daemon if needed.

```sh
# Claude Code
claude mcp add --scope user flipper -- flipper-bridge-mcp
```

A JSON config:

```json
{
  "mcpServers": {
    "flipper": {"command": "flipper-bridge-mcp"}
  }
}
```

From a clone, run the module with the clone's interpreter instead. `PYTHONPATH` matters because the client spawns the command from its own directory, and macOS can hide the venv's `.pth` files so Python 3.12 does not find `bridge` on its own.

```json
{
  "mcpServers": {
    "flipper": {
      "command": "/path/to/flipper-agent-bridge/.venv/bin/python3",
      "args": ["-m", "bridge.mcp_server"],
      "env": {"PYTHONPATH": "/path/to/flipper-agent-bridge"}
    }
  }
}
```

The HTTP endpoint only exists while the daemon runs. Install the [login service](daemon.md#login-service), or start the daemon before the client connects.
