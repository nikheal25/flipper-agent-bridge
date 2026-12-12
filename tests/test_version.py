"""The version has one home: `version` in pyproject.toml. Everything else takes it from there."""

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]


def test_the_flipper_app_source_holds_no_version_of_its_own():
    for name in ("application.fam", "bridge_settings.h"):
        assert not re.search(r'"\d+\.\d+', (ROOT / "fap" / name).read_text()), name
    assert "fap_version=_version" in (ROOT / "fap" / "application.fam").read_text()


def test_the_shipped_flipper_app_shows_the_package_version():
    """Settings > About shows "v" + the version. After a version bump, rebuild with `make fap`."""
    fap = (ROOT / "fap" / "dist" / "agent_bridge.fap").read_bytes()
    assert f"v{VERSION}\0".encode() in fap, (
        f"fap/dist/agent_bridge.fap is not built from {VERSION}: run `make fap`"
    )
