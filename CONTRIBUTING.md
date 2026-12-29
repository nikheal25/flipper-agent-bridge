# Contributing

Users clone the repository, run `uv tool install .` and use `flipper-bridge`. Contributors work in the clone: the launcher `./flipper-bridge` runs the same commands, and `uv run pytest` runs the tests.

## Layout

| Path | What it holds |
|---|---|
| `bridge/` | Python package (the computer side). |
| `bridge/rpc.py` | Bluetooth LE + protobuf RPC client (stock Flipper RPC, Bleak). |
| `bridge/device.py` | `BridgeDevice`: link, pause, app lifecycle, sessions, questions, replay. |
| `bridge/daemon.py` | Unix-socket JSON-lines server + MCP streamable HTTP endpoint. |
| `bridge/client.py` | Socket client; starts the daemon on demand unless launchd manages it. |
| `bridge/mcp_server.py` | MCP tools; in-process in the daemon, or stdio proxy. |
| `bridge/config.py` | Host settings: `config.json` keys, defaults and ranges. |
| `bridge/cron.py` | Pure: five-field cron schedules (parse, match a minute, next run). |
| `bridge/launch.py` | Launch templates: `launch.json`, the Launcher (runs, guard rails, schedule tick). |
| `bridge/launch_cli.py` | `flipper-bridge launch ...` |
| `bridge/inputs.py` | What the hardware inputs share: table files, key actions, waiting for the next input. |
| `bridge/ir.py` | Infrared: `ir.json`, the `.ir` file format, session events, rate limit, remote keys. |
| `bridge/ir_cli.py` | `flipper-bridge ir ...` |
| `bridge/tags.py` | NFC: `tags.json`, badge rules, taps, badge to approve. |
| `bridge/tags_cli.py` | `flipper-bridge nfc ...` |
| `bridge/cli.py` | The `flipper-bridge` command line, the Claude Code hook entry, launchd, hooks install, `uninstall`, `status`, `log`, `disconnect`, `connect`. |
| `bridge/hooks_cursor.py` | Cursor hooks adapter and its installer. |
| `bridge/hooks_pi.py` | pi coding agent: installer for the extension and the MCP registration. |
| `bridge/pi/flipper-bridge.ts` | The pi extension (TypeScript, loaded by pi; talks to the daemon socket). |
| `bridge/proto/` | Generated from flipperzero-protobuf. Do not edit by hand. |
| `fap/` | Flipper app (ufbt project). |
| `fap/bridge_msg.c`, `.h` | Firmware-free core: message parser, session table, list order, tab keys, question, wrap. |
| `fap/bridge_log.c`, `.h` | Firmware-free: log line format, ring buffer, rotation rule, message summary. |
| `fap/bridge_settings.c`, `.h` | Firmware-free: settings file parse/format, the events table (per-event levels, colours, patterns, sounds), the Settings rows and the Disconnect texts. |
| `fap/bridge_canned.c`, `.h` | Firmware-free: the Queue tab's `messages.txt` (parse, format, defaults; 8 messages of 60 characters). |
| `fap/bridge_hw.c`, `.h` | Firmware-free: NFC tag and infrared key debounce, the guard against the app's own infrared signal. |
| `fap/agent_bridge.c` | Screens (home, detail tabs, question, Settings, Disconnect confirm, Disconnected), input, `fire_notification`, device log and settings file I/O, RPC callback (furi code). |
| `fap/application.fam` | App manifest (id `agent_bridge`, category Tools). |
| `fap/images/` | Agent marks (`agent_<name>.png` 24x24, `agent_<name>_s.png` 10x10: the ones on the home rows and in the detail header), 10x10 badges, 8x8 link icons. |
| `fap/catalog/` | The app's page in the Flipper Apps Catalog: description, changelog and screenshots. The catalog accepts 512x256 screenshots in two colours only: orange (254, 138, 44) and black. `flipper-bridge screen -o` saves a different orange (255, 130, 0), so change it before you add a screenshot. `tests/test_catalog_screenshots.py` checks every file. |
| `fap/tools/make_icons.py` | ASCII art to PNGs. Edit the art here, not the PNGs. |
| `fap/tools/preview_icons.py` | Prints every PNG in `images/` as ASCII, to check them without a device. |
| `fap/tests/` | Host tests: `run.sh` builds five binaries: `test_bridge_msg.c`, `test_bridge_log.c`, `test_bridge_settings.c`, `test_bridge_canned.c` and `test_bridge_hw.c`. |
| `fap/dist/agent_bridge.fap` | Prebuilt app, committed. Rebuild and commit it when the C code changes. The wheel packs it as `bridge/assets/agent_bridge.fap` at build time (see `pyproject.toml`); that folder is not in the repo. |
| `tests/` | Python tests (pytest, pytest-asyncio) with fake Bluetooth, including `test_link.py` (disconnect, connect, short `status` and `log`) and `test_uninstall.py` (`flipper-bridge uninstall`). |
| `docs/` | Plain Markdown docs: `index.md` (list of every document), `running.md` (how to run the project, step by step), `faq.md` (short answers), `protocol.md` (message format, RPC transport, daemon socket API), `hardware.md` (infrared light and clicker, NFC tap and badge), `hooks.md` (Claude Code hook mapping and install), `cursor.md` (Cursor hooks adapter), `pi.md` (pi coding agent extension), `launch.md` (launch templates and the scheduler). |
| `docs/images/` | Device screenshots used by the docs. |
| `website/` | Docusaurus documentation site (usage, architecture, reference). |
| `.claude/skills/` | `flipper-sense`: the agent skill the Launch sensing templates use. |
| `Makefile` | `sync`, `test`, `lint`, `fmt`, `fap`, `icons`, `wheel`, `setup`, `install-fap`. |
| `.github/workflows/ci.yml` | Python tests (Ubuntu and macOS), the wheel build and its check, lint, the C host tests (gcc and clang), the app build and the docs site build on every push, summarised in one check, `all-green`, which passes only when every job succeeded; merges a Dependabot update that passes; a new version on `main` also gets a GitHub release with the built app. |
| `.github/workflows/ci-retry.yml` | Runs a CI run's failed jobs again when GitHub had no free machine for a job (mostly macOS) and cancelled it before it started. It stops after 3 re-runs. A run where every job started is not run again, so a real failure stays red. |
| `.github/workflows/docs.yml` | Publishes the documentation site to GitHub Pages from `main`. |
| `.github/dependabot.yml` | One grouped update per week (Python) or month (docs site, actions). |
| `flipper-bridge` | The launcher for a clone: `uv run python -m bridge.cli`. |
| `pyproject.toml`, `uv.lock` | Python 3.12 (exactly), bleak, protobuf, mcp; dev group: pytest, pytest-asyncio. |
| `CHANGELOG.md` | Release notes; add a line for every user-visible change. |
| `SECURITY.md` | How to report a vulnerability. |

