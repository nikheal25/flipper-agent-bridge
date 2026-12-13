---
title: Infrared
sidebar_label: Infrared
description: Turn a lamp with an infrared remote into an agent status light, and use any TV remote to answer questions or start a template.
---

# Infrared

The Flipper can send and receive infrared. The bridge uses that two ways:

- **A status light.** A lamp with an infrared remote changes colour with your agents: green when a turn is done, red when it fails, blue when a question waits.
- **A clicker.** Any TV remote answers questions or starts a [launch template](launch-and-schedule.md).

Both are **optional** and stay **off until you set them up**; agent rows work without them. The bridge only sends signals you mapped.

## Make a lamp a status light

### 1. Save the lamp's remote on the Flipper

On the Flipper, open the **Infrared** app, choose **Learn New Remote**, and save the lamp's buttons. The examples use the remote name **Lamp** and the buttons **Green**, **Red**, **Blue** and **Off**. Use your own names.

To check what the Flipper saved:

```sh
flipper-bridge ir remotes
```

### 2. Map events to buttons

Each command ties one event to one button of the remote, written as remote:button. Green when a turn is done:

```sh
flipper-bridge ir on done Lamp:Green
```

Red when it fails:

```sh
flipper-bridge ir on failed Lamp:Red
```

Blue when a question waits:

```sh
flipper-bridge ir on question Lamp:Blue
```

Off when every session is idle:

```sh
flipper-bridge ir on idle Lamp:Off
```

If you save a new remote on the Flipper later, tell the bridge to read the list again:

```sh
flipper-bridge ir reload
```

### 3. Test it

```sh
flipper-bridge ir send done
```

The lamp turns green.

| Event | When it fires |
|---|---|
| **question** | A question opens on the Flipper. |
| **done** | A turn ends. |
| **failed** | A turn or a launch fails. |
| **needs_you** | An agent waits for you on the computer. |
| **working** | An agent starts to run, or a question was answered. |
| **idle** | No agent runs or asks any more. |

To see your mappings:

```sh
flipper-bridge ir list
```

To remove one:

```sh
flipper-bridge ir off done
```

:::note
The Flipper sends **at most one signal per second**, and the same signal not twice within 10 seconds. No signal is sent while the link is down or another Flipper app is open.
:::

## Use a remote as a clicker

### 1. Turn the receiver on

On the Flipper: **Settings, General, IR remote: on**. Or from the computer:

```sh
flipper-bridge settings set ir_remote=on
```

### 2. Teach the bridge your keys

Each command waits 30 seconds for you to press a key on the remote:

A key that picks the first option, such as Allow:

```sh
flipper-bridge ir learn approve
```

A key that skips the question, like Back:

```sh
flipper-bridge ir learn deny
```

A key that starts a launch template:

```sh
flipper-bridge ir learn play --action launch:"Morning review"
```

A key that picks option 2:

```sh
flipper-bridge ir learn two --action option:2
```

| Action | What the key does |
|---|---|
| **approve** | Picks the first option of the open question. |
| **deny** | Skips the question, like **Back**. The terminal then asks. To pick Deny instead, use **option:2**. |
| **option:N** | Picks option N, 1 to 4. |
| **launch:NAME** | Starts that launch template. |

A key answers like a button. Keys you did not teach are ignored. A key never answers a [badge question](nfc.md#approve-with-a-badge).

To forget a key:

```sh
flipper-bridge ir remove play
```

## Problems

| You see | Fix |
|---|---|
| **Lamp.ir is not on the Flipper** | Save the remote in the Infrared app first. |
| **... has no button 'Purple'** | The button name is wrong. Names are case-sensitive. |
| **... is not in ir.json** | Map the signal first. See [Map events to buttons](#2-map-events-to-buttons). |
| **too soon after the last signal** | Wait a second: one signal per second. |
| **No key in 30 s** | Turn IR remote on, keep the app open, and use a common remote. |

## The mapping file

The mappings live in ~/.config/flipper-agent-bridge/ir.json, readable by you only. The bridge reads it again when it changes. Agents can send mapped signals through MCP: see [MCP tools](../reference/mcp-tools.md).
