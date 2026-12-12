---
title: Other agents (MCP)
sidebar_label: Other agents (MCP)
description: Let any MCP agent show a row, ask you a question, or use the Flipper.
---

# Other agents (MCP)

Any agent that speaks MCP can use the Flipper: show a row, ask you a question, take a screenshot. `flipper-bridge setup` already adds it to Claude Code and pi. For any other agent, add this one server:

```text
http://127.0.0.1:8420/mcp
```

It runs on your computer only, while the daemon runs.

## Add it to an agent

Cursor, in `~/.cursor/mcp.json`:

```json
{"mcpServers": {"flipper": {"url": "http://127.0.0.1:8420/mcp"}}}
```

Codex, in `~/.codex/config.toml`:

```toml
[mcp_servers.flipper]
url = "http://127.0.0.1:8420/mcp"
```

An agent that can only start a command uses `flipper-bridge-mcp` instead:

```json
{"mcpServers": {"flipper": {"command": "flipper-bridge-mcp"}}}
```

## Try it

Ask the agent: "Call flipper_ask and ask me on the Flipper whether to commit." The question shows on the Flipper, and the agent gets your answer.

## What the agent can do

| Tools | Do |
|---|---|
| `flipper_notify`, `flipper_end_session` | Show and update its row, and remove it. |
| `flipper_ask` | Ask you a question with up to 4 options. |
| `flipper_status`, `flipper_ping` | Check the link. |
| `flipper_alert`, `flipper_screenshot` | Buzz or blink, and see the screen. |
| `flipper_launch_list`, `flipper_launch_run` | Start a saved [launch template](launch-and-schedule.md). |
| `flipper_ir_send`, `flipper_ir_remotes`, `flipper_nfc_wait_tap`, `flipper_tags` | [Infrared](infrared.md) and [NFC](nfc.md). |
| `flipper_open_app`, `flipper_press`, `flipper_close_app`, `flipper_ls`, `flipper_read_file`, `flipper_write_file`, `flipper_device_log` | Drive the Flipper and its SD card. |

Arguments and results: [MCP tools](../reference/mcp-tools.md). To use another port, set `FZ_MCP_PORT` for the daemon.
