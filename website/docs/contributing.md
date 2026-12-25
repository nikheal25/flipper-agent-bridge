---
title: Contributing
sidebar_label: Contributing
description: Report a bug, ask for a feature, report a security problem, or send a pull request.
---

# Contributing

You can report a problem, ask for a feature, or change the code or docs of Flipper Agent Bridge (**the bridge**). To install and use the bridge, see the [Quickstart](usage/getting-started.md). Follow the [code of conduct](https://github.com/nikheal25/flipper-agent-bridge/blob/main/CODE_OF_CONDUCT.md).

## Report a bug

Follow these steps.

1. Search the [open issues](https://github.com/nikheal25/flipper-agent-bridge/issues).
2. Check [Troubleshooting](usage/troubleshooting.md) for a fix.
3. [Open a bug report](https://github.com/nikheal25/flipper-agent-bridge/issues/new?template=bug_report.yml). The form asks what you did, what you expected, what happened, which macOS and Flipper firmware versions you use, and whether the Flipper phone app was connected. It also asks for the output of these three commands. In a clone, type `./flipper-bridge`, because `flipper-bridge` runs the installed bridge:

```sh
flipper-bridge --version
flipper-bridge status --json
flipper-bridge log -n 50
```

The output can contain the name and Bluetooth address of your Flipper, and names of your folders. **Remove personal data before you send the form.**

## Ask for a feature

[Open a feature request](https://github.com/nikheal25/flipper-agent-bridge/issues/new?template=feature_request.yml). Say what you want to do and what you want the bridge to do. Include an example.

## Report a security problem

Do not describe the problem in public.

:::warning
[Report it privately](https://github.com/nikheal25/flipper-agent-bridge/security/advisories/new) through GitHub.
:::

The [security policy](https://github.com/nikheal25/flipper-agent-bridge/blob/main/SECURITY.md) says what to include and what happens next.

## Send a pull request

For a large change, open an issue before you write the code.

### 1. Set up

The bridge is built and tested on macOS. The automatic tests also run on Linux, but the bridge with a Flipper is untested there. You need these tools:

| You need | For |
|---|---|
| **git, make and [uv](https://docs.astral.sh/uv/)** | All changes. uv installs Python and the Python packages. |
| **A C compiler** (clang or gcc) | The tests. On macOS, the Xcode command line tools contain git, make and clang. |
| **A Flipper Zero** with official firmware 1.5.x | `make setup`, and changes to the Bluetooth code or the Flipper app. The tests do not need a Flipper. |
| **Node 22 or later, and pnpm** | The preview of the docs. Some tests also use Node, because they run the pi extension (the file that connects the pi agent). Without Node, these tests are skipped. |

Fork the repository on GitHub. Then run these commands. The last one prints the list of bridge commands.

```sh
git clone https://github.com/YOUR-NAME/flipper-agent-bridge.git
cd flipper-agent-bridge
make sync
./flipper-bridge --help
```

To try your code with your own agents, install the bridge from your clone. Turn on the Flipper and its Bluetooth, and keep the Flipper near your computer. Close the Flipper phone app. You do not need to pair it first. If the Flipper shows a pairing code, press **OK**.

```sh
make setup
```

The command makes these changes:

| Part | Change |
|---|---|
| **Claude Code** | Adds hooks (commands that the agent runs when an event happens) and a status line (the text at the bottom of Claude Code) to `~/.claude/settings.json`. Registers the MCP server, which gives the agent tools to use the Flipper. |
| **Cursor and pi** | Adds hooks to Cursor and an extension to pi, if they are installed. |
| **The daemon** | Restarts the bridge's background program from your clone. |
| **The Flipper** | Copies the app from `fap/dist/agent_bridge.fap` in your clone to the SD card. |

Your own hooks stay. After this, your agents run **your code**, not the released version. Without a Flipper, the step **App on the Flipper** fails and `make` reports an error. The other changes still work.

To check the result, make the Flipper show "Hello" for 6 seconds:

```sh
./flipper-bridge test
```

If a step fails, see [Troubleshooting](usage/troubleshooting.md). If you move the clone to another folder, run `make setup` again.

To stop using your clone, remove its setup. To use the released version after that, follow the [Quickstart](usage/getting-started.md).

```sh
./flipper-bridge uninstall
```

### 2. Make the change

Work on a branch:

```sh
git checkout -b fix-short-name
```

If you change the **Python code**, run `make setup` again. The daemon then restarts with your change.

If you change the **Flipper app** (the C code in `fap/`), build it and load it on the Flipper. The build uses ufbt, the build tool for Flipper apps. Install ufbt one time:

```sh
uv tool install ufbt
```

Then run these commands after each change:

```sh
make fap
make install-fap
```

`make fap` writes the built app to `fap/dist/agent_bridge.fap`. `make install-fap` copies this file to the Flipper over Bluetooth and closes the old app. To open the new app, run `./flipper-bridge test`.

### 3. Test it

Run the **tests** and the **linter** before you push. Both commands must finish without an error. `make test` runs the Python and the C tests. GitHub runs the same checks on each pull request.

```sh
make test
make lint
```

To format the code:

```sh
make fmt
```

:::info
A change to the Bluetooth code or the Flipper app also needs a check on a real Flipper. The steps are in the Tests section of [CONTRIBUTING.md](https://github.com/nikheal25/flipper-agent-bridge/blob/main/CONTRIBUTING.md#tests).
:::

### 4. Open the pull request

Commit your change and push the branch to your fork:

```sh
git add .
git commit -m "Say what changed and why"
git push -u origin fix-short-name
```

Then open a pull request to `main` on GitHub. The template has this checklist:

| Checklist item | Why |
|---|---|
| **Python and C tests pass** | The automatic checks fail if a test fails. |
| **The Flipper app builds** | If you changed the app, also commit the file `fap/dist/agent_bridge.fap` that `make fap` built. |
| **Tested on a real Flipper** | For changes to the Bluetooth code or the app. |
| **No personal data** | Do not put names, device names, Bluetooth addresses, email addresses or home folder paths in code, docs or screenshots. |
| **A changelog entry** | Add a line under the heading Unreleased in `CHANGELOG.md`. |
| **Docs updated** | Update `README.md` and the related page in `website/docs` if you change something that they describe, for example a limit, a command or an MCP tool. |

## Improve the docs

The docs are in the folder `website/docs`. For a small correction, use the **Edit this page** link at the bottom of the page. For a larger change, preview the site on your computer. You need Node 22 or later and pnpm. Run these commands in your clone:

```sh
cd website
pnpm install
pnpm start
```

The preview opens at this address. It reloads when you save a page.

```text title="Address"
http://localhost:3000/flipper-agent-bridge/
```

## License

The project is under the [MIT license](https://github.com/nikheal25/flipper-agent-bridge/blob/main/LICENSE). When you send a pull request, you agree that your change is under the same license.
