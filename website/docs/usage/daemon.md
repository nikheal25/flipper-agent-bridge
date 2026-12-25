---
title: The daemon
sidebar_label: The daemon
description: Check the daemon, turn the link off and on, and manage the macOS login service.
---

# The daemon

The daemon is a background program that holds the Bluetooth link to the Flipper. On macOS, `flipper-bridge setup` installs a [login service](#login-service). The service starts the daemon each time you log in. For the design, see [The computer side](../architecture/host.md).

## Check the daemon

Use these commands to see the state of the link and to read the log.

```sh
# three lines: link, rows, who runs the daemon (--json: everything)
flipper-bridge status
# the end of daemon.log: 40 lines (-n LINES), -f follows
flipper-bridge log
```

```text
link: up (Flipper Xxxxxx, app running)
rows: 2, open questions: 0
daemon: running (login service)
```

The first line shows one of these states:

| `link:` | Meaning |
|---|---|
| `up (<name>, app running)` | The daemon holds the link. |
| `idle (the next message connects)` | The daemon closed the link because nothing used it. |
| `down (<why>), next try in Ns` | The link dropped, or the daemon did not find the Flipper. A second line tells you what to check. |
| `off (disconnected by you)` | You turned the link off. |

`status` never connects to the Flipper. If no daemon runs, it prints `daemon: not running`. The part `open questions` appears only when there are rows.

`flipper-bridge daemon status` prints all the daemon data as JSON. These are the most important fields:

| Field | Meaning |
|---|---|
| `link` | `up`, `idle`, `down`, or `paused` (you turned the link off). |
| `down_for_s`, `attempts`, `last_error`, `hint` | How long the link is down, the attempts, the reason, and what to check. |
| `sessions` | The rows the daemon holds. |
| `mcp_url` | `http://127.0.0.1:8420/mcp` |
| `settings` | The effective [host settings](settings.md#daemon-settings-configjson). |
| `inputs` | The number of tags, badges, badge rules, IR events and IR keys that you set up. |
| `managed_by` | `started on demand` or `login service`. The command line adds this field. |

For all the fields, see [Daemon socket](../reference/daemon-socket.md#link-and-daemon-operations).

## Start and stop

You can start and stop the daemon by hand.

```sh
flipper-bridge daemon start
flipper-bridge daemon stop
flipper-bridge daemon log
```

If the daemon is not running, `start` first stops any old `bridge.daemon` processes. Then it starts the daemon and prints its status as JSON. Before `setup` or after `uninstall`, `start` fails with exit code 5. `stop` stops the daemon and removes the socket and pid files. `log` prints the last 4000 characters of `daemon.log`.

:::warning
If the login service manages the daemon, `stop` only **restarts** it. To turn the link off, use `disconnect`.
:::

## Turn the link off and on

You can turn the Bluetooth link off, for example to use the Flipper with another app.

```sh
# Bluetooth off, and it stays off until you connect
flipper-bridge disconnect
# on again, and connect now (exit 1 if the Flipper is not found)
flipper-bridge connect
```

`disconnect` closes the app on the Flipper, then closes the link. The link stays off after a restart of the daemon or the computer, because the daemon keeps a `paused` marker file. `connect` or `setup` turns the link on again. While the link is off, direct commands such as `scan`, `ping` and `send` work without `--force`. `install` and `device-log` still ask the daemon, so they fail unless you add `--force`.

| What | While the link is off |
|---|---|
| Hooks and the pi extension | They run, but nothing reaches the Flipper. The daemon keeps the rows and sends them when you connect. |
| A permission question | It returns at once. You answer it in the terminal. |
| `flipper_notify`, `flipper_ask`, `flipper_nfc_wait_tap` | They return `paused: true`. |
| `flipper_ir_send` | It returns `ok: false`. |
| `flipper_status`, `flipper_tags`, `flipper_launch_list`, `flipper_launch_run`, `flipper_end_session` | They work. They do not need the Flipper. |
| Other MCP tools that need the Flipper | They fail with ``the link is off: run `flipper-bridge connect` ``. |
| `ir learn`, `nfc learn` | They fail at once with the same error text. |
| `status` | `link: off` (JSON: `paused`). |

You can also turn the link off on the Flipper: select Settings, then General, then Disconnect. See [Settings](settings.md#on-the-flipper).

## Host settings

The daemon reads `config.json` one time, when it starts. If a value is not a whole number in its range, the daemon logs a warning and uses the default.

| Key | Default | Range | Effect |
|---|---|---|---|
| `idle_disconnect_s` | 900 | 0-86400 | Seconds without use before the daemon closes the link. `0` keeps the link up. See [Disconnects](#disconnects). |
| `session_ttl_s` | 21600 | 300-604800 | Seconds that a row stays without an update. |
| `permission_wait_s` | 600 | 0-600 | Seconds that a Claude Code permission question stays on the Flipper. With `0`, you answer only in the terminal. |
| `night_mode` | 0 | 0-1 | `1` turns on night mode between the two hours below. |
| `night_start_h` | 22 | 0-23 | The hour that night mode starts, by the computer's clock. |
| `night_end_h` | 6 | 0-23 | The hour that night mode ends. If it equals the start hour, night mode never starts. |

The file also holds the Flipper's `address` and `name`. After you change the file, run `flipper-bridge setup`. It restarts the daemon and writes `permission_wait_s` into the Claude Code hook. A restart of the daemon alone does not change the hook.

For the steps, see [Settings](settings.md#daemon-settings-configjson). For every file that the daemon keeps, see [Files](../architecture/host.md#files).

## Login service

The login service starts the daemon when you log in to macOS.

```sh
# install (or reinstall and restart) the service
flipper-bridge daemon install
# remove the service
flipper-bridge daemon uninstall
```

`install` stops the running daemon. Then it writes and loads the file `~/Library/LaunchAgents/com.flipper-agent-bridge.daemon.plist`. With this file, macOS starts the daemon at login and restarts it each time it exits (`KeepAlive`). macOS writes the daemon's stdout and stderr to `~/.config/flipper-agent-bridge/launchd.log`. The daemon writes its own log to `daemon.log`.

The service passes only `FZ_HOME` to the daemon. It does not pass `FZ_MCP_PORT` or `FZ_CONFIG`.

If the plist file exists, the commands, hooks and MCP servers never start a daemon. Without the login service, the HTTP endpoint for MCP is available only while a daemon runs. If another program uses port 8420, the daemon logs an error and exits with code 3.

:::info macOS only
You can install the login service only on macOS. On Linux, the first command or hook that needs the daemon starts it. To start it yourself, run `flipper-bridge daemon start`.
:::

After a computer restart, you do not need to do anything. The service starts the daemon. The next agent message connects to the Flipper, and the daemon reads the rows from `sessions.json`. If you ran `disconnect` before the restart, the link stays off.

## Rows after a restart

The daemon saves its rows in `sessions.json`. It writes the file every 30 seconds while there are rows, and when it stops. Each saved row has its state, title, body, folder, stats and age. When the daemon starts, it does not load rows older than `session_ttl_s`. A row that had an open question returns as `running`. The daemon ignores a missing or damaged file.

## Disconnects

The daemon closes the Bluetooth link after a period with no hooks, no MCP calls and no open question. `idle_disconnect_s` sets this period (default 15 minutes). The next hook or MCP call connects again, starts the app and sends the rows. This takes a few seconds. It can take about 30 seconds if the Flipper is slow to advertise. To advertise is to send the Bluetooth signal that lets the computer find the Flipper.

If the link drops unexpectedly, the daemon logs it (`link dropped after 16m05s up`). `idle_disconnect_s` decides what happens next:

| `idle_disconnect_s` | After an unexpected drop |
|---|---|
| Above `0` (default `900`) | The daemon **does not reconnect by itself**. The next message that needs the Flipper connects. |
| `0` | The daemon **reconnects by itself**, at once. If it does not find the Flipper, it tries again until it does. It also connects when it starts, and never closes an idle link. |

Both cases scan in the same way. The first attempt is two scans, 2 seconds apart. One scan takes up to 20 seconds. If both scans fail, the daemon waits 4 seconds before the next scan can start. After each new failure, it waits 8, 16 and then 30 seconds. Each of these attempts is one scan.

During a wait, messages fail at once, but the daemon keeps their rows. It sends the rows when the link is up again. The Flipper cannot show a question during this time, so you answer in the terminal.

When the app loses the link, it shows a full-screen notice. The Link lost setting (default `30s`) controls this notice:

| Link lost | Notice |
|---|---|
| `10s`, `30s`, `2m` | `Computer link lost. Waiting N s, then closing. Back = close now.` A bar becomes shorter, then the app closes. |
| `stay` | `Computer link lost. Waiting for it to come back. Back = close.` |

## Remove a row

You can remove one session row from the Flipper.

```sh
flipper-bridge remove --agent claude --project demo
# or by the exact key from `daemon status`
flipper-bridge remove --sid claude:1a2b3c4d
```

The command prints `{"removed": "<sid>"}`, even if the daemon cannot reach the Flipper. The daemon also deletes the session's feed, waiting saved messages and subagent lists. The daemon removes a row automatically if it gets no update for `session_ttl_s`. To remove every row, use `flipper-bridge reset`.
