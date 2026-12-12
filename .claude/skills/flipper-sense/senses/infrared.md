# Infrared

Marks: "(seen)" = observed on a real Flipper Zero (official firmware 1.5.1, Bluetooth link).
"(source)" = read in the 1.5.1 firmware source or official docs, not observed. No remote was
pressed in the hands-on test, so every result screen below is "(source)".

## What it senses

- One button press of an infrared remote, received through the IR window of the Flipper. (source)
- Decoded signals show the protocol, an address and a command. Protocols: NEC, NECext, NEC42,
  NEC42ext, Samsung32, RC5, RC5X, RC6, SIRC, SIRC15, SIRC20, Kaseikyo, RCA, Pioneer. (source)
- Any other signal shows as "Unknown" with a count of raw samples (at most 1024 timings). (source)
- The receiver is made for a 38 kHz carrier (plus or minus 5 %). (source)
- It cannot sense radio remotes (garage, car, most doorbells). Those show nothing here.
- It cannot name the brand or model of a remote. A code identifies a command, not a maker.
- An air conditioner remote sends its full state in each press: one capture is one state. (source)
- Sunlight and lamps can cause false captures. (source)

## Screens and keys

Match on the label on the screen, not on the cursor position. Take the label from each screenshot.

Main menu, in order: `Universal Remotes`, `Learn New Remote`, `Saved Remotes`, `GPIO Settings`. (seen)

| Key | What it does |
|---|---|
| up / down | Moves the cursor. (seen) |
| ok on `Learn New Remote` | Opens the learn screen. The receiver runs. (seen) |
| ok on `Universal Remotes` | Opens `TVs`, `Audio Players`, `Projectors`, `Air Conditioners`. TRANSMIT ONLY. (source) |
| ok on `Saved Remotes` | Opens the file browser. A remote opens as a list of buttons that TRANSMIT. (source) |
| ok on `GPIO Settings` | `Signal Output` and `5V on GPIO`, for an external transmitter. Do not change. (source) |
| back | Leaves the app. (source) |

Learn screen: "Point the remote at IR port and push the button", with a remote picture. (seen)

| Key | What it does |
|---|---|
| (no key) | The screen waits with no time limit. (source) |
| back | Returns to the main menu. Nothing is kept. (source) |

Result screen. (source)

| Field | Meaning |
|---|---|
| Header | The protocol name (for example `NEC`), or "Unknown". |
| `A: 0x..` | Address: which device family the remote speaks to. |
| `C: 0x..` | Command: which button it was. |
| `N samples` | Shown in place of A and C when the signal was not decoded. |

| Key | What it does |
|---|---|
| left (`Retry`) | Opens "Retry Reading?". There, left is labelled `Exit` but returns to the learn screen; right is `Stay`. (source) |
| ok (`Send`) | TRANSMITS the signal for as long as ok is held. (source) |
| right (`Save`) | Opens the keyboard "Name the button". (source) |
| back | Opens the exit dialog. (source) |

There is no More menu in this app. Save is the right key of the result screen.

Exit dialog "Exit to Infrared Menu?". (source)

| Key | What it does |
|---|---|
| left (`Exit`) | Drops the signal and returns to the main menu. |
| right (`Stay`) | Returns to the result screen. |
| back | Does nothing. |

## Keys that transmit, write or destroy

| Where | Key | Effect | Press instead |
|---|---|---|---|
| Result screen | ok (`Send`) | Sends the captured signal again. | back, then left (`Exit`) |
| A remote (after a save, or from `Saved Remotes`) | ok on any button name | Sends that button while ok is held. | back |
| `Universal Remotes` > any category | ok on any button | Sends a whole dictionary of codes, for up to two minutes, to every device in line of sight. | Do not enter this menu. |
| A remote | ok on `Edit` | Changes the remote: Add Button, Rename Button, Move Button, Delete Button, Rename Remote, Delete Remote. (source) | back |
| `GPIO Settings` | left / right | Moves the output to a pin or puts 5 V on the header. | back |
| MCP tool | `flipper_ir_send(...)` | Sends a mapped signal. | `flipper_ir_remotes()` |

