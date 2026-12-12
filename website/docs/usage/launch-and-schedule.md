---
title: Launch and schedule
sidebar_label: Launch and schedule
description: Start a new agent session from a named template, by hand, from the Flipper, over MCP, or on a schedule.
---

# Launch and schedule

A launch template starts a new agent session in a folder with a fixed prompt. You define templates on the computer. You start one from the computer, from the Flipper's Launch screen, from an agent over MCP, with an [NFC tag](nfc.md), with an [infrared remote key](infrared.md), or on a schedule.

The started session's own hooks register it, so it gets a row on the Flipper like any other session.

:::warning Security

Read this first.

- A template runs an agent with your rights, with nobody watching. The agent can read and change what you can. Give it a narrow prompt and a folder you would let it work in alone.
- Templates are defined only on the computer, in `launch.json`. The Flipper, the MCP tools, tags and remote keys send a template's name and nothing else. They cannot send a prompt, a folder or a command.
- Anyone who holds the Flipper can start a template that is listed. Anyone with a tag or a remote key that you mapped to a template can start that template. Any program on the computer that can reach the MCP endpoint (loopback, no authentication) can start any template by name.

  Define only templates you accept that for, and use `flipper-bridge launch off` when you want none to start.
- No default command adds a flag that skips permission prompts. A headless agent that needs a permission it does not have stops or fails. If you add such a flag with `args`, you remove the last check: do it only for a prompt and a folder you trust.
- `flipper-bridge launch` writes `launch.json` as an owner-only file (mode 0600). The run logs are owner-only files too. The run logs hold the agent's output.

:::

## Define a template

```sh
flipper-bridge launch add "Morning review" --description "Risks in yesterday's commits" --cwd ~/code/my-app --prompt "Review yesterday's commits and list risks" --schedule "0 9 * * 1-5"
# the template with its schedule and next run
flipper-bridge launch list
```

`add` checks the whole template before it writes: the name, that the folder exists, the prompt, the agent and the schedule. Options:

