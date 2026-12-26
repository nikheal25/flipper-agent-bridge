---
title: Let an agent show its status
sidebar_label: Let an agent show its status
description: Codex and other AI agents can show their own row on the Flipper and make it buzz when they finish. Claude Code, Cursor and pi do this by themselves after setup.
---

# Let an agent show its status

Sessions of Claude Code, Cursor and pi show on the Flipper by themselves after setup. Sessions of Codex and other AI agents do not. This page shows how to tell such an agent to send its status with the tool **flipper_notify**. The agent then has its own row on the Flipper, and the Flipper alerts you when the agent is done, failed or waits for you.

If you use only Claude Code, Cursor or pi, you need only the section [Alert the user](#alert-the-user).

## Before you begin

Install the bridge (Flipper Agent Bridge) with the [Quickstart](getting-started.md). Turn on the Flipper and its Bluetooth, and keep the Flipper near your computer. Then give the agent the Flipper tools once: [add the MCP server to Codex](mcp.md#codex) or [to another agent](mcp.md#other-agents).

## Show a row for the agent

Put the instruction in the project instructions, a file that the agent reads at every start.

1. Add this text to the project instructions. For Codex, that is the file AGENTS.md in your project. For another agent, use the file that its documentation names, and replace the name codex.

   ```text title="Project instructions"
   Use the Flipper tools with the agent name codex and the name of this folder as the project. When you start a task, call flipper_notify with the state running. When you finish, call it with the state done and a short answer. If you need something from me, use the state idle and say what you need. If you cannot finish, use the state failed.
   ```

2. Start a new session of the agent and give it a task. If the agent asks for permission to use flipper_notify, allow it.
3. The bridge opens the Agent Bridge app on the Flipper, and the agent has a row with the title that it sent. When the agent finishes, the row shows **Done**.

If the row does not appear, check these causes.

| Cause | Fix |
|---|---|
| **The agent did not call the tool** | Tell it directly: "Call flipper_notify now with the state running." If a row appears, check that the text is in the correct file, and start a new session. If no row appears, check the next two causes. |
| **The agent has no Flipper tools** | See [MCP server, Troubleshooting](mcp.md#troubleshooting). |
| **The Flipper is not connected** | See [Bluetooth connection](troubleshooting.md#bluetooth-connection). |

## States that the agent can send

Press **OK** on the row to open its details, which include the Feed and Stats tabs.

| The agent sends | The Flipper shows |
|---|---|
| **State running**, with a title | The title, without an alert. |
| **State done**, with its answer | Done, with light, a short buzz and sound. The Feed tab shows the answer. |
| **State failed** | Failed, with light, a long buzz and sound. |
| **State idle**, when it waits for you | Idle, with light, buzz and sound. |
| **The model and its context use**, if you ask for them | Both on the Stats tab. |

To change these alerts, see [Alerts](settings/alerts.md).

The bridge cuts text that is too long: the agent name and the model after 12 characters, the project after 24, the title after 60 and the answer after 600.

## Remove the row

The row keeps the last state that the agent sent. The bridge removes it after six hours without an update. To remove it sooner, tell the agent to call **flipper_end_session**, or run this command with the name of the agent and of your project folder:

```sh
flipper-bridge remove --agent codex --project my-app
```

The Flipper holds **eight rows** in total. A ninth session replaces the oldest.

## Alert the user

The tool **flipper_alert** makes the Flipper blink, buzz and beep. Unlike flipper_notify, it shows no row or text. Claude Code and pi can use it after setup. For Cursor, first [add the MCP server to Cursor](mcp.md#cursor). Tell the agent when to alert you:

```text title="Prompt"
Run all the tests. When they end, call flipper_alert.
```

The [settings](settings.md) on the Flipper do not change this alert.

## Send a status from a script

A script or a terminal can also show a message on a row. The state is idle, running, done or failed. Without a state, it is running. The agent and the project name the row.

```sh
flipper-bridge notify "Build done" "All tests pass" --state done --agent build --project my-app
```

## Next steps

<Cards>
  <Card title="Let an agent ask you a question" href="/docs/usage/ask-a-question" img="question.png">An agent shows a question on the Flipper and waits for your answer.</Card>
  <Card title="Supported agents" href="/docs/usage/supported-agents" icon="plug">The differences between Claude Code, Cursor, pi and other agents.</Card>
</Cards>
