"""Each version has one home: the package's in pyproject.toml, the Flipper app's in fap/application.fam."""

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FAP = ROOT / "fap"
REPO_URL = "https://github.com/nikheal25/flipper-agent-bridge"


def package_version() -> str:
    return tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]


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


def test_the_lock_file_has_the_package_version():
    """After a version change, run `uv lock`."""
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    (locked,) = [p["version"] for p in lock["package"] if p["name"] == "flipper-agent-bridge"]
    assert locked == package_version()


def test_the_changelog_names_the_package_version():
    """CI publishes the release of a new version from its CHANGELOG.md section, so the section must exist."""
    text, version = (ROOT / "CHANGELOG.md").read_text(), package_version()
    sections = re.findall(r"^## \[(\d+\.\d+\.\d+)\](.*)$", text, re.M)
    assert sections[0][0] == version, f"the first section of CHANGELOG.md is not [{version}]"
    assert re.fullmatch(r" - \d{4}-\d{2}-\d{2}", sections[0][1]), "write the section as ## [version] - date"
    links = dict(re.findall(r"^\[([^\]]+)\]: (\S+)$", text, re.M))
    assert links["Unreleased"] == f"{REPO_URL}/compare/v{version}...HEAD"
    assert links[version] == f"{REPO_URL}/releases/tag/v{version}"
    assert [v for v, _ in sections if v not in links] == [], "a section has no link at the bottom"


def test_a_new_version_on_main_is_released_without_a_tag_push():
    """The release job must run for a push to main and make the tag itself. A release that waits for a
    tag that somebody pushes by hand is a release that does not happen."""
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    job = re.search(r"^  release:\n(?:(?:    .*)?\n)+", ci, re.M).group(0)
    condition = re.search(r"^    if: (.+)$", job, re.M).group(1)
    assert "github.event_name == 'push'" in condition and "github.ref == 'refs/heads/main'" in condition
    assert "tag_name: v${{ steps.version.outputs.version }}" in job
    assert "target_commitish: ${{ github.sha }}" in job
    assert "pyproject.toml" in job and "CHANGELOG.md" in job and "gh release view" in job
    assert re.search(r"^    branches: \[main\]$", ci.split("jobs:")[0], re.M), (
        "CI must run for a push to main"
    )
