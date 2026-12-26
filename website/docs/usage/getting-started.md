---
title: Quickstart
sidebar_label: Quickstart
slug: /quickstart
description: Install Flipper Agent Bridge, see your first agent session on the Flipper Zero and answer a permission prompt with its buttons, in about five minutes.
---

# Quickstart

Flipper Agent Bridge (the bridge) shows your AI coding agents on a Flipper Zero. Each running conversation (session) with Claude Code, Cursor or pi has one row on the Flipper. The Flipper buzzes when an agent finishes or fails. With Claude Code, you can also answer permission prompts with the Flipper's buttons.

<Screen src="/img/home-list.png" alt="The home screen on the Flipper: Agents 6, one Claude row and three Cursor rows, each with a state icon, the project and the tool that it runs" caption="The home screen of the Agent Bridge app: one row for each session." />

## Before you begin

Check this list first.

| You need | Notes |
|---|---|
| **A Flipper Zero** | Turned on, Bluetooth on, official firmware 1.5.x, a microSD card. Close the Flipper phone app on your phone, because the Flipper accepts only one connection. |
| **A computer with Bluetooth** | Built and tested on macOS. Linux is untested. The bridge does not run on Windows. |
| **[uv](https://docs.astral.sh/uv/) and [git](https://git-scm.com/)** | git downloads the bridge. uv installs Python and the bridge. |
| **An AI agent** | Claude Code, Cursor or pi. These steps are for these three agents. For Codex and other agents, see [Supported agents](supported-agents.md). |

## Step 1: Install the bridge {#install}

Keep the Flipper near your computer. Run these four commands in a terminal. The last command is setup. It connects your agents and puts the Agent Bridge app on the Flipper.

```sh
git clone https://github.com/nikheal25/flipper-agent-bridge.git
cd flipper-agent-bridge
uv tool install .
flipper-bridge setup
```

:::info The first time
When macOS asks, **allow Bluetooth**. When the Flipper shows a pairing code, press **OK** on the Flipper.
:::

Setup can take a minute to connect to the Flipper. At the end, it prints "Setup complete". If a step fails, setup prints the reason. Correct the problem and run setup again. For what setup installs, and how to update or uninstall, see [Install](install.md).

### Check that setup worked

Run this command. The Flipper buzzes and shows "Hello" for 6 seconds.

```sh
flipper-bridge test
```

If the Flipper does not show "Hello", see [Troubleshooting](troubleshooting.md).

## Step 2: Start an agent session

Start a **new** agent session. For example, start Claude Code in a project folder:

```sh
claude
```

The Agent Bridge app opens on the Flipper by itself and shows a row for the session. Give the agent a task. The row shows the tool that the agent runs, then **Done**.

:::warning Sessions that were already open
A session that was open before setup does not appear on the Flipper. Close it and start a new one.
:::

If a new session has no row, see [Session rows](troubleshooting.md#session-rows).

## Step 3: Answer a permission prompt

This step is for **Claude Code**. Cursor asks for permission only in Cursor. pi has no permission prompts of its own, and a prompt from a pi extension shows only in pi. A permission prompt is the question that Claude Code asks before it runs a tool, such as a command or a file edit.

Give Claude Code a task that needs your permission, such as this prompt:

```text title="Prompt"
Create a file named hello.txt that contains the word hello.
```

The Flipper buzzes and shows the prompt. Press **Up** or **Down** to select **Allow**, then press **OK**. Claude Code then creates hello.txt.

<Screen src="/img/permission.png" alt="A permission prompt on the Flipper: Allow Bash? with the command, and the options Allow and Deny" caption="A permission prompt for a command. Your prompt can name a different tool." />

The same prompt shows in the terminal. You can answer in either place, and the first answer wins. If Claude Code creates the file without asking, its settings already allow the tool. To get a prompt, use the default permission mode and remove the rule for that tool with the Claude Code command **/permissions**. If the prompt shows only in the terminal, see [Permission prompts](troubleshooting.md#permission-prompts).

## Step 4: Let the agent ask you a question

This step is optional. An agent can also ask you its own question on the Flipper, with a tool named flipper_ask. Setup gave this tool to **Claude Code and pi**. For Cursor or Codex, first add the [MCP server](mcp.md). That page has the lines to copy.

Give the agent this prompt:

```text title="Prompt"
Call flipper_ask and ask me on the Flipper whether to commit, with the options Commit and push, Commit only and Not yet. This is a test: do not commit anything.
```

If the agent asks for permission to use the tool, allow it. The Flipper then shows the question. Select an option and press **OK**. The agent then tells you which option you selected. If no question shows, see [When the question is not shown](ask-a-question.md#when-the-question-is-not-shown).

<Screen src="/img/question.png" alt="A question on the Flipper: Commit the screen.., with the options Commit and push, Commit only and Not yet" caption="A question from an agent, with three options." />

## Next steps

Read one of these pages next.

<Cards>
  <Card title="Install" href="/docs/usage/install" icon="plug">Requirements, what setup installs, update and uninstall.</Card>
  <Card title="View sessions on the Flipper" href="/docs/usage/the-screen" img="tab-now.png">What the Flipper shows, and what each button does.</Card>
  <Card title="Answer permission prompts" href="/docs/usage/questions" img="permission.png">Allow or deny a Claude Code tool on the Flipper or in the terminal.</Card>
</Cards>
