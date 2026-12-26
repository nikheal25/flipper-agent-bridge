---
title: Answer permission prompts
sidebar_label: Answer permission prompts
description: Allow or deny a Claude Code permission prompt with the Flipper's buttons. The prompt shows on the Flipper and in the terminal at the same time.
---

# Answer permission prompts

Claude Code asks for your permission before it runs some tools, such as a shell command. The prompt shows on the Flipper and in the terminal at the same time. You can select **Allow** or **Deny** with the Flipper's buttons, or answer in the terminal. The first answer wins.

A question that an agent sends with the Flipper tool, such as "Commit the changes?", uses the same screen, but it does not show in the terminal. If you press **Back** or do not answer in 2 minutes, the agent continues without an answer. See [Let an agent ask you a question](ask-a-question.md).

<ScreenRow>
  <Screen src="/img/permission.png" alt="The permission prompt: Allow Bash? with the command, and Allow or Deny" caption="A permission prompt from Claude Code." />
  <Screen src="/img/question.png" alt="A question: Commit the screen.., with the options Commit and push, Commit only and Not yet" caption="An agent's own question." />
</ScreenRow>

## Before you begin

Install the bridge (Flipper Agent Bridge) with the [Quickstart](getting-started.md). Turn on the Flipper and its Bluetooth, and keep the Flipper near your computer. When it is connected, the top line of the Agent Bridge app shows **Agents** and a number.

Permission prompts show on the Flipper only for **Claude Code**. Cursor asks for permission only in Cursor. pi has no permission prompts of its own, and a prompt from a pi extension shows only in pi.

## Answer a prompt

Try it with this example.

1. Start a new Claude Code session and give it a task that needs your permission, such as this prompt:

   ```text title="Prompt"
   Create a file named hello.txt that contains the word hello.
   ```

2. The Flipper buzzes and shows the permission prompt. If the Agent Bridge app is closed, it opens by itself.
3. Press **Up** or **Down** to select **Allow** or **Deny**. Then press **OK**.
4. Claude Code gets the answer, and the prompt in the terminal closes. The Flipper shows **Answered**.

If Claude Code's permission mode or rules already allow file edits, Claude Code does not ask, and the Flipper shows nothing. If the terminal asks but the Flipper does not, see [Troubleshooting](troubleshooting.md#permission-prompts).

## Permission prompts

A prompt closes on the Flipper in one of these ways.

| You | Result |
|---|---|
| Press **OK** on **Allow** or **Deny** | Claude Code gets the answer. |
| Answer in the terminal | Claude Code gets the answer. |
| Press **Back** | The terminal still asks. |
| Do nothing for 10 minutes (the default time) | The terminal still asks. |

To change this time, set **permission_wait_s**, in seconds, in the [settings file on your computer](settings/computer.md). With 0, prompts stay in the terminal.

You cannot answer everything on the Flipper. In the three cases below, it only gives an alert, such as a buzz, and you answer in Claude Code:

- Claude Code asks a question with choices.
- Claude Code asks you to approve a plan.
- A subagent needs permission. A subagent is a second agent that Claude Code starts for one part of the work.

## Question screen

A question opens over any other screen of the app.

| Field | Meaning |
|---|---|
| **Icon** | The agent that asks. It does not show the project. If a permission prompt is open and you have several sessions, look for the same prompt in their terminals. |
| **Title** | The question, such as **Allow Bash?** |
| **Detail** | More text about the question, such as the command to run. Long text scrolls by itself. |
| **Options** | Up to four answers. A permission prompt has two: **Allow** and **Deny**. |

| Button | Action |
|---|---|
| **Up, Down** | Select an option. |
| **Left, Right** | Scroll the detail. |
| **OK** | Send the selected option to the agent. |
| **Back** | Skip the question. |

**The Flipper shows one question at a time**, from all your sessions. A new question replaces the open one. Answer a replaced permission prompt in the terminal.

## Question reminder

While a question is open, the LED blinks for the first **5 minutes**, and the Flipper buzzes again after **2, 4 and 6 minutes**.

<Screen src="/img/settings-reminder.png" alt="Question reminder on the Flipper: Buzz again every 2 min, Buzz at most 3, Keep blinking 5 min, Blink colour yellow" caption="Settings, Question reminder." />

To change these times, see [Question reminder](settings/question-reminder.md).

## Approve with a badge

Optional: you can choose commands that the Flipper approves only when you tap your badge, an NFC tag that you registered. The question screen then shows **Tap badge to approve** in place of the options. The terminal can still approve them. To set it up, see [Approve commands with a badge](nfc.md#approve-commands-with-a-badge).

## Answer with a TV remote

Optional: a key on a TV remote can pick an option or skip the question. To set it up, see [Answer with a TV remote](infrared.md#answer-with-a-tv-remote).

## Next steps

Read one of these pages next.

<Cards>
  <Card title="Let an agent ask you a question" href="/docs/usage/ask-a-question" img="question.png">Tell an agent to ask you on the Flipper, with up to four options.</Card>
  <Card title="Send a saved message" href="/docs/usage/saved-messages" img="tab-queue.png">Give the agent its next instruction from the Flipper.</Card>
  <Card title="Settings" href="/docs/usage/settings" img="settings-alerts.png">Choose the light, buzz and sound for each event.</Card>
</Cards>
