"""Host-side settings, read from config.json in the bridge's config folder.

One table holds every tunable with its default and range; nothing else in the host carries a copy.
The file is the one the command line already keeps the Flipper's address in, so a user adds keys next to it:

    {"address": "...", "idle_disconnect_s": 1800, "session_ttl_s": 43200}

A missing key takes its default. A value that is not a whole number, or outside its range, is
logged and ignored (the default is used), so a typo never stops the daemon.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from bridge import rpc

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Setting:
    default: int
    lo: int
    hi: int
    help: str


SETTINGS: dict[str, Setting] = {
    "idle_disconnect_s": Setting(
        15 * 60,
        0,
        24 * 3600,
        "seconds without agent traffic before the daemon drops the Bluetooth link; "
        "0 = always connected (the daemon connects at start and reconnects when the link drops)",
    ),
    "session_ttl_s": Setting(
        6 * 3600, 5 * 60, 7 * 24 * 3600, "seconds a session row stays on the Flipper without an update"
    ),
    "permission_wait_s": Setting(
        600,  # as long as the range allows: the buttons stay while the terminal prompt waits
        0,
        600,
        "seconds a permission question shows on the Flipper as Allow / Deny, while the computer shows "
        "its own prompt at the same time (either place answers); "
        "0 = never on the Flipper (the row shows the question as Needs you, the computer asks)",
    ),
    "night_mode": Setting(
        0,
        0,
        1,
        "1 = no sound on the Flipper between night_start_h and night_end_h (computer clock); "
        "the light and the buzz still work",
    ),
    "night_start_h": Setting(22, 0, 23, "hour (0-23, computer time) night mode starts; 22 = 10 pm"),
    "night_end_h": Setting(
        6, 0, 23, "hour (0-23, computer time) night mode ends; 6 = 6 am. Equal to night_start_h = never night"
    ),
}


def is_night(settings: dict[str, int], hour: int) -> bool:
    """True when night mode is on and `hour` (0-23) is inside the window, which may cross midnight."""
    if not settings["night_mode"]:
        return False
    start, end = settings["night_start_h"], settings["night_end_h"]
    if start == end:
        return False
    return start <= hour < end if start < end else hour >= start or hour < end


def clamp(key: str, value: object) -> int:
    """The value if it is a whole number inside the key's range, else the default (with a warning)."""
    s = SETTINGS[key]
    if isinstance(value, bool) or not isinstance(value, int) or not s.lo <= value <= s.hi:
        log.warning(
            "config %s=%r ignored (whole number %d..%d expected); using %d", key, value, s.lo, s.hi, s.default
        )
        return s.default
    return value


def load(cfg: dict | None = None) -> dict[str, int]:
    """Every setting with its effective value: the config file's (cfg, or config.json) or the default."""
    if cfg is None:
        cfg = rpc.load_config()
    return {key: clamp(key, cfg[key]) if key in cfg else s.default for key, s in SETTINGS.items()}


def defaults() -> dict[str, int]:
    return {key: s.default for key, s in SETTINGS.items()}
