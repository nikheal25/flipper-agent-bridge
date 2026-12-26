---
title: Set the question reminder
description: How the Flipper reminds you of a question that waits for an answer, and the four settings of the reminder.
---

# Set the question reminder

While a question waits for your answer, the LED blinks. The Flipper also buzzes again at set times, without sound. By default, the LED blinks for 5 minutes and the Flipper buzzes again after 2, 4 and 6 minutes, as long as the question still waits. By default, a question from an agent closes after 2 minutes, and a permission prompt closes after 10 minutes.

The reminder stops when you answer, when the connection drops, or when the app closes.

## Change the reminder

You change the reminder on the Question reminder page of the Flipper app.

1. On the home screen of Agent Bridge, press **Left** to open Settings.
2. Select **Question reminder** and press **OK**.
3. Select a row with **Up** or **Down**, and change its value with **Left** or **Right**.
4. Press **Back** until the home screen shows. The app then saves your changes.

<Screen src="/img/settings-reminder.png" alt="Question reminder on the Flipper: Buzz again every 2 min, Buzz at most 3, Keep blinking 5 min, Blink colour yellow" caption="Settings, Question reminder." />

## Settings of the reminder

The page has four rows.

| Row | Values | Default | What it does |
|---|---|---|---|
| **Buzz again** | off, every 1 min, every 2 min, every 5 min | every 2 min | How often the Flipper buzzes again. |
| **Buzz at most** | 1, 2, 3, 5 | 3 | The highest number of extra buzzes for one question. |
| **Keep blinking** | off, 1 min, 2 min, 5 min, until answered | 5 min | How long the LED blinks. |
| **Blink colour** | none, magenta, green, red, yellow, blue, cyan, white | yellow | The color of the blink. **none** also means yellow. To stop the blink, set Keep blinking to off. |

On the first page of Settings, the Question reminder row shows a summary: **2m x3** (every 2 minutes, 3 times), **blink only** or **off**.

## If the reminder does not blink or buzz

The reminder uses other settings too.

| The reminder does not | Check |
|---|---|
| **Blink** | **LED** is on in [General settings](general.md), and **Keep blinking** is not off. |
| **Buzz** | **Vibration** is on in General settings, [Silence](silence.md) is off, the **Question** [alert level](alerts.md) includes buzz, and **Buzz again** is not off. |

## Next steps

Read one of these pages next.

<Cards>
  <Card title="Answer permission prompts" href="/docs/usage/questions" img="permission.png">Answer a question on the Flipper, and how long it waits.</Card>
  <Card title="Set the alert for each event" href="/docs/usage/settings/alerts" img="settings-alerts.png">Choose the light, buzz and sound of one event.</Card>
  <Card title="Settings" href="/docs/usage/settings" img="settings.png">All settings of the bridge.</Card>
</Cards>
