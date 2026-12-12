## What changed and why

<!-- One or two sentences. Link the issue if there is one. -->

## Checklist

- [ ] Python tests pass: `uv run pytest -q`
- [ ] C tests pass: `fap/tests/run.sh`
- [ ] The Flipper app builds: `cd fap && ufbt` (and `fap/dist/agent_bridge.fap` is rebuilt and committed if `fap/*.c`, `fap/*.h` or the icons changed)
- [ ] Tested on a real Flipper if the change touches `bridge/device.py`, `bridge/rpc.py` or the C app (see the Hardware checks in CONTRIBUTING.md)
- [ ] No personal data: no names, device names, Bluetooth addresses, emails or home-directory paths in code, docs, screenshots or fixtures (`grep -rn -E '/Users/|/home/|([0-9A-F]{2}:){5}[0-9A-F]{2}' --exclude-dir=.venv --exclude-dir=.git .` is clean)
- [ ] `CHANGELOG.md` has an entry under `## [Unreleased]`
- [ ] Docs updated in the same PR if a limit, op, hook event, tool or return shape changed: `README.md`, `docs/protocol.md`, `docs/hooks.md` and the matching page under `website/docs/`

## How to see it work

<!-- The command to run and what appears on the Flipper, or the test that covers it. -->
