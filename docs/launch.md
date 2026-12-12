# Launch templates and schedule

A launch template starts a new agent session in a folder with a fixed prompt. You define templates on the computer, and you start one:

- from the computer, from the Flipper's Launch screen, or from an agent over MCP;
- from an NFC tag or a remote key ([hardware.md](hardware.md));
- on a schedule.

The started session's own hooks register it, so it gets a row on the Flipper like any other session.

Launching is off until you add a template: with no `launch.json`, nothing starts.

## Security

Read this first.

- A template runs an agent with your rights, with nobody watching. The agent can read and change what you can. Give it a narrow prompt and a folder you would let it work in alone.
- Templates are defined only on the computer, in `launch.json`. The Flipper, the MCP tools, the NFC tags and the remote keys send a template's name and nothing else. They cannot send a prompt, a folder or a command.
- Anyone who holds the Flipper can start a template that is listed. Any program on the computer that can reach the MCP endpoint (loopback, no authentication) can too. List only templates you accept that for. Use `flipper-bridge launch off` when you want none to start.
- No default command adds a flag that skips permission prompts. A headless agent that needs a permission it does not have stops or fails. If you add such a flag with `args`, you remove the last check. Do it only for a prompt and a folder you trust.
- `launch.json` and the run logs are owner-only files (mode 0600). The run logs hold the agent's output.

## Define a template

```sh
flipper-bridge launch add "Morning review" --description "Risks in yesterday's commits" --cwd ~/code/my-app --prompt "Review yesterday's commits and list risks" --schedule "0 9 * * 1-5"
```

`add` checks the name, the folder (it must exist), the prompt and the schedule before it writes. It prints the stored template as JSON, for example `{"added": "Morning review", "name": "Morning review", ...}`. A template with the same name is an error; add `--replace` to overwrite it.

The options of `add`:

| Option | What it does |
|---|---|
| `NAME` | The template's name. 1 to 24 printable ASCII characters, no `\|`. |
| `--cwd DIR` | Required. The folder the session starts in. A path that starts with `~` is stored as you typed it; any other path is stored in full. |
| `--prompt TEXT` | Required. What the agent is asked. See `prompt` below. |
| `--description TEXT` | What the template does, shown on the Flipper before it starts. Up to 40 printable ASCII characters. |
| `--agent NAME` | `claude` (the default), `codex`, `gemini` or `cursor-agent`. |
| `--mode MODE` | `headless` (the default) or `terminal`. See "Modes". |
| `--schedule "CRON"` | When the daemon starts it by itself. See "Schedule". |
| `--arg X` | An extra argument for the agent command. Repeat it for more than one. |
| `--max-running N` | Runs of this template alive at once, 1 to 8. The default is 1. |
| `--replace` | Overwrite the template that has this name. |

Then look at the result:

```sh
# every template, its schedule and its next run
flipper-bridge launch list

# one template as JSON
flipper-bridge launch show "Morning review"
```

`list` prints one block per template: the name, the agent, the mode, the schedule with its next run (`next 2025-01-31 09:00`) or `-`, then the folder and the description. It reads the file itself, so it works without the daemon. It also marks what is wrong:

- `disabled` when a template cannot start, and `(not on the device)` after the first 8, which the Flipper does not show.
- `launching is off` when the master switch is off.
- A `problem:` line for each template it skipped.

## `launch.json`

