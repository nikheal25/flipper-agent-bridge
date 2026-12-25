---
title: Let an agent control Flipper apps
sidebar_label: Let an agent control Flipper apps
description: An agent opens the Flipper's own apps, presses buttons, reads the screen, and reads the SD card.
---

# Let an agent control Flipper apps

Your AI agent can open the apps on your Flipper, such as Sub-GHz or Infrared, and use them for you. You say in a prompt what you want. The agent opens the app, presses its buttons over Bluetooth, and reads the screen after each press. For example, it can find the frequency of your gate remote. It can also read and write [files on the SD card](#sd-card-files).

<ScreenRow>
  <Screen src="/img/app-subghz.png" alt="The Sub-GHz app, opened by an agent: Read, Read RAW, Saved, Add Manually" caption="The agent opened Sub-GHz." />
  <Screen src="/img/app-subghz-analyzer.png" alt="The Frequency Analyzer on the Flipper, waiting for a signal: 000.000 MHz" caption="Then it opened the Frequency Analyzer to listen." />
</ScreenRow>

## Before you begin

Install the bridge (Flipper Agent Bridge) with the [Quickstart](getting-started.md). Turn on the Flipper and its Bluetooth, and keep the Flipper near your computer. Your agent must have the Flipper tools:

| Your agent | What you must do |
|---|---|
| **Claude Code or pi** | Nothing. The setup command in the Quickstart added the tools. |
| **Cursor** | [Add the MCP server to Cursor](mcp.md#cursor) once. |
| **Codex** | [Add the MCP server to Codex](mcp.md#codex) once. |
| **Another agent** | [Add the MCP server to your agent](mcp.md#other-agents) once. |

## Example

Give the agent a prompt such as this one.

```text title="Prompt"
Open Sub-GHz on the Flipper, start the Frequency Analyzer and listen for one minute. I will press my gate remote. Tell me the frequency, then close the app.
```

Then do these steps:

1. If the agent asks for permission to use a Flipper tool, allow it on your computer. While the app is open, the Flipper does not show permission requests.
2. Watch the Flipper. When it shows **000.000 MHz**, hold the remote directly against the Flipper and hold down the remote's button for a few seconds.
3. The agent tells you the frequency in the conversation and closes the app. The home screen with your agent sessions comes back.

If the agent found no frequency, give it the prompt again. While an agent uses an app, the Flipper shows no updates or questions from your agents.

## Take back control

The Flipper's buttons still work while an agent uses an app, but **Back** does not stop the agent. Do these steps:

1. Stop the agent on your computer, as you stop any task in that agent. In Claude Code, press **Esc**.
2. Tell the same agent, or another agent that has the Flipper tools, "Close the Flipper app". The home screen comes back at once.

If no agent closes the app, it stays open. The agent reserves the Flipper for 5 minutes, or up to 30 if it asks for more. After that time, the next message from any agent closes the app and brings back the home screen.

To stop all agents from using the Flipper, [turn off the connection](settings.md#turn-off-the-connection).

## Apps an agent can open

The agent opens a built-in app by its name, and any other app by its file path.

| App | What the agent can do with it |
|---|---|
| **Sub-GHz** | Listen for radio remotes, and find the frequency a remote uses. |
| **125 kHz RFID** | Read the type and ID of a low-frequency card or fob. |
| **Infrared** | Read the protocol and command of a remote's button. |
| **iButton** | Read the type and ID of a contact key. |
| **GPIO** | Control the pins on the top of the Flipper. The app can put voltage on them. |
| **Bad USB** | Run a script that types on a computer connected to the Flipper. |
| **Any other app** | Use the app by its screens. The agent needs the path of the app file. It can find the file in /ext/apps on the SD card. |

:::warning NFC
The Flipper's own NFC app usually does not start while Bluetooth is connected. Instead, the agent can wait for a tap in the Agent Bridge app. See [NFC tags and badge](nfc.md).
:::

## Safety

A button press inside a Flipper app can **send a radio signal** or **write a card**. The bridge cannot block such a press, because it does not know what a button does in each app. It only tells the agent not to send or write unless you ask for it. Let an agent do only tasks that you would do yourself.

While a question is open on the Flipper, no agent can press buttons, so an agent cannot answer for you.

## SD card files

The Flipper's apps save their results on the SD card. An agent can list the folders, read a file, or write a text file with the tools **flipper_ls**, **flipper_read_file** and **flipper_write_file**. For example, it can read a saved remote. A written file replaces a file that has the same name. The agent cannot delete a file or make a folder.

| Folder | Holds |
|---|---|
| **/ext/subghz** | Saved radio signals |
| **/ext/lfrfid** | Saved 125 kHz cards |
| **/ext/nfc** | Saved NFC cards |
| **/ext/infrared** | Saved remotes |
| **/ext/ibutton** | Saved keys |

:::warning Saved cards and keys
The agent can read every file on the SD card, including your saved cards and keys. The content becomes part of the conversation. The agent cannot write to the folders that hold the apps, the bridge's settings and the firmware updates.
:::

## Problems

If a tool fails, ask the agent for the reason.

| Problem | Fix |
|---|---|
| **The agent has no Flipper tools** | See [MCP server](mcp.md#troubleshooting). |
| **A question is open on the Flipper** | Answer it, or press **Back** to skip it. Then tell the agent to try again. |
| **The home screen does not come back** | Tell the agent to close the app. See [Take back control](#take-back-control). |
| **The Flipper is not connected** | See [Bluetooth connection](troubleshooting.md#bluetooth-connection). |

## Next steps

<Cards>
  <Card title="Identify signals and cards" href="/docs/usage/sense" img="app-subghz-analyzer.png">Radio remotes, infrared remotes, cards and fobs.</Card>
  <Card title="Let an agent ask you a question" href="/docs/usage/ask-a-question" img="question.png">An agent shows a question on the Flipper and waits for your answer.</Card>
</Cards>
