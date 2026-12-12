"""Host settings from config.json (bridge.config): defaults, ranges, bad values."""

from __future__ import annotations

import json
import logging

from bridge import config, rpc


def test_defaults_are_the_table():
    assert config.load({}) == config.defaults()
    assert config.defaults() == {
        "idle_disconnect_s": 900,
        "session_ttl_s": 21600,
        "permission_wait_s": 600,  # the buttons stay on the Flipper while the terminal prompt waits
        "night_mode": 0,
        "night_start_h": 22,
        "night_end_h": 6,
    }
    for key, s in config.SETTINGS.items():
        assert s.lo <= s.default <= s.hi and s.help, key


def test_values_inside_the_range_are_taken():
    out = config.load(
        {"idle_disconnect_s": 1800, "session_ttl_s": 300, "permission_wait_s": 600, "address": "x"}
    )
    assert out == {
        **config.defaults(),
        "idle_disconnect_s": 1800,
        "session_ttl_s": 300,
        "permission_wait_s": 600,
    }


def test_bad_values_fall_back_to_the_default_with_a_warning(caplog):
    bad = {"idle_disconnect_s": -5, "session_ttl_s": "6h", "permission_wait_s": True}
    with caplog.at_level(logging.WARNING, logger="bridge.config"):
        out = config.load(bad)
    assert out == config.defaults()
    assert caplog.text.count("ignored") == 3
    assert config.clamp("permission_wait_s", 10**9) == 600
    assert config.clamp("permission_wait_s", 1.5) == 600
    assert config.clamp("permission_wait_s", None) == 600
    assert config.clamp("permission_wait_s", 45) == 45


def test_load_reads_config_json(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    monkeypatch.setattr(rpc, "CONFIG_PATH", path)
    assert config.load() == config.defaults()  # no file
    path.write_text(json.dumps({"address": "AA", "session_ttl_s": 900}))
    assert config.load()["session_ttl_s"] == 900
    path.write_text("{not json")
    assert config.load() == config.defaults()


def test_is_night_window_crossing_midnight_and_off_states():
    on = {"night_mode": 1, "night_start_h": 22, "night_end_h": 6}
    assert [config.is_night(on, h) for h in (21, 22, 23, 0, 5, 6, 12)] == [
        False, True, True, True, True, False, False,
    ]  # fmt: skip
    assert not config.is_night({**on, "night_mode": 0}, 23)
    assert not config.is_night({**on, "night_end_h": 22}, 23)  # start == end: never
    day = {"night_mode": 1, "night_start_h": 13, "night_end_h": 15}
    assert [config.is_night(day, h) for h in (12, 13, 14, 15)] == [False, True, True, False]


def test_night_defaults_are_off_with_a_10pm_to_6am_window():
    d = config.defaults()
    assert (d["night_mode"], d["night_start_h"], d["night_end_h"]) == (0, 22, 6)
