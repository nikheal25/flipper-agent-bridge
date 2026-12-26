---
title: Settings file on your computer
description: The daemon settings in config.json. How long the connection, the session rows and the permission prompts last, and the hours without sound at night.
---

# Settings file on your computer

The daemon, the bridge's background program, has six settings. You set them in a file on your computer, not on the Flipper. They set how long the Bluetooth connection, the session rows and the permission prompts last, and the hours without sound at night. The defaults work, so you do not need to change anything.

## Change a setting

The path of the file is **~/.config/flipper-agent-bridge/config.json**.

1. Open the file in a text editor. It already contains the address and the name of your Flipper. Do not change these lines.

2. Add your keys directly below the first line, which contains only an opening brace. End each new line with a comma. For example, add these two lines:

   ```json title="Lines to add"
     "idle_disconnect_s": 0,
     "permission_wait_s": 300,
   ```

3. Run setup again, with the Flipper near the computer. Then check the values under **settings** in the output of the second command.

   ```sh
   flipper-bridge setup
   flipper-bridge status --json
   ```

:::warning
If the file is not valid JSON, the daemon ignores it. At the next connection, it writes a new file and **your keys are lost**.
:::

## All keys

You can add six keys to the file. A session is one conversation with an agent, and each session has one row on the Flipper.

| Key | Range | Default | What it does |
|---|---|---|---|
| **idle_disconnect_s** | 0 to 86400 (24 hours) | 900 (15 minutes) | The daemon closes the Bluetooth connection after this many seconds without agent activity. With **0**, the connection stays on all the time and uses more battery. |
| **session_ttl_s** | 300 (5 minutes) to 604800 (7 days) | 21600 (6 hours) | The Flipper removes the row of a session that sends no update for this many seconds. |
| **permission_wait_s** | 0 to 600 (10 minutes) | 600 (10 minutes) | How many seconds a Claude Code permission prompt stays on the Flipper. With **0**, you answer only in the terminal, and the Flipper only gives an alert. [Badge questions](../nfc.md#3-answer-with-the-badge) need a value above 0. |
| **night_mode** | 0 or 1 | 0 (off) | With **1**, the Flipper makes no sound between the two hours below, by the clock of the computer. See [Mute sound and vibration](silence.md#turn-off-the-sound-at-night). |
| **night_start_h** | 0 to 23 | 22 | The hour when the time without sound starts. |
| **night_end_h** | 0 to 23 | 6 | The hour when it ends. It can be on the next day. If both hours are the same, sound stays on. |

## If a value is wrong

Each value must be a whole number inside its range, without quotation marks. If a value is wrong, the daemon uses the default and writes a warning to its log. This command shows the log.

```sh
flipper-bridge log
```

## Next steps

Read one of these pages next.

<Cards>
  <Card title="Answer permission prompts" href="/docs/usage/questions" img="permission.png">How long a permission prompt waits on the Flipper.</Card>
  <Card title="Disconnect the Flipper" href="/docs/usage/settings/disconnect" img="settings-disconnect.png">Use the Flipper for something else.</Card>
  <Card title="Settings" href="/docs/usage/settings" img="settings.png">All settings of the bridge.</Card>
</Cards>
