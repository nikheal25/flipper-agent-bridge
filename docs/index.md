# Documentation

| Document | What it is for |
|---|---|
| [../README.md](../README.md) | What the project is, the install, usage with pictures, the features, the supported agents, update and uninstall, every command and MCP tool in short, configuration, architecture, troubleshooting, roadmap. |
| [running.md](running.md) | How to run it, step by step, with every command and what you should see: clone, `uv tool install .` and `flipper-bridge setup` (install and update), what happens after a restart of the computer, turning the link off and on (`flipper-bridge disconnect`, `connect`, Settings > General > Disconnect), stopping or removing the daemon, `flipper-bridge uninstall`, the device screens and Settings (profiles, Silence, per-event alert levels, night mode, `flipper-bridge settings`), the host settings in `config.json`, every MCP tool with its arguments, and troubleshooting. Start here. |
| [launch.md](launch.md) | Launch templates and their schedule: start a new agent session in a folder with a fixed prompt, from the computer (`flipper-bridge launch`), the Flipper, MCP or a cron schedule; `launch.json`, the modes, the guard rails, the security note. |
| [hardware.md](hardware.md) | The Flipper's own hardware: an infrared lamp that shows agent state, a remote as a clicker (`flipper-bridge ir`, `ir.json`), an NFC tag that starts a template and a badge that approves risky commands (`flipper-bridge nfc`, `tags.json`); the rule that nothing is sent unless mapped, the NFC security note. |
| [faq.md](faq.md) | Short answers: one Bluetooth central, USB, several agents, privacy, range, other firmware, Linux and Windows, why Python, the Stats tab numbers, the device Settings and per-event alerts, quiet nights, why the link disconnects and how to change the delays, how to turn the link off and on, the device log, updating and removing it. |
| [hooks.md](hooks.md) | Claude Code hooks: install, what each event shows on the Flipper, permission decisions, the activity feed, the answer on Done, the status line for plan usage and cost, the Stats and Subs tab keys, testing by hand. |
| [pi.md](pi.md) | pi coding agent extension (installed by `flipper-bridge setup`, or `flipper-bridge pi install`): what each event shows, messages from the Flipper that wake or steer a session, the Stats pi fills, the MCP registration. |
| [cursor.md](cursor.md) | Cursor hooks adapter (installed by `flipper-bridge setup`, or by hand, see the page): what each event shows, the Feed, Subs and Done answer, which Stats rows Cursor can fill, why a Cursor conversation has one row. |
| [protocol.md](protocol.md) | The `key=value` message format (including the `op=pause` message from the app), the stock RPC transport, the daemon socket API (including `pause` and `resume`), the MCP endpoint. For people writing a client or adapter. |
| [../CONTRIBUTING.md](../CONTRIBUTING.md) | Repo layout, tests, the rules (the C app must never crash, no personal data, keep the docs true). |
| [../CHANGELOG.md](../CHANGELOG.md) | What changed in each release. |
| [../SECURITY.md](../SECURITY.md) | How to report a security problem and what the bridge exposes (loopback MCP, user-only socket). |
| [../CODE_OF_CONDUCT.md](../CODE_OF_CONDUCT.md) | How we treat each other. |
| [../ACKNOWLEDGEMENTS.md](../ACKNOWLEDGEMENTS.md) | Projects this builds on. |
| [../website/static/llms.txt](../website/static/llms.txt) | Index of the website pages for agents (published as `/llms.txt`). |
| [images/](images/) | Five device screenshots used in the README and running.md: `home-list.png`, `tab-now.png`, `question.png`, `settings-disconnect.png` and `disconnect-confirm.png`. |
| [../.claude/skills/flipper-sense/SKILL.md](../.claude/skills/flipper-sense/SKILL.md) | A Claude Code skill that ships with the repo: how an agent uses the Flipper's radios and readers through the MCP tools, with playbooks and launch templates. |