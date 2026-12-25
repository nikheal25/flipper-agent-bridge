---
title: Launch and schedule agents
sidebar_label: Launch and schedule agents
description: Save an agent, a folder and a prompt as a template, and start it from the Flipper, the command line, a schedule, an NFC tag or a TV remote.
---

# Launch and schedule agents

You can save a task for an AI agent on your computer and start it later, from the Flipper, from the computer or at a set time. The saved task is a **launch template**: an agent, a folder and a prompt.

:::warning
A template runs an agent **with your permissions. It can run while nobody watches**. Give it a narrow prompt. Choose a folder where you can let the agent work alone. Any person who holds the Flipper can start your templates. To block all starts, see [Turn launching off](#turn-launching-off).
:::

## Before you begin

Check that you have these things.

- The bridge, installed with the [Quickstart](getting-started.md).
- An agent that works in your terminal: Claude Code, Codex, Gemini or Cursor's cursor-agent. Start it once and sign in.
- For a start from the Flipper: the Flipper on and near your computer. A start from the command line or a schedule works without the Flipper.

## Create a template

This example lists the risks in yesterday's commits, every weekday at 9:00. Do these steps in a terminal on your computer.

<Steps>

1. Create the template. Replace ~/code/my-app with the folder of your project. The run is headless: it has no window, so it cannot ask you for permission. The two **--arg** options let Claude Code use git log and git show.

   ```sh
   flipper-bridge launch add "Morning review" --description "Risks in yesterday's commits" --cwd ~/code/my-app --prompt "Review yesterday's commits and list risks" --schedule "0 9 * * 1-5" --arg=--allowedTools --arg="Bash(git log:*),Bash(git show:*)"
   ```

2. Start it now, to test it.

   ```sh
   flipper-bridge launch run "Morning review"
   ```

3. Open the Agent Bridge app on the Flipper (**Apps, Tools, Agent Bridge**). Its home screen has one row for each agent session. While Claude Code works, its session has a row. When the run ends, a row named Morning review shows **Done** and the end of the output.

4. Check the schedule. The line of the template shows **next** and the date and time of the next run.

   ```sh
   flipper-bridge launch list
   ```

</Steps>

### Options

The name, **--cwd** and **--prompt** are required. If a value breaks a limit, the command shows an error.

| Option | What it sets |
|---|---|
| **The name** | Up to 24 characters. Use only English letters, digits, spaces and common symbols, but not &#124;. |
| **--cwd** | The folder the agent starts in. It must exist. |
| **--prompt** | The task for the agent, up to 8000 characters. It must not start with a hyphen (-). |
| **--description** | A short line for the Flipper, up to 40 characters, with the same rules as the name. |
| **--agent** | claude (the default), codex, gemini or cursor-agent. |
| **--mode** | headless (the default, no window) or terminal (opens a Terminal window). See [Modes](#modes). |
| **--schedule** | The times when the template starts automatically. See [Schedule](#schedule). |
| **--arg** | An extra argument for the agent program. To add more arguments, repeat the option. If an argument starts with a hyphen, put an equals sign after **--arg**. |
| **--max-running** | The maximum number of headless runs of this template at the same time, 1 to 8. The default is 1. |
| **--replace** | Replaces the template that has the same name. |

The prompt can contain \{date\}, \{time\}, \{project\} (the name of the folder) and \{cwd\} (the full path of the folder). The bridge fills them in when the run starts.

:::tip Ready-made templates
The repository has five templates that use the Flipper's radios and readers, such as "Scan the air". See [Identify signals and cards](sense.md#start-a-task-from-the-flipper).
:::

## Start a template

You can start a template in the ways below. You can also start it with a [schedule](#schedule), an [NFC tag](nfc.md#start-a-template-with-a-tag) or a [TV remote](infrared.md#answer-with-a-tv-remote). An agent that has the [Flipper tools](mcp.md#available-tools) can start one too.

### From the Flipper

On the home screen of the Agent Bridge app, press **Right** or select the Launch row. The Launch screen shows your first eight templates and the next run time of each.

<Steps>

1. Pick a template with **Up** and **Down**.
2. Press **OK**. The Flipper shows the template's description.
3. Press **OK** again to start it. **Back** cancels.

</Steps>

A small triangle to the left of a name means that the template runs now. After a start, the Flipper shows **Started**, or **Opened in Terminal** in terminal mode. The table shows the messages that need an action.

| The Flipper says | Why, and what to do |
|---|---|
| **Already running** | This template reached its maximum number of runs. Wait until a run ends. |
| **Too many runs** | All templates together reached the maximum. Wait until a run ends. |
| **Disabled** | You turned the template off. See [Manage templates](#manage-templates). |
| **Launching is off** | You turned all launching off. See [Turn launching off](#turn-launching-off). |
| **Folder missing** | The template's folder does not exist. |
| **The computer did not answer** | The run can still start. To check, [list the runs](#from-the-command-line). |
| **No computer link** | The connection is down. See [Troubleshooting](troubleshooting.md#bluetooth-connection). |
| **... not found** | The bridge cannot find the agent program. Install it, or add its folder to **path** in [the template file](#the-template-file). |
| **Terminal mode needs macOS** | Use headless mode on this computer. |
| **Start failed** | The agent program did not start. Start the agent in a terminal to see the cause. |

### From the command line

To start a template, use the run command from [step 2](#create-a-template). To list the recent runs:

```sh
flipper-bridge launch runs
```

Each line shows the start time, the template, the process ID (pid), the state, where the start came from, and the log file. A run that ended shows **exit** and the exit code in place of **running**.

```text title="Output"
2026-12-26 09:00:00  Morning review            pid 12345   running   cli      /Users/you/.config/flipper-agent-bridge/runs/20261226-090000-morning-review.log
```

### When a run ends

When a headless run ends, the Flipper shows a row with the name of the template. The row shows **Done** or **Failed**, with the last part of the output. The next run replaces the row. The full output is in the log file. During the run, Codex and Gemini have no session row, unless they [show their status](agent-status.md).

### Stop a run

The bridge has no command that stops a run. In terminal mode, stop the agent in its window. For a headless run, find its pid with the list of runs, and end that process:

```sh
kill 12345
```

This signals only the agent. A program that the agent started can continue.

## Modes

The mode sets whether you can see the agent while it runs.

| Mode | What happens |
|---|---|
| **headless** | The agent runs in the background. Its output goes to a log file in ~/.config/flipper-agent-bridge/runs. The bridge keeps the newest 20 logs. |
| **terminal** | macOS opens a Terminal window and starts the agent there. You can watch and type. The Flipper shows no result row, and the limits on the number of runs do not apply. |

:::warning A headless run cannot ask you
The run can fail if the agent needs a tool that you did not allow. Allow the tools before the run, in the agent's own settings or with **--arg**. The argument --allowedTools works only with Claude Code. **The bridge never adds a flag that skips permission checks.**
:::

## Schedule

A template with a schedule starts automatically at the set time on your computer's clock. The schedule has five fields, as in cron: minute, hour, day of month, month, day of week.

| Schedule | Runs |
|---|---|
| 30 14 * * * | Every day at 14:30. |
| 0 9 * * 1-5 | 9:00, Monday to Friday. |
| 0 9,13,17 * * * | 9:00, 13:00 and 17:00. |
| */15 * * * * | Every 15 minutes. |
| 0 8 * jan mon | 8:00 on Mondays in January. |
| @hourly, @daily, @weekly, @monthly | At the start of each hour, day, week (Sunday) or month. |
| @weekdays | 9:00, Monday to Friday. |

If you set both a day of month and a day of week, the template runs on every day that matches one of them.

:::note
A schedule works only while the daemon, the bridge's background program on your computer, runs. On macOS, it starts when you log in. On other systems, it starts with the next agent session. If your computer sleeps at the scheduled time, that run does not happen later.
:::

## Manage templates

To change a template, run the add command again with the same name, all its options and **--replace**. You can also edit [the template file](#the-template-file).

To show all the values of one template:

```sh
flipper-bridge launch show "Morning review"
```

To turn a template off:

```sh
flipper-bridge launch disable "Morning review"
```

To turn it on again:

```sh
flipper-bridge launch enable "Morning review"
```

To delete it:

```sh
flipper-bridge launch remove "Morning review"
```

### Turn launching off

This command blocks every start, also from a schedule or an agent. It does not stop a current run.

```sh
flipper-bridge launch off
```

To allow starts again:

```sh
flipper-bridge launch on
```

## The template file

All templates are in one file, which you can edit yourself. The bridge reads the file again after each change. The Flipper lists the first eight templates, in the order of the file.

```json title="~/.config/flipper-agent-bridge/launch.json"
{
  "templates": [
    {
      "name": "Morning review",
      "description": "Risks in yesterday's commits",
      "cwd": "~/code/my-app",
      "prompt": "Review yesterday's commits and list risks.",
      "agent": "claude",
      "mode": "headless",
      "schedule": "0 9 * * 1-5",
      "args": ["--allowedTools", "Bash(git log:*),Bash(git show:*)"]
    }
  ]
}
```

The keys have the same meaning and limits as the [options](#options).

<details>
<summary>More keys</summary>

| Template key | Meaning |
|---|---|
| **enabled** | false turns the template off. |
| **max_running** | The same as **--max-running**. |
| **command** | A list that replaces the command of the agent. The bridge puts the prompt in place of \{prompt\}. Without \{prompt\}, the bridge adds the prompt at the end. |

| Top-level key | Meaning |
|---|---|
| **enabled** | false stops every start. |
| **max_running** | Maximum headless runs of all templates at the same time, 1 to 16. Default 4. |
| **keep_runs** | Number of run logs that the bridge keeps, 1 to 200. Default 20. |
| **path** | More folders where the bridge looks for the agent program. |

</details>

The bridge skips a template that has an error. The list command in [step 4](#create-a-template) shows the error. If a template still does not start, see [Troubleshooting](troubleshooting.md#optional-features).
