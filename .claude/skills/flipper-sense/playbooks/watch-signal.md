# watch-signal: tell me what transmits in the next minutes

Listens for five minutes and lists every signal: a doorbell press, a remote, a socket switch.
On 433.92 MHz with decoding when the Flipper has the memory for it; otherwise as bursts per
frequency. Use it to learn which of the owner's devices the Flipper can hear and
what they send. Read `senses/subghz.md` first.

The frequency is 433.92 MHz with AM650, the app's defaults, unless the prompt names another.

## Steps

1. `flipper_status`. Stop if the link is not up.
2. `flipper_open_app("Sub-GHz", minutes=8)`.
3. Move to `Read`, press `ok`. The screen says "Scanning...". Read the bottom line.
   - A count such as "00/50": go to step 4 (decode watch).
   - "Free heap LOW": press `back`, and `left` if a dialog asks to exit, so that you are on
     the main menu. Go to step 5 (carrier watch).
4. **Decode watch.** For another frequency first press `left` for Config, set the `Frequency`
   row with `left` or `right` while reading the value on the screen, then `back`.
   - `flipper_screenshot(wait_s=30)`, ten times. After each one read the list.
   - Keep a running note of each row you have seen: protocol, padlock (closed = rolling code),
     last 4 hex digits of the key, and in which 30-second window it first appeared. The same key
     again is the same device pressed again: count it.
   - "Memory is FULL" on the bottom line means 50 signals are held and no more are added: stop.
   - Do not press `ok` on a detail screen: there it sends.
   - Leave Read: `back`, then `left` (Exit) when the dialog asks. Go to step 6.
5. **Carrier watch.** Move to `Frequency Analyzer`, press `ok`.
   - `flipper_screenshot(wait_s=30)`, ten times. After each one, note the right-hand column
     (the last three frequencies heard) so you know in which window a burst came.
   - Press `right` for the history list and read every row: frequency and count. Three rows
     are drawn: press `down` until the rows stop changing. Press `back`.
   - This watch is not tied to 433.92: it reports any strong carrier on the analyzer's list.
6. `flipper_close_app`.
7. Report.

**The bottom line of the Read screen, as it is when you enter Read, tells whether decoding works.** A count such as "00/50"
means decoded signals are listed. "Free heap LOW" means the Flipper is short of memory and drops
them: that is the usual state over the Bluetooth link. Then do not wait on the Read screen; say in
the report that decoding was not available.

## What to report

- Each distinct signal: protocol, fixed or rolling, key ending, how many times, and roughly when
  ("in the second minute").
- Carrier watch instead: each frequency, how many bursts, roughly when, and that the signals
  could not be decoded for lack of memory.
- Nothing: "Nothing heard in 5 minutes", and which watch ran.

## Limits to state when they matter

- Carrier watch: any strong carrier near the analyzer's list frequencies. It counts bursts; it
  does not say what the device is.
- Decode watch: one frequency and one modulation at a time. A device on 315 or 868 MHz, or one
  that uses FM, is not heard; a signal the stock app has no decoder for does not appear at all.

## Example reports

Carrier watch (the usual case over the Bluetooth link):

```
2 frequencies active in 5 min: 433.92 MHz 3 bursts (minutes 1, 2, 4), 868.35 MHz once (minute 3). I could not name the devices: the Flipper is short of memory over Bluetooth, so nothing is decoded. Nothing saved or sent.
```

Decode watch:

```
2 devices on 433.92 MHz in 5 min. Princeton 24 bit, fixed, key ..3A1C: 3 presses (minutes 1, 2, 4). Nice FLO 12 bit, fixed, key ..0B7: once in minute 3. Nothing saved or sent.
```
