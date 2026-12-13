---
title: Help
sidebar_label: Help
description: Fix common problems, find answers to common questions, and report a bug.
---

# Help

## First checks

If something looks wrong, start here. This shows the link, the rows and whether the daemon runs:

```sh
flipper-bridge status
```

| Status line | What it means |
|---|---|
| **link: up** | Connected. It also says whether the app runs on the Flipper. |
| **link: idle** | No agent sent anything for a while. The next message connects. |
| **link: off** | You turned the link off. Connect again (below). |
| **link: down** | The Flipper is not found. The daemon retries by itself and says when. Check Bluetooth on the Flipper, and close the phone app. |
| **rows** | Sessions on the Flipper, and how many questions wait. |
| **daemon: running** | The background program runs. **daemon: not running** shows instead when it stopped: connect again (below). |

This shows what the daemon did last:

```sh
flipper-bridge log
```

## The link

| Problem | Fix |
|---|---|
| **The Flipper is not found** | On the Flipper, turn Bluetooth on (Settings, Bluetooth). Close the Flipper Mobile App on your phone. Come closer. Then connect again (below). |
| **macOS never asked for Bluetooth** | Open System Settings, Privacy & Security, Bluetooth, and turn on your terminal app. Then run setup again (below). |
| **No pairing code, or pairing fails** | On the Flipper, open Settings, Bluetooth, and forget the computer. On the Mac, remove the Flipper in System Settings, Bluetooth. Then run setup again. |
| **The Flipper went back to its desktop** | Normal after a quiet stretch. The next agent message opens the app again. |
| **"another app is open on the Flipper"** | Press **Back** on the Flipper until its desktop shows. |
| **"Agent Bridge app is not installed"** | Run setup again (below). |

To connect again:

```sh
flipper-bridge connect
```

To run setup again:

```sh
flipper-bridge setup
```

## Messages from the command line

| The command says | Fix |
|---|---|
| **the bridge is not set up on this computer** | Run setup (below). |
| **not shown: the link is off** | Connect again (below). |
| **the bridge daemon holds the Bluetooth link** | The command needs the link for itself. Use the bridge's own commands, or turn the link off first. |
| **Setup is done with failures** | Fix what the failed step says, then run setup again. It is safe to repeat. |
| **Connection refused** (from an MCP agent) | The daemon is not running. Run setup again. |

## Messages on the Flipper

| The Flipper says | What it means |
|---|---|
| **Computer link lost** | The link dropped. The app waits as long as **Settings, General, Link lost** says, then closes. **Back** closes it now. |
| **Disconnected** | You turned the link off. |
| **No agents yet** | The link is up, and no agent has sent anything yet. |
| **No stats yet** | The agent has not reported any numbers yet. |
| **No messages: edit messages.txt** | The Queue has no lines. See [Send the agent a line](the-screen.md#send-the-agent-a-line). |
| **Not linked**, **No computer link** | The link is down, so nothing was sent. See [The link](#the-link). |
| **(empty folder)**, **... more not shown** | The folder is empty, or has more entries than the screen lists. |
| **IR not available** | The infrared port is busy. Go back to the home list. |

| Files or Diff says | Why |
|---|---|
| **Folder unknown** | The agent has not sent its folder yet. Wait for its next step. |
| **(not a repository)** | The folder is not under git. |
| **(clean: nothing changed)** | git sees no changes. |
| **No answer from the computer** | The daemon did not answer. Press **OK** to retry. |

## The agents

| Problem | Fix |
|---|---|
| **A session has no row** | Start a **new** session: sessions that were open before setup do not show. Still no row? Run setup again. |
| **No row for Cursor or pi** | Install it first, then run setup again. |
| **No plan usage on Stats** | It needs a **Claude Pro, Max or Ultra** plan, and shows after the first reply. Cursor and pi do not report it. |
| **An old row stays** | Remove it by project name, or clear every row (below). |
| **The LED keeps blinking** | A question waits. Open the row and answer it. |
| **The Flipper buzzes too much** | Pick the Quiet profile, or turn Silence on. See [Settings](settings.md). |

To remove one row (use the agent's name and the project folder's name):

```sh
flipper-bridge remove --agent claude --project my-app
```

To clear every row:

```sh
flipper-bridge reset
```

## The Flipper

| Problem | Fix |
|---|---|
| **The Flipper froze** | Hold **Left** and **Back** for 5 seconds to restart it. |
| **The app shows something odd** | Print the Flipper's own log (below) and add it to a bug report. |

To print the Flipper's own log:

```sh
flipper-bridge device-log
```

## Questions

**Does it work over USB?**
No, only over Bluetooth.

**How many sessions can it show?**
Eight. One question shows at a time.

**How far away can the Flipper be?**
Bluetooth range: a few metres indoors.

**Does it work after the Mac restarts?**
Yes. The daemon starts at login, and the next agent message connects.

**Can I keep permission questions in the terminal?**
Yes, if you prefer. Set **permission_wait_s** to **0**. See [Settings](settings.md#daemon-settings-configjson).

**Can the link stay up all the time?**
Yes. Set **idle_disconnect_s** to **0** in [config.json](settings.md#daemon-settings-configjson). It uses more battery.

**Does it send my code anywhere?**
No. Only what the Flipper screen shows goes over Bluetooth to the Flipper. See [What leaves your computer](how-it-works.md#what-leaves-your-computer).

**Other firmware, Linux or Windows?**
Untested. The bridge is built and tested on macOS with the official Flipper firmware.

## Report a bug

Search the [open issues](https://github.com/nikheal25/flipper-agent-bridge/issues) first. If yours is new, [open a bug report](https://github.com/nikheal25/flipper-agent-bridge/issues/new?template=bug_report.yml). The form asks for the output of these two commands:

```sh
flipper-bridge status --json
flipper-bridge log -n 50
```

For a security problem, do not open an issue. [Report it privately](https://github.com/nikheal25/flipper-agent-bridge/security/advisories/new) instead.

More: [Contributing](../contributing.md).
