---
title: Use it
sidebar_label: Use it
description: What the Flipper shows, how to answer an agent, and how to send it a line.
---

# Use it

**There is nothing to set up or start.** Start an agent session as you always do. Its row appears on the Flipper, and the app opens by itself. When the agent needs you, the Flipper buzzes.

Everything below is what you **can** do. None of it is required.

## See your sessions

<Screen src="/img/home-list.png" alt="Home list: Agents 6, one Claude row and three Cursor rows, each with a badge, the project and the tool it runs" caption="One row per session: its state, the project, and the tool it runs now." />

Each row shows the state of one session. Rows come and go by themselves.

| Icon | State |
|---|---|
| ring | **Idle**: waits for your prompt. |
| spinner | **Working**: the row shows the tool, such as Bash or Edit. |
| bell | **Needs you**: a question waits. |
| check | **Done**: the turn ended. |
| cross | **Failed**: the turn stopped on an error. |

**Up** and **Down** move between rows. **OK** opens one. **Back** closes the app; it opens again by itself at the next message.

## Look inside a session

Open a row to see what the agent does. **Left** and **Right** switch tabs, **Up** and **Down** scroll, **Back** returns to the list.

<ScreenRow>
  <Screen src="/img/tab-now.png" alt="Feed tab: the tool Bash, 23k output tokens and the last calls" caption="Feed: the tool now, the last calls, then the answer." />
  <Screen src="/img/tab-stats.png" alt="Stats tab: Context 30%, Plan 5h 47%, Plan week 13% and the reset times" caption="Stats: context, plan usage and cost." />
</ScreenRow>

<ScreenRow>
  <Screen src="/img/tab-files.png" alt="Files tab: the folders bridge, docs, fap, tests and website" caption="Files and Diff: the folder and its git changes." />
  <Screen src="/img/tab-info.png" alt="Info tab: Keep screen on, agent claude, the session key, the model and the folder" caption="Info: the agent, model and folder." />
</ScreenRow>

| Tab | Shows |
|---|---|
| **Feed** | The tool that runs now, the latest calls, and the agent's answer when the turn ends. |
| **Stats** | Context, plan usage with reset times, cost, model, turns and tokens. |
| **Subs** | Subagents that run now, and the answers of those that finished. |
| **Queue** | Your saved lines. See [Send the agent a line](#send-the-agent-a-line). |
| **Files** | The session's folder. **OK** opens a folder or a file. |
| **Diff** | The changed files. **OK** shows a file's diff. |
| **Info** | The agent, model and folder. **Keep screen on** keeps this session on screen, even when another alert comes. |

Files and Diff are **read-only**. The bridge never edits, stages or commits.

## Answer a question

<ScreenRow>
  <Screen src="/img/question.png" alt="A question: Commit the changes? with the options Commit and push, Commit only and Not yet" caption="A question with options." />
  <Screen src="/img/permission.png" alt="The permission question: Allow Bash? with the command, and Allow or Deny" caption="A permission question." />
</ScreenRow>

The Flipper buzzes and the question takes the screen. Pick an option with **Up** and **Down**, and press **OK**. **Back** skips it.

When Claude Code asks permission to run a tool, the question shows **on the Flipper and in the terminal at the same time**. Answer in either place: **the first answer wins**, and the other one closes. If you do nothing, the terminal keeps asking.

An unanswered question blinks the LED and buzzes again a few times. Change that in [Settings](settings.md#question-reminder).

## Send the agent a line

<Screen src="/img/tab-queue.png" alt="Queue tab: Continue, Review your changes, Run the tests, Summarise what you did, Stop here and wait for me" caption="Queue: lines you can send." />

Open the session, go to **Queue**, pick a line, press **OK**, then **OK** again to confirm. The agent gets it when its turn ends, and goes on with it. The bridge **never types into your terminal**: only these saved lines go to the agent.

The Queue already has five lines, such as Continue and Run the tests. **Optional:** to use your own, up to eight, run:

```sh
flipper-bridge messages set "Continue" "Run the tests" "Commit it"
```

## Where the agents differ

They all show the same way, except for these.

| | Claude Code | Cursor | pi |
|---|---|---|---|
| Permission questions on the Flipper | Yes | No, they stay in Cursor | No, they stay in pi |
| A Queue line arrives | When the turn ends | When the turn ends | At once, even mid-turn |
| Stats | Everything. Plan usage needs a Claude Pro, Max or Ultra plan. | Context and model | All but plan usage |

Any other agent can use the Flipper through [MCP](mcp.md), for example to ask you a question.

## Pause it

**Optional.** To use the Flipper for something else, or to keep it quiet in a meeting, turn the link off. It **stays off, also after a restart**, until you turn it on:

```sh
flipper-bridge disconnect
```

Turn it on again:

```sh
flipper-bridge connect
```

On the Flipper, **Settings, General, Disconnect** does the same. While the link is off, Claude Code asks in the terminal only.
