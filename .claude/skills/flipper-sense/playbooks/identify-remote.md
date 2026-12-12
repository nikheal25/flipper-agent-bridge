# identify-remote: what does this infrared remote button send?

The owner points an infrared remote (TV, air conditioner, fan, LED strip) at the Flipper and
presses one button. You read the protocol, address and command off the screen and leave without
saving. Also answers "does this remote still work?". Read `senses/infrared.md` first.

## Steps

1. `flipper_status`. Stop if the link is not up.
2. Ask before opening anything:
   `flipper_ask(title="Identify remote", body="Point the remote at the Flipper's dark window, a hand away. After Start, press ONE button once.", options=["Start", "Cancel"], timeout_s=90)`.
   Stop on `Cancel`, on a dismissal (index -1) or on a timeout, with a one-line report.
3. `flipper_open_app("Infrared", minutes=4)`.
4. Move to `Learn New Remote`, press `ok`. The screen says "Point the remote at IR port and
   push the button".
5. `flipper_screenshot(wait_s=15)`. When a signal arrives the screen changes to the result: a
   protocol name with `A:` (address) and `C:` (command), or "Unknown" with a sample count for a
   raw signal. If the prompt is still there, wait once more with `flipper_screenshot(wait_s=20)`.
6. Read the result. **Do not press `ok` here: it is Send and transmits the signal.**
7. Leave without saving: press `back`, and when the dialog asks to exit press `left` (Exit).
8. `flipper_close_app`.
9. Report.

## What to report

- Decoded: the protocol, address and command, as shown.
- Raw: "an infrared signal the Flipper does not decode, N samples". That is common for air
  conditioners, which send the whole state in one long frame.
- Nothing received in 35 seconds: say so, and that it is weak evidence only. The remote may be a
  radio remote (try the find-frequency playbook), the aim or distance may be off, or the
  battery may be flat.

A phone camera shows a working infrared LED as a faint purple light: a quick check the owner can
do themselves.

## Example report

```
NEC, address 0x04, command 0x08. The remote works: one clean frame received. Read with Infrared > Learn New Remote, nothing saved or sent.
```
