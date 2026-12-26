---
title: Send a saved message
sidebar_label: Send a saved message
description: Send your agent a saved message, such as Continue or Run the tests, from the Queue tab of a session on the Flipper.
---

# Send a saved message

While your agent works, you can send it the next instruction from the Flipper. The Flipper holds a list of short messages, such as "Run the tests and fix what fails". You pick one on the **Queue** tab of an agent session, and the agent gets it as a prompt. This works with **Claude Code, Cursor and pi** (a coding agent for the terminal). Other agents cannot receive saved messages.

<Screen src="/img/tab-queue.png" alt="Queue tab: Continue, Review your changes, Run the tests, Summarise what you did, Stop here and wait for me" caption="The Queue tab with the five default messages." />

## Before you begin

Install the bridge (Flipper Agent Bridge) with the [Quickstart](getting-started.md). Turn on the Flipper and its Bluetooth, and keep the Flipper near your computer. When it is connected, the top line of the Agent Bridge app shows **Agents** and a number. Then start an agent session.

## When the message arrives

Each agent gets the message at a different time. A turn is one prompt and everything the agent does until it stops.

| Agent | While the agent works | After the agent finished |
|---|---|---|
| **Claude Code, Cursor** | The agent gets the message when the turn ends, and continues with it. | The message waits until you type a prompt on the computer and that turn ends. |
| **pi** | Within 2 seconds. | Within 2 seconds. pi starts a new turn. |

## Send a message

Start on the home screen of the Agent Bridge app, which lists your sessions. If the app is closed, select **Apps, Tools, Agent Bridge** on the Flipper.

<Steps>

1. Select the session with **Up** and **Down**, and press **OK**.
2. Press **Right** three times to go to the **Queue** tab.
3. Select a message with **Up** and **Down**, and press **OK**.
4. The Flipper asks you to confirm, for example **Queue for my-app?** Press **OK** to send the message, or **Back** to cancel.

</Steps>

The Flipper then shows the result for about 4 seconds.

| The Flipper says | Meaning |
|---|---|
| **Queued** | The message waits on your computer until the agent gets it. |
| **Not queued: No computer link** | The computer is not connected. Send the message again when the connection is back. See [Troubleshooting](troubleshooting.md#bluetooth-connection). |
| **Not queued: The session has ended** | The agent session ended, so the message cannot arrive. |

When the agent gets the message, the first tab, **Feed**, shows the title **Message**. If that does not happen, the agent is still working, is idle or cannot receive messages. See [When the message arrives](#when-the-message-arrives).

You can send more than one message. Claude Code and Cursor get one at the end of each turn, oldest first. Up to eight **sent** messages can wait for each session. One more replaces the oldest. You cannot cancel a sent message.

## Change the messages

You can replace the list on the Queue tab. All sessions use the same list, which holds up to eight messages of 60 characters each.

Run these commands on your computer. This command shows the list:

```sh
flipper-bridge messages
```

This command replaces **all** the messages, so include each message that you want to keep:

```sh
flipper-bridge messages set "Continue" "Run the tests" "Commit it"
```

This second command closes the Agent Bridge app on the Flipper. The app opens again when an agent sends its next update, or when you open it. Use only English letters, digits and common symbols.

This command restores the default messages:

```sh
flipper-bridge messages set "Continue" "Review your changes with a subagent" "Run the tests and fix what fails" "Summarise what you did so far" "Stop here and wait for me"
```

## Next steps

Read one of these pages next.

<Cards>
  <Card title="Browse files and git changes" href="/docs/usage/files-and-diff" img="diff-file.png">Read the files and the diffs of a session on the Flipper.</Card>
  <Card title="Answer permission prompts" href="/docs/usage/questions" img="permission.png">Allow or deny a Claude Code tool from the Flipper.</Card>
</Cards>
