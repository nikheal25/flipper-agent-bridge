"""The CI workflows: `all-green` passes only when every job succeeded, and a job that GitHub never
started is run again by `ci-retry.yml`."""

import json
import re
import shutil
import subprocess
import textwrap
from pathlib import Path

import pytest

WORKFLOWS = Path(__file__).resolve().parent.parent / ".github" / "workflows"
NEEDED = ["python", "lint", "c-tests", "fap", "docs-site"]


def job(workflow: str, name: str) -> str:
    """The text of one job of a workflow file."""
    return re.search(rf"^  {name}:\n(?:(?:    .*)?\n)+", (WORKFLOWS / workflow).read_text(), re.M).group(0)


def script(job_text: str) -> str:
    """The shell text of the first `run: |` step of a job."""
    block = re.search(r"^        run: \|\n((?:(?:          .*)?\n)+)", job_text, re.M).group(1)
    return textwrap.dedent(block)


def test_all_green_waits_for_every_job_and_always_runs():
    text = job("ci.yml", "all-green")
    assert re.search(r"^    needs: \[(.+)\]$", text, re.M).group(1).split(", ") == NEEDED
    assert re.search(r"^    if: always\(\)$", text, re.M)
    assert "RESULTS: ${{ toJSON(needs) }}" in text
    assert '!= "success"' in script(text), "all-green must pass on success only, not list the bad results"


@pytest.mark.skipif(not (shutil.which("bash") and shutil.which("jq")), reason="needs bash and jq")
@pytest.mark.parametrize(
    "result", ["success", "failure", "cancelled", "skipped", "abandoned", "a-new-result"]
)
def test_all_green_passes_on_success_only(result):
    """GitHub gave "abandoned" for a macOS job that it never started, and the old check let it pass."""
    results = {name: {"result": "success", "outputs": {}} for name in NEEDED}
    results["python"]["result"] = result
    path = "/usr/bin:/bin:" + str(Path(shutil.which("jq")).parent)
    done = subprocess.run(
        ["bash", "-e", "-c", script(job("ci.yml", "all-green"))],
        env={"RESULTS": json.dumps(results, indent=2), "PATH": path},
        capture_output=True,
        text=True,
    )
    if result == "success":
        assert done.returncode == 0, done.stdout + done.stderr
    else:
        assert done.returncode == 1 and f"python: {result}" in done.stdout, done.stdout + done.stderr


def test_a_job_that_github_never_started_is_run_again():
    ci = (WORKFLOWS / "ci.yml").read_text()
    retry = (WORKFLOWS / "ci-retry.yml").read_text()
    assert re.search(r"^name: CI$", ci, re.M)
    assert re.search(r"^on:\n  workflow_run:\n    workflows: \[CI\]\n    types: \[completed\]\n", retry, re.M)
    look = script(job("ci-retry.yml", "retry"))
    # Only a job that GitHub cancelled before it started, and only when no newer run replaced this one.
    assert 'select(.conclusion == "cancelled")' in look and "was not acquired by Runner" in look
    assert "check-runs/$job/annotations" in look and ".run_number > $number" in look
    assert "rerun" not in look.replace("rerun=", ""), "the step that looks must not start a re-run"
    steps = job("ci-retry.yml", "retry").split("      - name: ")
    assert len(steps) == 3 and "if: steps.look.outputs.rerun == 'true'" in steps[2]
    assert "rerun-failed-jobs" in steps[2]


def test_the_retry_stops_after_a_fixed_number_of_attempts():
    retry = (WORKFLOWS / "ci-retry.yml").read_text()
    assert 2 <= int(re.search(r"^  MAX_ATTEMPTS: (\d+)$", retry, re.M).group(1)) <= 5
    look = script(job("ci-retry.yml", "retry"))
    limit = look.index('if [ "$RUN_ATTEMPT" -ge "$MAX_ATTEMPTS" ]; then')
    assert limit < look.index("gh api"), "the attempt limit comes before anything else"
    assert "RUN_ATTEMPT: ${{ github.event.workflow_run.run_attempt }}" in retry


def test_the_retry_has_two_permissions_and_runs_no_pull_request_code():
    """It runs with the repository's token, also for a pull request from a fork."""
    retry = (WORKFLOWS / "ci-retry.yml").read_text()
    permissions = re.findall(r"^permissions:\n((?:  .+\n)+)", retry, re.M)
    assert permissions == ["  actions: write\n  checks: read\n"]
    assert retry.count("permissions:") == 1
    assert "uses:" not in retry, "no checkout and no other action in this workflow"
