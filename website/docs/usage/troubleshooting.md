---
title: Troubleshooting
sidebar_label: Troubleshooting
description: Fix common problems with the Bluetooth connection, the agents and the Flipper, and report a bug.
---

# Troubleshooting

Use this page when the Flipper shows nothing, or shows a message that you do not understand. Run the commands in a terminal on your computer. The **daemon** is the bridge's background program on your computer. It holds the Bluetooth connection to the Flipper.

## First checks

This command shows the state of the connection and the daemon:

```sh
flipper-bridge status
```

When everything works, the output is similar to this:

```text title="Output"
link: up (Flipper Xxxxxx, app running)
rows: 2, open questions: 0
daemon: running (login service)
```

Find your output in this table.

| Status line | What it means | What to do |
|---|---|---|
| **link: up**, app running | The computer and the Flipper are connected. | If a session is missing, see [Session rows](#session-rows). |
| **link: up**, app not running | The Agent Bridge app is closed on the Flipper. | Close any other app on the Flipper. Then [connect again](#two-commands). |
| **link: idle** | No agent sent a message for 15 minutes, so the daemon closed the connection. | Nothing. The next agent message connects again. To change the time, see the [daemon settings](settings/computer.md). |
| **link: off** | You turned the connection off. | [Connect again](#two-commands). |
| **link: down** | The computer cannot reach the Flipper. | See [Bluetooth connection](#bluetooth-connection). |
| **daemon: not running** | The background program is stopped. | [Connect again](#two-commands). If that fails, [run setup](#two-commands). |

### The two commands that fix most problems {#two-commands}

**Connect again** to turn the connection on and open the app on the Flipper:

```sh
flipper-bridge connect
```

**Run setup** to install all parts again and restart the daemon. You can repeat this safely. Setup keeps your settings.

```sh
flipper-bridge setup
```

### Check that the fix worked

This command shows "Hello" on the Flipper for 6 seconds. It then prints **ok: the Flipper showed "Hello"**.

```sh
flipper-bridge test
```

If it prints **not shown** and a reason, find the reason in the tables below, or read the log of the daemon:

```sh
flipper-bridge log
```

To see new lines while you test, add -f. Press **Ctrl+C** to stop.

```sh
flipper-bridge log -f
```

## Bluetooth connection

These problems stop the connection between the computer and the Flipper.

| Problem | Fix |
|---|---|
| **The Flipper is not found** | On the Flipper, turn Bluetooth on (Settings, Bluetooth). Close the Flipper phone app, because the Flipper accepts only one connection. Move the Flipper nearer to the computer. Then [connect again](#two-commands). If it still fails, restart the Flipper. |
| **macOS never asked for Bluetooth** | Open System Settings, Privacy & Security, Bluetooth, and turn on your terminal app. Then [run setup](#two-commands). |
| **No pairing code, or pairing fails** | On the Flipper, use Settings, Bluetooth, Forget All Paired Devices. On macOS, remove the Flipper in System Settings, Bluetooth. Then [run setup](#two-commands). |
| **"another app is open on the Flipper"** | Press **Back** on the Flipper until its desktop shows. |
| **"Agent Bridge app is not installed"** | [Run setup](#two-commands). |

## Messages from the command line

A bridge command shows one of these messages when it cannot do its task.

| The command says | Fix |
|---|---|
| **command not found: flipper-bridge** | Run the command below this table, then open a new terminal. If the message returns, [install the bridge](getting-started.md) again. |
| **the bridge is not set up on this computer** | The bridge was uninstalled, or never set up. [Run setup](#two-commands). |
| **the daemon is not running** | [Connect again](#two-commands). If that fails, [run setup](#two-commands). |
| **bridge daemon did not come up**, **bridge daemon did not answer** | [Run setup](#two-commands). If the message returns, another program may be using the bridge's port. See [The port is in use](mcp.md#the-port-is-in-use). |
| **Connection refused** (from an agent that uses the Flipper tools) | The daemon is stopped. [Connect again](#two-commands). If that fails, [run setup](#two-commands). |
| **The Flipper is not advertising** | The computer cannot find the Flipper. See [Bluetooth connection](#bluetooth-connection). |
| **not shown: the link is off** | [Connect again](#two-commands). |
| **the Flipper is in use** | An agent has another Flipper app open. Tell the agent to close it. If no agent closes it, the first agent message after 5 minutes closes it. The time is up to 30 minutes if the agent asked for more. |
| **the bridge daemon holds the Bluetooth link** | Some commands, such as flipper-bridge ping, connect to the Flipper directly. Run flipper-bridge disconnect, then the same command again. Then [connect again](#two-commands). |
| **Setup is done with failures** | Find the step with **failed** in the output and correct the problem that it names. Then [run setup](#two-commands) again. |

This command lets your terminal find flipper-bridge:

```sh
uv tool update-shell
```

For infrared and NFC commands, see [Infrared: problems](infrared.md#problems) and [NFC: problems](nfc.md#problems).

## Messages on the Flipper

The Agent Bridge app shows these messages.

| The Flipper says | What it means and what to do |
|---|---|
| **Disconnected: Computer link lost** | The connection dropped. This is normal after 15 minutes without agent activity: the next agent message opens the app again. Otherwise, [connect again](#two-commands). |
| **No agents yet** | This is normal. The Flipper is connected, but no agent sent a message yet. Start a new agent session. |
| **No stats yet** | This is normal at the start of a session. The agent did not send any statistics yet. |
| **No messages: edit messages.txt** | The Queue tab, which holds messages for the agent, is empty. See [Send a saved message](saved-messages.md#change-the-messages). |
| **Not linked**, **No computer link** | The Flipper is not connected to the computer, so your button press or NFC tap had no effect. See [Bluetooth connection](#bluetooth-connection). |
| **(empty folder)**, **... more not shown** | The folder is empty, or it has more entries than the screen shows. |
| **Not queued** | The Flipper is not connected, or the session ended. The agent does not get the message. |
| **NFC not available** | The NFC chip is busy, or the Flipper has too little free memory. Go back to the home screen of the app. The Flipper then tries again. |
| **IR not available** | The infrared hardware is busy, or the Flipper has too little free memory. On the home screen, press **Left** to open Settings. In General, turn IR remote off and on again. |

After an NFC tap or a button press on a TV remote, the app shows one of these short messages for a moment.

| The Flipper says | What it means |
|---|---|
| **Approved**, **Dismissed**, **Picked** and an option | The tap or the key answered the open question. |
| **Started** and a template name | The tap or the key started a launch template. |
| **Learned** and a name | The bridge saved the tag or the key that you taught it. |
| **Not stored** | The bridge could not save the tag or the key. The terminal shows the reason. |
| **Tag read**, or the name of a tag | An agent waited for a tap, and it got this tag. |
| **Unknown tag** | The bridge does not know this tag. Teach the bridge the tag first. See [NFC tags and badge](nfc.md). |
| **Wrong badge** | A badge question is open, and this tag is not your badge. The question stays open. |
| **Nothing to approve**, **No open question** | No question is open that this tap or key can answer. |

These messages show on the Files and Diff tabs of a session.

| Files or Diff says | What it means and what to do |
|---|---|
| **Folder unknown** | The agent did not send its folder yet. Wait for its next step. |
| **(not a repository)** | The folder is not a git repository. |
| **(clean: nothing changed)** | git finds no changes. |
| **(no version control tool)** | The computer has no git. Install git. |
| **(changes unavailable)** | The daemon could not read the changes. To try again, [refresh the list](files-and-diff.md#refresh-a-list). |
| **No answer from the computer** | The daemon did not answer. Press **OK** to try again. |

## Permission prompts

A permission prompt is a request from the agent to use a tool. If it does not appear on the Flipper, answer it in the terminal, then find the cause here.

| Cause | Fix |
|---|---|
| **The agent is Cursor or pi** | This is normal. Cursor asks only in Cursor. pi has no permission prompts of its own, and a prompt from a pi extension shows only in pi. See [Supported agents](supported-agents.md#differences-between-agents). |
| **A subagent asks, or Claude Code asks a question with choices or shows a plan** | This is normal. The Flipper only alerts you. Answer in Claude Code. See [Permission prompts](questions.md#permission-prompts). |
| **Claude Code already has permission for the tool** | This is normal. Claude Code does not ask, so there is no prompt. |
| **The connection is off or lost** | [Connect again](#two-commands). |
| **The setting permission_wait_s is 0** | Prompts then stay in the terminal. Set a number from 1 to 600 in ~/.config/flipper-agent-bridge/config.json. See the [steps](settings/computer.md). |
| **Another Flipper app is open** | Press **Back** on the Flipper until the app closes. |
| **The session was open before setup** | Start a new session. |

If the Flipper shows **Tap badge to approve**, the command matches one of your badge rules. Tap your badge (your registered NFC tag) or answer in the terminal. To remove a rule, see [Mark risky commands](nfc.md#2-mark-risky-commands).

## Session rows

A row is one line on the home screen of the Agent Bridge app. Each agent session has one row.

| Problem | Fix |
|---|---|
| **A session has no row** | Sessions that you opened before setup do not show. Start a **new** session. If it still has no row, [run setup](#two-commands). |
| **No row for Cursor or pi** | [Run setup](#two-commands) and look at the step **Cursor hooks** or **pi extension**. If it says **skipped**, setup did not find the agent. It looks in your home folder for the folder .cursor (Cursor), or for the folder .pi/agent or the pi command (pi). Open the agent one time, run setup again and start a new session. |
| **No row for Codex or another agent** | Setup does not connect these agents. You add one entry to the agent's configuration file: the [MCP server](mcp.md). Then [let the agent show its status](agent-status.md). |
| **No plan usage on the Stats tab** | Plan usage needs a **Claude Pro, Max or Ultra** plan. It shows after the first reply. Cursor and pi do not send it. |
| **An old row stays** | A row stays for 6 hours after the last update. To remove it now, use a command below this table. |
| **The LED continues to blink** | A question is open. On the home screen, select its row, press **OK** and answer. |
| **The Flipper buzzes too much** | On the home screen, press **Left** to open Settings. Select the Quiet [profile](settings/profiles.md), or turn [Silence](settings/silence.md) on. |

To remove one row, give the name of the agent and the name of the project folder:

```sh
flipper-bridge remove --agent claude --project my-app
```

If two rows have the same agent and project, remove one by its key. The first command shows the keys, under **sessions**. In the second command, replace the example key with yours.

```sh
flipper-bridge status --json
flipper-bridge remove --sid claude:1a2b3c4d
```

To clear every row, use this command. It clears the Flipper and the saved rows, and then restarts the daemon. If the connection was off, it stays off.

```sh
flipper-bridge reset
```

## Stop or restart the daemon

You rarely need these commands. On macOS, this command restarts the daemon, because the login service starts it again by itself. On Linux, it stops the daemon until an agent or a command needs it.

```sh
flipper-bridge daemon stop
```

On macOS, this command stops the daemon and removes the login service. The daemon then starts only when an agent or a command needs it, not when you log in.

```sh
flipper-bridge daemon uninstall
```

This command brings the login service back and starts the daemon:

```sh
flipper-bridge daemon install
```

To stop only the Bluetooth connection, [turn off the connection](settings/disconnect.md).

## Optional features

These features work only after you set them up.

| Problem | Fix |
|---|---|
| **A schedule did not run** | The computer must be awake, you must be logged in, and the daemon must run. A missed run does not start later. List the templates (command below) to see the next run and any error. See [Schedule](launch-and-schedule.md#schedule). |
| **A launch template does not start** | Read the message on the Flipper. See [the messages of the Launch screen](launch-and-schedule.md#from-the-flipper). |
| **A headless run fails** | A headless run has no window, so the agent cannot ask for permission. Allow the tools in the agent first, or use terminal mode. See [Modes](launch-and-schedule.md#modes). |
| **The lamp does not react** | Make sure that the Flipper is connected and that you [mapped the event to a button of the lamp's remote](infrared.md#2-map-events-to-buttons). Point the top of the Flipper at the lamp. See [Infrared: problems](infrared.md#problems). |
| **The TV remote does nothing** | Turn on **IR remote** in [Settings](settings/general.md) and [teach the bridge the key](infrared.md#2-learn-the-remotes-buttons). |
| **The tag does nothing** | Turn on **NFC** in [Settings](settings/general.md), and open the home screen of Agent Bridge. See [NFC: problems](nfc.md#problems). |

To list the templates with their next run and errors:

```sh
flipper-bridge launch list
```

## Flipper problems

These problems are on the Flipper itself.

| Problem | Fix |
|---|---|
| **The Flipper froze** | Hold **Left** and **Back** for 5 seconds to restart it. |
| **The Flipper shows its desktop, not the app** | This is normal after 15 minutes without agent activity, or after the connection drops. The next agent message opens the app again. |
| **The Flipper's own NFC app does not start** | It may not start while Bluetooth is connected. [Turn off the connection](settings/disconnect.md) first. |
| **The app shows unexpected content** | Print the Flipper log (command below) and add it to a [bug report](#report-a-bug). |

To print the Flipper log:

```sh
flipper-bridge device-log
```

This prints the last 8 KB. To print the whole log, add --all.

## All commands

The first command lists every command, with one line about each. The second shows the options of one command, in this example ask.

```sh
flipper-bridge --help
flipper-bridge ask --help
```

This table shows the commands that you rarely need. The commands in the last five rows connect to the Flipper directly. [Turn off the connection](settings/disconnect.md) before you use them, and turn it on again when you are done.

| Command | What it does |
|---|---|
| **daemon** status, start, stop, log, install, uninstall | Manages the daemon and its login service. |
| **hooks** install, uninstall, show | Manages the Claude Code hooks. With install, the option --permission-wait sets how many seconds a prompt stays on the Flipper. |
| **statusline** install, uninstall, show | Manages the Claude Code status line. |
| **pi** install, uninstall, show | Manages the pi extension. With install, the option --no-mcp leaves out the Flipper tools. |
| **install** | Puts the app on the Flipper again. |
| **scan**, **ping**, **info** | Find the Flipper, measure the delay of the connection, show the firmware details. |
| **ls**, **read**, **write** | List, read and write files on the SD card. |
| **start**, **exit** | Start a Flipper app, close it. |
| **press**, **screen** | Press a button, capture the screen. |
| **send**, **alert** | Show a message without the daemon, make the Flipper blink, buzz and beep. |

## Report a bug

A newer version can contain the fix. To [update](install.md#update), run these commands in the flipper-agent-bridge folder that you cloned:

```sh
git pull
uv tool install --reinstall .
flipper-bridge setup
```

If the problem stays, search the [open issues](https://github.com/nikheal25/flipper-agent-bridge/issues). If it is not there, [open a bug report](https://github.com/nikheal25/flipper-agent-bridge/issues/new?template=bug_report.yml). The form asks for your macOS and Flipper firmware versions, and whether the Flipper phone app was connected. It also asks for the output of these three commands:

```sh
flipper-bridge --version
flipper-bridge status --json
flipper-bridge log -n 50
```

The output can contain the name and Bluetooth address of your Flipper, and names of your folders. **Remove personal data before you send the form.**

:::warning Security problems
Do not open a public issue. [Report it privately](https://github.com/nikheal25/flipper-agent-bridge/security/advisories/new) instead.
:::

See also [Frequently asked questions](faq.md) and [Contributing](../contributing.md).
