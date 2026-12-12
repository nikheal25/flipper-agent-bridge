# Sub-GHz sense

Stock Sub-GHz app, official firmware 1.5.1. "(seen)" = observed on a real device over Bluetooth. "(source)" = read in the 1.5.1 firmware source, not yet seen on a device.
These recipes are receive-only. Send a signal only when the owner asks for that exact signal.

## What it senses

- Hears simple remote-control transmitters in 300-348, 387-464 and 779-928 MHz: gate and garage remotes, doorbells, remote sockets, blind motors, some alarm sensors and car fobs. (protocol list: source; device classes: general knowledge)
- Decodes about 50 remote protocols. Fixed-code ones (Princeton, CAME, Nice FLO, Holtek, Linear and others) give protocol + key. (source)
- Rolling-code ones (KeeLoq, Security+, Star Line, Somfy and others) are shown with serial, button and counter, but cannot be saved or replayed. (source)
- One frequency and one modulation at a time. Hopping steps through 310.00, 315.00, 318.00, 390.00, 433.92, 868.35 only; it is a slow scan, not parallel listening. (source)
- The hopper list has no 915 or 925 entry. For 915-928 MHz devices (the band used in the Americas and Australia) set the frequency by hand (recipe C). (source)
- Weather stations, TPMS, pagers, LoRa, Zigbee, Z-Wave and smart meters are NOT decoded by the stock app. They show nothing in Read. (source)
- Only a transmitter that sends during the listening window is heard. Most remotes send for a fraction of a second.
- It cannot hear WiFi, Bluetooth, FM broadcast radio or anything outside the three bands. (source)

## Screens and keys

Every `flipper_press` sends press + short (or long) + release. A key that acts on "press" acts on every OK you send.

**Main menu.** Order: Read, Read RAW, Saved, Add Manually, Frequency Analyzer, Region Information, Radio Settings. Four rows are visible. (seen)

| Key | What it does |
|---|---|
| Up / Down | Move the cursor. It is on Read when the app opens. (seen) After you return from an item it stays on that item. (source) |
| OK | Open the item. (seen) |
| Back | Leave the app. (source) Use `flipper_close_app` instead. |

**Read (list screen).** Empty state: dolphin picture, "Scanning...", "Config" bottom left. (seen)

| Key | What it does |
|---|---|
| Left | Open Config. (seen) |
| Up / Down | Move the selection in the list. (source) |
| OK | Open the detail screen of the selected row. Nothing when the list is empty. (source) |
| Right, long presses | Nothing. (source; long Back seen) |
| Back | Nothing received: back to the main menu (seen). After any decode, even one that was dropped and left the list empty, the exit dialog opens instead (source): press Left there. |

**Read > Config.** The cursor starts on Frequency. (source) Frequency, Hopping and Modulation reset to 433.92 / OFF / AM650 every time Read is left to the main menu; Bin_Raw and Sound keep their values until the app closes. (source) It keeps its values while you stay inside Read. (seen)

| Key | What it does |
|---|---|
| Up / Down | Select a row: Frequency, Hopping, Modulation, Bin_Raw, Sound, Lock Keyboard. (seen) |
| Left / Right | Change the value of the selected row. No wrap at the ends. (source; Right on Hopping seen) |
| Frequency | Default 433.92. (seen) Stock list: 300.00, 303.87, 304.25, 310.00, 315.00, 318.00, 390.00, 418.00, 433.07, 433.42, 433.92, 434.42, 434.77, 438.90, 868.35, 915.00, 925.00. (source) |
| Hopping | Default OFF. ON makes the Frequency row show "-----". (seen) Setting it OFF again puts Frequency back to 433.92. (source) |
| Modulation | Default AM650. (seen) Values: AM270, AM650, FM238, FM476, FM12K. (source) |
| Bin_Raw | Default OFF. (seen) ON also lists signals that no protocol decoded. (source) |
| Sound | Default OFF. (seen) Leave OFF. |
| OK on Lock Keyboard | Locks the Read screen. Unlock needs three short Back presses inside 1 second. (source) Do not press it. |
| Back | Return to the Read screen. (seen) |

**Read list rows.** Up to four rows visible. No time and no frequency per row. (source)

| Part | Meaning |
|---|---|
| Open padlock | Static (fixed) code. Can be saved when the detail screen shows a "Save" label. (source) |
| Closed padlock | Dynamic (rolling) code. Cannot be saved. (source) |
| Question mark | Unknown type. (source) |
| Text | `<Protocol> <KEY HEX>`; KeeLoq is `KL <maker> <KEY HEX>`; Star Line is `SL <maker> <KEY HEX>`. (source) |
| Bottom line | `433.92 AM 03/50` = frequency, modulation, rows used. (source) Over Bluetooth it showed "Free heap LOW" instead. (seen) |

