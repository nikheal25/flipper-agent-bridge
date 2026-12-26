---
title: MCP server
sidebar_label: MCP server
description: The bridge's MCP server gives an AI agent 20 tools to use the Flipper. Setup adds the server to Claude Code and pi. For Cursor, Codex and other agents, you add one server address.
---

# MCP server

**Do you need to add this server? For Claude Code and pi, no.** The setup command in the [Quickstart](getting-started.md) already added it. **For Codex and other agents, yes. For Cursor, only if you want Cursor to use the tools.** You add it once, by hand.

MCP (Model Context Protocol) is the standard way to give tools to an AI agent. This server runs on your computer and gives an agent **20 tools** to use the Flipper.

| Your agent | After setup | What you must do |
|---|---|---|
| **Claude Code, pi** | Sessions show on the Flipper, and the agent has the tools. | Nothing. |
| **Cursor** | Sessions show on the Flipper. Cursor does not have the tools. | [Add the server](#cursor) if you want the tools. |
| **Codex** | Sessions do not show, and Codex does not have the tools. | [Add the server](#codex). |
| **Another agent** | The same as Codex. | [Add the server](#other-agents). |

Codex and other agents show on the Flipper only when they send their status. After you add the server, [put this instruction in your project once](agent-status.md#show-a-row-for-the-agent).

## Before you begin

Install the bridge with the [Quickstart](getting-started.md). The server is part of the daemon, the bridge's background program. Setup starts it. To check that it runs, use this command:

```sh
flipper-bridge status
```

If the output shows **daemon: not running**, start the daemon:

```sh
flipper-bridge connect
```

:::warning
The server has no password. Any program on your computer can call it. Other computers on the network cannot reach it.
:::

## Claude Code and pi

Setup added the server under the name flipper. To see it, run the command for your agent:

```sh title="Claude Code"
claude mcp get flipper
```

```sh title="pi"
pi mcp list
```

If the server is not there, run setup again. This is necessary if you installed the agent after the bridge.

```sh
flipper-bridge setup
```

If you do not want the Flipper tools in Claude Code and pi, run setup with this option. It does not remove a server that is already there.

```sh
flipper-bridge setup --no-mcp
```

## Add the server to another agent

Add the server address to the configuration file of the agent. If the file does not exist, create it. Then restart the agent. This is the address:

```text title="Server address"
http://127.0.0.1:8420/mcp
```

### Cursor

Add this entry to Cursor's configuration file. If the file already has an mcpServers section, keep it and add only the flipper entry inside that section.

```json title="~/.cursor/mcp.json"
{"mcpServers": {"flipper": {"url": "http://127.0.0.1:8420/mcp"}}}
```

### Codex

Add these lines to the Codex configuration file. The last line gives you enough time to answer a question on the Flipper.

```toml title="~/.codex/config.toml"
[mcp_servers.flipper]
url = "http://127.0.0.1:8420/mcp"
tool_timeout_sec = 180
```

### Other agents

Look for "MCP servers" in the documentation of your agent. It tells you where the configuration file is and which format it has. There are two ways to connect:

| The documentation says that the agent supports | Add |
|---|---|
| **HTTP servers** (also called remote, URL or streamable HTTP) | The server address. Use this way if you can. |
| **Only stdio servers** (also called local or command) | The program flipper-bridge-mcp, which was installed with the bridge. The agent starts this program, and the program sends each tool call to the daemon. |

Many agents use this format for the program:

```json title="MCP configuration"
{"mcpServers": {"flipper": {"command": "flipper-bridge-mcp"}}}
```

If the agent cannot find the program, put its full path in the entry. The command below shows the path. If your agent has a time limit for tools, set it to more than 2 minutes, because a question waits 2 minutes for your answer.

```sh
which flipper-bridge-mcp
```

## Check the connection

The Flipper must be on and near your computer. If you added the server by hand, restart the agent first. Then give the agent this prompt:

```text title="Prompt"
Call flipper_ask and ask me on the Flipper "Commit the changes?", with the options "Commit and push", "Commit only" and "Not yet". This is a test: tell me my answer and do not commit.
```

If the agent asks for permission to use the tool, allow it. The Flipper buzzes and shows the question. Select an option with **Up** or **Down** and press **OK**. The agent then tells you your answer. If the Flipper shows no question, see [Troubleshooting](#troubleshooting).

<Screen src="/img/question.png" alt="A question on the Flipper: Commit the screen.., with the options Commit and push, Commit only and Not yet" caption="A question that an agent asks with the tool flipper_ask." />

## Available tools

The agent gets the description and the arguments of each tool from the server, so you do not need to know them. Tell the agent to give its name and the project folder to flipper_notify, flipper_ask and flipper_end_session. These tools then use the row of that agent and project.

| The agent can | Tools | Page |
|---|---|---|
| **Ask you a question** | flipper_ask | [Let an agent ask you a question](ask-a-question.md) |
| **Show its session as a row on the Flipper, and make the Flipper buzz** | flipper_notify, flipper_end_session, flipper_alert | [Let an agent show its status](agent-status.md) |
| **Open the Flipper's apps and press buttons** | flipper_open_app, flipper_press, flipper_screenshot, flipper_close_app | [Let an agent control Flipper apps](drive-flipper-apps.md) |
| **Read and write the SD card** | flipper_ls, flipper_read_file, flipper_write_file | [SD card files](drive-flipper-apps.md#sd-card-files) |
| **Identify signals and cards** | The app tools above | [Identify signals and cards](sense.md) |
| **Start a launch template** (a saved agent, folder and prompt) | flipper_launch_list, flipper_launch_run | [Launch and schedule agents](launch-and-schedule.md) |
| **Send an infrared signal** that you set up before | flipper_ir_send, flipper_ir_remotes | [Infrared status light and TV remote](infrared.md) |
| **Wait for an NFC tap** | flipper_nfc_wait_tap, flipper_tags | [NFC tags and badge](nfc.md) |
| **Check the connection** and measure its delay | flipper_status, flipper_ping | [Bluetooth connection](troubleshooting.md#bluetooth-connection) |
| **Read the log of the Flipper app** | flipper_device_log | [Flipper problems](troubleshooting.md#flipper-problems) |

## Troubleshooting

The tools need the daemon and a Bluetooth connection to the Flipper.

| Problem | Fix |
|---|---|
| **The agent does not have the Flipper tools** | In Claude Code or pi, run setup again. In another agent, check the entry in the configuration file. Then restart the agent. |
| **The agent shows "Connection refused"** | The daemon does not run. [Start it](#before-you-begin). If it stops again, see [The port is in use](#the-port-is-in-use). |
| **A tool returns an error** | The error text gives the reason. For a connection error, see [Bluetooth connection](troubleshooting.md#bluetooth-connection). |
| **The question is not on the Flipper** | See [When the question is not shown](ask-a-question.md#when-the-question-is-not-shown). |

### The port is in use

If another program uses port 8420, the daemon stops, and the Flipper shows no new updates. The daemon's log then contains "port 8420 busy". These commands show the log and the program that uses the port:

```sh
flipper-bridge log
lsof -nP -iTCP:8420 -sTCP:LISTEN
```

Stop the other program. On macOS, the daemon then starts again by itself. On Linux, run the connect command above.

If you cannot stop the other program, use another port. Run these commands, but skip the first one on Linux. It removes the macOS login service, which ignores the port variable:

```sh
flipper-bridge daemon uninstall
export FZ_MCP_PORT=8421
flipper-bridge connect
```

Add the export line to your shell's startup file, and change the port in the server address of each agent.

## Remove the server

The [uninstall command](install.md#uninstall) removes the server from Claude Code and pi. If you added the server to another agent, delete the flipper entry from that agent's configuration file.
