---
title: Supported agents
sidebar_label: Supported agents
description: What Claude Code, Cursor and pi each show on the Flipper, and how other agents connect.
---

# Supported agents

Flipper Agent Bridge (the bridge) works with **Claude Code, Cursor and pi**. After you install the bridge and run setup (see the [Quickstart](getting-started.md)), their sessions show on the Flipper automatically. Each session, which is one running conversation, has its own row on the Flipper's home screen.

## Differences between agents

For all three agents, the Flipper shows the sessions, the project files and the git changes. A turn is one prompt and all the work that the agent does until it stops. Feed, Subs and Stats are tabs of the [session screen](the-screen.md#session-screen), which opens when you select a row.

| | Claude Code | Cursor | pi |
|---|---|---|---|
| **Flipper tools**, which let the agent ask you a question or use the Flipper | Setup adds them | You [add the MCP server](mcp.md#cursor), which provides the tools | Setup adds them |
| **Answer [permission prompts](questions.md) on the Flipper** | Yes, or in the terminal | No, only in Cursor | pi has no permission prompts of its own. A prompt from a pi extension shows only in pi. |
| **The Flipper buzzes when the agent waits for you on the computer** | Yes | No | Yes |
| **The agent gets a [saved message](saved-messages.md)** that you send from the Flipper | When the turn ends | When the turn ends | Within 2 seconds |
| **Feed tab** shows a tool call | When it starts | After it finishes | When it starts |
| **Subs tab** shows the agent's subagents (helper agents) | Yes | Yes | No |
| **Stats tab** | Model, context, cost and plan usage | Model, and context after Cursor summarizes the conversation | Model, context and cost |

Plan usage is the share of your Claude subscription limits that you have used. For Claude Code, cost and plan usage come from the status line that setup adds.

## Other agents

Only Claude Code, Cursor and pi are tested. Codex, Gemini and other AI agents can use the Flipper tools if they support MCP (Model Context Protocol), the standard way to give tools to an AI agent. Do these steps once:

1. Add the bridge's [MCP server](mcp.md) to the agent. That page has the lines to copy.
2. In the agent's project instructions, tell it to [show its status](agent-status.md) on the Flipper. That page has the text to copy. Each new session then gets a row.

You answer the permission prompts of these agents on the computer. They cannot receive saved messages.

## If a session has no row

Start a **new** session. A session that was open before setup does not appear. If you installed the agent after the bridge, run setup again to connect it, then start a new session:

```sh
flipper-bridge setup
```

For other causes, see [Session rows](troubleshooting.md#session-rows).