**Detail screen** (OK on a row). Shows protocol, bits, `Key:`, serial and button; frequency and modulation top right. (source)

| Key | What it does |
|---|---|
| OK | TRANSMITS the signal while a "Send" label is shown. (source) Never press it. |
| Right | Opens the "Name signal" prompt. Works only when a "Save" label is shown (static codes). (source) |
| Back | Return to the Read list. (source) |

**Frequency Analyzer.** Live view: big "000.000 MHz" until a carrier is strong enough, RSSI bar bottom left, last three frequencies on the right ("---.--- MHz" when empty). (seen) History view: header "Frequency Analyzer [Seq. D]", rows `<frequency>  <count>`. (seen)

| Key | What it does |
|---|---|
| Left or Right | Switch between the live view and the history view. (seen) |
| OK | Live view: nothing. History view: change the sort order shown in the brackets. (source) |
| Up / Down | Live view: nothing. History view: scroll. (source) |
| Back | Main menu, no dialog. (seen) History is erased when the analyzer is opened again. (source) |

**Read RAW.** Header "433.92 AM", "0 spl.", an RSSI graph frame, "Config" and "REC". (seen) The graph was empty in a quiet room; the source feeds it only while recording, so do not use it as a meter without recording.

| Screen labels | Left | OK | Right | Back |
|---|---|---|---|---|
| Config / REC (seen) | Config: Frequency, Modulation, Sound, RSSI Threshold (source) | Start recording to the SD card (source) | Nothing (source) | Main menu (source) |
| Stop (source) | Nothing | Stop recording | Nothing | Stop recording |
| Erase / Send / Save (source) | ERASES the recording | TRANSMITS the recording | Name prompt, then save | Exit dialog |
| New / Send / More (source) | Clear the screen | TRANSMITS the file | Rename / Delete menu | Leave |

**Region Information and the exit dialog.** The dialog text is "Exit to Sub-GHz Menu? All unsaved data will be lost". (source)

| Key | What it does |
|---|---|
| Region Information: Back | Return to the menu. The screen is text only: "Region: <code>" and the transmit bands in kHz. (seen) |
| Exit dialog: Left | Exit. The unsaved list or recording is dropped. (source) |
| Exit dialog: Right or Back | Stay. (source) |

## Keys that transmit or destroy

Transmit (all verified in source; the radio refuses only when the frequency is outside the region bands):

| Screen | Key | Effect | Press instead |
|---|---|---|---|
| Detail screen with a "Send" label | OK (any press) | Sends the captured code until release | Right to save, Back to leave |
| Read RAW with "Erase / Send / Save" | OK (any press) | Sends the recording | Right to save. Left erases. Back opens the exit dialog. |
| Read RAW with "New / Send / More" (shown after a RAW save, or for a RAW file opened from Saved) | OK (any press) | Sends the file | Back |
| Saved > key file > "Emulate" > the next screen | OK | Sends the saved key | Back. Do not open Emulate. |

Rule: after a recording has stopped, never press OK again on Read RAW. Never press OK on a detail screen. Do not open Saved or Add Manually for a listening task. Read, Config, Frequency Analyzer and Region Information have no transmit key.

Destroy:

| Screen | Key | Effect |
|---|---|---|
| Exit dialog | Left | Drops every unsaved row or the unsaved recording. A new Read visit starts empty; Frequency, Modulation and Hopping are back to their defaults, Bin_Raw and Sound keep their values until the app closes. |
| Read with rows | `flipper_close_app` | Same loss: it presses Back and Left until the desktop (Back path seen; Left path from the bridge code). Save first. |
| Read RAW with "Erase / Send / Save" | Left | Deletes the recording file |
| Read RAW while recording ("Stop") | `flipper_close_app` | Its Back stops the recording and its Left then erases it. Stop with OK and save with Right before you close. (source) |
| Read RAW with "Config / REC" | OK | Overwrites `/ext/subghz/Raw_signal_.sub` |
| Saved > file > Delete, or More > Delete | Right | Deletes the file (Left = Cancel) |
| "Name signal" prompt | Long Back | Deletes a character (short Back leaves without saving) |

## Listening recipes

