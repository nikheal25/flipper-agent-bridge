# NFC (13.56 MHz)

Marks: "(seen)" = observed on a real Flipper Zero (official firmware 1.5.1, Bluetooth link).
"(source)" = read in the 1.5.1 firmware source, official docs or this bridge's docs, not observed.

## Status

The stock NFC app does not start through this bridge. Use `flipper_nfc_wait_tap`.

| Item | Detail |
|---|---|
| Symptom | `flipper_open_app("NFC")` returns "Error executing tool flipper_open_app". (seen) |
| Daemon log | `ERROR_APP_CANT_START (16)`. (seen) |
| Tries made | 4, all failed: by name, by `.fap` path, from the agent list, from another open app. (seen) |
| Likely cause | Not enough free memory while the Bluetooth link is up. NOT CONFIRMED. The NFC app is the largest stock app (207 kB), and Sub-GHz showed "Free heap LOW" in the same session. |

- Disagreement: the firmware source and the MCP server's own instructions describe the NFC app
  as usable. The device observation wins: treat it as not usable here.
- Try `flipper_open_app("NFC")` at most once per task. On the error, stop and use the tool below.
- Other stock apps did open in the same session (125 kHz RFID, Infrared, iButton, GPIO). (seen)

## What works instead: flipper_nfc_wait_tap

Not exercised with a real tag in the research session: the test device had the NFC setting Off.
Everything below is from the bridge's code and docs.

The bridge app has its own small NFC reader. It works while no stock app is open.

| Question | Answer |
|---|---|
| What it reads | ISO 14443-3A tags only (NTAG, MIFARE, most stickers and cards). It reads the UID and nothing else. (source) |
| What it returns | `{tag, action, kind, timed_out}`. `tag` is the name the owner gave a known tag, or `unknown`. (source) |
| What it never returns | The UID. No tool and no log line gives it. (source) |
| Timeout | `timeout_s` from 1 to 120, default 30. On a timeout the answer is `{tag: null, timed_out: true}`. (source) |
| Side effect | The tag's own action (start a template) does not run for this tap. (source) |

Preconditions. Check all of them before the call.

1. The `NFC` row in the bridge app's Settings > General is On. The default is Off. Ask the owner
   to switch it on. It takes effect when the owner is back on the agent list. (source)
2. The agent list (home list) or the Launch screen is on the screen. The reader scans only
   there. (source) Right after the owner answers a `flipper_ask` the Flipper shows that
   session's detail screen instead (seen), and the reader does not scan there.
   `flipper_close_app()` brings the list back. No other app is open: call `flipper_close_app()`
   first if you opened one. (source)
3. No badge question is open. While one is open, a tap answers that question and not you. (source)

Recipe.

1. Tell the owner: "Tap the tag on the back of the Flipper now and hold it for a second."
2. `flipper_nfc_wait_tap(timeout_s=30)`.
3. Read the result:
   - `tag` is a name: it is a tag the owner registered. `action` is what it does.
   - `tag` is `unknown`: a 14443-3A tag was read and it is not registered.
   - `timed_out` is true: nothing was read. See the limits below.
4. For a second tap of the same tag, ask the owner to take it away for 2 seconds first. (source)

`flipper_tags()` returns `{tags: [{name, action}], badge_rules, problems}`. It lists the owner's
registered tags and sends nothing to the Flipper's reader. It holds no UIDs. (source)

If the Flipper shows `NFC not available`, its reader could not start (chip busy or memory short).
Ask the owner to leave and re-enter the agent list, then try once more. (source)

What this tool cannot tell you: the chip model, the memory content, NDEF text or links, and
anything about a tag that is not ISO 14443-3A.

## If the stock app does open

For other devices or firmware. Everything in this section is "(source)". Match on labels.

Main menu, in order: `Read`, `Extract MF Keys`, `Saved`, `Extra Actions`, `Add Manually`.

| Step | Screen | Key |
|---|---|---|
| 1 | Menu, cursor on `Read` | ok |
| 2 | "Reading", "Hold card next to Flipper's back" | Wait: `wait_s=15`. back returns to the menu. |
| 3 | "Don't move" | Wait. |
| 4 | "Multi-protocol card" (only for some cards) | ok on a `Read as <protocol>` row. |
| 5 | Dictionary attack (MIFARE Classic only): "Keys found: a/b", "Sectors Read: a/b", centre `Skip` | ok = `Skip`. See below. |
| 6 | Result screen: left `Retry`, right `More` | Read the fields. |
| 7 | back > "Exit to NFC Menu?" | left = `Exit`, right = `Stay`. |