| Option | Meaning |
|---|---|
| `--description TEXT` | What the template does, shown on the Flipper. |
| `--agent claude` | Default; also `codex`, `gemini`, `cursor-agent`. |
| `--mode headless\|terminal` | See [Modes](#modes). |
| `--schedule "CRON"` | See [Schedule](#schedule). |
| `--arg X` | An extra argument for the agent command; repeat it. |
| `--max-running N` | Runs of this template alive at once. |
| `--replace` | Overwrite the template with this name. |

The templates live in `~/.config/flipper-agent-bridge/launch.json`. The environment variable `FZ_HOME` moves that folder. You can edit the file by hand.

The daemon reads it again when it changes; no restart is needed.

```json
{
  "enabled": true,
  "max_running": 4,
  "keep_runs": 20,
  "templates": [
    {
      "name": "Morning review",
      "description": "Risks in yesterday's commits",
      "cwd": "~/code/my-app",
      "prompt": "Review yesterday's commits and list risks. Today is {date}.",
      "agent": "claude",
      "mode": "headless",
      "schedule": "0 9 * * 1-5",
      "enabled": true,
      "args": []
    }
  ]
}
```

| Key | Meaning |
|---|---|
| `name` | 1 to 24 printable ASCII characters, no `\|`, unique. The first 8 valid templates in the file are listed on the Flipper. |
| `description` | Optional. What the template does, in up to 40 printable ASCII characters on one line, no `\|`. The Flipper shows it before you start the template. |
| `cwd` | The folder the session starts in. `~` is expanded. It must exist when the run starts. |
| `prompt` | What the agent is asked, up to 8000 characters. It must not start with `-`. Placeholders: `{date}` (2025-01-31), `{time}` (09:00), `{project}` (the folder's name), `{cwd}`. |
| `agent` | `claude` (default), `codex`, `gemini` or `cursor-agent`. With `command`, any name. |
| `mode` | `headless` (default) or `terminal`. See below. |
| `schedule` | Optional. See "Schedule". |
| `enabled` | `false` keeps the template from starting, from anywhere. Default `true`. |
| `args` | A list of extra arguments, put right after the program name. |
| `command` | Optional list that replaces the agent's command, for example `["/opt/tools/my-agent", "--ask", "{prompt}"]`. The item `{prompt}` becomes the prompt; without one the prompt goes last. `~` in the program is expanded. |
| `max_running` | Runs of this template alive at once, 1 to 8. Default 1. |

Top-level keys: `enabled` (`false` turns every start off), `max_running` (runs alive at once over all templates, 1 to 16, default 4), `keep_runs` (run logs kept, 1 to 200, default 20), `path` (a list of extra folders to look for the agent program in).

A template with a mistake is skipped and the others still load. `flipper-bridge launch list` prints a `problem:` line for each one, and the daemon log has the same line. A mistake never stops the daemon.

## Modes

| Mode | Command for `claude` | What happens |
|---|---|---|
| `headless` | `claude [args] -p <prompt>` | Runs without a window, detached from the daemon. Output goes to a log file in `~/.config/flipper-agent-bridge/runs/`, named like `20250131-090000-morning-review.log` (date, time, and the name in lower case with dashes). The newest `keep_runs` logs are kept. |
| `terminal` | `claude [args] <prompt>` | macOS only. Opens the Terminal app in the folder with the interactive agent and the prompt. macOS asks once for permission to control Terminal. |

The other agents: `codex exec <prompt>` and `codex <prompt>`; `gemini -p <prompt>` and `gemini -i <prompt>`; `cursor-agent -p <prompt>` and `cursor-agent <prompt>`. The table is `AGENT_COMMANDS` in `bridge/launch.py`.

The command is an argument list. No shell reads the prompt in headless mode. In terminal mode the line typed into Terminal is quoted with `shlex`, and every run of spaces and line breaks in the prompt becomes one space.

The program is looked for, in order, in the daemon's `PATH`, the `path` folders of `launch.json`, then `~/.local/bin`, `~/.claude/local`, `~/bin`, `~/.bun/bin`, `~/.npm-global/bin`, `/opt/homebrew/bin` and `/usr/local/bin`. A login-service daemon has a short `PATH`, hence the extra folders. When it is not found the run fails with `<program> not found`.

## Start a template

```sh
flipper-bridge launch run "Morning review"
flipper-bridge launch runs
```

- `run` asks the daemon, because the daemon owns the started processes. It prints `{"name": ..., "ok": true, "note": "Started", "pid": ..., "log": ...}`, or `ok: false` with the reason and exit code 1.
- A name that is not in `launch.json` fails before the daemon is asked, with the list of known names.
- When the daemon is not running, `run` and `runs` say so and do not start one: run `flipper-bridge daemon start` first.
- `runs` lists what the daemon started since it started, newest first: time, template, pid, `running` or `exit N`, who asked (`cli`, `device`, `mcp`, `nfc`, `ir`, `schedule`) and the log file. Finished runs past `keep_runs` are dropped.

The notes:

| Note | Meaning |
|---|---|
| `Started` | A headless run is alive. |
| `Opened in Terminal` | Terminal was asked to open the session. |
| `Already running` | `max_running` runs of this template are alive. |
| `Too many runs` | The top-level `max_running` is reached. |
| `Unknown template` | No template has this name. |
| `Disabled` | The template has `enabled: false`. |
| `Launching is off` | `launch.json` has `enabled: false` at the top. |
| `Folder missing` | `cwd` does not exist. |
| `<program> not found` | The agent program is not installed where the daemon looks. |
| `Terminal mode needs macOS` | `terminal` mode on another system. |
| `Start failed: ...` | The system refused to start the process. |

A note is cut to 40 characters.

A terminal-mode run counts as alive only while Terminal is being asked, so `max_running` does not hold a second window back. Headless runs keep running when the daemon stops; a restarted daemon does not know them, so `runs` and `Already running` start fresh.

When a headless run ends, its result stays on the Flipper as its own row, `launch:<template>`: Done, or `Failed (exit N)`, with the end of its output. The template's next run replaces it. A terminal run gets no such row.

On the Flipper, the Launch screen lists the first 8 templates with their next run. OK on one asks `Start <name>?` and shows the template's `description` (a fixed sentence when it has none); OK again starts it and shows the note. From an agent, the MCP tools `flipper_launch_list` and `flipper_launch_run(name)` do the same.

## Schedule

A template with a `schedule` is started by the daemon at that local time. The daemon must be running. On macOS, run it as a login service (`flipper-bridge daemon install`) for schedules you rely on.

The schedule is five fields: minute, hour, day of month, month, day of week.

| Form | Example | Meaning |
|---|---|---|
| `*` | `* * * * *` | Every minute. |
| Number | `30 14 * * *` | 14:30 every day. |
| List | `0 9,13,17 * * *` | 09:00, 13:00 and 17:00. |
| Range | `0 9 * * 1-5` | 09:00, Monday to Friday. |
| Step | `*/15 * * * *` | Every 15 minutes. `10-30/10` is 10, 20, 30. `50/5` is 50 and 55. |
| Names | `0 8 * jan mon` | Three-letter English month and day names, in any case. They also work in ranges: `mon-fri`. |

Day of week: 0 and 7 are Sunday, 1 is Monday. When day of month and day of week are both set (neither starts with `*`), the run happens when either matches, as in cron: `0 12 13 * 5` is noon on the 13th and noon on every Friday.

Aliases: `@hourly` (`0 * * * *`), `@daily` and `@midnight` (`0 0 * * *`), `@weekdays` (`0 9 * * 1-5`), `@weekly` (`0 0 * * 0`), `@monthly` (`0 0 1 * *`).

Rules:

- A minute is handled once. The check runs at the start of every minute.
- Missed runs are not caught up. When the computer slept through one or more runs, the daemon log gets one line, `schedule: N run(s) missed between ... and ... (asleep?); not catching up`, and the next run happens at its normal time.
- `max_running` holds: when the template already has `max_running` runs alive (1 by default), the scheduled start is skipped and logged as `Already running`.
- Every start and every refusal is a line in the daemon log (`flipper-bridge daemon log`), with who asked.
- `flipper-bridge launch list` shows the next run of each template. A schedule that can never match (`0 0 30 2 *`) is rejected.

## Commands

| Command | What it does |
|---|---|
| `flipper-bridge launch list` | The templates, their schedule and next run, and any problems in the file. |
| `flipper-bridge launch show NAME` | One template as JSON. |
| `flipper-bridge launch add NAME --cwd DIR --prompt TEXT [--description TEXT] [--agent claude] [--mode headless\|terminal] [--schedule "CRON"] [--arg X] [--max-running N] [--replace]` | Add a template. |
| `flipper-bridge launch remove NAME` | Delete a template. |
| `flipper-bridge launch run NAME` | Start a template now, through the daemon. |
| `flipper-bridge launch runs` | The runs the daemon started. |
| `flipper-bridge launch enable NAME`, `disable NAME` | Let one template start, or keep it from starting. |
| `flipper-bridge launch on`, `off` | Turn every start on or off. |

Reference: [wire messages](../reference/wire-messages.md#launch), [daemon ops](../reference/daemon-socket.md), [MCP tools](../reference/mcp-tools.md).