Rules for all recipes:
- Match on screen labels. Do not count on cursor positions. After every press, read the picture and confirm the screen and the highlighted row before the next press.
- Ask the owner what to do (hold the remote near, press its button) BEFORE `flipper_open_app`. Report AFTER `flipper_close_app`. Questions and notices do not show while an app is open. (bridge code)
- Pass `minutes` to `flipper_open_app` to cover the whole task (default 5, max 30). (tool doc)
- A listening window is `flipper_screenshot(wait_s=N)`, N up to 30 per call: it waits, then returns the screen, and presses nothing. Repeat it for a longer window.
- One call takes 1 to 7 seconds. Short events between screenshots are still kept in the Read list and in the analyzer history.

**A. Listen on one frequency for N seconds (default 433.92 AM650)**
1. `flipper_open_app("Sub-GHz")`. Confirm the menu with the cursor on "Read".
2. `flipper_press("ok")`. Confirm "Scanning...". Read the bottom line: a count such as "00/50" means decodes are listed; "Free heap LOW" means they are dropped (see Reading results) and waiting here is pointless. The bottom line is a snapshot from the moment Read was entered: it is redrawn only on entry, after a signal is listed and on hopper steps. Leave and enter Read again to re-check.
3. `flipper_screenshot(wait_s=30)`, repeated for N seconds. Confirm "Scanning..." or a list of rows each time.
4. Read the rows (see Reading results), save what the owner asked for, then `flipper_close_app`.

**B. Listen with hopping**
1. Steps 1-2 of A.
2. `flipper_press("left")`. Confirm the Config rows.
3. `flipper_press("down")`. Confirm "Hopping" is highlighted.
4. `flipper_press("right")`. Confirm "Hopping: ON" and Frequency "-----".
5. `flipper_press("back")`. Confirm the Read screen, then listen as in A step 3. Report that hopping covers six frequencies and no 915/925.

**C. Listen on a manual frequency (example: 915 MHz band)**
1. Steps 1-2 of A, then `flipper_press("left")`.
2. Confirm "Frequency" is highlighted and Hopping is OFF.
3. Step the list: Right = next higher entry, Left = next lower, no wrap. On the stock list 915.00 is five Rights from 433.92 and 925.00 is six. A custom list on the SD card changes this, so read the value on the screen after each press and stop when it is correct.
4. If the device is FM, move Down to "Modulation" and set it. Otherwise leave AM650.
5. `flipper_press("back")`, then listen as in A step 3. Listen on 915.00 and on 925.00 in turn for the 915-928 band. Set the frequency again after every return to the main menu.

**D. Find what transmits, and on which frequency, with the Frequency Analyzer**
1. Before you open the app, ask with `flipper_ask` (options `Start`, `Cancel`): hold the remote against the Flipper and, after Start, press its button several times for 20 seconds.
2. `flipper_open_app("Sub-GHz")`. Press Down until "Frequency Analyzer" is highlighted (four Downs from "Read" on stock). Press OK. Confirm the big "000.000 MHz".
3. `flipper_screenshot(wait_s=20)` while the owner presses the remote.
4. Read the right-hand column: the last three frequencies heard.
5. `flipper_press("right")`. Read the history rows `<frequency>  <count>`. Three rows are drawn: press Down until the rows stop changing. "No records" means nothing was heard; the list holds 60 entries. The remote is the row with the highest count, or a group of neighbouring rows: the count rises each time the carrier comes back, and one remote can split over rows 20 kHz apart. (source)
6. Map the value to the nearest list frequency (a value near 433.92 means 433.92) and use it in recipe C. Then `flipper_close_app`.

## Reading results

- Each row is one decoded transmission: padlock type, protocol, key. A held button gives one row; a new press gives a new row. (source) Count rows for "how many times". Add your own timestamps; the screen has none.
- For serial, button and counter open the detail screen (OK on the row), read it, press Back. Do not press OK there. Same static protocol + key = same button of the same remote. For rolling codes the serial identifies the remote.
- Limit: 50 rows per Read visit. Then the bottom line shows "Memory is FULL" and new signals are dropped. Save what is needed, leave Read (Back, then Left = Exit) and enter again. (source)
- "Free heap LOW" on the bottom line means free RAM is under 20480 bytes, and the app then does NOT add decoded signals to the list (source: `subghz_history_add_to_history` returns early). Over Bluetooth it was on the Read screen in every session (seen), so expect Read to list nothing through the bridge, even for a remote pressed next to the Flipper. A decode of a real signal over Bluetooth was never observed. The Frequency Analyzer does not use that list and works (seen). So: read the bottom line when you enter Read. With "Free heap LOW", do not wait for rows; use recipe D to show what transmits and on which frequency, and say in the report that decoding was not available. The message was still there right after the bridge app reported about 37 kB free with itself loaded (seen), so it is the memory budget of the link, not a leak; a reboot of the Flipper is the one thing not yet tried.

