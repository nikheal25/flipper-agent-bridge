---
title: Identify signals and cards
sidebar_label: Identify signals and cards
description: The flipper-sense skill lets Claude Code use the Flipper's radios and readers to find a remote's frequency, identify an infrared button, or identify a card or fob.
---

# Identify signals and cards

You can ask Claude Code questions such as "What frequency is my gate remote on?" or "What kind of card is this?". Claude Code then does the scan with your Flipper: it opens the correct Flipper app, reads the result on the screen, and tells you what it found. You only hold the remote or card to the Flipper.

Claude Code follows a **skill** named flipper-sense, a set of written instructions. You do not install it: it is in the flipper-agent-bridge folder that you cloned in the Quickstart, and Claude Code loads it when you start a session in that folder. The skill is for Claude Code only.

## Before you begin

Install the bridge (Flipper Agent Bridge) with the [Quickstart](getting-started.md). Its setup command gives Claude Code the Flipper tools. Turn on the Flipper and its Bluetooth, and keep the Flipper near your computer.

## Use the skill

Do these steps for each question.

1. Start Claude Code in the folder that you cloned:

   ```sh
   cd flipper-agent-bridge
   claude
   ```

2. Ask your question in your own words:

   ```text title="Prompt"
   What is transmitting around me?
   ```

3. If Claude Code asks for permission to use a Flipper tool, allow it. While a Flipper app is open, the prompt appears only in the terminal, and the scan waits for you.
4. If you must hold or press something, the Flipper first shows what to do, with the options **Start** and **Cancel**. Select **Start** and press **OK** within 90 seconds. If the time ends, ask again.
5. Read the answer in the terminal. It looks like this example:

   ```text title="Example answer"
   1 carrier heard: 433.92 MHz, 4 bursts in 60 s. Something near you transmits there (a remote, doorbell or sensor). I could not decode it: the Flipper is short of memory over Bluetooth.
   ```

For radio signals, you usually get only the frequency. While Bluetooth is connected, the Flipper usually has too little memory to decode a signal (find its protocol). If Claude Code heard nothing, hold the remote nearer to the Flipper and try again. If the Flipper does not connect, see [Troubleshooting](troubleshooting.md#bluetooth-connection).

## What you can ask

Claude Code chooses one of these tasks from your question.

:::note Tested on a device
Scan for radio signals and Monitor radio signals are tested on a real Flipper. The other four tasks are not yet tested with a real remote, card or key.
:::

### Scan for radio signals

Claude Code listens on the common remote frequencies for one to two minutes. Then it reports the frequencies that had a signal. You do not need to hold or press anything, and there is no **Start** question.

<Screen src="/img/app-subghz-read.png" alt="The Sub-GHz app in Read: Scanning, 433.92 AM, 00/50" caption="The Sub-GHz app, listening." />

```text title="Prompt"
What is transmitting around me?
```

### Find a radio remote's frequency

This works for a radio remote, such as a gate, garage or doorbell remote. Hold the remote against the Flipper. After you select Start, hold down a button on the remote for 10 seconds, release it, and repeat. Claude Code reads the frequency. The Flipper receives 300 to 348, 387 to 464 and 779 to 928 MHz.

<Screen src="/img/app-subghz-analyzer.png" alt="The Frequency Analyzer on the Flipper, waiting for a signal: 000.000 MHz" caption="The Frequency Analyzer, waiting for the remote." />

```text title="Prompt"
What frequency is my gate remote on?
```

### Identify an infrared remote

This works for an infrared remote, such as a TV or air conditioner remote. Point the remote at the dark window of the Flipper, from about one hand's length away. After you select Start, press one button once. Claude Code reads the protocol, the address and the command from the screen.

<Screen src="/img/app-infrared-learn.png" alt="The Infrared app: Point the remote at IR port and push the button" caption="The Infrared app, waiting for a button." />

```text title="Prompt"
What does the power button of this remote send?
```

### Identify a card or fob

For an NFC tag, first [turn NFC on](nfc.md#turn-nfc-on), because it is off by default. After you select Start, hold the card, fob or sticker flat against the back of the Flipper for 45 seconds. Claude Code tells you whether it is a 125 kHz RFID card or a 13.56 MHz NFC tag. For an RFID card, it also tells you the card type.

<Screen src="/img/app-rfid-read.png" alt="The 125 kHz RFID app reading: Reading 1/2, ASK, PSK, Don't move card" caption="The 125 kHz RFID app, reading." />

```text title="Prompt"
What kind of card is this?
```

The bridge reads only NFC tags of the type ISO 14443-3A, such as NTAG and MIFARE.

### Monitor radio signals

Claude Code listens for five minutes. It then reports how many signals each frequency had, and in which minutes. There is no **Start** question.

```text title="Prompt"
Listen for five minutes and tell me what transmits here.
```

### iButton keys

An iButton is a small metal key that opens a door by contact. After you select Start, press the metal face of the key against the contact pins on the back of the Flipper for 30 seconds.

```text title="Prompt"
What type of iButton key is this?
```

## Start a task from the Flipper

You can also start a task on the Flipper. For this, the skill has five [launch templates](launch-and-schedule.md) (a saved agent, folder and prompt). The templates already allow the Flipper tools that they need, so no permission prompt appears for them.

| Name on the Flipper | Task |
|---|---|
| **Scan the air** | [Scan for radio signals](#scan-for-radio-signals) |
| **Find remote frequency** | [Find a radio remote's frequency](#find-a-radio-remotes-frequency) |
| **Identify IR remote** | [Identify an infrared remote](#identify-an-infrared-remote) |
| **What is this card** | [Identify a card or fob](#identify-a-card-or-fob) |
| **Watch for signals** | [Monitor radio signals](#monitor-radio-signals) |

Setup does not add these templates. Add them once.

<Steps>

1. Run these commands in the folder that you cloned. They do not overwrite an existing template file. If you have one, copy the entries from templates.json into the [templates list of your file](launch-and-schedule.md#the-template-file) yourself.

   ```sh
   mkdir -p ~/.config/flipper-agent-bridge
   cp -n .claude/skills/flipper-sense/launch/templates.json ~/.config/flipper-agent-bridge/launch.json
   ```

2. Open ~/.config/flipper-agent-bridge/launch.json. In each of the five templates, change the cwd line to the folder that you cloned:

   ```json
   "cwd": "~/code/flipper-agent-bridge",
   ```

3. Make sure that the new templates are in the list:

   ```sh
   flipper-bridge launch list
   ```

</Steps>

To start a template, press **Right** on the home screen of the Agent Bridge app, select the template and press **OK**. Read the description and press **OK** again. When the task ends, the row of the template shows **Done**. Press **OK** on it to read the answer. The Flipper shows only the first eight templates in the file.

## Rules and limits

The skill gives Claude Code these rules. The bridge does not enforce them.

- **Receive only.** Claude Code does not send a signal, emulate a card or write a card unless you ask for exactly that.
- **IDs are private.** It reports at most the last four digits of an ID, unless you ask for the full ID. It saves nothing unless you ask.

The Flipper hears a remote only while you press its button. It cannot find WiFi networks, Bluetooth devices or people, and it has no motion, light or sound sensor. During a scan, the Flipper does not show your agent sessions.