The templates live in `~/.config/flipper-agent-bridge/launch.json` (the folder `FZ_HOME` names). `flipper-bridge launch` writes this file, and you can also edit it by hand. The daemon reads it again when it changes; no restart is needed.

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
| `name` | 1 to 24 printable ASCII characters, no `\|`, unique. The first 8 templates in the file are listed on the Flipper. |
| `description` | Optional. What the template does, in up to 40 printable ASCII characters on one line, no `\|`. The Flipper shows it before you start the template. |
| `cwd` | The folder the session starts in. `~` is expanded. It must exist when the run starts. |
| `prompt` | What the agent is asked, up to 8000 characters. It must not start with `-`. Placeholders: `{date}` (2025-01-31), `{time}` (09:00), `{project}` (the folder's name), `{cwd}` (the full folder path). Other braces stay as they are. |
| `agent` | `claude` (default), `codex`, `gemini` or `cursor-agent`. With `command`, any name: it then only picks the agent's mark on the Flipper. |
| `mode` | `headless` (default) or `terminal`. See "Modes". |
| `schedule` | Optional. See "Schedule". |
| `enabled` | `false` keeps the template from starting, from anywhere. Default `true`. |
| `args` | Extra arguments, put right after the program name. |
| `command` | Optional list that replaces the agent's command, for example `["/opt/tools/my-agent", "--ask", "{prompt}"]`. The item `{prompt}` becomes the prompt; without one the prompt goes last. `~` in the program is expanded. Only a hand edit sets it. |
| `max_running` | Runs of this template alive at once, 1 to 8. Default 1. |

Top-level keys:

| Key | Default | Meaning |
|---|---|---|
| `enabled` | `true` | `false` turns every start off: schedule, device, MCP, tags, remote keys and `flipper-bridge launch run`. |
| `max_running` | 4 | Runs alive at once over all templates, 1 to 16. |
| `keep_runs` | 20 | Run logs kept in `runs/`, and finished runs `flipper-bridge launch runs` remembers, 1 to 200. |
| `path` | none | A list of extra folders to look for the agent program in. |

A mistake never stops the daemon:

- A template with a mistake is skipped and the others still load. A second template with the same name is skipped too.
- A setting with a bad value takes its default.
- `flipper-bridge launch list` prints a `problem:` line for each, and the daemon log has the same line.

## Modes

| Mode | Command for `claude` | What happens |
|---|---|---|
| `headless` | `claude [args] -p <prompt>` | Runs without a window, detached from the daemon. Output goes to a log file in `~/.config/flipper-agent-bridge/runs/`, named after the start time and the template, for example `20250131-090000-morning-review.log`. The newest `keep_runs` logs are kept. |
| `terminal` | `claude [args] <prompt>` | Opens the macOS Terminal app in the folder with the interactive agent and the prompt. macOS asks once for permission to control Terminal. |

The other agents: `codex exec <prompt>` and `codex <prompt>`; `gemini -p <prompt>` and `gemini -i <prompt>`; `cursor-agent -p <prompt>` and `cursor-agent <prompt>`. The table is `AGENT_COMMANDS` in `bridge/launch.py`.

The command is an argument list. No shell reads the prompt in headless mode, and in terminal mode the line typed into Terminal is quoted with `shlex` (line breaks in the prompt become spaces).

The program is looked for in the daemon's `PATH`, then in the `path` folders of `launch.json`, then in `~/.local/bin`, `~/.claude/local`, `~/bin`, `~/.bun/bin`, `~/.npm-global/bin`, `/opt/homebrew/bin` and `/usr/local/bin`. A daemon that runs as a login service has a short `PATH`, which is why the extra folders are searched. When the program is not found the run fails with `<program> not found`.

## Start a template

The daemon owns the started processes, so `run` and `runs` go through it. They do not start a daemon. When the daemon is not running they say ``the daemon is not running; start it with `flipper-bridge daemon start`, then try again``.

```sh
# start a template now
flipper-bridge launch run "Morning review"

# see what the daemon started
flipper-bridge launch runs
```

`run` prints `{"name": ..., "ok": true, "note": "Started", "pid": ..., "log": ...}`. When the template cannot start it prints `"ok": false` with the reason in `note` and exits 1. A name that is not in `launch.json` fails before the daemon is asked, with the list of known templates.

`runs` prints one line per run since the daemon started, newest first: the start time, the template, the pid, `running` or `exit N`, who asked (`cli`, `device`, `mcp`, `schedule`, `nfc` or `ir`) and the log file.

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

A terminal-mode run counts as alive only while Terminal is being asked, so `max_running` does not hold a second window back. Headless runs keep running when the daemon stops, but a restarted daemon does not know them, so `runs` and `Already running` start fresh.

When a headless run ends, its result stays on the Flipper as its own row, `launch:<template>`, with the template's name as the project. The row reads `Done`, or `Failed (exit N)`, and its body is the end of the output (600 characters; `No output.` when there is none). The template's next run replaces it, and a terminal run gets no such row.

### From the Flipper

Open **Launch** from the home list: move down to the Launch row (a play mark) and press OK, or press Right on the home list. The app asks the computer for the list and shows `Loading...`.

- The list shows the first 8 templates. A play mark at the left means a run of it is alive. The right side shows the next scheduled run: `in 5m` inside the hour, `09:00` inside 24 hours, `Mon 09:00` inside a week, else a date such as `16 Nov`, and `-` when it has no schedule or cannot start.
- Up/Down move. OK opens `Start <name>?` with the template's `description` (or "The computer starts an agent from this template now." when it has none).
- On `Start <name>?`, OK starts it and Back or Left cancels.
- The app shows `Starting...`, then `Started` or `Not started` with the note from the table above. Any key closes the notice; it also closes by itself after 4 seconds. With no answer after 8 seconds it reads `No answer`: "The computer did not answer. It may still start."
- With no templates the screen reads "No templates. Add one on the computer: flipper-bridge launch add", and OK asks again. With no answer in 8 seconds it reads "No answer from the computer (OK: retry)".
- Without a link it reads `Not linked` and what to check.
- Back returns to the home list.

### From an agent

| MCP tool | What it does |
|---|---|
| `flipper_launch_list()` | Every template as `{name, description, cwd, agent, mode, schedule, enabled, next_run, next, running}`, plus `enabled` (the master switch) and `problems`. The prompt is never sent. |
| `flipper_launch_run(name)` | Starts the template. Returns `{name, ok, note}`, plus `pid` and `log` when it started. |

## Schedule

A template with a `schedule` is started by the daemon at that local time. The daemon must be running. Run it as a login service (`flipper-bridge daemon install`, which `flipper-bridge setup` already did) for schedules you rely on.

The schedule is five fields: minute, hour, day of month, month, day of week.

| Form | Example | Meaning |
|---|---|---|
| `*` | `* * * * *` | Every minute. |
| Number | `30 14 * * *` | 14:30 every day. |
| List | `0 9,13,17 * * *` | 09:00, 13:00 and 17:00. |
| Range | `0 9 * * 1-5` | 09:00, Monday to Friday. |
| Step | `*/15 * * * *` | Every 15 minutes. `10-30/10` is 10, 20, 30. `50/5` is 50 and 55. |
| Names | `0 8 * jan mon` | Three-letter month and day names. |

Day of week: 0 and 7 are Sunday, 1 is Monday. When day of month and day of week are both set (neither starts with `*`), the run happens when either matches, as in cron: `0 12 13 * 5` is noon on the 13th and noon on every Friday.

Aliases: `@hourly` (`0 * * * *`), `@daily` and `@midnight` (`0 0 * * *`), `@weekdays` (`0 9 * * 1-5`), `@weekly` (`0 0 * * 0`), `@monthly` (`0 0 1 * *`).

Rules:

- A minute is handled once. The check runs at the start of every minute.
- Missed runs are not caught up. When the computer slept through one or more runs, the daemon log gets one line, `schedule: N run(s) missed between ... and ... (asleep?); not catching up`, and the next run happens at its normal time.
- `max_running` holds: when that many runs of the template are still alive, the scheduled start is skipped and logged as `Already running`.
- A disabled template, or launching turned off, has no next run.
- Every start and every refusal is a line in the daemon log (`flipper-bridge log`), with who asked.
- `flipper-bridge launch list` shows the next run of each template. A schedule that can never match (`0 0 30 2 *`) is rejected.

## Turn templates on and off

```sh
# keep one template from starting, from anywhere
flipper-bridge launch disable "Morning review"

# let it start again
flipper-bridge launch enable "Morning review"

# turn every start off (schedule, device, MCP, tags, remote keys and `flipper-bridge launch run`)
flipper-bridge launch off

# turn launching on again
flipper-bridge launch on

# delete a template
flipper-bridge launch remove "Morning review"
```

## Remove launching completely

Turn every start off first, then delete the templates file and the run logs:

```sh
flipper-bridge launch off
rm ~/.config/flipper-agent-bridge/launch.json
rm -r ~/.config/flipper-agent-bridge/runs
```

Without `launch.json` the daemon starts nothing, and the Launch screen reads "No templates". An NFC tag or a remote key that names a template then gets `Unknown template`; remove it with `flipper-bridge nfc remove NAME` or `flipper-bridge ir remove NAME` ([hardware.md](hardware.md)).

## Commands

| Command | What it does |
|---|---|
| `flipper-bridge launch list` | The templates, their schedule and next run, and any problems in the file. |
| `flipper-bridge launch show NAME` | One template as JSON. |
| `flipper-bridge launch add NAME --cwd DIR --prompt TEXT [--description TEXT] [--agent claude] [--mode headless\|terminal] [--schedule "CRON"] [--arg X] [--max-running N] [--replace]` | Add a template. |
| `flipper-bridge launch remove NAME` | Delete a template. |
| `flipper-bridge launch run NAME` | Start a template now, through the daemon. |
| `flipper-bridge launch runs` | The runs the daemon started. |
| `flipper-bridge launch enable NAME`, `flipper-bridge launch disable NAME` | Let one template start, or keep it from starting. |
| `flipper-bridge launch on`, `flipper-bridge launch off` | Turn every start on or off. |

`list`, `show`, `add`, `remove`, `enable`, `disable`, `on` and `off` only read or write `launch.json`. `run` and `runs` need the daemon.

The wire messages of the Launch screen and the daemon ops (`launch_list`, `launch_run`, `launch_runs`) are in [protocol.md](protocol.md).
