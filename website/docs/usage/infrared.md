---
title: Infrared status light and TV remote
sidebar_label: Infrared status light and TV remote
description: Turn a lamp with an infrared remote into an agent status light, and use any TV remote to answer questions or start a template.
---

# Infrared status light and TV remote

The Flipper can send and receive infrared signals. The bridge uses this in two ways. You can set up one or both.

| Use | What it does |
|---|---|
| [Status light](#status-light) | The Flipper changes the color of a lamp to show the state of your agents. For example: green when a turn is done, red when it fails, blue when a question waits. A turn is the work that an agent does for one prompt. |
| [TV remote](#answer-with-a-tv-remote) | You press a key on any TV remote to answer a question on the Flipper or start a [launch template](launch-and-schedule.md), which is a saved agent, folder and prompt. |

## Before you begin

Check that you have these things.

- The bridge, installed with the [Quickstart](getting-started.md), and the Flipper on and near your computer.
- For the status light: a lamp that has an infrared remote.
- For the TV remote: any common TV remote. To start an agent with a key, you also need a [launch template](launch-and-schedule.md#create-a-template).

Run the commands on this page in a terminal on your computer. Both features work only while the Agent Bridge app is open on the Flipper. The app opens by itself when an agent session sends an update.

## Status light

The Flipper must point at the lamp all the time, because it sends a signal at each change.

### 1. Save the lamp's remote on the Flipper

Use the **Infrared** app of the Flipper. For pictures, see the [Flipper documentation](https://docs.flipper.net/zero/infrared/read).

<Steps>

1. Open the **Infrared** app and choose **Learn New Remote**.
2. Point the lamp's remote at the Flipper and press a button, such as green. The Flipper shows the name of the protocol. If it shows **Unknown**, the bridge cannot send this signal.
3. Choose **Save**, name the button, and save it.
4. In the saved remote, select **+** to add the next button.
5. When you have all the buttons, close the Infrared app. You do not need to open Agent Bridge: the test in step 3 opens it.

</Steps>

Then list the remotes and buttons that the Flipper saved:

```sh
flipper-bridge ir remotes
```

The command prints one line for each button. The line starts with the names of the remote and the button, such as Lamp:Green.

### 2. Map events to buttons

An event is a change in the state of your agents. For an event without a button, the Flipper sends nothing.

| Event | When it happens |
|---|---|
| **question** | A question or a permission prompt opens on the Flipper. |
| **done** | A turn ends without an error. |
| **failed** | A turn fails. |
| **needs_you** | An agent waits for an answer that you can give only at the computer, such as a plan approval. |
| **working** | An agent starts to work, or you answer a question. |
| **idle** | No agent works and no question waits. After **done** or **failed**, this event comes only when the finished session closes. |

Each command maps one event to one button. These examples use a remote named **Lamp** with the buttons **Green**, **Red**, **Blue** and **Off**. Use your own names. If a name has a space, put quotes around the text.

```sh
flipper-bridge ir on done Lamp:Green
flipper-bridge ir on failed Lamp:Red
flipper-bridge ir on question Lamp:Blue
flipper-bridge ir on idle Lamp:Off
```

### 3. Test it

Point the top of the Flipper at the lamp. Then send the signal of one event yourself:

```sh
flipper-bridge ir send done
```

The lamp turns green, and the command prints "Sent". From now on, the lamp keeps the color of the latest event until the next one. If one agent finishes while another waits for you, the lamp turns green.

:::note
The Flipper sends **at most one signal per second**. It sends no signal while the connection is down or another Flipper app is open.
:::

### Change the mappings

To see your mappings:

```sh
flipper-bridge ir list
```

To map an event to a different button, run the command from step 2 again. To remove a mapping:

```sh
flipper-bridge ir off done
```

If you change a remote on the Flipper later, tell the bridge to read the remotes again:

```sh
flipper-bridge ir reload
```

## Answer with a TV remote

A key on a TV remote can answer a permission prompt from Claude Code or a [question from an agent](ask-a-question.md). A key can also start a launch template.

### 1. Turn IR remote on

On the Flipper, in the Agent Bridge app (**Apps, Tools, Agent Bridge**): **Settings, General, IR remote: on**.

<Screen src="/img/settings-ir.png" alt="Settings, General on the Flipper with the IR remote row selected" caption="Settings, General, IR remote." />

You can also turn it on from the computer. The first command changes the setting and closes the Agent Bridge app. The second command opens the app again.

```sh
flipper-bridge settings set ir_remote=on
flipper-bridge connect
```

### 2. Learn the remote's buttons

Keep the Agent Bridge app open. Run a command, point the remote at the Flipper, and press one key within 30 seconds. The Flipper shows "Learned" and the name of the key. Your TV can also react to the key, so choose one that it does not use.

This command teaches a key that picks the first option, which is Allow in a permission prompt:

```sh
flipper-bridge ir learn approve
```

This command teaches a key that picks the second option, which is Deny in a permission prompt. You choose the name of the key, here **two**:

```sh
flipper-bridge ir learn two --action option:2
```

This command teaches a key that starts a launch template. A template with the name Morning review must exist:

```sh
flipper-bridge ir learn play --action launch:"Morning review"
```

A key with the name **approve** or **deny** gets the action of that name. For any other name, use **--action**.

| Action | What the key does |
|---|---|
| **approve** | Picks the first option of the open question, whatever that option says. |
| **deny** | Takes the question off the Flipper, the same as **Back**. **It does not pick Deny.** A permission prompt stays open in the terminal. |
| **option:N** | Picks option N, from 1 to 4. Use **option:2** to deny a permission prompt. |
| **launch:NAME** | Starts that launch template. |

### 3. Test a key

The first command shows a test question on the Flipper. Press the approve key within 2 minutes. The Flipper shows "Approved". The second command removes the test question from the home screen.

```sh
flipper-bridge ask "Test question" --opts "Allow|Deny" --agent test --project test
flipper-bridge remove --agent test --project test
```

A remote key never answers a [badge question](nfc.md#approve-commands-with-a-badge), which is a permission prompt that needs your NFC tag.

### Change the keys

The list command in [Change the mappings](#change-the-mappings) also shows your keys. To change a key, run the learn command again with the same name. To forget a key:

```sh
flipper-bridge ir remove play
```

## Problems

For other problems, see [Troubleshooting](troubleshooting.md).

| You see | Fix |
|---|---|
| **Lamp.ir is not on the Flipper** | Save the remote in the Infrared app first. |
| **... has no button 'Purple'** | The button name is wrong. Names are case-sensitive. |
| **... is not in ir.json** | Map the signal first. See [Map events to buttons](#2-map-events-to-buttons). |
| **... cannot be sent: raw signal** | The Flipper could not decode the signal of this button. Use a different button or remote. |
| **the Flipper is in use by another app** | An agent uses another Flipper app. Wait until that app closes. |
| **the link is off**, **the daemon is not running** | The connection is off, or the bridge's background program stopped. [Connect again](troubleshooting.md#bluetooth-connection). |
| **No key in 30 s** | Turn IR remote on. Keep the Agent Bridge app open. Use a common TV remote. |
| **this remote key is already ...** | You already taught the bridge this key under another name. Remove that name first. |
| **Nothing to approve**, **No open question**, **No option ... to pick** | No question is open that this key can answer. |
| **IR not available** | The infrared hardware is busy, or the Flipper has too little free memory. In [Settings, General](settings.md#general), turn IR remote off and on again. |

If **the lamp does not react** and you see no error, move the Flipper nearer and point its top at the lamp.

## The mapping file

Your mappings and keys are in the file ~/.config/flipper-agent-bridge/ir.json. You can edit it yourself. The bridge reads the file again after each change.
