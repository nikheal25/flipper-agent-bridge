---
title: Launch and schedule
sidebar_label: Launch and schedule
description: Start a new agent session from a named template, by hand, from the Flipper, over MCP, or on a schedule.
---

# Launch and schedule

A launch template starts a new agent session in a folder with a fixed prompt. Start one from the computer, the Flipper's Launch screen, MCP, an [NFC tag](nfc.md), an [IR key](infrared.md), or a schedule. The session's own hooks give it a row.

:::warning Security
- A template runs an agent with your rights and nobody watching. Use a narrow prompt and a folder you would let it work in alone.
- Templates exist only on the computer, in `launch.json`. The Flipper, MCP, tags and remote keys send a template's name, never a prompt, folder or command.
- Whoever holds the Flipper, or a mapped tag or key, can start that template. Any local program can start any template by name through the MCP endpoint. `flipper-bridge launch off` stops every start.
- No default command skips permission prompts. Adding such a flag through `args` removes the last check.
- `launch.json` and the run logs are owner-only. The logs hold the agent's output.
:::

## Define a template

```sh
flipper-bridge launch add "Morning review" --description "Risks in yesterday's commits" --cwd ~/code/my-app --prompt "Review yesterday's commits and list risks" --schedule "0 9 * * 1-5"
# templates with schedule and next run
flipper-bridge launch list
```

| Option | Meaning |
|---|---|
| `--description TEXT` | Up to 40 characters, shown on the Flipper. |
| `--agent claude` | Also `codex`, `gemini`, `cursor-agent`. |
| `--mode headless\|terminal` | See [Modes](#modes). |
| `--schedule "CRON"` | See [Schedule](#schedule). |
| `--arg X` | An extra argument for the agent; repeat it. |
| `--max-running N` | Runs of this template alive at once. |
| `--replace` | Overwrite the template with this name. |

Templates live in `~/.config/flipper-agent-bridge/launch.json` (`FZ_HOME` moves the folder). The daemon re-reads it when it changes.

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

| Template key | Meaning |
|---|---|
| `name` | 1 to 24 printable ASCII characters, no `\|`, unique. The Flipper lists the first 8. |
| `description` | Optional, up to 40 characters. |
| `cwd` | Start folder. `~` expands. It must exist when the run starts. |
| `prompt` | Up to 8000 characters, not starting with `-`. Placeholders: `{date}`, `{time}`, `{project}`, `{cwd}`. |
| `agent` | `claude` (default), `codex`, `gemini`, `cursor-agent`. With `command`, any name. |
| `mode` | `headless` (default) or `terminal`. |
| `schedule` | Optional cron. |
| `enabled` | `false` blocks the template everywhere. |
| `args` | Extra arguments after the program name. |
| `command` | A list that replaces the agent's command, such as `["/opt/tools/my-agent", "--ask", "{prompt}"]`. Without `{prompt}`, the prompt goes last. |
| `max_running` | 1 to 8, default 1. |

Top level: `enabled` (`false` stops every start), `max_running` (all templates, 1 to 16, default 4), `keep_runs` (logs kept, 1 to 200, default 20), `path` (extra folders to find the agent program). A template with a mistake is skipped and the rest load; `launch list` and the daemon log show a `problem:` line.

## Modes

| Mode | Command for `claude` | What happens |
|---|---|---|
| `headless` | `claude [args] -p <prompt>` | Runs detached with no window. Output goes to `~/.config/flipper-agent-bridge/runs/`, for example `20250131-090000-morning-review.log`. The newest `keep_runs` logs stay. |
| `terminal` | `claude [args] <prompt>` | macOS only. Opens Terminal in the folder with the interactive agent. |

Other agents: `codex exec <prompt>` / `codex <prompt>`, `gemini -p` / `gemini -i`, `cursor-agent -p` / `cursor-agent`.

The program is searched in the daemon's `PATH`, the `path` folders, then `~/.local/bin`, `~/.claude/local`, `~/bin`, `~/.bun/bin`, `~/.npm-global/bin`, `/opt/homebrew/bin` and `/usr/local/bin`. Otherwise the run fails with `<program> not found`.

## Start a template

```sh
flipper-bridge launch run "Morning review"
flipper-bridge launch runs
```

`run` goes through the daemon and prints `{"name": ..., "ok": true, "note": "Started", "pid": ..., "log": ...}`, or `ok: false` with the reason and exit 1. `runs` lists what the daemon started: time, template, pid, `running` or `exit N`, who asked (`cli`, `device`, `mcp`, `nfc`, `ir`, `schedule`) and the log file.

| Note | Meaning |
|---|---|
| `Started` / `Opened in Terminal` | A headless run is alive / Terminal was asked. |
| `Already running` | `max_running` runs of this template are alive. |
| `Too many runs` | The top-level `max_running` is reached. |
| `Unknown template` / `Disabled` / `Launching is off` | No such name / `enabled: false` on it / on the file. |
| `Folder missing` | `cwd` does not exist. |
| `<program> not found` | The agent program is not installed where the daemon looks. |

Headless runs keep running if the daemon stops; a restarted daemon does not know them. When one ends, the Flipper shows a row `launch:<template>`: Done, or `Failed (exit N)`, with the end of the output. The next run replaces it. A terminal run gets no row.

Over MCP use `flipper_launch_list` and `flipper_launch_run(name)`.

## Schedule

The daemon starts a template with a `schedule` at that local time, so it must be running. On macOS, use the [login service](daemon.md#login-service). The schedule has five fields: minute, hour, day of month, month, day of week.

| Form | Example | Meaning |
|---|---|---|
| `*` | `* * * * *` | Every minute. |
| Number | `30 14 * * *` | 14:30 daily. |
| List | `0 9,13,17 * * *` | 09:00, 13:00, 17:00. |
| Range | `0 9 * * 1-5` | 09:00, Monday to Friday. |
| Step | `*/15 * * * *` | Every 15 minutes. `10-30/10` is 10, 20, 30. |
| Names | `0 8 * jan mon` | Three-letter English month and day names, also in ranges (`mon-fri`). |

Day of week: 0 and 7 are Sunday. When day of month and day of week are both set, either matching runs it, as in cron. Aliases: `@hourly`, `@daily`, `@midnight`, `@weekdays`, `@weekly`, `@monthly`.

- Missed runs are not caught up. After sleep the daemon log gets one `schedule: N run(s) missed ... not catching up` line.
- `max_running` holds: a scheduled start is skipped and logged as `Already running`.
- Every start and refusal is in `flipper-bridge daemon log`.

## Commands

```sh
flipper-bridge launch list
flipper-bridge launch show NAME
flipper-bridge launch remove NAME
# allow or block one template, or every start
flipper-bridge launch disable NAME
flipper-bridge launch enable NAME
flipper-bridge launch off
flipper-bridge launch on
```

See also: [wire messages](../reference/wire-messages.md#launch), [daemon ops](../reference/daemon-socket.md), [MCP tools](../reference/mcp-tools.md).
