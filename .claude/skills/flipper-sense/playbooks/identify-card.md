# identify-card: what kind of card or fob is this?

The owner holds a card, fob or sticker on the Flipper's back. You tell which technology it is:
13.56 MHz NFC or 125 kHz RFID, and for RFID the card type. Read `senses/nfc.md` and
`senses/rfid.md` first.

Two readers are tried in turn, because the stock NFC app does not start through the bridge:
first the 125 kHz RFID app, then the bridge's own NFC reader. The order matters: the NFC reader
scans only while the agent list is on the screen, and closing the RFID app is what brings that
list back. Right after the owner answers a question the Flipper shows that session's detail
screen, where the NFC reader does not scan (seen).

## Steps

1. `flipper_status`. Stop if the link is not up.
2. Ask before anything else:
   `flipper_ask(title="What is this card", body="After Start, hold the card flat on the Flipper's back and keep it there for 45 s.", options=["Start", "Cancel"], timeout_s=90)`.
   Stop on `Cancel`, on a dismissal (index -1) or on a timeout, with a one-line report.
3. **125 kHz RFID, about 15 seconds.** `flipper_open_app("125 kHz RFID", minutes=3)`. Put the
   cursor on `Read`, press `ok`. The screen alternates "Reading 1/2 ASK" and "Reading 2/2 PSK".
   `flipper_screenshot(wait_s=12)`.
   - A result screen names the card type and shows its data. Note the type; keep only the last 4
     hex digits of the ID. **Do not open `More`: it holds Emulate and Write.**
   - Still "Reading": no 125 kHz card was read.
   - Leave: `back`, and `left` if a dialog asks to exit.
4. `flipper_close_app`. The agent list is on the screen again.
5. **NFC, 12 seconds.** Skip this step if step 3 found a card. `flipper_nfc_wait_tap(timeout_s=12)`.
   - A tap returns `kind` (for example ISO14443-3A) and `tag`: the owner's name for a known tag
     or "unknown". It never returns the UID.
   - `timed_out` means no ISO 14443-3A tag was read. That also happens when the NFC setting of
     the bridge app is Off (Settings > General > NFC, Off by default), and you cannot see or
     change that setting. So a timeout never rules NFC out: say so in the report.
   - An error from the tool: note it and continue.
6. Report.

## What to report

- NFC tap: "13.56 MHz NFC, <kind>", and the tag's name if it is one the owner registered.
- RFID result: "125 kHz RFID, <type as shown>", ID ending in the last 4 hex digits.
- Neither: say that both readers found nothing, and what that leaves: an NFC type the bridge's
  reader does not read (ISO 14443-B, ISO 15693, FeliCa), a UHF tag, a dead tag, the card not flat
  on the back, or the NFC setting Off.

## Limits to state when they matter

- The bridge's NFC reader reads ISO 14443-3A only and tells the kind, not the chip model.
- This names the technology. It cannot tell which building or system the card belongs to.

## Example report

```
125 kHz RFID card, EM4100, ID ends ..9F2C. Read with the 125 kHz RFID app in about 5 s. I did not try NFC after that; a card can carry both. Read only, nothing saved.
```
