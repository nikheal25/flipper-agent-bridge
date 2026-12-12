# Acknowledgements

flipper-agent-bridge stands on other people's work. This file lists what was reused, how, and under which license. The project itself is MIT (see [LICENSE](LICENSE)).

## Vendored code

| Project | License | What we took |
|---|---|---|
| [flipperdevices/flipperzero-protobuf](https://github.com/flipperdevices/flipperzero-protobuf) | BSD-3-Clause | The `.proto` definitions of the Flipper Zero RPC protocol. The generated Python classes in `bridge/proto/` are derived from them (see the module docstring in `bridge/proto/__init__.py` for the regeneration command). The BSD-3-Clause notice of the upstream project applies to those generated files. |
| [excitoon/zero-updater](https://github.com/excitoon/zero-updater) | MIT | The vendored generated protobuf modules in `bridge/proto/` were taken from this project rather than regenerated from scratch, and the Bluetooth LE framing in `bridge/rpc.py` (varint length prefix, MTU-sized chunks, `has_next` reassembly) follows its approach. |

## Build dependencies

| Project | License | Role |
|---|---|---|
| [flipperdevices/flipperzero-firmware](https://github.com/flipperdevices/flipperzero-firmware) | GPL-3.0 | The Flipper app in `fap/` is built against the official SDK through [ufbt](https://github.com/flipperdevices/flipperzero-ufbt). The SDK is downloaded at build time, not vendored. |
| [facebook/docusaurus](https://github.com/facebook/docusaurus) | MIT | Builds the documentation site in `website/`. Installed at build time, not vendored. |

## Runtime dependencies

| Project | License | Role |
|---|---|---|
| [hbldh/bleak](https://github.com/hbldh/bleak) | MIT | Cross-platform Bluetooth LE client; the daemon talks to the Flipper through its CoreBluetooth backend. |
| [modelcontextprotocol/python-sdk](https://github.com/modelcontextprotocol/python-sdk) | MIT | The `mcp` package: streamable-HTTP server in the daemon and the stdio proxy in `bridge/mcp_server.py`. |
| [protocolbuffers/protobuf](https://github.com/protocolbuffers/protobuf) | BSD-3-Clause | Runtime for the generated RPC classes. |

## Design references

| Project | License | What we learned from it |
|---|---|---|
| [pogorelov-labs/flipper-ble-mcp](https://github.com/pogorelov-labs/flipper-ble-mcp) | MIT | The closest existing bridge and the architecture reference for this one: a single persistent Bluetooth link owned by one process, with MCP kept separate from the Bluetooth layer. No code was copied. |
| [roostercoopllc/flipper-mcp](https://github.com/roostercoopllc/flipper-mcp) | MIT | A related MCP server for the Flipper Zero, reached over WiFi, covering Sub-GHz, NFC, RFID, IR, BLE and GPIO. A different transport from this bridge's Bluetooth link to stock firmware. No code was copied. |

## Thanks

To the Flipper Zero community for documenting the RPC protocol and the app lifecycle well enough that a stock-firmware bridge was possible without a custom Bluetooth service.