Never press ok on the result screen. Never press ok on a button name in a remote.
Do none of these unless the owner asked for exactly that signal to be sent.

## Read recipe

1. Before you open the app, ask with `flipper_ask` (options `Start`, `Cancel`): "Point the
   remote at the Flipper's IR window, close to it. After Start, press the button once; if
   nothing shows, press it again from closer." Nothing can be said to the owner while the app is open, so the body must hold the whole
   instruction, including what to do if nothing happens.
2. `flipper_open_app("Infrared", minutes=5)`. Check that the menu shows `Learn New Remote`.
3. Move the cursor to `Learn New Remote` (press down, read the screenshot).
4. `flipper_press("ok", wait_s=20)`. This one call opens the learn screen, waits 20 seconds and
   returns the picture.
5. Look at the picture:
   - Still "Point the remote at IR port": call `flipper_screenshot(wait_s=15)`. After two more
     tries, press back and go to step 8.
   - A result screen: read the header, `A:` and `C:`, or the sample count.
6. To leave without saving: `flipper_press("back")`, check the dialog says
   "Exit to Infrared Menu?", then `flipper_press("left")`. Do not press ok at any point.
7. Check that the main menu is back.
8. `flipper_close_app()`. Then report to the owner.

Save steps. Use them only when the owner asked to keep the button. Start from the result screen.

1. `flipper_press("right")` (`Save`). The keyboard "Name the button" opens with a name filled in,
   such as `NEC_5D` or `RAW_<samples>`. (source)
2. `flipper_press("ok")` once: with a name filled in, the cursor is already on the Save key. Do not
   move it first: other keys type characters. (source)
3. A popup says "Success!" and the new remote opens as a list of buttons. (source)
   Do NOT press ok now: ok on a button name transmits.
4. `flipper_close_app()`.
5. `flipper_ir_remotes()` or `flipper_ls("/ext/infrared")` to confirm. The first save makes
   `Remote.ir`, or the next free name. (source) Tell the owner the path.

To list what is already saved, use `flipper_ir_remotes()`. It opens no app and sends nothing.

## Result files

Folder `/ext/infrared`, extension `.ir`. One file is one remote; `#` separates its buttons. (source)

```
Filetype: IR signals file
Version: 1
#
name: Power
type: parsed
protocol: NEC
address: 04 00 00 00
command: 08 00 00 00
#
name: Fan_low
type: raw
frequency: 38000
duty_cycle: 0.330000
data: 504 3432 502 483 500 484
```

| Field | Meaning |
|---|---|
| `name` | The button name given at save time. |
| `type` | `parsed` (decoded) or `raw` (timings only). |
| `protocol`, `address`, `command` | The decoded code. Address and command are 4 bytes each. |
| `frequency`, `duty_cycle`, `data` | Raw only: carrier in Hz, duty cycle, microseconds between level changes. |

How to interpret: two parsed buttons with the same protocol, address and command are the same
code. Buttons of one remote usually share the address. The byte order of `address` and `command`
was not checked in the parser. (unverified) The bridge can send only `parsed` buttons.

## Limits and privacy

- No receive range is published. Ask the owner to hold the remote close and aim at the IR window.
- A capture proves that the remote emits infrared. It does not prove that the device obeys it.
- No capture does not prove a dead remote or flat battery. The aim, the distance or the carrier
  can be wrong, or the remote can be a radio remote. Say "no infrared signal was received".
- "Unknown" means the Flipper does not decode that protocol. It does not mean a fault.
- IR codes are not secret: you may report protocol, address and command in full.
- A saved `.ir` file can operate equipment. Do not copy the files of remotes the owner did not
  present, and do not send any code on a guess.

## Other firmware

- Unleashed adds universal remotes (Fans, LEDs), a `Learn New Remote RAW` row and `Debug RX`.
- Momentum adds Fans, LEDs, Monitors, Blu-ray, Digital signs, "from file" and `Debug RX`.
- Menu positions differ from stock on both. Select by label, never by counting presses.
