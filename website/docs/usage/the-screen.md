---
title: Use it
sidebar_label: Use it
description: The screens of the Flipper app, every tab and field, answering questions, and sending a message to the agent.
---

# Use it

After installation, the bridge works by itself. Start Claude Code, Cursor or pi as usual. Each session appears on the Flipper, and the Flipper buzzes when an agent finishes, fails or asks a question.

This page describes every screen of the Flipper app.

| Screen | What it is for |
|---|---|
| [Home screen](#home-screen) | All sessions, one row each. |
| [Session screen](#session-screen) | One session in detail, in seven tabs. |
| [Question screen](#question-screen) | Answer an agent's question. |
| [Queue tab](#send-a-message-to-the-agent) | Send a saved message to the agent. |
| [Settings](settings.md) and [Launch](launch-and-schedule.md) | Change the alerts, and start new sessions. |

## Home screen

<Screen src="/img/home-list.png" alt="Home screen: Agents 6, one Claude row and three Cursor rows, each with a state icon, the project and the tool it runs" caption="The home screen with four sessions." />

### Header

| Field | Meaning |
|---|---|
| **Agents 6** | The number of sessions. |
| **Bluetooth icon** | The computer is connected. Without a connection the header says **Not linked**. |
| **Bell** | A question is waiting. |
| **silent** | Silence is on. |

### Rows

Each row is one session. The list holds **up to eight sessions**. A row disappears when the session ends, or after six hours without activity.

| Field | Meaning |
|---|---|
| **State icon** | The state of the session (table below). |
| **Agent icon** | Claude Code, Cursor or pi. |
| **Project** | The name of the folder the session works in. |
| **Tool or state** | The tool that runs now, such as Bash or Edit, or the state. |

| Icon | State | Meaning |
|---|---|---|
| ring | **Idle** | The session waits for your prompt. |
| spinner | **Working** | The agent is working. |
| bell | **Needs you** | The agent is waiting for an answer from you. |
| check | **Done** | The turn finished. |
| cross | **Failed** | The turn stopped with an error. |

Below the sessions are two more rows: **Launch** and **Settings**.

### Buttons

| Button | Action |
|---|---|
| **Up, Down** | Select a row. |
| **OK** | Open the session, or its question if one is waiting. |
| **Left** | Open Settings. |
| **Right** | Open Launch. |
| **Back** | Close the app. It opens again by itself at the next agent message. |

## Session screen

Press **OK** on a row to open the session. The screen has seven tabs: **Feed, Stats, Subs, Queue, Files, Diff, Info**. An underlined tab has content.

| Button | Action |
|---|---|
| **Left, Right** | Previous or next tab. |
| **Up, Down** | Scroll, or select a line. |
| **OK** | Open the selected line, or the waiting question. |
| **Back** | Return to the home screen. In Files and Diff, go up one level first. |

When an alert opens a session, the app returns to the home screen after about **6 seconds**. Press any button to stay.

### Feed tab

<Screen src="/img/tab-now.png" alt="Feed tab: the tool Bash, 23k output tokens and the last calls" caption="Feed while the agent works." />

| Field | Meaning |
|---|---|
| **Title** | The tool that runs now, such as Bash. When the turn ends: **Done** or **Failed**. |
| **Arrow and number** | The output tokens of this turn, such as 23k. |
| **Lines with >** | The last four tool calls. |
| **Answer** | When the turn ends, the agent's final answer replaces the tool calls. |

### Stats tab

<Screen src="/img/tab-stats.png" alt="Stats tab: Context 30%, Plan 5h 47%, Plan week 13% and the reset times" caption="Stats for a Claude Code session." />

A field shows only when the agent reports it. See [Differences between agents](#differences-between-agents).

| Field | Meaning |
|---|---|
| **Context** | How full the context window is, with a bar. |
| **Plan 5h** | Use of your Claude plan's 5-hour limit, with a bar. |
| **5h resets in** | Time until the 5-hour limit resets. |
| **Plan week** | Use of your Claude plan's weekly limit, with a bar. |
| **Week resets in** | Time until the weekly limit resets. |
| **Cost** | The cost of the session so far. |
| **Model** | The model the agent uses. |
| **Turns** | The number of turns in the session. |
| **Context tokens** | The tokens in the context window. |
| **Turn output** | The output tokens of the last turn. |

### Subs tab

Subagents that the agent started. The tab name shows the number that run, such as **Subs(2)**.

| Field | Meaning |
|---|---|
| **N running** | The number of subagents that run now, and their names. |
| **Finished** | The last three subagents that finished, newest first, with their final answer. |

### Queue tab

Saved messages you can send to the agent. See [Send a message to the agent](#send-a-message-to-the-agent).

### Files tab

<Screen src="/img/tab-files.png" alt="Files tab: the folders bridge, docs, fap, tests and website" caption="Files: the folder of the session." />

The folder of the session: folders first, then files, up to 16 entries. **OK** opens a folder, or shows the start of a file. **Back** goes up one folder.

### Diff tab

The files with git changes, under two headings: **Staged** and **Changes**. Each file has git's status letter.

| Letter | Meaning |
|---|---|
| **M** | Modified |
| **A** | Added |
| **D** | Deleted |
| **R** | Renamed |
| **?** | Not tracked by git |

**OK** on a file shows its diff. Added lines are inverted; removed lines start with a minus.

Files and Diff are **read-only**. The bridge never edits, stages or commits.

### Info tab

<Screen src="/img/tab-info.png" alt="Info tab: Keep screen on, agent claude, the session key, the model and the folder" caption="Info for a Claude Code session." />

| Field | Meaning |
|---|---|
| **Keep screen on** | **OK** turns it on or off. On: this session stays on the screen, with the backlight on, until you press **Back**. |
| **Agent** | claude, cursor or pi. |
| **Session** | The session's ID. |
| **Model** | The model the agent uses. |
| **Folder** | The full path of the folder the session works in. |

## Question screen

<ScreenRow>
  <Screen src="/img/question.png" alt="A question: Commit the changes? with the options Commit and push, Commit only and Not yet" caption="A question with three options." />
  <Screen src="/img/permission.png" alt="The permission question: Allow Bash? with the command, and Allow or Deny" caption="A permission question from Claude Code." />
</ScreenRow>

When an agent asks a question, the Flipper buzzes and the question opens from any screen. **One question shows at a time.**

| Field | Meaning |
|---|---|
| **Title** | The question, such as **Allow Bash?** |
| **Detail** | Up to two lines, such as the command to run. |
| **Options** | Up to four answers. |

| Button | Action |
|---|---|
| **Up, Down** | Select an answer. |
| **OK** | Send the answer to the agent. |
| **Back** | Skip the question. |

An unanswered question blinks the LED and buzzes again every two minutes, up to three times. To change this, see [Question reminder](settings.md#question-reminder).

### Permission questions

When Claude Code asks permission to run a tool, the question shows **on the Flipper and in the terminal at the same time**.

| You | Result |
|---|---|
| Press **OK** on **Allow** or **Deny** | Claude Code gets the answer. The terminal prompt closes. |
| Answer in the terminal | The question closes on the Flipper. |
| Press **Back** | The question closes on the Flipper. Answer in the terminal. |
| Do nothing for 10 minutes | The question closes on the Flipper. The terminal still asks. |

### Badge questions

A command you marked as risky needs your **NFC badge** instead of a button. The screen says **Tap badge to approve**. Hold the badge to the back of the Flipper. See [NFC](nfc.md#approve-commands-with-a-badge).

## Send a message to the agent

<Screen src="/img/tab-queue.png" alt="Queue tab: Continue, Review your changes, Run the tests, Summarise what you did, Stop here and wait for me" caption="The Queue tab with the five default messages." />

1. Open the session and go to the **Queue** tab.
2. Select a message with **Up** and **Down**, and press **OK**.
3. Press **OK** again to confirm.

The Flipper shows **Queued**. The agent gets the message when its turn ends, and continues with it. The bridge **never types into your terminal**: only these saved messages reach the agent.

The Queue has five default messages: Continue, Review your changes with a subagent, Run the tests and fix what fails, Summarise what you did so far, and Stop here and wait for me. To replace them with your own (up to eight, 60 characters each):

```sh
flipper-bridge messages set "Continue" "Run the tests" "Commit it"
```

## Differences between agents

| | Claude Code | Cursor | pi |
|---|---|---|---|
| Permission questions on the Flipper | Yes | No, they stay in Cursor | No, they stay in pi |
| A Queue message arrives | When the turn ends | When the turn ends | At once, even during a turn |
| Stats | All fields. Plan fields need a Claude Pro, Max or Ultra plan. | Context and Model | All except the plan fields |

Other agents can use the Flipper through [MCP](mcp.md).

## Turn off the connection

To use the Flipper for something else, turn off the Bluetooth connection. It **stays off, also after a restart**, until you turn it on:

```sh
flipper-bridge disconnect
```

To turn it on again:

```sh
flipper-bridge connect
```

On the Flipper, **Settings, General, Disconnect** does the same. While the connection is off, Claude Code asks in the terminal only.