MIFARE Classic: a plain `Read` starts a dictionary attack by itself. It tries known keys against
the card and can take several minutes. Press ok (`Skip`) when the owner only wants the card type.
Tell the owner that this pass ran.

Result fields: line 1 is the card type in bold. Then:

| Card | Fields |
|---|---|
| ISO14443-3A / 4A | `UID`. The `Info` screen adds `Tech`, `ATQA`, `SAK`. |
| MIFARE Ultralight / NTAG | `UID`, `Pages Read: a/b`, `Password-protected pages!` |
| MIFARE Classic | `UID`, `Keys Found: a/b`, `Sectors Read: a/b` |
| MIFARE DESFire | `UID`, applications and files, or `Auth required to read apps!` |
| ISO15693-3 | `UID`, `Memory: N bytes` |
| FeliCa | `IDm`, `Blocks Read: a/b` |

More menu, in order: `Save`, `Emulate UID` or `Emulate`, card-specific rows, `Info`.
Save: `More` > `Save` > keyboard "Name the card" > popup "Saved".

Readable types: ISO14443-3A/-3B/-4A/-4B, ISO15693-3, FeliCa, MIFARE Ultralight, Classic, Plus,
DESFire, SLIX, ST25TB. Stock firmware has no EMV support: a bank card reads as a generic
ISO14443-4A card (UID, ATQA, SAK, ATS). No card number, no expiry, no name.

Do not select these unless the owner asked for exactly that action:

| Row | Effect | Press instead |
|---|---|---|
| `Emulate UID`, `Emulate` | The Flipper acts as the card. | back |
| `Write` (Ultralight) | Overwrites a card. | back |
| `Extract MF Keys`, `Unlock with Dictionary`, `Crack nonces in MFKey32`, `Unlock`, `Unlock NTAG/Ultralight`, `Unlock SLIX-L` | Key recovery against a card or reader. | back |
| `Add Manually` | Makes a card that was never read. | back |

## Result files

Folder `/ext/nfc`, extension `.nfc` (a `.shd` file is a shadow copy). (source)

```
Filetype: Flipper NFC device
Version: 4
Device type: NTAG/Ultralight
UID: 04 AA BB CC DD EE FF
ATQA: 00 44
SAK: 00
NTAG/Ultralight type: NTAG216
Pages total: 231
Pages read: 231
Page 0: 04 AA BB CC
```

| Field | Meaning |
|---|---|
| `Device type` | The card family. Report this. |
| `UID` | The card's ID. Sensitive. |
| `ATQA`, `SAK` | ISO14443-3A type bytes. Not secret. `ATS` is added for 4A cards. |
| `Pages read` / `Pages total` | How much of an Ultralight / NTAG was read. |
| `Page N` | 4 bytes of tag memory. Can hold passwords. |
| `Block N` | MIFARE Classic: 16 bytes; `??` = not read. Every 4th block holds Key A and Key B: secrets. |

`/ext/nfc/assets` holds key dictionaries. Do not read them out.

## Limits and privacy

- Range: the tag must touch or almost touch the back of the Flipper. No figure is published.
- `timed_out` does not prove that the object has no chip. It can be a 125 kHz card (see
  `rfid.md`), a type other than ISO 14443-3A, a bad position, or the NFC setting is Off.
- `unknown` proves only that a 14443-3A tag was there. It does not name the card.
- Bank cards: never save one, never emulate one. Say at most "a payment-style ISO14443-4 card".
- A UID is the whole credential in many access systems. Keys, passwords, pages and blocks are
  secrets. Do not copy any of them into reports, logs, commits, issues or files outside the
  Flipper. Report the type and at most the last 4 hex digits of a UID, unless the owner asked
  for the full value.
- Custom firmware (Momentum, Unleashed) adds EMV reading: a bank card read there can show card
  data. Treat every such read as highly sensitive. Their menu says `Extract MFC Keys`.
- Read only cards the owner presents as their own.