## Setup

```sh
# Create .venv and install the dependencies
make sync

# Check that the command line starts
./flipper-bridge --help

# Install or update the whole bridge from this clone (same as ./flipper-bridge setup)
make setup
```

`make setup` installs the hooks, status line, Cursor hooks, daemon service, the app on the Flipper and the MCP registration. Run it again after pulling changes so the daemon restarts on the new code. Hook commands written from a clone are prefixed with `PYTHONPATH=<clone>`, so run setup again after you move the folder.

For the Flipper app: `uv tool install ufbt`, then `make fap` (runs `ufbt` in `fap/`). `make install-fap` uploads the built app over Bluetooth. See [docs/running.md](docs/running.md) for the full path including hardware.

## Build the package

`uv tool install .` builds a wheel from the clone. The wheel must carry the Flipper app and the pi extension, and the installed command must start after the clone is deleted.

```sh
# Build the wheel (the .fap is copied in from fap/dist/agent_bridge.fap)
make wheel

# What CI checks: the wheel holds the app and the extension, and the command runs from it
unzip -l dist/*.whl | grep -E 'bridge/assets/agent_bridge.fap|bridge/pi/flipper-bridge.ts'
cd "$(mktemp -d)" && uv tool run --from /path/to/flipper-agent-bridge/dist/*.whl flipper-bridge --help
```

The `python` job in `.github/workflows/ci.yml` does the same on every push: `uv build --wheel`, a check that `bridge/assets/agent_bridge.fap` and `bridge/pi/flipper-bridge.ts` are inside, then `flipper-bridge --help` run from the wheel outside the clone.

## Tests

`make test` runs both suites; `make lint` runs the linter; `make fmt` formats. CI (`.github/workflows/ci.yml`) runs the same on every push, so run them before opening a PR.

