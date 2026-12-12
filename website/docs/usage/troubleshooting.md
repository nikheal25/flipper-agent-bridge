---
title: Troubleshooting
sidebar_label: Troubleshooting
description: What to do when scan, the daemon, the hooks, or the Flipper misbehave.
---

# Troubleshooting

| Symptom | What to do |
|---|---|
| macOS never asked for Bluetooth; `connect failed` | System Settings → Privacy & Security → Bluetooth. Enable the terminal app (Terminal, iTerm, VS Code, Cursor). Run `flipper-bridge scan` again. |
| `link: off` in `flipper-bridge status`, or `the link is off: run flipper-bridge connect` | Someone turned the link off (`flipper-bridge disconnect`, or Settings → General → Disconnect on the Flipper). Run `flipper-bridge connect`: it tries at once, even after earlier failures. `flipper-bridge setup` also turns it on. While it is off, `ir send`, `ir learn`, `nfc learn` and `flipper_nfc_wait_tap` fail or return at once with that text. [The daemon](daemon.md#turn-the-link-off-and-on). |
| `no Flipper seen`, `no Flipper found`, `Flipper away for ...`, `The Flipper is not advertising` | The text the bridge prints is: "The Flipper is not advertising. Usual causes: Bluetooth is off on the Flipper, the phone's Flipper app holds the connection, the Flipper is out of range, or it needs a reboot. qFlipper over USB does not matter." Check those four in turn: Bluetooth on, phone app closed, device within a few metres, then reboot the Flipper. Only one central can be connected, and a connected Flipper stops advertising. |
| The Flipper shows `No agents yet` or `Not linked` while agents work | Run `flipper-bridge status`. `link: down` means the daemon cannot reach the Flipper: it prints the reason and a hint, and `flipper-bridge daemon status` also has `down_for_s` and `last_error`. Fix the cause in the row above. With `idle_disconnect_s` at `0` the daemon reconnects by itself within about 30 seconds and shows the rows again. Otherwise the next message does. `link: idle` is normal: the next message connects. `link: off` is the row above. [The daemon](daemon.md#disconnects). |
| `the bridge is not set up on this computer: run flipper-bridge setup` | `flipper-bridge uninstall` ran, or `setup` never did. No client starts a daemon and the daemon refuses to start while the `uninstalled` marker exists or the bridge folder is missing. Run `flipper-bridge setup`. `daemon install` and `connect` also end that state; `daemon start` does not. Hooks of agent sessions that are still open do nothing until then. |
| The Flipper shows its desktop after a quiet stretch | The app closes itself 30 seconds after the link drops (the Link lost setting, default `30s`). The next agent message opens it again. Set Link lost to `stay` on the Flipper to keep it open. [The daemon](daemon.md#disconnects). |
| `the bridge daemon holds the Bluetooth link` | A direct command ran while the daemon is up and the link is on. Use `flipper-bridge notify` or `flipper-bridge ask`, or run `flipper-bridge disconnect` first: the direct command then works with no `--force`. `daemon stop` does not free the link. |
| `another app is open on the Flipper` | Press Back until the desktop shows. A direct command retries `App.Start` for about 8 seconds. The daemon retries for about 10 seconds, and after 4 seconds closes the open app with a long Back. |
| `app not on the Flipper` or `Agent Bridge app is not installed` | `flipper-bridge install`, or `flipper-bridge setup`. |
| `the open app is not ours (or lost its link)` | An app without an RPC callback is open. Close it and retry. |
| Flipper frozen, buttons dead | Hold Back and Left for about 5 seconds to reboot. Then `flipper-bridge log` and `flipper-bridge device-log`. The app is written so this does not happen. A freeze is a bug. |
| The app shows something odd, ignores a message, or closes by itself | [Pull the device log](../reference/device-log.md). |
| Daemon misbehaving | `flipper-bridge log`, then `flipper-bridge daemon stop`. It restarts on the next command, or at once if it is a login service. `daemon stop` does not turn the link off under the service: use `flipper-bridge disconnect`. |
| `bridge daemon did not come up` | Read `daemon.log`. `flipper-bridge daemon stop` removes a stale `bridge.sock`. If the log says another daemon holds `daemon.lock`, that process is still alive. |
| `daemon: not running` right after `flipper-bridge daemon install` | An old daemon still holds the lock and the radio, so the new one is waiting. Run `pkill -9 -f bridge.daemon`, then `flipper-bridge daemon install` again. |
| Port 8420 in use | Set `FZ_MCP_PORT` for the daemon and use that port in the MCP client. |
| Hooks do nothing | `flipper-bridge hooks show` against `~/.claude/settings.json`. The command must point at an interpreter that has `bridge`. Run `flipper-bridge setup` again (after moving a clone, too). Start a new Claude Code session. Also check `flipper-bridge status`: with `link: off` the hooks run but send nothing. |
| No row for a pi session | `flipper-bridge pi show` against `~/.pi/agent/settings.json`. Run `flipper-bridge pi install`, then start a new pi session or `/reload`. pi's footer shows `flipper` while the daemon answers. |
| `ModuleNotFoundError: No module named 'bridge'` | Clones only: macOS hid the venv `.pth` files. Run `chflags nohidden .venv/lib/python3.12/site-packages/*.pth` in the clone, or keep the `PYTHONPATH` prefix. `flipper-bridge hooks install` writes that prefix. |
| qFlipper is connected over USB | Leave it. USB and Bluetooth RPC run together. |
| An old demo row is still on the list | `flipper-bridge remove --agent claude --project demo`, or `--sid` from `flipper-bridge daemon status`. Otherwise it expires after `session_ttl_s` (6 hours). |
| The link drops after a quiet stretch | By design, after `idle_disconnect_s` (default 15 minutes) without agent traffic. Set it to `0` to stay connected. [The daemon](daemon.md#disconnects). |
| No plan usage on Stats | `flipper-bridge statusline install`, then a new Claude Code session. Pro, Max, or Ultra only, and only after the first API response. |
| No token count on a Cursor row | Cursor has no transcript the hooks can read. |
| The LED blinks and will not stop | A question is waiting. The reminder blinks in hardware for 5 minutes by default (`remind_light` in Settings), or until you answer, dismiss, or the link drops. `flipper-bridge settings set remind_light=off`. |

Files the bridge writes, all under `~/.config/flipper-agent-bridge/` unless overridden: `config.json`, `sessions.json`, `bridge.sock`, `daemon.pid`, `daemon.lock`, `daemon.log`, `launchd.log`, the `paused` marker while the link is off, the `uninstalled` marker after an uninstall, and `launch.json`, `ir.json`, `tags.json` once you use them. [The computer](../architecture/host.md#files) lists them all.

To force a new scan, remove the `address` and `name` keys from `config.json`. Do not delete the whole file: it also holds your host settings.
