---
title: Help
sidebar_label: Help
description: Fix the common problems, and answers to common questions.
---

# Help

Start here. `status` shows the link and the rows; `log` shows what the daemon did.

```sh
flipper-bridge status
flipper-bridge log
```

## Problems

| Problem | Fix |
|---|---|
| The Flipper is not found | Turn Bluetooth on (Flipper: Settings > Bluetooth), close the Flipper Mobile App, and come closer. Then run `flipper-bridge connect`. |
| macOS never asked for Bluetooth | System Settings > Privacy & Security > Bluetooth: turn on your terminal app. Run `flipper-bridge setup` again. |
| `status` says `link: off` | Run `flipper-bridge connect`. |
| `status` says `link: idle` | Normal. The next agent message connects. |
| A session has no row | Start a new session: open sessions keep their old setup. Still none? Run `flipper-bridge setup` again. |
| No plan usage on Stats | It needs a Claude Pro, Max or Ultra plan, and shows after the first reply. |
| An old row stays | Run `flipper-bridge remove --agent claude --project NAME`, or `flipper-bridge reset` to clear every row. |
| The LED keeps blinking | A question waits. Answer it. |
| `another app is open on the Flipper` | Press Back until the Flipper desktop shows. |
| `Agent Bridge app is not installed` | Run `flipper-bridge setup`. |
| The Flipper froze | Hold Left and Back for 5 seconds to restart it. |

Still stuck? [Open an issue](https://github.com/nikheal25/flipper-agent-bridge/issues) with the output of `flipper-bridge log`.

## Questions

**Does it work over USB?**
No, Bluetooth only. qFlipper can stay connected over USB.

**How many sessions can it show?**
Eight rows. One question shows at a time.

**How far away can the Flipper be?**
Bluetooth range: a few metres indoors.

**Does it work after the Mac restarts?**
Yes. The daemon starts at login, and the next agent message connects.

**Can I keep the questions in the terminal?**
Yes. Set `permission_wait_s` to `0` ([Settings](settings.md#on-the-computer)).

**Other firmware, Linux or Windows?**
Untested.

## Uninstall

```sh
# remove everything setup installed, also the app on the Flipper
flipper-bridge uninstall
# last: remove the command itself
uv tool uninstall flipper-agent-bridge
```

Keep the Flipper near, so `uninstall` can remove the app.