| Where | What | Run |
|---|---|---|
| `tests/` | Python (pytest, pytest-asyncio); the whole suite runs in a few seconds. `conftest.py` has `FakeBleakClient` (drives `rpc.Flipper` byte for byte) and `FakeFlipper` (drives `BridgeDevice` at the message level). `test_rpc.py`, `test_device.py`, `test_daemon.py`, `test_mcp.py`, `test_cli.py` (hook mapping, the status line command, frame decoding), `test_link.py` (disconnect, connect, `op=pause`, short `status` and `log`), `test_uninstall.py` (`uninstall`; it touches no real home folder, daemon or Flipper), `test_client.py` (daemon socket failures), `test_hooks_cursor.py`, `test_hooks_pi.py` (it drives the pi extension through `pi_driver.mjs` and needs `node`), `test_launch.py` and `test_cron.py` (launch templates and schedules), `test_device_log.py`, `test_host_keys.py` (the Stats and Subs tab keys, subagent tracking), `test_config.py` (host settings), `test_ir.py` and `test_tags.py` (infrared and NFC: the table files, events, rate limit, learn, badge to approve; `hardware_fakes.py` holds their shared fakes), `test_diff_tab.py` (the Diff tab; its tests create a temporary repository, so they run only with `FZ_VCS_TESTS=1`, which CI sets). | `uv run pytest -q` |
| `fap/tests/` | C, built on the host with ASan + UBSan; needs only a C11 compiler. `test_bridge_msg.c`: parsing, truncation, options, eviction, list order, replies to questions, wrapping, `quiet`, the tab keys, and a fuzz pass. `test_bridge_log.c`: line format, ring buffer, rotation, message summary. `test_bridge_settings.c`: the settings file, the choice and event-level settings and every event of the notification policy under every level and combination of masters. `test_bridge_canned.c`: the Queue tab's messages file (parse limits and comments, format, defaults). `test_bridge_hw.c`: the tag and remote-key debounce and the guard against reading back the app's own infrared signal. | `fap/tests/run.sh` |

Code that touches Bluetooth needs a fake, not a Flipper: CI has no radio. Anything new in `bridge_msg.c`, `bridge_log.c`, `bridge_settings.c`, `bridge_canned.c` or `bridge_hw.c` needs a case in its test file; keep `agent_bridge.c` to drawing and furi plumbing so the testable part stays firmware-free.

Hardware checks before a PR that changes `device.py`, `rpc.py` or the C app, with the link off. Direct commands refuse while the daemon runs and holds the link, and the login service restarts a stopped daemon, so turn the link off instead; the direct commands then work without `--force`:

```sh
# Close the app and the link, and keep the link off
./flipper-bridge disconnect

# Ask a question, press keys, take a screenshot
./flipper-bridge send "Test" "body" --state ask --opts "A|B|C|D" --press down,down,ok --shot /tmp/ask.png --timeout 10

# Link on again, two sessions, then check the daemon
./flipper-bridge connect
./flipper-bridge notify "Replay" "two sessions" --agent cursor --project other
./flipper-bridge daemon status
```

Then let the daemon idle out (or `./flipper-bridge daemon stop` and `./flipper-bridge notify ...` again) and confirm both rows come back on the Flipper. Also check Settings > General > Disconnect on the device: OK must close the app, `./flipper-bridge status` must show `link: off`, and `./flipper-bridge connect` must bring the link back.

## Rules

### The C app must never crash

A crash means a frozen Flipper and a hard reboot (Back + Left for 5 seconds).

- Bounds on every copy. Every string field has a `*_LEN` define and a `+1` buffer; use `copy_field` or `snprintf`, never raw `strcpy` from input. Check `n_opts < MAX_OPTS`, `slot >= 0`, `index < n_opts` before indexing.
- Treat every byte from the host as hostile: missing `=`, no trailing newline, empty values, 4000-byte lines, unknown keys, `op=remove` for a session that does not exist, a reply when no question is open.
- Clear the RPC callback on `SessionClose`. The firmware waits until the callback is cleared before freeing the session. `rpc_callback` must set `app->rpc = NULL` and call `rpc_system_app_set_callback(rpc, NULL, NULL)` on `RpcAppEventTypeSessionClose`, and the exit path must clear it again and wait for `cb_busy` to drop before `rpc_system_app_send_exited`. Skipping this freezes the device.
- Hold `app->mutex` for every read or write of `App` state outside the main thread (RPC thread, GUI draw callback). Never call into RPC or the notification service while holding it.
- Confirm every `DataExchange` with `rpc_system_app_confirm(rpc, true)` even when the message is garbage, or the host times out.
- Drawing code must cope with an empty session list, a removed session while the detail screen is open, and a question that was dropped while the question screen is open (`draw_callback` already resets the screen in those cases; keep it that way).
- Body scrolling: only the draw callback can measure text, so it records `body_lines` / `body_visible` and clamps `scroll`; the tick and input handlers read those values and never assume them current. Keep `BODY_MAX_LINES` so one draw does bounded work whatever the body.
- On `SessionClose` keep the session rows; only the open question is dropped. The daemon replays rows after reconnect, and a cleared list would flicker. The Disconnected screen must exit on its own (30 s) and on Back.
- Daemon: exactly one instance. The `flock` on `daemon.lock` is what prevents two copies (launchd plus an on-demand one) from fighting over the socket and port; do not remove it, and keep the port-busy exit code 3 so launchd restarts the service.
- Build with `make fap`, test on the device, and commit the rebuilt `fap/dist/agent_bridge.fap` before opening a PR. Check `./flipper-bridge log` for `app closed` lines you did not expect.

