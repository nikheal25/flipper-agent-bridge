---
title: Agent sessions
sidebar_label: Agent sessions
slug: /agent-sessions
description: See your Claude Code, Cursor and pi sessions on the Flipper, answer Claude Code permission prompts and send saved messages.
---

# Agent sessions

An **agent session** is one running conversation with an AI agent, such as Claude Code, Cursor or pi. The Agent Bridge app on the Flipper shows each session as one row. Select a row and press **OK** to see what the agent does. You can also answer Claude Code's permission prompts and send the agent a saved message, a short text such as "Run the tests" that you select on the Flipper.

## Before you begin

Install the bridge (Flipper Agent Bridge) with the [Quickstart](usage/getting-started.md). Turn on the Flipper and its Bluetooth, and keep the Flipper near your computer. The bridge connects by itself.

## See your first session

Start a **new** agent session as usual. A session that was open before you installed the bridge does not show. The Agent Bridge app opens by itself on the Flipper. Its top line shows **Agents** and the number of sessions, and each session has a row. If no row appears, see [Troubleshooting](usage/troubleshooting.md#session-rows).

## What you can do

You do all of this with the Flipper's buttons.

<FeatureCards group="agents" />

## What works with each agent

The setup command in the Quickstart connects these three agents. Some features differ.

| Feature | Claude Code | Cursor | pi |
|---|---|---|---|
| **Session row, tool calls, files and git changes** | Yes | Yes | Yes |
| **Saved messages** | Yes | Yes | Yes |
| **Permission prompts on the Flipper** | Yes | No, answer in Cursor | pi has none of its own. Answer a prompt from a pi extension in pi. |
| **Subagents** (helper agents that the agent starts) | Yes | Yes | No |
| **Plan usage** (how much of your subscription limit is used) | Yes | No | No |

Other agents, such as Codex, show a row only after you add the bridge's [MCP server](usage/mcp.md) to them. See [Supported agents](usage/supported-agents.md).
