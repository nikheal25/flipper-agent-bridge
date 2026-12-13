---
title: Launch and schedule
sidebar_label: Launch and schedule
description: Save an agent, a folder and a prompt as a template, and start it from the Flipper, the command line, a schedule, an NFC tag or a remote.
---

# Launch and schedule

A **launch template** starts a new agent session in a folder, with a prompt you wrote. Start it from the Flipper's Launch screen, the command line, a schedule, an [NFC tag](nfc.md) or a [TV remote](infrared.md). The new session shows on the Flipper like any other.

Templates are **optional**: setup creates none, and agents you start yourself show as usual.

:::warning
A template runs an agent **with your rights and nobody watching**. Give it a narrow prompt and a folder you would let it work in alone. Anyone holding the Flipper can start your templates. To stop every start at once, see [Turn launching off](#turn-launching-off).
:::

## Create a template

This template reviews yesterday's commits in my-app every weekday at 9:00:

```sh
flipper-bridge launch add "Morning review" --description "Risks in yesterday's commits" --cwd ~/code/my-app --prompt "Review yesterday's commits and list risks" --schedule "0 9 * * 1-5"
```

To see your templates, with their schedule and next run:

```sh
flipper-bridge launch list
```

| Option | What it sets |
|---|---|
| **--description** | A short line for the Flipper, up to 40 characters. |
| **--cwd** | The folder the agent starts in. |
| **--prompt** | What the agent is asked to do. |
| **--agent** | claude (the default), codex, gemini or cursor-agent. |
| **--mode** | headless (the default) or terminal. See [Modes](#modes). |
| **--schedule** | When it starts by itself. See [Schedule](#schedule). |
| **--arg** | An extra argument for the agent. Repeat it for more. |
| **--max-running** | How many runs of this template may run at once. |
| **--replace** | Overwrite a template with the same name. |

The prompt may hold \{date\}, \{time\}, \{project\} and \{cwd\}. They are filled in when the run starts.

## Start a template

### From the Flipper

Press **Right** on the home list, or pick the Launch row. The list shows your first eight templates and when each runs next.

1. Pick a template with **Up** and **Down**.
2. Press **OK**. The Flipper shows the template's description.
3. Press **OK** again to start it. **Back** cancels.

The Flipper says "Started", or why it did not start.

### From the command line

```sh
flipper-bridge launch run "Morning review"
```

To see what ran, when, and where its output went:

```sh
flipper-bridge launch runs
```

### When a run ends

A headless run gets a row named after its template. When it ends, the row shows **Done** with the end of the output, or **Failed** with the exit code. The next run replaces the row.

| The Flipper says | Why |
|---|---|
| **Started** | The run is alive. |
| **Opened in Terminal** | A terminal run opened its window. |
| **Already running** | This template already runs as often as it may. |
| **Too many runs** | All templates together run as often as they may. |
| **Unknown template** | No template has that name. |
| **Disabled** | The template is turned off. |
| **Launching is off** | All launching is turned off. |
| **Folder missing** | The template's folder does not exist. |
| **No templates** | None saved yet. See [Create a template](#create-a-template). |
| **The computer did not answer** | The run may still have started. Check the run list (below). |
| **Not started** | The link is down. See [Help](troubleshooting.md#bluetooth-connection). |
| **... not found** | The agent program is not installed where the bridge looks. |
| **Terminal mode needs macOS** | Use headless mode on this computer. |
| **Start failed** | The agent program could not start. Run it once by hand to see why. |

A **Failed** row shows only the exit code. The whole output is in the run's log file, which this command lists:

```sh
flipper-bridge launch runs
```

## Modes

| Mode | What happens |
|---|---|
| **headless** | The agent runs in the background with no window. Its output goes to a log file in ~/.config/flipper-agent-bridge/runs. The newest 20 logs stay. |
| **terminal** | macOS opens Terminal in the folder with the agent, so you can watch and type. |

:::caution A headless run cannot ask you
Nobody is there to allow a tool, so a tool the agent is not already allowed to use is refused, and the run may fail. Allow the tools in the agent's own settings first. **The bridge never adds a flag that skips permission checks.**
:::

## Schedule

A template with a schedule starts by itself at that time on the computer's clock. The schedule uses five fields, as in cron: minute, hour, day of month, month, day of week.

| Schedule | Runs |
|---|---|
| 30 14 * * * | Every day at 14:30. |
| 0 9 * * 1-5 | 9:00, Monday to Friday. |
| 0 9,13,17 * * * | 9:00, 13:00 and 17:00. |
| */15 * * * * | Every 15 minutes. |
| 0 8 * jan mon | 8:00 on Mondays in January. |
| @daily, @hourly, @weekly, @weekdays, @monthly | As the name says. |

:::note
The daemon must run for a schedule to fire. Setup installs it as a login service, so it runs whenever you are logged in. A run missed while the Mac slept is not made up later.
:::

## Manage templates

Show one template:

```sh
flipper-bridge launch show "Morning review"
```

Delete it:

```sh
flipper-bridge launch remove "Morning review"
```

Turn one template off:

```sh
flipper-bridge launch disable "Morning review"
```

Turn it on again:

```sh
flipper-bridge launch enable "Morning review"
```

### Turn launching off

To block every start, from the Flipper, a schedule, a tag, a remote and the command line:

```sh
flipper-bridge launch off
```

To allow starts again:

```sh
flipper-bridge launch on
```

## The template file

Templates live in ~/.config/flipper-agent-bridge/launch.json. The bridge reads it again when it changes, so you can also edit it by hand.

```json
{
  "templates": [
    {
      "name": "Morning review",
      "description": "Risks in yesterday's commits",
      "cwd": "~/code/my-app",
      "prompt": "Review yesterday's commits and list risks. Today is {date}.",
      "agent": "claude",
      "mode": "headless",
      "schedule": "0 9 * * 1-5"
    }
  ]
}
```

<details>
<summary>All keys</summary>

| Template key | Meaning |
|---|---|
| **name** | 1 to 24 characters, unique. The Flipper lists the first 8 templates. |
| **description** | Optional, up to 40 characters. |
| **cwd** | The start folder. It must exist when the run starts. |
| **prompt** | Up to 8000 characters. May hold \{date\}, \{time\}, \{project\} and \{cwd\}. |
| **agent** | claude (default), codex, gemini or cursor-agent. |
| **mode** | headless (default) or terminal. |
| **schedule** | Optional, as in [Schedule](#schedule). |
| **enabled** | false turns the template off. |
| **args** | Extra arguments for the agent. |
| **command** | A list that replaces the agent's command. Where \{prompt\} appears, the prompt goes; otherwise it goes last. |
| **max_running** | Runs of this template at once, 1 to 8. Default 1. |

| Top-level key | Meaning |
|---|---|
| **enabled** | false stops every start. |
| **max_running** | Runs of all templates at once, 1 to 16. Default 4. |
| **keep_runs** | Run logs kept, 1 to 200. Default 20. |
| **path** | More folders to look in for the agent program. |

</details>

A template with a mistake is skipped, and the others still load. This command shows the problem:

```sh
flipper-bridge launch list
```
