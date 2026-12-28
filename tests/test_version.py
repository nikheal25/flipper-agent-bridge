"""Each version has one home: the package's in pyproject.toml, the Flipper app's in fap/application.fam."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FAP = ROOT / "fap"


def app_version() -> str:
    return re.search(r'fap_version="([^"]+)"', (FAP / "application.fam").read_text()).group(1)


def test_the_flipper_app_version_fits_the_apps_catalog():
    """The catalog takes "major.minor" only, and builds fap/ without the rest of the repository."""
    assert re.fullmatch(r"\d+\.\d+", app_version())
    assert "pyproject" not in (FAP / "application.fam").read_text()
    assert not re.search(r'"\d+\.\d+', (FAP / "bridge_settings.h").read_text())


def test_the_catalog_changelog_starts_with_the_app_version():
    assert (FAP / "catalog" / "changelog.md").read_text().startswith(f"v{app_version()}:\n")


def test_the_shipped_flipper_app_shows_its_version():
    """Settings > About shows "v" + the version. After a version change, rebuild with `make fap`."""
    fap = (FAP / "dist" / "agent_bridge.fap").read_bytes()
    assert f"v{app_version()}\0".encode() in fap, (
        f"fap/dist/agent_bridge.fap is not built from {app_version()}: run `make fap`"
    )


def test_the_website_takes_the_version_from_pyproject():
    web = ROOT / "website"
    assert '"version"' not in (web / "package.json").read_text()
    config = (web / "docusaurus.config.js").read_text()
    assert "pyproject.toml" in config and not re.search(r"Version \d", config)
    for page in [
        ROOT / "README.md",
        ROOT / "SECURITY.md",
        ROOT / "CONTRIBUTING.md",
        *(web / "docs").rglob("*.md*"),
        *(web / "src").rglob("*.*"),
    ]:
        assert not re.search(
            r"(?i)version:?\s+v?\d+\.\d+\.\d+|\bv\d+\.\d+\.\d+|\b1\.0\.x\b", page.read_text()
        ), page
