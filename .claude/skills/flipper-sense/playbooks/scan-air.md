# scan-air: what is transmitting around me?

Listens on the common remote frequencies for about two minutes and reports what was heard:
which frequencies carried a signal and, when the Flipper has the memory for it, what the signal was. The
owner does nothing. Read `senses/subghz.md` first.

## Steps

1. `flipper_status`. Stop if the link is not up.
2. `flipper_open_app("Sub-GHz", minutes=6)`.
3. **Carrier pass, 60 seconds.** This pass works over the link and shows that something
   transmits and on which frequency.
   1. Move to `Frequency Analyzer`, press `ok`. The live view shows "000.000 MHz".
   2. `flipper_screenshot(wait_s=30)` twice.
   3. Press `right` for the history list ("[Seq. D]" in the header) and read every row:
      frequency and how many times it was heard. Three rows are drawn: press `down` until the rows stop
      changing. "No records" means nothing was heard.
      Press `back` to return to the menu.
4. **Decode pass with hopping, up to 60 seconds.**
   1. Move to `Read`, press `ok`. The screen says "Scanning...". Read the bottom line.
   2. If it says "Free heap LOW": press `back` (and `left` if a dialog asks to exit) and go to
      step 5.
   3. Otherwise press `left` for Config, move to the `Hopping` row, press `right` so it reads
      `ON` (the Frequency row then shows `-----`), and press `back` once to the Scanning screen.
   4. `flipper_screenshot(wait_s=30)` twice. A decoded signal appears as a list row with a
      padlock, a protocol name and a key.
   5. Note every row: protocol, the key's last 4 hex digits, and whether the padlock is closed
      (rolling code) or open (fixed code). Never press `ok` on a detail screen: there it sends.
   6. Leave Read: press `back`. If a dialog asks to exit, press `left` (Exit).
5. `flipper_close_app`.
6. Report.

**The bottom line of the Read screen, as it is when you enter Read, tells whether decoding works.** A count such as "00/50"
means decoded signals are listed. "Free heap LOW" means the Flipper is short of memory and drops
them: that is the usual state over the Bluetooth link. Then do not wait on the Read screen; say in
the report that decoding was not available.

## What to report

- Each decoded signal: protocol, fixed or rolling, last 4 hex digits of the key.
- Each carrier from the Frequency Analyzer: frequency in MHz and count. A carrier with no decode
  means something transmitted there that the Read pass did not understand or was not tuned to.
- If nothing was heard: "Nothing heard in N s" and what was covered. The analyzer checks 17
  fixed frequencies between 300 and 925 MHz; hopping covers 310, 315, 318, 390, 433.92 and
  868.35 MHz, not 915-928.
- Whether the decode pass ran or was skipped for lack of memory.

## Limits to state when they matter

- Only devices that transmitted during the window, near the Flipper, are heard.
- Weather stations and tyre sensors transmit here but the stock app does not decode them; they
  can only show up as a carrier.

## Example report

```
1 carrier heard: 433.92 MHz, 4 bursts in 60 s. Something near you transmits there (a remote, doorbell or sensor). I could not decode it: the Flipper is short of memory over Bluetooth, so the Read list stays empty. Only what transmitted in that minute shows.
```
