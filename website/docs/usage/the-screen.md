---
title: View sessions on the Flipper
sidebar_label: View sessions on the Flipper
description: The home screen with one row per agent session, and the seven tabs of a session. Every field and button.
---

# View sessions on the Flipper

The Agent Bridge app on the Flipper lists your agent sessions. An agent session is one running conversation with an AI agent: Claude Code, Cursor or pi (a coding agent for the terminal). Each session has one row, which shows whether the agent is working, is done or has failed. Open a row to see the agent's tool calls (the commands and file edits that it runs), its usage and its files.

## Before you begin

Install the bridge (Flipper Agent Bridge) with the [Quickstart](getting-started.md). Turn on the Flipper and its Bluetooth, and keep the Flipper near your computer. When it is connected, the top line of the Agent Bridge app shows **Agents** and a number.

## Open a session

The app opens by itself when an agent session starts.

1. Start a **new** agent session on your computer. A row for it appears on the Flipper. To open the app yourself, select **Apps, Tools, Agent Bridge**.
2. Press **Up** or **Down** to select the row, and press **OK**. The session opens on its first tab, Feed.
3. Press **Left** or **Right** to go to another tab.
4. Press **Back** to return to the list of sessions.

Sessions that were open before you installed the bridge do not appear. If a new session has no row, see [Troubleshooting](troubleshooting.md#session-rows).

## Home screen

The home screen lists the sessions, one row each.

<Screen src="/img/home-list.png" alt="Home screen: Agents 6, one Claude row and three Cursor rows, each with a state icon, the project and the tool it runs" caption="Six sessions. The screen shows four at a time." />

### Header

The top line shows the connection and the number of sessions.

| Field | Meaning |
|---|---|
| **Agents 6** | The number of sessions. |
| **Bluetooth icon** | The computer is connected. If you open the app without a connection, the header shows **Not linked**. |
| **Bell** | A question is open on the Flipper. |
| **silent** | [Silence](settings/silence.md) is on. |

### Rows

The list holds **up to eight sessions**. A ninth session replaces the one with the oldest update. A row disappears when the session ends, or after six hours without an update.

| Field | Meaning |
|---|---|
| **State icon** | The state of the session (table below). |
| **Agent icon** | The agent, such as Claude Code, Cursor or pi. An agent without its own icon has a general icon. |
| **Project** | The name of the folder the session works in. |
| **Tool or state** | While the agent works, the tool that runs now, such as Bash or Edit. At other times, the state. |

A turn is one prompt and everything the agent does until it stops.

| Icon | State | Meaning |
|---|---|---|
| ring | **Idle** | The session waits for you on the computer. |
| spinner | **Working** | The agent is working. |
| bell | **Needs you** | The agent asked a question on the Flipper, such as a Claude Code [permission prompt](questions.md). Press **OK** to answer it. |
| check | **Done** | The turn finished. |
| cross | **Failed** | The turn stopped with an error. |

:::note Questions on the computer
When you must answer on the computer, for example to approve a plan, the row shows **Idle**. The Flipper gives an alert, except for Cursor.
:::

Below the sessions are two more rows. **Launch** starts a new agent from a launch template, which is a saved agent, folder and prompt: see [Launch and schedule agents](launch-and-schedule.md). **Settings** changes the alerts: see [Settings](settings.md).

### Buttons

To close the app from any other screen, hold **Back**.

| Button | Action |
|---|---|
| **Up, Down** | Select a row. |
| **OK** | Open the question of the selected session. If no question is open, open the session. |
| **Left** | Open [Settings](settings.md). |
| **Right** | Open [Launch](launch-and-schedule.md). |
| **Back** | Close the app. It opens again when an agent sends the next update. |

## Session screen

The session screen has seven tabs. If a tab has content, a line shows under its name. The icon at the top right shows the state of the session.

| Tab | Shows |
|---|---|
| [Feed](#agent-tool-calls) | The current tool, the last tool calls and, at the end, the final answer. |
| [Stats](#context-and-plan-usage) | How full the context window is (the text that the model can use at one time), plan usage, cost and model. |
| [Subs](#subagents) | Subagents: the helper agents that the main agent started. |
| [Queue](saved-messages.md) | Saved messages that you can send to the agent. |
| [Files](files-and-diff.md#project-files) | The folder of the session. |
| [Diff](files-and-diff.md#git-changes) | The files with git changes, and each diff. |
| [Info](#session-details) | The agent, the session, the model and the folder. |

| Button | Action |
|---|---|
| **Left, Right** | Go to the previous or next tab. |
| **Up, Down** | Scroll, or select a line. |
| **OK** | On Queue, Files and Diff, open the selected line. On Info, turn **Keep screen on** on or off. On the other tabs, open the session's question. Without a question, nothing happens. |
| **Back** | Return to the home screen. In Files and Diff, **Back** first goes up one level. |

:::note
If an alert such as Done arrives while the home screen is open, its session opens for about **6 seconds**. To stay there, press **Up** or **Down**. To change this, see Open alerts in [Settings, General](settings/general.md).
:::

### Agent tool calls

The Feed tab shows each tool call when it starts, such as a command or a file edit. When the turn ends, the tab shows the first 600 characters of the agent's final answer. For Cursor, the tab shows a tool call after it finishes.

<Screen src="/img/tab-now.png" alt="Feed tab: the tool Bash, 23k output tokens and the last calls" caption="Feed while the agent works." />

| Field | Meaning |
|---|---|
| **Title** | The tool that runs now, such as Bash, or one of the titles in the next table. |
| **Arrow and number** | The output tokens of this turn, such as 23k. |
| **Lines with >** | The last four tool calls. An **x** after the > means that the tool failed. |
| **Lines with \<** | A [saved message](saved-messages.md) that you sent. |
| **Answer** | When the turn ends, the agent's final answer replaces the tool calls. |

When no tool runs, the title shows what happened last.

| Title | Meaning |
|---|---|
| **Session open** | The session started and waits for a task. |
| **New task** | You sent a prompt. The tab shows the start of the prompt. |
| **Message** | The agent received a saved message. |
| **Needs you**, **Has a question**, **Note** | On this tab: the agent waits for you on the computer, or sent you a note. |
| **Answered**, **Dismissed** | You answered or skipped a question on the Flipper. |
| **Compacting** | pi compacts the conversation: it makes a summary to free space in the context window. |
| **Done** | The turn finished. |
| **Failed**, or the name of the error | The turn stopped with an error. |
| **Stopped** | You stopped Cursor or pi. |

### Context and plan usage

The Stats tab shows how much of your Claude plan you used and how full the context window is.

<Screen src="/img/tab-stats.png" alt="Stats tab: Context 30%, Plan 5h 47%, Plan week 13% and the reset times" caption="Stats for a Claude Code session." />

A field appears only when the agent reports its value. Before the first value, the tab shows **No stats yet**. See [Supported agents](supported-agents.md).

| Field | Meaning |
|---|---|
| **Context** | How full the context window is, with a bar. |
| **Plan 5h** | How much of your Claude plan's 5-hour limit you used, with a bar. |
| **5h resets in** | Time until the 5-hour limit resets. |
| **Plan week** | How much of your Claude plan's weekly limit you used, with a bar. |
| **Week resets in** | Time until the weekly limit resets. |
| **Cost** | The cost of the session so far. |
| **Model** | The model the agent uses. |
| **Turns** | The number of turns in the session. |
| **Context tokens** | The number of tokens in the context window. |
| **Turn output** | The number of output tokens in the current or last turn. |

### Subagents

A subagent is a second agent that the main agent starts for one part of the work. The tab name shows how many subagents run, such as **Subs(3)**.

<Screen src="/img/tab-subs.png" alt="Subs tab: Subs(3), 3 running, three general-purpose subagents, and the heading Finished" caption="Subs: three subagents run." />

| Field | Meaning |
|---|---|
| **N running** | The number of subagents that run now, and the names of up to four. |
| **+N more** | N more subagents run, but the tab does not show their names. |
| **none running** | No subagent runs now, but some finished. |
| **none** | No subagents ran in the last hour. pi always shows this. |
| **Finished** | The last three finished subagents and the start of their final answers, newest first. An entry stays for up to one hour. |

### Session details

The Info tab identifies the session. It also has a switch that keeps this session on the screen.

<Screen src="/img/tab-info.png" alt="Info tab: Keep screen on, agent claude, the session key, the model and the folder" caption="Info for a Claude Code session." />

| Field | Meaning |
|---|---|
| **Keep screen on** | Press **OK** to turn it on or off. When it is on, the session stays on the screen and the backlight stays on. The switch turns off when you press **Back**. |
| **Agent** | The name of the agent, such as claude, cursor or pi. |
| **Session** | The agent and the ID of the session. |
| **Model** | The model the agent uses. |
| **Folder** | The path of the folder the session works in. **Folder unknown** means that the agent has not sent the folder yet. |

## Other screens and messages

The app can also show these.

### Alert banner

When an alert buzzes or makes a sound, a banner at the top of the screen shows the event and the project for **3 seconds**. The banner does not show for the session that is already on the screen.

| Button | Action |
|---|---|
| **OK** | Open that session, or its question. |
| **Back** | Close the banner. |
| **Other buttons** | Close the banner and do their normal action. |

To change which alerts show a banner, see the Alert banner row in [Settings, General](settings/general.md).

### No sessions

When the list is empty, the home screen shows one of these messages above the **Launch** and **Settings** rows.

| The screen says | Meaning |
|---|---|
| **No agents yet** | The computer is connected, but no session is open. Start an agent. |
| **The computer connects by itself. If not: Bluetooth on? Phone's Flipper app closed?** | The computer is not connected yet. |

### Disconnected

Without a connection, the app closes by itself. It opens again when an agent sends the next update.

| What happened | The app closes |
|---|---|
| You opened the app, and the computer did not connect. | 8 seconds after your last button press. |
| The connection dropped. The app shows **Disconnected**. | After 30 seconds, or when you press **Back**. To change this time, see Link lost in [Settings, General](settings/general.md). |

After 15 minutes without agent activity, the computer drops the connection on purpose. For other causes, see [Troubleshooting](troubleshooting.md#bluetooth-connection).

## Next steps

Read one of these pages next.

<Cards>
  <Card title="Answer permission prompts" href="/docs/usage/questions" img="permission.png">Allow or deny a Claude Code tool from the Flipper.</Card>
  <Card title="Send a saved message" href="/docs/usage/saved-messages" img="tab-queue.png">Give the agent its next instruction from the Flipper.</Card>
  <Card title="Browse files and git changes" href="/docs/usage/files-and-diff" img="diff-file.png">Browse the folder and read each diff.</Card>
  <Card title="Settings" href="/docs/usage/settings" img="settings-alerts.png">Choose the light, buzz and sound for each event.</Card>
</Cards>
