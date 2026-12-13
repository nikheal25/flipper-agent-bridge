---
title: Contributing
sidebar_label: Contributing
description: Report a bug, ask for a feature, report a security problem, or send a pull request.
---

# Contributing

Bug reports, feature ideas and pull requests are welcome. **You need none of this to use the bridge.** Follow the [code of conduct](https://github.com/nikheal25/flipper-agent-bridge/blob/main/CODE_OF_CONDUCT.md).

## Report a bug

1. Search the [open issues](https://github.com/nikheal25/flipper-agent-bridge/issues). Your bug may be known.
2. Check [Help](usage/troubleshooting.md) for a fix.
3. [Open a bug report](https://github.com/nikheal25/flipper-agent-bridge/issues/new?template=bug_report.yml). The form asks what happened, your macOS and Flipper firmware versions, and the output of two commands.

The status:

```sh
flipper-bridge status --json
```

And the end of the log:

```sh
flipper-bridge log -n 50
```

:::tip
A good report says what you did, what you expected, and what happened instead. The smaller the steps to reproduce it, the faster it gets fixed.
:::

## Ask for a feature

[Open a feature request](https://github.com/nikheal25/flipper-agent-bridge/issues/new?template=feature_request.yml). Say what you are trying to do, and what you would like to happen. A real use case helps more than a solution.

## Report a security problem

**Do not open a public issue.** [Report it privately](https://github.com/nikheal25/flipper-agent-bridge/security/advisories/new) through GitHub. The [security policy](https://github.com/nikheal25/flipper-agent-bridge/blob/main/SECURITY.md) says what to include and what happens next.

## Send a pull request

For a large change, open an issue first, so the idea can be agreed on before you write the code.

### 1. Set up

Fork the repository on GitHub, then clone your fork:

```sh
git clone https://github.com/YOUR-NAME/flipper-agent-bridge.git
```

Go into its folder:

```sh
cd flipper-agent-bridge
```

Create the environment:

```sh
make sync
```

Check that the command starts:

```sh
./flipper-bridge --help
```

Install the bridge from your clone, so your own agents run **your code** instead of the released version:

```sh
make setup
```

### 2. Make the change

Work on a branch:

```sh
git checkout -b fix-short-name
```

Only if you change the **Flipper app**, install ufbt once:

```sh
uv tool install ufbt
```

Then build:

```sh
make fap
```

### 3. Test it

Run the **tests** and the **linter** before you push. Every pull request runs the same checks automatically.

```sh
make test
```

Run the linter:

```sh
make lint
```

To format the code:

```sh
make fmt
```

A change to the Bluetooth code or the Flipper app also needs a check on a real Flipper. The steps are in [CONTRIBUTING.md](https://github.com/nikheal25/flipper-agent-bridge/blob/main/CONTRIBUTING.md).

### 4. Open the pull request

Push your branch and open a pull request on GitHub. The template asks:

| Checklist item | Why |
|---|---|
| **Python and C tests pass** | CI fails without them. |
| **The Flipper app builds** | If you changed the app, commit the rebuilt app file too. |
| **Tested on a real Flipper** | For changes to the Bluetooth code or the app. |
| **No personal data** | No names, device names, Bluetooth addresses, emails or home paths in code, docs or screenshots. |
| **A changelog entry** | Under Unreleased in CHANGELOG.md. |
| **Docs updated** | When a command, setting, limit, tool or hook event changes: README.md and the matching page in website/docs. |

## Improve the docs

The docs are in website/docs in the repository. Every page has an **Edit this page** link at the bottom. To preview the site on your computer:

```sh
cd website
```

Install the site's dependencies:

```sh
pnpm install
```

Start the preview:

```sh
pnpm start
```

It opens this address and reloads when you save a page:

```text
http://localhost:3000/flipper-agent-bridge/
```

## Licence

The project is under the [MIT licence](https://github.com/nikheal25/flipper-agent-bridge/blob/main/LICENSE). By sending a pull request, you agree that your change is under the same licence.
