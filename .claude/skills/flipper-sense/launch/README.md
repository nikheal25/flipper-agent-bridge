# Launch templates for the sensing playbooks

`templates.json` holds one launch template per playbook. Installed, they appear on the Flipper's
Launch screen. OK on one shows its description; OK again starts a headless Claude session in this
repository that runs the playbook and reports on the Flipper.

| Name on the Flipper | Description shown | Playbook |
|---|---|---|
| Scan the air | What is transmitting near me? 2 minutes | `playbooks/scan-air.md` |
| Find remote frequency | Hold a radio remote on me: MHz and type | `playbooks/find-frequency.md` |
| Identify IR remote | Point a remote at me: I read its code | `playbooks/identify-remote.md` |
| What is this card | Hold a card or fob on my back | `playbooks/identify-card.md` |
| Watch for signals | List what transmits in the next 5 min | `playbooks/watch-signal.md` |

## Install

Copy the entries of `templates.json` into the `templates` list of
`~/.config/flipper-agent-bridge/launch.json`. When that file does not exist yet, copy
`templates.json` there as it is. Then set each `cwd` to the folder of your clone of this
repository, for example `~/code/flipper-agent-bridge`. The session must start there: the skill
is a project skill and is found only from that folder. The daemon reads the file again when it
changes.

Or add them one at a time with `flipper-bridge launch add`, taking the values from `templates.json`. For
example, the first one (put the prompt and the tool list from `templates.json` in place of the
dots):

```sh
flipper-bridge launch add "Scan the air" --cwd ~/code/flipper-agent-bridge --description "What is transmitting near me? 2 minutes" --prompt "..." --arg=--allowedTools --arg="..."
```

Write `--arg=--allowedTools` with the `=`: without it the command reads `--allowedTools` as its
own option.

Check the result:

```sh
flipper-bridge launch list
```

The Flipper lists the first 8 templates of the file.

## What the templates allow

A headless session cannot answer a permission prompt, so each template passes `--allowedTools`
with what the playbooks call and nothing more: `Skill`, and the flipper tools `status`, `ask`,
`open_app`, `press`, `screenshot`, `close_app` and `nfc_wait_tap`. Reading the skill's own files
needs no entry: Claude Code reads files in the session's folder without asking.

Left out on purpose: `flipper_ir_send`, `flipper_write_file` and `flipper_launch_run`,
`flipper_ls` and `flipper_read_file` (the SD card holds saved cards and keys), and every tool
that edits files or runs commands on the computer. A sensing session has no need to send a
signal, read or write the SD card or start other sessions.

`flipper_press` is allowed, and a key press inside a Flipper app can send a signal. The skill's
rules and each playbook say which keys those are. Keep that in mind before you add a template of
your own: anyone holding the Flipper can start a listed template.

## Writing a new template

1. Write the playbook first, in `playbooks/`, and run it by hand in an interactive session.
2. Keep the name to 24 characters and the description to 40, printable ASCII without `|`: that
   is what fits the screen, and `flipper-bridge launch` refuses longer ones.
3. Say in the prompt which playbook to run and that the last message is the report. The prompt
   may use `{date}`, `{time}`, `{project}` and `{cwd}`; they are filled in when the template
   starts. It must not start with `-`.
4. Start it once and read the run log under `~/.config/flipper-agent-bridge/runs/` before you
   rely on it:

```sh
flipper-bridge launch run NAME
```
