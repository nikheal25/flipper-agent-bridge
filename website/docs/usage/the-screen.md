---
title: Use it
sidebar_label: Use it
description: Read your sessions, answer questions, send the agent a line, and browse the session's files on the Flipper.
---

# Use it

Each agent session is a row on the Flipper. Open a row to see what the agent does. Answer when it buzzes.

## The home list

![Home list: Agents 6, one Claude row and three Cursor rows, each with a badge, the project and the tool it runs](/img/home-list.png)

| Badge | Means |
|---|---|
| ring | Idle |
| spinner | Working. The row shows the tool it runs. |
| bell | Needs you |
| check | Done |
| cross | Failed |

Up and Down move. OK opens the session. Left opens [Settings](settings.md), Right opens [Launch](launch-and-schedule.md). Back closes the app.

## Inside a session

Left and Right switch tabs. Up and Down scroll. Back returns to the list.

| Tab | Shows |
|---|---|
| Feed | The tool running now and the last four calls. When the turn ends, the answer. |
| Stats | Context, plan usage, cost, model and turns, as the agent reports them. |
| Subs | Subagents running now, and the last three that finished. |
| Queue | Your saved lines to send to the agent. |
| Files | The session folder. OK opens a folder or a file. |
| Diff | The folder's git changes. OK opens one file's diff. |
| Info | Agent, session, model, folder, and Keep screen on. |

| | |
|---|---|
| ![Feed tab: the tool Bash, 23k output tokens and the last calls](/img/tab-now.png) | ![Stats tab: Context 30%, Plan 5h 47%, Plan week 13% and the reset times](/img/tab-stats.png) |
| ![Files tab: the folders bridge, docs, fap, tests and website](/img/tab-files.png) | ![Info tab: Keep screen on, agent claude, the session key, the model and the folder](/img/tab-info.png) |

Files and Diff are read-only. The bridge never edits, stages or commits.

## Answer a question

![A question: Commit the screen.. with the options Commit and push, Commit only and Not yet](/img/question.png)

The Flipper buzzes and the question takes the screen. Up and Down pick an option, OK sends it, Back skips it.

A Claude Code permission question shows on the Flipper and in the terminal at the same time. Answer in either place, and the other one closes. Back on the Flipper leaves the answer to the terminal. How it travels: [How it works](how-it-works.md#a-question-end-to-end).

## Send the agent a line

![Queue tab: Continue, Review your changes, Run the tests, Summarise what you did, Stop here and wait for me](/img/tab-queue.png)

Open the Queue tab, pick a line, and press OK twice. The agent gets the line when its turn ends. Feed shows `< line (queued)` until then.

```sh
# replace the saved lines (up to 8)
flipper-bridge messages set "Continue" "Run the tests" "Commit it"
```

## Where the agents differ

The Flipper shows Claude Code, Cursor and pi sessions the same way, except for these.

| | Claude Code | Cursor | pi |
|---|---|---|---|
| Permission questions on the Flipper | Yes | No, they stay in Cursor | No, they stay in pi |
| A Queue line arrives | When the turn ends | When the turn ends | At once, even mid-turn |
| Stats | Context, model, tokens, turns, plan usage, cost | Context and model | Context, model, tokens, turns, cost |

Plan usage needs a Claude Pro, Max or Ultra plan. If you install Cursor or pi after `setup`, run `flipper-bridge setup` again. Other agents can use the Flipper through [MCP](mcp.md).

## Turn it off and on

```sh
# leave the Flipper alone until you connect again
flipper-bridge disconnect
# connect again
flipper-bridge connect
```

Settings > General > Disconnect on the Flipper does the same as `disconnect`.
