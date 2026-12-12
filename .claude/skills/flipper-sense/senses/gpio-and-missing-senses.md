# GPIO and the senses the Flipper does not have

Marks: "(seen)" = observed on a real Flipper Zero (official firmware 1.5.1). "(source)" = read in
the 1.5.1 firmware source or official docs. "(unverified)" = a community claim, not checked.

## What the Flipper cannot sense

| Asked for | Answer | Why | What would add it |
|---|---|---|---|
| WiFi networks | No | There is no WiFi radio. (source) | An ESP32 board with third-party firmware and its app. (unverified) |
| Nearby Bluetooth devices | No | The radio is Bluetooth LE in the peripheral role only: it advertises and accepts connections. It does not scan. (source) | An ESP32 board with third-party firmware. (unverified) |
| Human presence / proximity | No | There is no proximity or presence sensor. (source) | A PIR or radar module with a community app. (unverified) |
| Motion / tilt | No | There is no accelerometer and no gyroscope. (source) | Nothing verified. |
| Light | No | There is no light sensor. (source) | Nothing verified. |
| Room temperature | No | The only on-board temperature is the battery gauge (Settings > Power > Battery Info). It measures the battery, not the room. (source) | The Unitemp app and a wired sensor. See below. |
| Sound | No | There is no microphone. (source) | Nothing verified. |

The nearest real signals: an NFC tap proves that someone held a tag to the Flipper (`nfc.md`),
and a captured IR signal proves that someone pressed a remote (`infrared.md`).

## Stock GPIO app

`flipper_open_app("GPIO")`. Menu, in order: `USB-UART Bridge`, `GPIO Manual Control`,
`5V on GPIO < OFF >`. (seen) Match on labels, not cursor positions.

| Item | What it does |
|---|---|
| `USB-UART Bridge` | Passes bytes between the USB port and the UART pins. The screen shows counters only, not the data. Back asks "Exit USB-UART?": left `Exit`, right `Stay`. (source) |
| `GPIO Manual Control` | "GPIO Output Mode Test". Opening this screen already makes every header pin an output. Left / right pick a pin. Holding ok DRIVES the pin high. Output only. (source) |
| `5V on GPIO` | Left / right switch 5 V on header pin 1 between `OFF` and `ON`. (source) |

- No item reads a pin level or a sensor. The app is not a sense. (seen for the menu, source for the rest)
- Do not change `5V on GPIO` and do not open `GPIO Manual Control` unless the owner asked.
  A wrong output can damage a wired module: pins are 3.3 V logic. (source)
- To leave: back from the menu, then `flipper_close_app()`.

## External modules

| Module | Status |
|---|---|
| Unitemp app and a sensor | Real. A catalog app, not in stock firmware and not installed on the tested device. It reads DHT11/12/21/22, AM2320, DS18B20, MAX6675/MAX31855 and many I2C sensors (BME280, SHT3x, SCD40 and others) and shows temperature, humidity, pressure and CO2 on the screen. (source: the app's README) |
| Reading Unitemp as an agent | Open it by its `.fap` path and read the values from a screenshot. The owner must add the sensor in the app first. Its screens and install path are not checked. (unverified) |
| WiFi Developer Board, stock firmware | A debugger for the Flipper's own processor. It gives no WiFi scan and no internet. (source) |
| ESP32 with third-party firmware | Said to add WiFi and Bluetooth scanning with a companion app. Not official. (unverified) |
| PIR, mmWave or radar module | No stock app. Community apps are reported. (unverified) |

## What to tell the owner

- Say it plainly: "The Flipper has no sensor for that. I cannot measure it."
- WiFi or Bluetooth devices: the computer this agent runs on already has both radios. Scan there.
- Room temperature or humidity: the Unitemp app with one wired sensor it supports.
- Presence, motion, light, sound: no verified way on the Flipper. Do not promise one.
