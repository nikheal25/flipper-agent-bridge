---
title: Files and Diff
sidebar_label: Files and Diff
description: Read the session folder and its git diff from the Flipper. Nothing is written.
---

# Files and Diff

Both tabs are read-only. Arriving on the tab asks the computer for the page. The daemon must be running, and the session must have a working directory.

`Loading...` shows while the computer answers. After 8 seconds the tab says `No answer from the computer (OK: retry)`. OK asks again.

If the agent never sent a folder, the tab says `Folder unknown: the agent has not sent one yet.`

Every hook sends `cwd`, and the Info tab shows it as Folder:

- Claude Code: the payload's directory, or the process directory.
- Cursor: the first `workspace_roots` entry, else `CURSOR_PROJECT_DIR`, else the payload `cwd`, else the hook's directory.

A daemon restart keeps it: the row is restored from `sessions.json`, and the next hook sends `cwd` again.

## Files

The listing is the session's working directory, up to 16 entries: folders first (they end with `/`), then files, then hidden entries (`.git`, `.venv`, and the rest). A folder with more entries shows the first 16, then the row `... more not shown`. A name is cut to 24 characters, a folder name to 23 plus the `/`.

Below the root, the path is on the first line with a folder icon. An empty page reads `(empty folder)`.

| Button | Effect |
|---|---|
| Up / Down | Move. They stop at the first and the last entry. In a file, scroll. |
| OK | Enter a folder, or open a file. A file shows at most 600 characters of its start, or `(empty file)`. |
| Back | Up one folder, or from a file back to its folder. At the root, Back leaves the session. |
| Left / Right | Change tabs, including from inside a folder. |

Paths stay inside the session folder. The daemon resolves them with `realpath`. A path that leaves the folder, a missing folder, or an unreadable file is an empty page.

The device asks with `op=ls` or `op=cat`; the daemon answers with `op=list` or `op=file`. For a file, the daemon reads the first 4096 bytes, drops blank lines and runs of spaces, and turns other characters into printable ASCII. It sends at most 600 characters.

Line breaks travel as the two characters `\n`, each counting as two of the 600.

## Diff

The tab lists version-control changes under two bold headings, `Staged` and `Changes`, in the same spirit as a source-control view. Each file is a status letter and a name:

| Letter | Meaning |
|---|---|
| `M` | modified |
| `A` | added |
| `D` | deleted |
| `R` | renamed |
| `?` | untracked |
| `U` | unmerged: a merge conflict, listed once under `Changes` |

Any other letter is git's own status code, as `git status --porcelain` prints it. Names are relative to the session folder, and only changes inside that folder are listed. A long name shows its last 22 characters.

The list holds at most 16 lines, headings included.

Up and Down skip the headings. OK on a file shows that file's diff: `git diff --cached` under Staged, `git diff` under Changes. An untracked file shows `(new file)` and its first lines.

Back returns to the list. Back on the list leaves the session.

The diff is drawn line by line, cut to the screen width. Added lines are inverted. Removed lines stay plain, with their `-`.

Context lines are plain. A hunk mark looks like `@@ 12` (the line in the new file) with a rule above it. The daemon drops the file header (`diff`, `index`, `---`, `+++`) and the indentation after the `+`, `-`, or space marker so the code fits.

The diff text has the same 600-character limit as a file.

| Situation | Text |
|---|---|
| The folder is not a repository | `(not a repository)` |
| git is not installed, or took longer than 8 seconds | `(no version control tool)` |
| Nothing changed | `(clean: nothing changed)` |
| That side of the file has no diff | `(no diff)` |
| An untracked file that cannot be read | `(new file, unreadable)` |
| An untracked link to a file outside the folder | `(new file, outside the folder)` |
| git gave output the daemon could not read | `(changes unavailable)` |

The daemon runs git in the session folder with an 8 second timeout, so git must be installed on the computer. The bridge never stages, commits, or edits.

Wire format: [Wire messages](../reference/wire-messages.md#files-and-diff).
