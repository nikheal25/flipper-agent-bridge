# find-frequency: what frequency is this radio remote on, and what is it?

The owner holds a radio remote (garage, gate, car, doorbell button, socket remote) against the
Flipper and presses it. You name its frequency, then try to decode it. Read `senses/subghz.md`
first.

## Steps

1. `flipper_status`. Stop if the link is not up.
2. Ask before opening anything:
   `flipper_ask(title="Find frequency", body="Hold the remote on the Flipper. After Start, hold its button for 10 s, release, repeat.", options=["Start", "Cancel"], timeout_s=90)`.
   Stop on `Cancel`, on a dismissal (index -1) or on a timeout, with a one-line report.
3. `flipper_open_app("Sub-GHz", minutes=6)`.
4. **Frequency.** Move to `Frequency Analyzer`, press `ok`. `flipper_screenshot(wait_s=20)`.
   - The big number is the carrier while the button is held; the right-hand column keeps the
     last three frequencies heard.
   - Press `right` for the history list (three rows are drawn; `down` shows more) and read the
     frequency with the highest count, or a group of neighbouring rows: one remote can split
     over rows 20 kHz apart. That is the remote. One row with count 1 far from every common frequency is more likely stray noise.
   - If the list is empty, `right` back to the live view, `flipper_screenshot(wait_s=20)` once
     more, then check again. Still empty: go to step 7 and report that nothing was strong enough.
   - Press `back` to the menu.
5. **Decode.** Move to `Read`, press `ok`. Read the bottom line of the Scanning screen.
   - "Free heap LOW": decoding is not available (see below). Press `back`, and `left` if a
     dialog asks to exit (it does when the remote was pressed meanwhile). Go to step 6.
   - Otherwise press `left` for Config. On the `Frequency` row press `left` or `right` until it
     shows the listed frequency nearest to the reading (seen: the analyzer showed 438.899 for
     the list entry 438.90). Read the value on the screen after each press; do not count presses.
   - Press `back` to the Scanning screen. `flipper_screenshot(wait_s=20)`, twice if needed.
   - A row appears when the code is decoded: note the protocol, the padlock (closed = rolling
     code) and the key's last 4 hex digits. Do not press `ok` on a detail screen.
   - No row after 40 seconds: the remote uses a protocol the stock app does not decode, or
     another modulation. Say so; do not guess a protocol.
   - Leave with `back`, and `left` if a dialog asks to exit.
6. `flipper_close_app`.
7. Report.

**The bottom line of the Read screen, as it is when you enter Read, tells whether decoding works.** A count such as "00/50"
means decoded signals are listed. "Free heap LOW" means the Flipper is short of memory and drops
them: that is the usual state over the Bluetooth link. Then do not wait on the Read screen; say in
the report that decoding was not available.

## What to report

- The frequency in MHz, as measured and the standard frequency it matches.
- The protocol and bit length if decoded, and "fixed code" or "rolling code". If decoding was
  not available, say so: the frequency is still a full answer to "what frequency".
- If rolling: a copy would not work, the code changes on every press.

## Limits to state when they matter

- The analyzer reports only a strong carrier: the remote should be held against the Flipper.
  It also picks up ambient bursts, so a single count-1 row is not the remote.
- It checks a fixed list of frequencies and their surroundings, not the whole band.

## Example reports

Over the Bluetooth link (the usual case):

```
433.92 MHz (analyzer read 433.89, heard 6 times). I could not name the protocol: the Flipper is short of memory over Bluetooth, so its Read list stays empty. Nothing saved or sent.
```

When the Read screen's bottom line shows a count:

```
433.92 MHz (analyzer read 433.89). KeeLoq 64 bit, rolling code: it changes each press, so a copy would not open anything. Decoded on Read at 433.92 AM650.
```
