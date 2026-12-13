---
title: Other agents (MCP)
sidebar_label: Other agents (MCP)
description: Let any MCP agent show a row, ask you a question, or use the Flipper.
---

# Other agents (MCP)

Any agent that speaks **MCP** (Model Context Protocol) can use the Flipper: show its own row, ask you a question with up to four options, buzz, or take a screenshot. Setup already gives **Claude Code and pi** the Flipper tools. For any other agent, add one server address.

## Add the server to an agent

The server address is:

```text
http://127.0.0.1:8420/mcp
```

It is on your computer only, and it answers while the daemon runs.

### Cursor

Setup already shows Cursor sessions as rows. This step only gives Cursor the Flipper tools, such as **flipper_ask**.

Add this to ~/.cursor/mcp.json:

```json
{"mcpServers": {"flipper": {"url": "http://127.0.0.1:8420/mcp"}}}
```

### Codex

Add this to ~/.codex/config.toml:

```toml
[mcp_servers.flipper]
url = "http://127.0.0.1:8420/mcp"
```

### An agent that can only start a command

Use this command instead of the address:

```json
{"mcpServers": {"flipper": {"command": "flipper-bridge-mcp"}}}
```

## Try it

Restart the agent, then ask it:

```text
Call flipper_ask and ask me on the Flipper whether to commit, with the options Commit and Not yet.
```

The question shows on the Flipper. Pick an option with **OK**, and the agent gets your answer.

## What an agent can do

| Tools | What they do |
|---|---|
| **flipper_notify**, **flipper_end_session** | Show and update the agent's row, and remove it. |
| **flipper_ask** | Ask you a question with up to four options. |
| **flipper_status**, **flipper_ping** | Check the link. |
| **flipper_alert**, **flipper_screenshot** | Buzz or blink, and see the screen. |
| **flipper_launch_list**, **flipper_launch_run** | Start a [launch template](launch-and-schedule.md). |
| **flipper_ir_send**, **flipper_ir_remotes** | Send a mapped [infrared](infrared.md) signal. |
| **flipper_nfc_wait_tap**, **flipper_tags** | Wait for an [NFC](nfc.md) tap. |
| **flipper_open_app**, **flipper_press**, **flipper_close_app** | Open another Flipper app and press its buttons. |
| **flipper_ls**, **flipper_read_file**, **flipper_write_file**, **flipper_device_log** | Read and write the Flipper's SD card. |

Each tool's arguments and results are in [MCP tools](../reference/mcp-tools.md).

:::note
An agent should pass its own name and the project folder's name on every call, so its row is named right.
:::

:::warning
The server has no password. Any program on your computer can call it. It never listens to the network.
:::
