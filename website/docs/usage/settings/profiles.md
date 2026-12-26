---
title: Choose an alert profile
description: The four alert profiles of the Flipper app, Loud, Normal, Quiet and Silent, what each profile sets, and how to select one.
---

# Choose an alert profile

A profile sets the light, buzz and sound of every alert in one step. Use a profile to make the Flipper louder or quieter without changing each alert. The default profile is **Normal**.

## Select a profile

You select a profile on the Flipper. The terminal command cannot set it.

1. On the home screen of Agent Bridge, press **Left** to open Settings.
2. Select the **Profile** row. It is the first row.
3. Press **Left** or **Right** until the row shows the profile that you want.
4. Press **Back**. The app then saves the setting.

<Screen src="/img/settings.png" alt="Settings on the Flipper: Profile Normal, Silence off, General all on, Alerts Normal" caption="Settings, first page. The Profile row is selected." />

## What each profile does

An event is something that happens in a session, such as a question or a finished turn.

| Profile | What it does |
|---|---|
| **Loud** | All [events](alerts.md#events) light, buzz and sound, except tool calls, which only light and buzz. |
| **Normal** | The default. Question, Done, Failed, Needs you and Subagent start use light, buzz and sound. Link lost only lights. |
| **Quiet** | No sound. Questions, Done, Failed and Needs you light and buzz. Subagent start and Link lost only light. |
| **Silent** | No sound, no buzz, and the screen stays dark. Questions, Done, Failed, Needs you and Link lost only light. |

## What a profile changes

A profile sets the level of every alert. It also sets Sound, Vibration, LED and Wake screen in [General settings](general.md). It does not change any other setting.

If you change one of these settings later, the Profile row shows **Custom**. After you select a profile, you can still return to Custom until you close the app.

## Next steps

Read one of these pages next.

<Cards>
  <Card title="Set the alert for each event" href="/docs/usage/settings/alerts" img="settings-alerts.png">Choose the light, buzz and sound of one event.</Card>
  <Card title="Mute sound and vibration" href="/docs/usage/settings/silence" icon="mute">Silence the Flipper for a meeting or at night.</Card>
  <Card title="Settings" href="/docs/usage/settings" img="settings.png">All settings of the bridge.</Card>
</Cards>
