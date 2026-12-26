---
title: How it works
sidebar_label: How it works
description: The parts of Flipper Agent Bridge, how permission prompts and questions reach you, when Bluetooth is connected, and what data leaves your computer.
---

# How it works

Flipper Agent Bridge (the bridge) shows your AI agent sessions on a Flipper Zero over Bluetooth. It has three parts: the hooks or the extension in your **agents**, a background program on your computer called **the daemon**, and the **Agent Bridge app** on the Flipper. The setup command in the [Quickstart](getting-started.md) installs all three.

## Components

The diagram shows the three parts.

<Architecture />

Point at a session in the diagram, or click the Flipper, to see the messages move. Each agent reports its work to the daemon. All sessions share the daemon's **one Bluetooth connection** to the Flipper.

| Part | What it does |
|---|---|
| **Hooks and the pi extension** | A hook is a command that an agent runs when a certain event happens. Claude Code and Cursor have hooks. pi has an extension instead. They report each prompt, tool call and end of turn to the daemon. If the Flipper is not connected, **your agent continues to work**. |
| **The daemon** | Keeps one row (one line on the Flipper's home screen) for each session and sends each change to the Flipper. On macOS, it **starts when you log in**. On Linux, it starts with the next agent session. |
| **The app** | Shows the rows, buzzes, and sends your button presses back. It is a normal Flipper app on the SD card. The Flipper keeps its **official firmware**. |

The daemon also gives agents the **Flipper tools**. They let an agent ask you a question or use the Flipper. The agents and the Flipper talk only through the daemon. The bridge never types into your agent's terminal.

- **Claude Code and pi:** after setup, the sessions show on the Flipper and the agent has the tools.
- **Cursor:** after setup, the sessions show on the Flipper. To get the tools, you add the [MCP server](mcp.md).
- **Codex and other agents:** you add the MCP server. A session shows only after the agent uses a tool to send its status or a question.

## How a permission prompt is answered

This applies to **Claude Code**. Cursor asks for permission only in Cursor. pi has no permission prompts of its own, and a prompt from a pi extension shows only in pi. In this example, Claude Code wants to run a command. It asks on the Flipper **and in the terminal** at the same time.

```mermaid
sequenceDiagram
  participant A as Claude Code
  participant D as Daemon
  participant F as Flipper
  actor You
  Note over A: The terminal also asks
  A->>D: Allow Bash: git push?
  D->>F: prompt with Allow and Deny
  F->>You: buzz
  You->>F: OK on Allow
  F->>D: Allow
  D->>A: allow
```

The first answer wins, and the other prompt closes. If you do not answer for 10 minutes, the prompt closes on the Flipper, and the terminal still asks. If the Flipper is not connected, answer in the terminal.

<Screen src="/img/permission.png" alt="The permission prompt on the Flipper: Allow Bash?, the command, and the options Allow and Deny" caption="A Claude Code permission prompt." />

For the buttons and the exceptions, see [Answer permission prompts](questions.md).

## How a question from an agent is answered

An agent that has the Flipper tools can also ask its own question, such as "Commit the changes?". It does this when you tell it to. The agent calls the tool flipper_ask with up to four options and waits for your answer.

```mermaid
sequenceDiagram
  participant A as Agent
  participant D as Daemon
  participant F as Flipper
  actor You
  A->>D: flipper_ask: Commit the changes?
  D->>F: question with the options
  F->>You: buzz
  You->>F: OK on Commit only
  F->>D: Commit only
  D->>A: Commit only
```

If you do not answer in 2 minutes, the tool tells the agent that the time ran out. It never reports an option that you did not select. The agent then decides what to do. See [Let an agent ask you a question](ask-a-question.md).

## How the Flipper shows progress

A turn is one prompt and all the work that the agent does until it stops. The row on the Flipper changes during the turn.

```mermaid
sequenceDiagram
  actor You
  participant A as Agent
  participant D as Daemon
  participant F as Flipper
  You->>A: prompt
  A->>D: the turn starts
  D->>F: row shows Working
  A->>D: tool call: Bash
  D->>F: row shows Bash
  A->>D: the turn ends
  D->>F: row shows Done, buzz
```

If the turn fails, the row shows **Failed**.

You can send a [saved message](saved-messages.md), such as "Run the tests", from the Flipper during a turn. Claude Code and Cursor get the message when the turn ends, and then **continue to work**. pi gets the message within 2 seconds, during the turn.

## When Bluetooth is connected

The daemon connects automatically, and only while your agents are active.

| Moment | What happens |
|---|---|
| **An agent sends an update** | The daemon connects, and the app **opens** on the Flipper automatically. |
| **15 minutes without agent activity** | The daemon **disconnects to save the battery**. It connects again when an agent sends an update. |
| **The connection is lost**, for example when you walk away | The app waits 30 seconds and then closes. When the Flipper is nearby again, the next agent update opens it. |
| **You open another Flipper app** | The next agent update can close that app and open Agent Bridge. To prevent this, turn off the connection first (next row). |
| **You [turn off the connection](settings/disconnect.md)** | The connection **stays off until you turn it on** from the computer, even after a restart. |

The daemon **keeps the rows** while the Flipper is off, out of range or disconnected, and also after a restart of the computer. When the connection is back, the rows show again.

To change the 15 minutes, see [Daemon settings](settings/computer.md). To change the 30 seconds, change **Link lost** in [Settings, General](settings/general.md) on the Flipper.

## Privacy

The bridge sends data from your computer **only to the Flipper, over Bluetooth**. The bridge itself sends nothing to the internet.

### What goes to the Flipper

The table shows each type of data.

| Data | When |
|---|---|
| **Session data**: the start of each prompt, the tool calls, the answers and the questions. Also the folder, model, cost and plan usage. | While an agent works. |
| **File names, file text and diffs** | When you open the Files or Diff tab of a session on the Flipper. |
| **Names and descriptions of your launch templates** (a saved agent, folder and prompt) | When you open the Launch screen on the Flipper. |
| **Files, button presses and infrared commands that an agent sends** | When the agent uses the Flipper tools. |
| **Infrared commands for your lamp** | When the state of an agent changes, if you set up the [infrared status light](infrared.md). |
| **The Agent Bridge app and your settings** | When you run setup or change a setting on the computer. |

### What an agent can read

Through the hooks and the pi extension, an agent gets only your Allow or Deny and the saved messages that you send. **An agent with the Flipper tools can read more**: the Flipper's screen, which can show your other sessions, and the files on its SD card. What the agent reads becomes part of your conversation with it, so it can go to the agent's AI service.

:::warning
Text that you type into an agent, including secrets, can appear on the Flipper's screen. Keep the Flipper where only you can see it.
:::

The hooks, the pi extension and the commands reach the daemon through a private file that only your user account can open. The MCP server accepts calls only from your own computer, but any program on it can call the server.

## Next steps

Read one of these pages next.

<Cards>
  <Card title="View sessions on the Flipper" href="/docs/usage/the-screen" img="tab-now.png">What the Flipper shows, and what each button does.</Card>
  <Card title="Supported agents" href="/docs/usage/supported-agents" img="home-list.png">What Claude Code, Cursor and pi each show on the Flipper.</Card>
  <Card title="Troubleshooting" href="/docs/usage/troubleshooting" icon="plug">Fix a missing row, prompt or connection.</Card>
</Cards>