### The Python side must never block an agent

- A hook exits 0 whatever happens. A dead Flipper is a log line, not an error for the user.
- Every socket request has a timeout; every device operation has a timeout.
- The daemon serves on after any client or device error.

### No personal data in the repo

No names, device names, Bluetooth addresses, emails, or home-directory paths in code, docs, commits, screenshots or test fixtures. Use `/path/to/flipper-agent-bridge`, `Flipper Xxxxxx`, `<address>`. `~/.config/flipper-agent-bridge/config.json` holds your Flipper's address; never commit it. Grep before you push:

```sh
grep -rn -E '/Users/|/home/|([0-9A-F]{2}:){5}[0-9A-F]{2}' --exclude-dir=.venv --exclude-dir=.git .
```

### Keep the docs true

If you change a limit, an op, a hook event or a return shape, change `docs/protocol.md`, `docs/hooks.md`, the matching page under `website/docs/` and the README table in the same PR, and add a line to `CHANGELOG.md`. The docs describe the code, not the plan. New screenshots go in `docs/images/` (and the same file in `website/static/img/`) and must not show real project or path names you would not publish.

### Security

Report vulnerabilities as described in `SECURITY.md`, not in a public issue.

## Style

- Python: short functions, type hints, no new dependencies without a reason in the PR.
- C: Flipper firmware style (`ufbt format` if you have it), 4-space indent, braces on the same line.
- Commit messages: one line saying what changed and why.

## Dependency updates

Dependabot does them. It opens one pull request per group (`.github/dependabot.yml`): Python packages each week, the docs site and the workflow actions each month, and a security fix as soon as GitHub knows about one. CI runs on the pull request, and its last job merges it when every check passes. A pull request that stays open is one whose checks failed: fix it or close it.

To update by hand:

```sh
# The Python packages
uv lock --upgrade

# The docs site, in website/
pnpm update
```

`pnpm audit` and `uvx pip-audit` list known vulnerabilities. Patches for packages that Docusaurus pulls in are the `overrides` in `website/pnpm-workspace.yaml`.

## Releasing

A new version on `main` is released by itself. When a commit reaches `main` and the version in `pyproject.toml` has no GitHub release, CI makes the tag `v<version>` on that commit, builds the app again and publishes the release with `agent_bridge.fap` and the notes from `CHANGELOG.md`. You do not push a tag.

1. `make test` and `make lint` pass. `make wheel` builds, and `pnpm run build` in `website/` builds the site with no warning.
2. Rebuild the app with `make fap`, upload it with `./flipper-bridge setup`, and run the hardware checks above on a real Flipper.
3. Set `version` in `pyproject.toml`. Then run `uv lock`. The Flipper app has its own version, `fap_version` in `fap/application.fam` (Settings > About). When the app changes, raise it, add it to `fap/catalog/changelog.md` and run `make fap`; a test fails when the app was not rebuilt.
4. In `CHANGELOG.md`, rename `## [Unreleased]` to the version with the date, add a fresh `## [Unreleased]` above it, and update the two links at the bottom.
5. Commit and open a pull request. After the merge, wait for the `all-green` check and the `GitHub release` job on `main`. A red macOS job with the message "The job was not acquired by Runner" is GitHub having no free machine: `ci-retry.yml` runs it again, so wait.

The tests fail on the pull request when `uv.lock`, the first section of `CHANGELOG.md` or its two links do not name the version in `pyproject.toml`. The `GitHub release` job fails when `CHANGELOG.md` has no section for the version. When the release exists, the job does nothing. A `v*` tag that you push is still released, and it must equal the version.

Versions follow [Semantic Versioning](https://semver.org/). What counts as the public interface: the `flipper-bridge` commands and flags, the keys in `config.json`, `settings.txt`, `launch.json`, `ir.json` and `tags.json`, the MCP tool names, arguments and return shapes, the daemon socket ops, and the device message keys in `docs/protocol.md`.
