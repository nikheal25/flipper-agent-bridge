---
title: Let an agent ask you a question
sidebar_label: Let an agent ask you a question
description: Your AI agent shows a question with up to four options on the Flipper and waits. You pick an option with the Flipper's buttons, and the agent continues with your answer.
---

# Let an agent ask you a question

Your AI agent can ask **you** a question on the Flipper. The agent writes the question and up to four options, and then it waits. You select an option with the Flipper's buttons, and the agent continues with your answer. For example, when you are away from the keyboard, the agent can ask whether to commit its work.

The agent asks only when you tell it to, in a prompt or in your project instructions (a file that the agent reads when it starts). It uses a tool named **flipper_ask**, one of the [Flipper tools for agents](../flipper-tools.md). You can answer only on the Flipper, not in the terminal.

<Screen src="/img/question.png" alt="A question on the Flipper: Commit the screen.., with the options Commit and push, Commit only and Not yet" caption="A question from an agent, with three options." />

:::info This is not a permission prompt
Claude Code shows a permission prompt by itself when it needs your permission to run a tool. You answer Allow or Deny, on the Flipper or in the terminal. See [Answer permission prompts](questions.md).
:::

## Before you begin

Install the bridge (Flipper Agent Bridge) with the [Quickstart](getting-started.md). Turn on the Flipper and its Bluetooth, and keep the Flipper near your computer. Your agent must have the Flipper tools:

| Your agent | What you must do |
|---|---|
| **Claude Code or pi** | Nothing. The setup command in the Quickstart added the tools. |
| **Cursor** | [Add the MCP server to Cursor](mcp.md#cursor) once. |
| **Codex** | [Add the MCP server to Codex](mcp.md#codex) once. |
| **Another agent** | [Add the MCP server to your agent](mcp.md#other-agents) once. |

## Ask a question

This test shows a question with three options.

1. Give the agent this prompt:

   ```text title="Prompt"
   Call flipper_ask and ask me on the Flipper "Commit the changes?", with the options "Commit and push", "Commit only" and "Not yet". This is a test: tell me my answer and do not commit.
   ```

2. If the agent asks for permission to use flipper_ask, allow it on your computer. Claude Code also shows this prompt on the Flipper, and you can allow it there. To allow the tool permanently in Claude Code, run /permissions and add the allow rule **mcp\_\_flipper\_\_flipper_ask**.
3. The Flipper buzzes and shows the question. Press **Up** or **Down** to select an option. To scroll a long text, press **Left** or **Right**. Then press **OK**.
4. The agent tells you which option you selected.

If the agent says that it has no such tool, see [MCP server](mcp.md#troubleshooting). If the Flipper shows nothing, see [When the question is not shown](#when-the-question-is-not-shown).

## Answers that the agent gets

The agent waits 2 minutes for your answer. To change this time, add a sentence such as "Wait 10 minutes for my answer" to your prompt. The bridge has no maximum, but your agent can have its own time limit for tools. For Codex, the [server entry](mcp.md#codex) sets this limit to 180 seconds.

| You | The agent gets |
|---|---|
| Press **OK** on an option | That option. |
| Press **Back** | No answer: you dismissed the question. |
| Do nothing for 2 minutes | No answer: the question timed out. |

Without an answer, the agent decides what to do next. So say in your prompt what to do then.

## Ask at the end of each task

To make the agent ask each time, put the instruction in your project instructions. For Claude Code, that is the file CLAUDE.md in your project. For Codex and pi, it is AGENTS.md. For example:

```text title="Project instructions"
When the work is done, call flipper_ask with the title "Commit the changes?" and the options "Commit and push", "Commit only" and "Not yet". Do what I pick. If I do not answer, do not commit.
```

## Ask from a script

A script can ask a question too. The command waits 120 seconds, or the time that you set, and prints the answer as JSON. Its exit code is 0 if you select an option and 3 if you do not. Any other code means an error.

```sh
flipper-bridge ask "Deploy?" --opts "Yes|No" --body "Version 2 to production" --timeout 300 --agent build --project my-app
```

## When the question is not shown

The bridge opens the Agent Bridge app on the Flipper when a question arrives. If the Flipper cannot show the question, the agent gets the reason.

| Case | What happens |
|---|---|
| **An agent [controls another Flipper app](drive-flipper-apps.md)** | The question does not show. Tell the agent to close the app and ask again. |
| **You use another Flipper app yourself** | The bridge tries to close it with a long **Back** press. If the app stays open, the agent gets an error. Close the app and tell the agent to ask again. |
| **You turned the Bluetooth connection off** | The question does not show. To turn the connection on, see [Turn off the connection](settings/disconnect.md). |
| **The Flipper is off or too far away** | The bridge searches for the Flipper. This can take about 40 seconds. Then the agent gets an error. See [Bluetooth connection](troubleshooting.md#bluetooth-connection). |
| **A question is already open** | The new question replaces it. You can no longer answer the first one. |

## Limits

The bridge cuts text that is too long: an option after 24 characters, the title after 60 and the detail text below the title after 600.

## Next steps

<Cards>
  <Card title="Answer permission prompts" href="/docs/usage/questions" img="permission.png">Allow or deny a tool that Claude Code wants to run.</Card>
  <Card title="Let an agent show its status" href="/docs/usage/agent-status" icon="bell">Codex and other agents show their own row on the Flipper.</Card>
  <Card title="Settings" href="/docs/usage/settings" img="settings-alerts.png">Choose the light, buzz and sound for a question.</Card>
</Cards>
