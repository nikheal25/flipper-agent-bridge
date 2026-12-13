---
title: Use it
sidebar_label: Use it
description: The home list, the session tabs, answering questions, sending the agent a line, Files and Diff, and where the agents differ.
---

# Use it

Each agent session is a row on the Flipper. Open a row to see what the agent does, and answer when it buzzes. The app **opens by itself** when an agent sends something.

## The home list

<Screen src="/img/home-list.png" alt="Home list: Agents 6, one Claude row and three Cursor rows, each with a badge, the project and the tool it runs" caption="The home list: one row per session." />

The header shows "Agents" with the number of sessions, and the Bluetooth icon. A bell shows while a question waits, and "silent" while Silence is on. Each row has a state badge, the agent's mark, the project name, and the state or the tool that runs now, such as Bash or Edit.

| Badge | State | What it means |
|---|---|---|
| ring | **Idle** | The session is open and waits for your prompt. |
| spinner | **Working** | The agent runs. The row shows the tool. |
| bell | **Needs you** | The agent waits for you: a question, a permission, or a prompt in its own window. |
| check | **Done** | The turn ended. Open the row to read the answer. |
| cross | **Failed** | The turn stopped on an error. |

| Button | Effect |
|---|---|
| **Up, Down** | Move between rows. |
| **OK** | Open the session, or its question if one waits. |
| **Left** | Open [Settings](settings.md). |
| **Right** | Open [Launch](launch-and-schedule.md#start-a-template). |
| **Back** | Close the app. Hold Back to close it from any screen. |

The last two rows are Launch and Settings. With no sessions, the list says "Linked. Waiting for agents". When it says "Not linked", see [Help](troubleshooting.md).

The list holds **up to eight sessions**. A session that ends leaves the list, and so does a session with no news for six hours.

## Inside a session

**OK** on a row opens the session. The tab bar runs **Feed, Stats, Subs, Queue, Files, Diff, Info**. A tab with something in it is underlined. **Left** on Feed and **Right** on Info do nothing.

| Button | Effect |
|---|---|
| **Left, Right** | Previous or next tab. |
| **Up, Down** | Scroll, or move in a list. |
| **OK** | Open the waiting question. On Queue, Files and Diff, pick the line. |
| **Back** | Back to the home list. On Files and Diff, up one level first. |

When an alert opens a session by itself, the app returns to the list after about 6 seconds. Press **any key** to stay. **Keep screen on**, in the Info tab, holds the session on screen until you press Back.

### Feed

<Screen src="/img/tab-now.png" alt="Feed tab: the tool Bash, 23k output tokens and the last calls" caption="Feed: the tool that runs now and the last calls." />

While the agent works, the title is the tool it runs, the right corner shows the turn's output tokens, and the body lists the last four tool calls. When the turn ends, the title is Done and the body is the agent's answer. **Up** and **Down** scroll a long answer.

### Stats

<Screen src="/img/tab-stats.png" alt="Stats tab: Context 30%, Plan 5h 47%, Plan week 13% and the reset times" caption="Stats: context and plan usage." />

One line per number, with a bar for each percentage: context, plan usage for five hours and for the week with their reset times, cost, model, turns and tokens. A line shows **only when the agent reports it**. See [where the agents differ](#where-the-agents-differ).

### Subs

When the agent starts subagents, this tab lists them. The tab name reads **Subs(2)** while two run.

- **Running**: up to four names of subagents that run now.
- **Finished**: the final text of the last three that ended, newest first.

Claude Code and Cursor report subagents. pi does not have them.


### Queue

Your saved lines. See [Send the agent a line](#send-the-agent-a-line).

### Info

<Screen src="/img/tab-info.png" alt="Info tab: Keep screen on, agent claude, the session key, the model and the folder" caption="Info: agent, session, model and folder." />

| Row | Shows |
|---|---|
| **Keep screen on** | **OK** switches it. On: this session stays on screen until you press **Back**, even when another alert comes. |
| **Agent** | claude, cursor or pi. |
| **Session** | The session's key. |
| **Model** | The model the agent uses. |
| **Folder** | The folder the session works in. Files and Diff show this folder. |

## Answer a question

<Screen src="/img/question.png" alt="A question: Commit the screen.. with the options Commit and push, Commit only and Not yet" caption="A question from an agent." />

The Flipper buzzes, and the question takes the screen from wherever you are. It shows the agent's mark, the question, up to two lines of detail, and up to four options.

| Button | Effect |
|---|---|
| **Up, Down** | Pick an option. |
| **OK** | Send the option to the agent. |
| **Back** | Skip the question. The agent gets no answer from the Flipper. |

**One question shows at a time.** Until you answer, the LED blinks and the Flipper buzzes again every two minutes, up to three times. Change that in [Settings](settings.md#question-reminder).

### Permission questions

<Screen src="/img/permission.png" alt="The permission question: Allow Bash? with the command, and Allow or Deny" caption="A Claude Code permission question." />

When Claude Code asks to run a tool, the Flipper shows "Allow Bash?" (or the tool's name) with the command. Claude Code asks **in the terminal at the same time**.

| You do | Result |
|---|---|
| **OK on Allow or Deny** | Claude Code takes that answer, and the terminal prompt closes. |
| **Answer in the terminal** | The question leaves the Flipper. |
| **Back on the Flipper** | The question leaves the Flipper. Answer in the terminal. |
| **Nothing for 10 minutes** | The question leaves the Flipper. The terminal still asks. |

To keep permission questions in the terminal only, set **permission_wait_s** to **0**. See [Settings](settings.md#daemon-settings-configjson).

### Badge questions

If you marked a command as risky, its question needs your **NFC badge** instead of a button. The screen says "Tap badge to approve": hold the badge to the back of the Flipper. Another tag shows "Wrong badge". **Back** skips. See [NFC](nfc.md#approve-with-a-badge).

## Send the agent a line

<Screen src="/img/tab-queue.png" alt="Queue tab: Continue, Review your changes, Run the tests, Summarise what you did, Stop here and wait for me" caption="Queue: your saved lines." />

1. Open the session and go to the **Queue** tab.
2. Pick a line with **Up** and **Down**, and press **OK**.
3. Press **OK** again to confirm.

The Flipper says **Queued**. Feed shows the line as queued until the agent takes it. **Not queued** means the link is down or the session ended: nothing was sent.

| Agent | When it gets the line |
|---|---|
| Claude Code or Cursor, working | When the current turn ends. The agent goes on with the line. |
| Claude Code or Cursor, idle | When its next turn ends. |
| pi | At once. It starts a turn, or steers the one that runs. |

You write the lines yourself: up to **eight lines, 60 characters each**, in plain ASCII (other characters show as ?). The first five are Continue, Review your changes with a subagent, Run the tests and fix what fails, Summarise what you did so far, and Stop here and wait for me. To see your lines:

```sh
flipper-bridge messages
```

To replace them (the app restarts):

```sh
flipper-bridge messages set "Continue" "Run the tests" "Commit it"
```

The lines live on the Flipper's SD card, in apps_data/agent_bridge/messages.txt, one per line. **Reset to defaults** in Settings keeps them.

The bridge **never types into your terminal**. Only these saved lines go to the agent.

## Files and Diff

Two **read-only** tabs show the session's folder and its git changes. The bridge **never edits, stages or commits**.

<Screen src="/img/tab-files.png" alt="Files tab: the folders bridge, docs, fap, tests and website" caption="Files: the session folder." />

**Files** lists up to 16 entries: folders first, then files. **OK** opens a folder, or shows the start of a file. **Back** goes up one folder.

**Diff** lists the changed files under Staged and Changes, with git's status letter: M modified, A added, D deleted, R renamed, ? untracked. **OK** shows that file's diff. Added lines show inverted, and removed lines start with a minus.

| The tab says | Why |
|---|---|
| Folder unknown | The agent has not sent its folder yet. Wait for its next step. |
| (not a repository) | The folder is not under git. |
| (clean: nothing changed) | git sees no changes. |
| No answer from the computer | The daemon did not answer in 8 seconds. Press OK to retry. |

## Messages on the Flipper

| The Flipper says | What it means |
|---|---|
| **Computer link lost** | The link dropped. The app waits as long as **Settings, General, Link lost** says, then closes. **Back** closes it now. |
| **Disconnected** | You turned the link off. |
| **No agents yet** | The link is up, and no agent has sent anything yet. |
| **No stats yet** | The agent has not reported any numbers yet. |
| **No messages: edit messages.txt** | The Queue file is empty. Set your lines from the computer (above). |
| **Tag accepted**, **Tag refused** | The NFC tag you tapped was or was not taught. See [NFC](nfc.md). |
| **Not linked** | The computer link is down. See [Help](troubleshooting.md#the-link). |
| **No computer link** | On Queue, Files, Diff or Launch: nothing was sent. Connect again. |
| **(empty folder)**, **... more not shown** | Files shows a limited number of entries. The rest is cut. |
| **IR not available** | The infrared port is busy. Go back to the home list. |

## Where the agents differ

Claude Code, Cursor and pi show the same way on the Flipper, except for these.

| | Claude Code | Cursor | pi |
|---|---|---|---|
| Permission questions on the Flipper | Yes | No, they stay in Cursor | No, they stay in pi |
| A Queue line arrives | When the turn ends | When the turn ends | At once, even mid-turn |
| A tool shows | When it starts | After it ran | When it starts |
| Stats | Context, model, tokens, turns, plan usage, cost | Context and model | Context, model, tokens, turns, cost |

Plan usage needs a **Claude Pro, Max or Ultra** plan. If you install Cursor or pi after setup, run setup again:

```sh
flipper-bridge setup
```

Other agents use the Flipper through [MCP](mcp.md).

## Turn the link off and on

For a meeting, or to use the Flipper for something else, turn the link off. The app closes and Bluetooth is released. The link **stays off, also after a restart**, until you turn it on.

```sh
flipper-bridge disconnect
```

To turn it on and connect now:

```sh
flipper-bridge connect
```

<ScreenRow>
  <Screen src="/img/settings-disconnect.png" alt="Settings, General: the last row, Disconnect, is selected" caption="Settings, General: the Disconnect row." />
  <Screen src="/img/disconnect-confirm.png" alt="The Disconnect? screen with Cancel and OK" caption="The Disconnect confirmation." />
</ScreenRow>

On the Flipper, **Settings, General, Disconnect** does the same. While the link is off, Claude Code asks **in the terminal only**.
