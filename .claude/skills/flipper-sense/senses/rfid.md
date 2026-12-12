# 125 kHz RFID

Marks: "(seen)" = observed on a real Flipper Zero (official firmware 1.5.1, Bluetooth link).
"(source)" = read in the 1.5.1 firmware source or official docs, not observed. No card was
presented in the hands-on test, so every result screen below is "(source)".

## What it senses

- Low-frequency proximity cards and fobs at 125 kHz, ASK and PSK coding. (source)
- It returns the protocol name and the decoded ID bytes. Nothing else is on these cards. (source)
- 24 protocols: EM4100 (and /32, /16), Electra, H10301 (HID), Idteck, Indala26, IoProxXSF, AWID,
  FDX-A, FDX-B (animal chips), HIDProx, HIDExt, Pyramid, Viking, Jablotron, Paradox, PAC/Stanley,
  Keri, Gallagher, Nexwatch, Radio Key, GProxII, Noralsy. (source)
- It cannot read 13.56 MHz cards (NFC, MIFARE, bank cards). Those need the NFC sense: see `nfc.md`.
- It cannot tell which building or system a card belongs to. It shows a number, not an owner.
- It cannot read a card that is not one of the 24 protocols. The screen then stays on "Reading".

## Screens and keys

Match on the label on the screen, not on the cursor position. Take the label from each screenshot.

Main menu, in order: `Read`, `Saved`, `Add Manually`, `Extra Actions`. (seen)

| Key | What it does |
|---|---|
| up / down | Moves the cursor. (seen) |
| ok on `Read` | Opens the read screen and starts reading. (seen) |
| ok on `Saved` | Opens the saved cards. The menu of a saved card was not checked: its rows are Emulate, Write, Edit, Rename, Delete, Info. (source) |
| ok on `Add Manually` | Makes a card without a read. Not a sense. (source for the label only) |
| ok on `Extra Actions` | `Read ASK (Animal, Ordinary Card)`, `Read PSK (Indala)`: read with one coding only. (source) |
| back | Leaves the app. (source) |

Read screen: a card-under-Flipper picture, "Reading 1/2" with `ASK` and "Reading 2/2" with `PSK`
in turn, and "Don't move card". (seen)

| Key | What it does |
|---|---|
| (no key) | The screen waits with no time limit. The coding changes about every 2.5 seconds. (source) |
| back | Returns to the main menu. Nothing is kept. (seen) |

Result screen. (source)

| Field | Meaning |
|---|---|
| Line 1, bold | `<Manufacturer> <Protocol>`, for example `EM-Micro EM4100` or `HID H10301`. |
| `Hex: xx xx ..` | The ID bytes (the first 7, then `...`). Sensitive. |
| `FC: n` / `Card: n` | Facility code and card number (EM4100, H10301). Sensitive. |

| Key | What it does |
|---|---|
| left (`Retry`) | Opens "Retry Reading?": left `Retry` reads again, right `Stay`, back does nothing. (source) |
| right (`More`) | Opens the More menu. (source) |
| back | Opens the exit dialog. (source) |

More menu, in order: `Save`, `Emulate`, `Write`. (source)

| Key | What it does |
|---|---|
| ok on `Save` | Opens the keyboard "Name the card" with a name already filled in. (source) |
| ok on `Emulate` | TRANSMITS the card. (source) |
| ok on `Write` | OVERWRITES a writable blank (T5577 / EM4305). (source) |
| back | Returns to the result screen. (source) |

Exit dialog "Exit to RFID Menu?". (source)

| Key | What it does |
|---|---|
| left (`Exit`) | Drops the result and returns to the main menu. |
| right (`Stay`) | Returns to the result screen. |
| back | Does nothing. |

## Keys that transmit, write or destroy

| Where | Key | Effect | Press instead |
|---|---|---|---|
| More menu | ok on `Emulate` | The Flipper acts as the card. | back |
| More menu | ok on `Write` | Overwrites the blank that is on the Flipper. | back |
| `Saved` > a card | ok on `Emulate`, `Write`, `Edit`, `Rename` or `Delete` | Transmits, overwrites a blank, or changes or deletes the file. (source) | back |
| `Add Manually` | any | Makes a card that was never read. | back |

Select none of these unless the owner asked for exactly that action on that card.
`Save` writes a file to the SD card. Use it only when the owner asked to keep the card.

## Read recipe

1. Before you open the app, ask with `flipper_ask` (options `Start`, `Cancel`): "After Start,
   hold the card flat on the back of the Flipper for 30 s. If nothing shows, slide it slowly
   over the back." Nothing can be said to the owner while the app is open, so the body must hold the whole
   instruction, including what to do if nothing happens.
2. `flipper_open_app("125 kHz RFID", minutes=5)`. Check that the menu shows `Read`.
3. Move the cursor to `Read` (it is the first row). `flipper_press("ok", wait_s=15)`.
   Some cards need up to 10 seconds. (source)
4. Look at the picture:
   - Still "Reading ...": call `flipper_screenshot(wait_s=10)` once or twice more. After about
     30 seconds in total, stop: go to step 7.
   - A result screen: read line 1 (the type). Note at most the last 4 hex digits of the ID.
5. To leave without saving: `flipper_press("back")`, check the dialog says "Exit to RFID Menu?",
   then `flipper_press("left")`.
6. Check that the main menu is back.
7. `flipper_close_app()`. Then report to the owner.

Save steps. Use them only when the owner asked to keep the card. Start from the result screen.

1. `flipper_press("right")` (`More`). Check that `Save` is highlighted.
2. `flipper_press("ok")`. The keyboard "Name the card" opens. Read the filled-in name.
3. `flipper_press("ok")` once: with a name filled in, the cursor is already on the Save key. Do not
   move it first: other keys type characters. (source)
4. A popup says "Saved". (source) Then `flipper_close_app()`.
5. `flipper_ls("/ext/lfrfid")` and confirm the file. Tell the owner its path.

## Result files

Folder `/ext/lfrfid`, extension `.rfid`. (source)

```
Filetype: Flipper RFID key
Version: 1
Key type: EM4100
Data: 00 11 22 33 44
```

| Field | Meaning |
|---|---|
| `Key type` | The protocol name. Report this. |
| `Data` | The raw ID bytes in hex: 5 bytes for EM4100, 3 bytes for H10301. Sensitive. |

How to interpret: `Key type` tells the card family. `Data` is the number the door reader
compares. Two files with the same `Key type` and `Data` are the same card.

## Limits and privacy

- Range: the card must touch or almost touch the back of the Flipper. No range figure is published.
- No result does not prove that the object has no chip. It can be a 13.56 MHz card, a protocol
  outside the list, a dead tag, or a bad position. Say "no 125 kHz card was read", not "no chip".
- A result proves the card is 125 kHz and names its protocol. It does not prove what it opens.
- The ID is the complete credential: `Hex`, `FC`, `Card` on the screen and `Data` in the file.
  Anyone with it can copy the card.
- Do not copy the full ID into reports, logs, commits, issues or files outside the Flipper.
  Report the type and at most the last 4 hex digits, unless the owner asked for the full value.
- Read only cards the owner presents as their own.

## Other firmware

- Unleashed adds a DEZ 8 display line for EM4100 and an RFID fuzzer plugin. The fuzzer transmits.
- Custom firmware can add or reorder menu rows. Select by label.
