---
title: Disconnect the Flipper
description: How to turn off the Bluetooth connection between the Flipper and your computer, on the Flipper or with a command, and how to turn it on again.
---

# Disconnect the Flipper

The Flipper accepts only one Bluetooth connection. To use the Flipper for something else, such as its phone app, turn off the connection to the computer. The connection **stays off until you turn it on, even after a restart**.

## Turn it off on the Flipper

You need the Agent Bridge app on the Flipper, with the computer connected.

1. On the home screen of Agent Bridge, press **Left** to open Settings.
2. Select **General** and press **OK**.
3. Select **Disconnect**, the last row, and press **OK**.
4. The Flipper asks **Disconnect?** Press **OK** to turn off the connection and close the app, or **Back** to cancel.

<ScreenRow>
  <Screen src="/img/settings-disconnect.png" alt="Settings, General on the Flipper with the Disconnect row selected" caption="Settings, General, Disconnect." />
  <Screen src="/img/disconnect-confirm.png" alt="The confirm screen on the Flipper: Disconnect? Link stays off. Reconnect: flipper-bridge connect, with Cancel and OK" caption="The Flipper asks first." />
</ScreenRow>

If the computer is not connected, the Settings screen shows **Not connected** and nothing changes.

## Turn it off from the computer

This command turns off the connection. It also closes the app on the Flipper.

```sh
flipper-bridge disconnect
```

## Turn it on again

Run this command on the computer. You cannot turn the connection on from the Flipper.

```sh
flipper-bridge connect
```

Setup also turns the connection on.

## While the connection is off

The Flipper shows nothing from your agents. Answer every permission prompt on the computer.

If the connection does not come back, see [Troubleshooting](../troubleshooting.md).

## Next steps

Read one of these pages next.

<Cards>
  <Card title="How it works" href="/docs/usage/how-it-works" icon="plug">When the connection is on, and when the daemon closes it.</Card>
  <Card title="Troubleshooting" href="/docs/usage/troubleshooting" icon="plug">Fix a missing row, prompt or connection.</Card>
  <Card title="Settings" href="/docs/usage/settings" img="settings.png">All settings of the bridge.</Card>
</Cards>
