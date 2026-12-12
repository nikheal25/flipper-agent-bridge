# The Flipper's own hardware: infrared and NFC

The bridge can use the Flipper's infrared LED and receiver and its NFC reader. Every feature is off by default: a fresh install powers no reader, transmits nothing and shows no new prompt.

The rules are the same for all of them:

- The device sends facts (a tag's UID, a decoded remote key). The computer decides what they mean. Prompts, commands and mappings never come from the device.
- Nothing is transmitted unless you mapped that exact signal on the computer.
- A failure is a plain message on the device or in `flipper-bridge` and one log line. It never closes the app, drops the link or blocks a question.

The `flipper-bridge ir` and `flipper-bridge nfc` commands that wait for the Flipper (`send`, `learn`, `remotes`, `reload`, and `on` for its check) go through the daemon. They do not start one. When the daemon is not running they say ``the daemon is not running; start it with `flipper-bridge daemon start`, then try again``.

`flipper-bridge status --json` shows how much is mapped under `inputs`, as counts only: `tags`, `badges`, `badge_rules`, `ir_events` and `ir_keys`. The wire messages are in [protocol.md](protocol.md).

## The two reader settings

The Flipper has two switches for its readers, in Settings > General ([running.md](running.md#settings)). Both are off by default.

| Row | Key in `settings.txt` | What it does |
|---|---|---|
| NFC | `nfc` | On: the app reads NFC tags while the home list or the Launch screen is on screen, and always while a badge question is open. Off: the NFC chip is never powered. |
| IR remote | `ir_remote` | On: the infrared receiver runs while the app is open. Off: it never starts. |

Neither reader runs while the app shows the "Disconnected" notice. The status light does not need either setting: the app sends a mapped signal with both off.

You can also set them from the computer ([running.md](running.md#change-settings-from-the-computer)):

```sh
flipper-bridge settings set nfc=on ir_remote=on
```

Settings > About shows the state of both on the `Readers` line: `NFC on`, `off` or `err`, and `IR rx`, `off` or `err`. `err` means the reader could not start.

## Infrared: status light and remote clicker

A lamp or LED strip with an infrared remote shows what your agents do. Any infrared remote is a clicker: one key approves a question, one dismisses it, one starts a launch template.

Both parts are off until you map something. **Nothing is transmitted that `ir.json` does not name.** With no `ir.json`, or an empty one, the daemon sends no infrared message at all, and a remote key does nothing.

### The status light

First save the lamp's remote with the Flipper's own Infrared app (`Learn New Remote`). For example, save it as `Lamp` with the buttons `Green`, `Red`, `Blue` and `Off`. The file is `/ext/infrared/Lamp.ir` on the SD card.

Then list the saved remotes and their buttons, and map events to buttons: done turns the lamp green, failed red, a question blue, an idle agent off.

```sh
# the saved remotes and their buttons
flipper-bridge ir remotes

# map an event to a button
flipper-bridge ir on done Lamp:Green
flipper-bridge ir on failed Lamp:Red
flipper-bridge ir on question Lamp:Blue
flipper-bridge ir on idle Lamp:Off

# send a mapped signal once, as a test
flipper-bridge ir send done

# see what is mapped
flipper-bridge ir list

# stop sending a signal for an event
flipper-bridge ir off done
```

- `ir remotes` prints each line as `Remote:Button` with its protocol, address and command, or `cannot be sent:` and the reason. Only the first 24 remotes are listed.
- `Lamp:Green` means the button `Green` in `/ext/infrared/Lamp.ir`. `ir on` asks the daemon to check the file and the button on the Flipper before it writes, and prints `{"event": "done", "signal": "Lamp:Green", "checked": true}`. When the daemon is not running it writes without the check and says so in a `note`.
- `ir send` takes an event name or a `Remote:Button`, and sends only a signal that `ir.json` names: map it first, then test it. `--repeat N` (1 to 3) sends the signal N times. It prints `{"ok": true, "signal": ..., "note": "Sent", ...}`, or `"ok": false` with the reason, and exits 1.
- `ir list` prints one line per event (`on`), per extra signal (`allow`) and per learned key (`key`), and a `problem:` line for each entry it skipped. It reads `ir.json` itself, so it works without the daemon.

| Event | When |
|---|---|
| `question` | A question opens on the Flipper. |
| `done` | A turn ends (a `done` message that is not quiet). |
| `failed` | A turn or a launch fails (a `failed` message that is not quiet). |
| `needs_you` | An agent waits for you on the computer (an `idle` message that is not quiet). |
| `working` | The sessions start to work: at least one row runs and no question waits, and that was not so before. This is also the event after a question is answered. |
| `idle` | No row runs or asks any more, and one did before; or the last row that showed a result (done, failed) went away or back to idle. |

The first four are the events the Flipper itself signals, by the same rule. One row change is at most one event, in the order of the table.

**Rate limit.** At most one signal per second. Of the signals that arrive inside that second, only the newest is sent. The signal that was sent last is not sent again within 10 seconds.

**The remote file.** The daemon reads a `.ir` file over the link once and keeps the decoded signals (protocol, address, command). It reads the first 256 KB and up to 256 buttons of a file. `flipper-bridge ir send`, `ir on` and `ir remotes` read the file again by themselves when a button is not in the kept copy. To make the daemon read every remote again the next time it needs one:

```sh
flipper-bridge ir reload
```

Only decoded (`parsed`) signals can be sent. A raw signal is reported as not supported.

**Link down.** There is no light change, and nothing is kept for later. The one exception: the message that brings an idle link up again still gets its event, when the link is up within 15 seconds.

While an agent has another Flipper app open (`flipper_open_app`), no signal is sent. The same holds while you have turned the link off with `flipper-bridge disconnect`: `flipper-bridge ir send` and the `flipper_ir_send` tool answer `ok: false` with the note `the link is off: run flipper-bridge connect`.

### The clicker

Turn on `IR remote` in the device's Settings > General. The receiver then runs while the app is open. A key the app decodes is sent to the computer, which looks it up in `ir.json`.

To teach a key, run `learn` and then press the key on the remote, pointed at the Flipper:

```sh
# approve a question
flipper-bridge ir learn approve

# dismiss a question
flipper-bridge ir learn deny

# a key that starts the launch template "Morning review"
flipper-bridge ir learn play --action launch:"Morning review"

# a key that picks the second option of a question
flipper-bridge ir learn two --action option:2

# forget a learned key
flipper-bridge ir remove play
```

The command prints `press the key on the remote, pointed at the Flipper (waiting 30 s)...` and waits for the next key. `--timeout N` changes the wait (1 to 120 seconds). When the key comes it prints `{"ok": true, "name": "approve", "action": "approve", ...}` and the Flipper shows `Learned approve`.

| Action | What the key does |
|---|---|
| `approve` | Picks the first option of the question on the Flipper's screen. |
| `deny` | Dismisses that question, like Back. The computer's own prompt then asks. Use `option:2` to pick `Deny`. |
| `option:N` | Picks option N (1 to 4). |
| `launch:<template>` | Starts that [launch template](launch.md). |

`flipper-bridge ir learn NAME` needs `--action`, except when the name is itself `approve`, `deny` or `option:N`.

- While a learn waits, the next key goes to it and its old action does not run. Only one learn waits at a time.
- One remote key can have only one name: learning it again under a new name is refused until you remove the old one. A key name is up to 24 printable ASCII characters.

An answer by key takes the same path as a button press, so the agent cannot tell them apart. A key that is not in the table is ignored silently, and a held key counts once per 1.5 seconds. For a short time after the Flipper sends its own signal, the app ignores what it receives, so the lamp signal is never read as a key.

After a key the Flipper shows what it did: `Approved`, `Picked <option>`, `Dismissed`, `Started <template>`, or why nothing happened: `Nothing to approve`, `No open question`, `No option N to pick`, or the launcher's reason (`Already running`, `Launching is off`, ...). A remote key never answers a [badge question](#nfc-tap-to-launch-and-badge-to-approve): `approve` then shows `Nothing to approve`.

### `ir.json`

The file is `~/.config/flipper-agent-bridge/ir.json` (mode 0600). `flipper-bridge ir` writes it, and you can also edit it by hand; the daemon reads it again when it changes.

```json
{
  "on": {"done": "Lamp:Green", "failed": "Lamp:Red", "question": "Lamp:Blue", "idle": "Lamp:Off"},
  "allow": ["Lamp:White"],
  "keys": {
    "approve": {"proto": "NEC", "addr": "04", "cmd": "08", "action": "approve"}
  }
}
```

| Key | Meaning |
|---|---|
| `on` | Event to `Remote:Button`. The remote name is the file name without `.ir`: letters, digits, space and `_.+-`, at most 32 characters. The button name is at most 32 printable characters and is case-sensitive. |
| `allow` | More `Remote:Button` names that `flipper-bridge ir send` and an agent may send. Only a hand edit sets it. |
| `keys` | Name (at most 24 characters) to a remote key (`proto`, and `addr` and `cmd` as hex) and its `action`. At most 64 keys. `flipper-bridge ir learn` writes these. |

A bad entry is skipped and listed by `flipper-bridge ir list` as a problem; the rest work.

### Agents

| MCP tool | What it does |
|---|---|
| `flipper_ir_send(signal)` | Sends an event's signal (`done`) or a `Remote:Button` that `ir.json` names in `on` or `allow`, once. Anything else is refused. Returns `{ok, signal, note}`. |
| `flipper_ir_remotes()` | Lists the saved remotes and their buttons: `{remotes, problems, more}`. It sends nothing. |

### When something is wrong

| You see | Cause |
|---|---|
| `/ext/infrared/Lamp.ir is not on the Flipper` | The remote file is missing. Save it with the Infrared app. |
| `/ext/infrared/Lamp.ir has no button 'Purple' (buttons: ...)` | The button name is wrong. Names are case-sensitive. |
| `Lamp:Fade cannot be sent: raw signal (not decoded), not supported` | The Flipper could not decode that button. |
| `Lamp:Blue is not in ir.json: map it first ...` | The signal is not mapped. Map it with `flipper-bridge ir on`, or add it to `allow`. |
| `too soon after the last signal (one per second)` | The rate limit. |
| `the Flipper is in use by another app` | An agent has another Flipper app open. Wait until it closes. |
| `the link is off: run flipper-bridge connect` | You ran `flipper-bridge disconnect`. Run `flipper-bridge connect`. `ir send` and `ir learn` fail at once with it. |
| `No key in 30 s` | `flipper-bridge ir learn` saw no key: `IR remote` is off, the app is not open, or the remote uses a protocol the Flipper does not decode. |
| `this remote key is already 'NAME'; remove that first` | The key is learned under another name. |
| `IR not available` on the Flipper | The receiver could not start. The About page shows `IR err`. |

The daemon log has one warning per signal that cannot be sent, not one per event. On the device, a signal the app cannot send (unknown protocol, infrared busy) is skipped with one line in the device log.

## NFC: tap to launch and badge to approve

Tap the Flipper on an NFC tag and the launch template tied to that tag starts. For commands you mark as risky, a button press is not enough: the Flipper asks for your badge.

NFC is off by default: turn on `NFC` in the device's Settings > General. Off, the NFC chip is never powered. On, the app scans while the home list or the Launch screen is on screen, and always while a badge question is open.

The app reads ISO 14443-3A tags, and only their UID. A tag that stays on the Flipper counts once; take it away for 2 seconds before it counts again.

**Security.** A UID can be copied by anyone who reads the tag. The badge proves the presence of an object, not your identity: it protects against a stray button press and against approving from across the room, not against a prepared attacker. `tags.json` holds the UIDs: it is an owner-only file, and the UIDs are in no log.

### Tap to launch

Turn on NFC on the Flipper and leave the home list on screen. Then run `learn`, and tap the tag on the back of the Flipper:

```sh
# learn a tag that starts a template
flipper-bridge nfc learn desk --launch "Morning review"

# see the tags and the badge rules
flipper-bridge nfc list

# forget a tag
flipper-bridge nfc remove desk
```

`learn` checks that the [launch template](launch.md) exists, prints `tap the tag on the back of the Flipper (waiting 30 s)...` and waits for the next tap. `--timeout N` changes the wait (1 to 120 seconds). Then it stores the tag and prints `{"ok": true, "name": "desk", ..., "uid": ...}`, and the Flipper shows `Learned desk`.

- The UID is in that line only; no other command and no log line shows it.
- While a learn waits, the tap goes to it and the tag's old action does not run. One tag can have only one name.

After a tap the Flipper shows the result: `Started Morning review`, `Unknown tag`, or the launcher's reason (`Already running`, `Launching is off`, `Unknown template`, ...).

### Badge to approve

Learn the tag you want to use as a badge, then add rules for the commands that need it. A plain rule is a substring; a rule that starts with `re:` is a regular expression:

```sh
# learn the badge
flipper-bridge nfc learn badge --badge

# add rules
flipper-bridge nfc rules add "git push --force"
flipper-bridge nfc rules add "re:rm\s+-rf"

# list the rules
flipper-bridge nfc rules list

# remove a rule, given exactly as `rules list` prints it
flipper-bridge nfc rules remove "git push --force"
```

Badge approval is an extra you turn on: set `"permission_wait_s": 30` in `config.json` and run `flipper-bridge setup` again, because with the default `0` no permission question is asked on the Flipper. When a permission question matches a rule, the question on the Flipper has no option rows. It shows the body and a frame that reads `Tap badge to approve`, and Back dismisses it (the hint at the bottom left reads `Back: skip`). OK does nothing.

- A tap of a tag registered as `badge` answers allow and the Flipper shows `Approved`.
- Any other tag gives `Wrong badge` and the question stays.
- With no badge before `permission_wait_s` ends, the computer's own prompt asks, exactly as for an unanswered question.

**What a rule matches.** A rule applies to permission questions only: questions whose options are exactly `Allow` and `Deny`, which is what the hooks send. An agent's own `flipper_ask` keeps its buttons. The rule is matched against the question's title, a space, and its body:

| Agent | The text |
|---|---|
| Claude Code | `Allow <tool>? <detail>`, for example `Allow Bash? git push --force origin main`. The detail is the command, else the file path, else the tool's own description, else the tool's input as JSON. |
| Cursor | None. Cursor asks on the computer, so no badge rule applies to it. |
| pi | None. The pi extension sends no permission questions to the Flipper. |

A rule is a substring, compared without case. A rule that starts with `re:` is a regular expression (Python syntax, also without case), for example `re:^Allow Bash\? .*\bsudo\b`. A rule is at most 200 characters; at most 32 rules are read.

Badge questions need `permission_wait_s` above 0: with 0 (the default) no permission question goes to the Flipper. A remote key never answers a badge question. An older app that does not know badge questions shows a normal question with the one button `Tap badge`; the daemon does not accept that button as approval, and the computer asks.

To try a rule without an agent:

```sh
flipper-bridge ask "Allow Bash?" --body "git push --force" --opts "Allow|Deny"
```

### `tags.json`

The file is `~/.config/flipper-agent-bridge/tags.json` (mode 0600). `flipper-bridge nfc` writes it, and you can also edit it by hand; the daemon reads it again when it changes.

```json
{
  "tags": {
    "desk": {"uid": "04A1B2C3D4E5F6", "action": "launch:Morning review"},
    "badge": {"uid": "0A1B2C3D", "action": "badge"}
  },
  "badge_rules": ["git push --force", "re:rm\\s+-rf"]
}
```

Limits of an entry:

- A `uid` is 8 to 20 hex characters (4 to 10 whole bytes), compared without case; spaces and colons between the bytes are dropped.
- An `action` is `badge` or `launch:<template>`.
- A name is at most 24 printable ASCII characters. At most 64 tags are read.

A bad entry is skipped and listed by `flipper-bridge nfc list` as a problem; the rest work. Rules without a badge tag are a problem too: a matching question can then only be answered on the computer.

The daemon log names a tag by its name, or by a short hash (`tag#1a2b3c4d`) while it has none. It never holds a UID.

### Agents

| MCP tool | What it does |
|---|---|
| `flipper_nfc_wait_tap(timeout_s=30)` | Waits for the next tap, 1 to 120 seconds. Returns `{tag, action, kind, timed_out}`: `tag` is the name of a known tag or `unknown`. The tag's own action does not run for that tap. NFC must be on and the home list on screen. While the link is off it returns at once `{"tag": null, "timed_out": true, "paused": true, "note": "the link is off: ..."}`. |
| `flipper_tags()` | Lists the tags by name with their action, and the badge rules: `{tags, badge_rules, problems}`. |

Neither returns a UID. While a badge question is open, a tap goes to that question and not to a waiting agent.

### When something is wrong

| The Flipper shows | Cause |
|---|---|
| `Unknown tag` | The tag is not in `tags.json`. |
| `Wrong badge` | A badge question is open and the tag is not a badge. |
| `Nothing to approve` | A badge was tapped and no badge question is on screen. |
| `NFC not available` | The NFC chip is busy or did not start. The app tries again on the next screen change. The About page shows `NFC err`. |
| `Not linked` | No computer link at tap time. Nothing is kept for later. |
| `Unreadable tag` | The computer could not read the UID the app sent. |
| `Turn NFC on in Settings` | Shown in the frame of a badge question when NFC is off. The badge cannot answer it; press Back, or answer on the computer when its prompt asks. |

| `flipper-bridge nfc` says | Cause |
|---|---|
| `No tap in 30 s` | `flipper-bridge nfc learn` saw no tap: NFC is off, the home list or Launch screen is not on screen, or the tag is not ISO 14443-3A. |
| `the link is off: run flipper-bridge connect` | You ran `flipper-bridge disconnect`. `nfc learn` fails at once with it; run `flipper-bridge connect`. |
| `no template named ...` | The template in `--launch` is not in `launch.json`. |
| `this tag is already 'NAME'; remove that first` | The tag is learned under another name. |
| `another learn is waiting; let it finish first` | Only one learn waits at a time. |

## Turn it all off and remove it

Turn both readers off on the Flipper (Settings > General: NFC off, IR remote off), or from the computer. Then delete the two tables:

```sh
# the readers off
flipper-bridge settings set nfc=off ir_remote=off

# the infrared table: the daemon then sends no signal, and no remote key does anything
rm ~/.config/flipper-agent-bridge/ir.json

# the tag table: no tag then does anything, and no question needs a badge
rm ~/.config/flipper-agent-bridge/tags.json
```

The daemon reads both files again when they change, so no restart is needed. The remotes you saved with the Flipper's own Infrared app stay in `/ext/infrared` on the SD card; the bridge does not touch them.

## Commands

| Command | What it does |
|---|---|
| `flipper-bridge ir list` | What `ir.json` maps: events, extra signals, remote keys, problems. |
| `flipper-bridge ir on EVENT Remote:Button` | Send that signal when the event happens. `EVENT` is `question`, `done`, `failed`, `needs_you`, `working` or `idle`. |
| `flipper-bridge ir off EVENT` | Stop sending a signal for the event. |
| `flipper-bridge ir send SIGNAL [--repeat N]` | Send a mapped signal now: an event name or a `Remote:Button`. N is 1 to 3. |
| `flipper-bridge ir learn NAME [--action ACTION] [--timeout S]` | Store the next remote key with its action: `approve`, `deny`, `option:N` or `launch:TEMPLATE`. |
| `flipper-bridge ir remove NAME` | Forget a learned key. |
| `flipper-bridge ir remotes` | The remotes saved on the Flipper and their buttons. |
| `flipper-bridge ir reload` | Read the remotes from the Flipper again when next needed. |
| `flipper-bridge nfc list` | The tags (names and actions), the badge rules and any problems. |
| `flipper-bridge nfc learn NAME (--launch TEMPLATE \| --badge) [--timeout S]` | Store the next tag tapped on the Flipper. |
| `flipper-bridge nfc remove NAME` | Forget a tag. |
| `flipper-bridge nfc rules list` | The badge rules. |
| `flipper-bridge nfc rules add RULE` | Add a rule: text (a substring, without case) or `re:REGEX`. |
| `flipper-bridge nfc rules remove RULE` | Remove a rule, given exactly as `rules list` prints it. |

`ir list`, `ir off`, `ir remove`, `nfc list`, `nfc remove` and `nfc rules` only read or write the JSON files, so they work without the daemon. The device log lines of the readers are in [running.md](running.md#pull-the-device-log).