Save a static capture (only when the owner asks):
1. Read list: Up/Down to the row, then OK. The detail screen opens.
2. Detail screen: confirm the "Save" label, then press Right. The "Name signal" prompt opens with a default name and the cursor on the Save key. (source)
3. "Name signal" prompt: press OK once. A "Saved" popup shows, then the Read list returns. (source)
4. Saving turns Hopping OFF; set it again in Config if needed. (source) File: `/ext/subghz/<name>.sub`. The default name is random (`Word_word`) or `SubGHz-YYYY_MM_DD-HH_MM`, by a system setting. (source) Call `flipper_ls("/ext/subghz")` before and after and take the new file, then `flipper_read_file`.
5. Rolling-code captures show no "Save" label and cannot be saved. Report what the detail screen shows. (source)

A RAW recording saved from Read RAW (Right, then OK) is `/ext/subghz/RAW-YYYYMMDD-HHMMSS.sub`. (source)

Key file:
```
Filetype: Flipper SubGhz Key File
Version: 1
Frequency: 433920000
Preset: FuriHalSubGhzPresetOok650Async
Protocol: Princeton
Bit: 24
Key: 00 00 00 00 00 95 D5 D4
TE: 400
```

RAW file: `Filetype: Flipper SubGhz RAW File`, the same Version, Frequency and Preset lines, then:
```
Protocol: RAW
RAW_Data: 29262 361 -68 2635 -66 24113 -66 11 ...
```

| Field | Meaning |
|---|---|
| `Frequency` | Tuned frequency in Hz (what the Flipper was set to, not a measured carrier) |
| `Preset` | `...Ook270Async` = AM270, `...Ook650Async` = AM650, `...2FSKDev238Async` = FM238, `...2FSKDev476Async` = FM476, `...2FSKDev12KAsync` = FM12K |
| `Protocol` | Decoder name, or `RAW`, or `BinRAW` |
| `Bit` | Code length in bits |
| `Key` | The code: 8 hex bytes, right-aligned; the low `Bit` bits are the code |
| `TE` | Base pulse length in microseconds (some protocols) |
| `RAW_Data` | Durations in microseconds; positive = carrier on, negative = carrier off; up to 512 values per line |
| Time | Not in the file. Only in a `RAW-...` or `SubGHz-...` file name. |

## Limits and honesty

- Range: the vendor docs say up to 50 m (docs, not source; not tested). Indoors expect much less.
- The Frequency Analyzer reports only a strong carrier, the one strongest above -93 dBm, and checks only the list frequencies and their surroundings. (source) Have the remote held against the Flipper to be sure. It also logged one ambient burst with nothing held near it (seen), so a single count-1 row is not proof of the remote. A transmitter far from every list frequency is not found.
- A quiet room shows nothing: 30 s on 433.92 and 30 s with hopping gave no rows; 20 s of the analyzer gave one stray burst at 438.899. (seen)
- "Nothing heard" proves only that no decodable signal arrived on that frequency and modulation in that window (a wrong modulation gives no decode). It does not prove that no device exists, that a device is off, or that nothing transmits on another frequency, modulation or protocol.
- Receive is not region-gated: every list frequency can be heard in every region. Transmit is gated to the region bands. (source)
- Region Information shows the device's bands. For example, a device provisioned for region AU showed 304100-321950, 433050-434790 and 915000-928000 kHz. (seen)
- In an interactive session, state in the report: frequency, modulation, hopping on or off, window length, and whether "Free heap LOW" was on the screen. In a session started from the Flipper the 500-character rule of SKILL.md wins: keep the answer and the one limit that matters.

## Other firmware

These recipes are for official firmware. On Momentum or Unleashed (from the research notes, not re-checked here):
- The main menu has "Add Manually [Advanced]" and no "Region Information". Item positions differ.
- The frequency list is much longer (about 65 entries). The step counts in recipe C are wrong; read the value on the screen.
- The hopper list differs (315.00, 390.00, 430.50, 433.92, 434.42, 868.35).
- Unleashed adds Config rows (Ignore ..., Delete old signals). Momentum allows far more than 50 list rows. Both add protocols.
- Keys may have extra actions there (unverified). Check every label before OK.
