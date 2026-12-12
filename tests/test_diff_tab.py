"""The Diff tab: the daemon lists a session folder's version-control changes and one file's diff.

These tests create a throwaway repository under the pytest temp folder and run the version-control
tool there. They are skipped unless FZ_VCS_TESTS=1 is set (CI sets it), so a plain `pytest` run never
touches the tool on a developer's machine.
"""

from __future__ import annotations

import os
import shutil
import subprocess

import pytest

from bridge import daemon

pytestmark = pytest.mark.skipif(
    os.environ.get("FZ_VCS_TESTS") != "1" or not shutil.which(daemon.VCS_TOOL),
    reason="set FZ_VCS_TESTS=1 (and have the tool installed) to run the Diff tab tests",
)


def _repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    env = {
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.invalid",
        "HOME": str(tmp_path),
        "PATH": os.environ["PATH"],
    }

    def run(*a):
        subprocess.run([daemon.VCS_TOOL, *a], cwd=repo, check=True, capture_output=True, env=env)

    run("init", "-q")
    (repo / "a.py").write_text("print(1)\n")
    (repo / "b.txt").write_text("one\ntwo\n")
    run("add", ".")
    run("commit", "-q", "-m", "first")
    (repo / "a.py").write_text("print(2)\n")  # modified, unstaged
    (repo / "b.txt").write_text("one\ntwo\nthree\n")
    run("add", "b.txt")  # staged
    (repo / "c.md").write_text("# new\n")  # untracked
    return repo


def test_changes_list_staged_modified_and_new_files(tmp_path):
    repo = _repo(tmp_path)
    items, text = daemon.vcs_changes(str(repo), "")
    assert items == ["#Staged", "M b.txt", "#Changes", "M a.py", "? c.md"] and text == ""
    items, text = daemon.vcs_changes(str(repo), "a.py")
    assert text == "@@ 1\n-print(1)\n+print(2)"
    _, text = daemon.vcs_changes(str(repo), "b.txt", staged_side=True)
    assert text == "@@ 1\n one\n two\n+three"
    _, text = daemon.vcs_changes(str(repo), "b.txt")
    assert text == "(no diff)"  # nothing unstaged in b.txt
    _, text = daemon.vcs_changes(str(repo), "c.md")
    assert text == "(new file)\n# new\n"
    _, text = daemon.vcs_changes(str(repo), "nope.txt")
    assert text == "(no diff)"
    plain = tmp_path / "plain"
    plain.mkdir()
    assert daemon.vcs_changes(str(plain), "") == (["(not a repository)"], "")


async def test_diff_op_goes_through_the_browser_pages(tmp_path):
    repo = _repo(tmp_path)
    (repo / "a.py").write_text("print(1)\n")  # clean again except b.txt and c.md
    d = daemon.Daemon()
    pages: list = []

    class Dev:
        sessions = {"s": {"cwd": str(repo)}}

        async def browse_page(self, sid, path, items, more):
            pages.append(("list", path, items, more))

        async def browse_file(self, sid, path, text):
            pages.append(("file", path, text))

    d.dev = Dev()  # type: ignore[assignment]
    await d.browse("s", "diff", "")
    assert pages[-1] == ("list", "", ["#Staged", "M b.txt", "#Changes", "? c.md"], False)
    await d.browse("s", "diff", "b.txt", "staged")
    assert pages[-1] == ("file", "b.txt", "@@ 1\n one\n two\n+three")
    await d.browse("s", "diff", "../x")  # outside the folder: an empty folder page
    assert pages[-1] == ("list", "", [], False)


def test_diff_for_device_keeps_markers_and_drops_headers():
    raw = (
        "diff --git a/x.py b/x.py\nindex 1..2 100644\n--- a/x.py\n+++ b/x.py\n"
        "@@ -10,4 +12,5 @@ def f():\n     a = 1\n-    b = 2\n+    b = 3\n+    c = 4\n\\ No newline at end of file\n"
    )
    assert daemon.diff_for_device(raw) == "@@ 12\n a = 1\n-b = 2\n+b = 3\n+c = 4"


def test_not_a_repository_says_so_on_a_file_page(tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    assert daemon.vcs_changes(str(plain), "a.py") == (["(not a repository)"], "(not a repository)")


def test_a_session_in_a_subfolder_sees_its_own_changes(tmp_path):
    """A session started in a folder inside the repository: the tool names paths from the
    repository's top, the device from the session's folder."""
    repo = _repo(tmp_path)
    sub = repo / "pkg"
    sub.mkdir()
    (sub / "new.txt").write_text("hello\n")
    (sub / "café notes.md").write_text("x\n")
    items, _ = daemon.vcs_changes(str(sub), "")
    assert items == ["#Changes", "? café notes.md", "? new.txt"]  # nothing from the top folder
    assert daemon.vcs_changes(str(sub), "new.txt")[1] == "(new file)\nhello\n"
    # a pathspec is a name, never magic that reaches the rest of the repository
    assert daemon.vcs_changes(str(sub), ":(top)a.py")[1] == "(no diff)"


def test_an_untracked_link_out_of_the_folder_is_not_read(tmp_path):
    repo = _repo(tmp_path)
    secret = tmp_path / "secret.txt"
    secret.write_text("TOKEN=1\n")
    (repo / "link.txt").symlink_to(secret)
    items, _ = daemon.vcs_changes(str(repo), "")
    assert "? link.txt" in items
    # "nk.txt" passes the browse check (it is inside the folder) and matches link.txt by its end
    _, text = daemon.vcs_changes(str(repo), "nk.txt")
    assert text == "(new file, outside the folder)" and "TOKEN" not in text


def test_a_rename_lists_the_new_name(tmp_path):
    repo = _repo(tmp_path)
    env = {**os.environ, "HOME": str(tmp_path)}
    subprocess.run([daemon.VCS_TOOL, "mv", "b.txt", "renamed.txt"], cwd=repo, check=True, env=env)
    items, _ = daemon.vcs_changes(str(repo), "")
    assert items[:2] == ["#Staged", "R renamed.txt"] and "b.txt" not in " ".join(items)


def test_a_merge_conflict_is_not_an_untracked_file(tmp_path):
    """git's "U" (unmerged) and the daemon's untracked mark were the same letter: a conflicted
    file opened as "(new file)". Untracked is now git's own "?"; a conflict is "U", listed once
    under Changes, and opens its diff."""
    repo = _repo(tmp_path)
    env = {
        **os.environ,
        "HOME": str(tmp_path),
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.invalid",
    }

    def git(*a):
        return subprocess.run([daemon.VCS_TOOL, *a], cwd=repo, capture_output=True, env=env)

    git("stash", "-u")
    base = git("rev-parse", "--abbrev-ref", "HEAD").stdout.decode().strip()  # main or master
    git("checkout", "-q", "-b", "other")
    (repo / "a.py").write_text("print(3)\n")
    git("commit", "-q", "-am", "other")
    git("checkout", "-q", base)
    (repo / "a.py").write_text("print(4)\n")
    git("commit", "-q", "-am", "mine")
    assert git("merge", "-q", "other").returncode != 0  # the conflict
    (repo / "new.txt").write_text("n\n")
    items, _ = daemon.vcs_changes(str(repo), "")
    assert items == ["#Changes", "U a.py", "? new.txt"]
    _, text = daemon.vcs_changes(str(repo), "a.py")
    assert not text.startswith("(new file)") and "print(4)" in text and "print(3)" in text
