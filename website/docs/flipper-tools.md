---
title: Flipper tools for agents
sidebar_label: Flipper tools for agents
slug: /flipper-tools
description: Your agent can ask you a question on the Flipper, open the Flipper's apps and use the SD card.
---

# Flipper tools for agents

The bridge (Flipper Agent Bridge, the program on your computer) gives an AI agent **20 tools** to use your Flipper. Tell the agent in a prompt what you want, and it uses the tools. For example, it can ask you a question on the Flipper, or find the frequency of a radio remote.

## Before you begin

Install the bridge with the [Quickstart](usage/getting-started.md). Turn on the Flipper and its Bluetooth, and keep the Flipper near your computer. The agent must have the tools:

| Your agent | What you must do |
|---|---|
| **Claude Code or pi** | Nothing. The setup command in the Quickstart added the tools. |
| **Cursor, Codex or another agent** | Add the bridge's MCP server once. It gives the agent the tools. Follow the steps for your agent: [Cursor](usage/mcp.md#cursor), [Codex](usage/mcp.md#codex), [other agents](usage/mcp.md#other-agents). |

To check that the agent has the tools, give it this prompt:

```text title="Prompt"
Call flipper_alert.
```

The Flipper blinks, buzzes and beeps. If nothing happens, see [Troubleshooting](usage/mcp.md#troubleshooting).

## What an agent can do

An agent can ask questions, show its status, control Flipper apps, use the SD card, and identify signals and cards.

<FeatureCards group="tools" />

An agent can also start a saved agent task, send an infrared signal and wait for an NFC tap. You must first set up these features: see [Launch, infrared and NFC](launch-infrared-nfc.md). For the tool names, see [Available tools](usage/mcp.md#available-tools). You choose the light, buzz and sound of alerts in [Settings](usage/settings.md).

## Permissions and safety

The bridge does not ask you before it runs a tool. The permission settings of your agent decide whether the agent asks first.

:::warning
When an agent presses a button in a Flipper app, the Flipper can send a radio signal or write a card. Read [Safety](usage/drive-flipper-apps.md#safety) before you let an agent control apps.
:::
