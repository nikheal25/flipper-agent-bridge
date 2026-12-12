# iButton

Marks: "(seen)" = observed on a real Flipper Zero (official firmware 1.5.1, Bluetooth link).
"(source)" = read in the 1.5.1 firmware source or official docs, not observed. Only the main menu
was seen in the hands-on test. The read screen and everything after it are "(source)".

## What it senses

- Contact keys on the 1-Wire bus: small metal buttons that touch a reader. (source)
- Dallas DS1990 gives its ID. DS1992 and DS1996 give ID and memory (SRAM). DS1971 gives ID and
  EEPROM. Cyfral and Metakom give an ID. (source)
- Any other 1-Wire device shows as a generic ROM ID with no checks. (source)
- It is a contact sense. There is no range: the key must touch the pins on the back.
- It is not a 1-Wire sensor reader. A DS18B20 shows only an ID, not a temperature. (source)
- It cannot tell which door or system a key belongs to.

## Screens and keys

Match on the label on the screen, not on the cursor position. Take the label from each screenshot.

Main menu, in order: `Read`, `Saved`, `Add Manually`. (seen)

| Key | What it does |
|---|---|
| up / down | Moves the cursor. (source) |
| ok on `Read` | Opens the read screen. (source) |
| ok on `Saved` | Opens the saved keys. The menu of a saved key was not checked: its rows are Emulate, Write ID, Full Write on Same Type, Edit, Rename, Delete, Info. (source) |
| ok on `Add Manually` | Makes a key without a read. Not a sense. (source for the label only) |
| back | Leaves the app. (source) |

Read screen: header "Reading", text "Connect key with pogo pins". (source)

| Key | What it does |
|---|---|
| (no key) | The screen waits with no time limit. (source) |
| back | Returns to the main menu. Nothing is kept. (source) |

Result screen. (source)

| Field | Meaning |
|---|---|
| Line 1 | `<Manufacturer> <Protocol>`, for example `Dallas DS1990` or `Cyfral Cyfral`. |
| `ID: xx xx ..` | The key ID. Sensitive. |
| `Family Code: xx` | Dallas only: the first ROM byte, which names the chip family. |

| Key | What it does |
|---|---|
| left (`Retry`) | Opens "Retry Reading?": left `Retry` reads again, right `Stay`, back does nothing. (source) |
| right (`More`) | Opens the More menu. (source) |
| back | Opens the exit dialog. (source) |

Error screen: "CRC Error" with the bytes and `Expected CRC: xx`. Left is `Retry`, right is
`More`. (source) Treat it as a failed read: press left and ask the owner to hold the key again.

More menu, in order: `Save`, `Emulate`, then (when the key type supports them) `Write ID`,
`Full Write on Same Type`, `Data Info`. (source)

| Key | What it does |
|---|---|
| ok on `Save` | Opens the keyboard "Name the key" with a name already filled in. (source) |
| ok on `Emulate` | The Flipper ACTS AS the key on its pins. (source) |
| ok on `Write ID` | OVERWRITES the ID of a blank key on the pins. (source) |
| ok on `Full Write on Same Type` | OVERWRITES ID and memory of a key of the same type. (source) |
| ok on `Data Info` | Shows the stored data. Read-only. (source) |
| back | Returns to the result screen. (source) |

Exit dialog "Exit to iButton Menu?". (source)

| Key | What it does |
|---|---|
| left (`Exit`) | Drops the result and returns to the main menu. |
| right (`Stay`) | Returns to the result screen. |
| back | Does nothing. |

## Keys that transmit, write or destroy

| Where | Key | Effect | Press instead |
|---|---|---|---|
| More menu | ok on `Emulate` | The Flipper answers a reader as this key. | back |
| More menu | ok on `Write ID` | Overwrites a blank (RW1990, TM01x, TM2004). | back |
| More menu | ok on `Full Write on Same Type` | Overwrites ID and memory of the key on the pins. | back |
| `Saved` > a key | ok on any row but `Info` | Emulates, overwrites a blank, or changes or deletes the file. (source) | back |
| `Add Manually` | any | Makes a key that was never read. | back |

Select none of these unless the owner asked for exactly that action on that key.
`Save` writes a file to the SD card. Use it only when the owner asked to keep the key.

## Read recipe

1. Before you open the app, ask with `flipper_ask` (options `Start`, `Cancel`): "After Start,
   press the key's metal face on the contact pins on the Flipper's back for 30 s. If nothing
   shows, shift it a little." Nothing can be said to the owner while the app is open, so the body must hold the whole
   instruction, including what to do if nothing happens.
2. `flipper_open_app("iButton", minutes=5)`. Check that the menu shows `Read`.
3. Move the cursor to `Read` (it is the first row). `flipper_press("ok", wait_s=10)`.
4. Look at the picture:
   - Still "Reading": call `flipper_screenshot(wait_s=10)`. After about 30 seconds in total,
     press back and go to step 7.
   - "CRC Error": `flipper_press("left", wait_s=10)` (Retry) and read the screen again.
   - A result screen: read line 1 (the type). Note at most the last 4 hex digits of the ID.
5. To leave without saving: `flipper_press("back")`, check the dialog says
   "Exit to iButton Menu?", then `flipper_press("left")`.
6. Check that the main menu is back.
7. `flipper_close_app()`. Then report to the owner.

Save steps. Use them only when the owner asked to keep the key. Start from the result screen.

1. `flipper_press("right")` (`More`). Check that `Save` is highlighted.
2. `flipper_press("ok")`. The keyboard "Name the key" opens. Read the filled-in name.
3. `flipper_press("ok")` once: with a name filled in, the cursor is already on the Save key. Do not
   move it first: other keys type characters. (source)
4. A popup says "Saved". (source) Then `flipper_close_app()`.
5. `flipper_ls("/ext/ibutton")` and confirm the file. Tell the owner its path.

## Result files

Folder `/ext/ibutton`, extension `.ibtn`. (source)

```
Filetype: Flipper iButton key
Version: 2
Protocol: DS1990
Rom Data: 01 00 11 22 33 44 55 AA
```

| Field | Meaning |
|---|---|
| `Protocol` | The key type. Report this. |
| `Rom Data` | Dallas: 8 bytes = family code, 6-byte serial, CRC. Sensitive. |
| `Sram Data` | DS1992 / DS1996 memory. Sensitive. |
| `Eeprom Data` | DS1971 memory. Sensitive. |
| `Data` | Cyfral / Metakom ID. Sensitive. |

How to interpret: `Protocol` tells the key family. The first byte of `Rom Data` is the family
code; the last byte is a checksum. Two files with the same `Rom Data` are the same key.

## Limits and privacy

- Contact only. A read needs both pins to touch the key at the same time.
- No result does not prove a dead key. Poor contact is the first thing to rule out. A key type
  outside the list above can also stay unread. Say "no key was read", not "the key is dead".
- A "CRC Error" means the bytes did not pass the checksum. Retry before you draw a conclusion.
- The ID is the complete door credential: `ID` on the screen, `Rom Data` or `Data` in the file.
  The memory of DS1992, DS1996 and DS1971 keys can hold more private data.
- Do not copy the full ID or memory into reports, logs, commits, issues or files outside the
  Flipper. Report the type and at most the last 4 hex digits, unless the owner asked for the
  full value.
- Read only keys the owner presents as their own.

## Other firmware

- Unleashed adds an iButton fuzzer plugin. The fuzzer emulates many keys: do not use it.
- Custom firmware can add or reorder menu rows. Select by label.
