---
title: Browse files and git changes
sidebar_label: Browse files and git changes
description: Browse the folder of an agent session and read its git changes on the Flipper. Both are read-only.
---

# Browse files and git changes

You can read the project files of an agent session on the Flipper, and see which files changed. The **Files** tab of a session shows the folder that the agent works in. The **Diff** tab shows the git changes in that folder, for example before you tell the agent to commit them. Both tabs are **read-only**.

## Before you begin

Install the bridge (Flipper Agent Bridge) with the [Quickstart](getting-started.md). Turn on the Flipper and its Bluetooth, and keep the Flipper near your computer. When it is connected, the top line of the Agent Bridge app shows **Agents** and a number. Then start a session of Claude Code, Cursor or pi (a coding agent for the terminal).

## Open the Files or Diff tab

Start on the home screen of the Agent Bridge app, which lists your sessions. If the app is closed, select **Apps, Tools, Agent Bridge** on the Flipper. If your session is not in the list, see [Troubleshooting](troubleshooting.md#session-rows).

1. Select the session with **Up** and **Down**, and press **OK**. The session opens on its first tab, Feed.
2. Press **Right** four times to go to **Files**. The tab lists the folder. Press **Right** again to go to **Diff**.

## Project files

The Files tab shows up to 16 entries of a folder. Folders come first, then files, then hidden entries (names that start with a dot). In a subfolder, the first line shows the path of the subfolder.

<Screen src="/img/tab-files.png" alt="Files tab: the folders bridge, docs, fap, tests and website" caption="Files: the folder of the session." />

When you open a file, the tab shows its first 600 characters, without empty lines and indentation. The Flipper cannot show more entries or more text.

| Button | Action |
|---|---|
| **Up, Down** | Select an entry, or scroll the file. |
| **OK** | Open the selected folder or file. |
| **Back** | Go from a file to its folder, or up one folder. From the top folder, return to the home screen. |
| **Left, Right** | Go to the previous or next tab. |

:::warning
The tab does not hide private files, such as .env. A person who holds your Flipper can open them while it is connected. To prevent this, [turn off the connection](settings.md#turn-off-the-connection).
:::

## Git changes

The Diff tab lists the files in the session's folder with uncommitted changes, from the agent or from you. It shows up to 16 lines, including headings.

<ScreenRow>
  <Screen src="/img/tab-diff.png" alt="Diff tab: the heading Changes and four modified files" caption="The files with changes." />
  <Screen src="/img/diff-file.png" alt="The diff of one file: two added lines inverted, and removed lines that start with a minus" caption="The diff of one file." />
</ScreenRow>

Files under the heading **Staged** go into the next commit. Files under **Changes** are not staged yet. A file with both kinds of changes is in both lists. The letter before the name is the git status.

| Letter | Meaning |
|---|---|
| **M** | Modified |
| **A** | Added |
| **D** | Deleted |
| **R** | Renamed |
| **U** | Merge conflict |
| **?** | Not tracked by git |

Open a file to read the first 600 characters of its diff. **Added lines are inverted** (light on dark), and **removed lines start with a minus**. A line such as **@@ 12** starts a new part of the diff. The number is the line number in the new file.

| Button | Action |
|---|---|
| **Up, Down** | Select a file, or scroll the diff. |
| **OK** | Show the diff of the selected file. |
| **Back** | Return from the diff to the list. From the list, return to the home screen. |
| **Left, Right** | Go to the previous or next tab. |

## Refresh a list

A list does not change while it is open. To refresh the Files tab, go to Diff and back. To refresh the Diff tab, go to Files and back.

## Messages on the Files and Diff tabs

This table explains each message.

| The tab says | Why |
|---|---|
| **Loading...** | The computer prepares the list or the file. Wait a moment. |
| **Folder unknown** | The agent has not sent its folder yet. Give the agent a prompt, or wait for its next tool call. |
| **(not a repository)** | The folder is not in a git repository. |
| **(clean: nothing changed)** | git finds no changes. |
| **(no version control tool)** | git is not installed, or it did not answer in time. |
| **(changes unavailable)** | The computer could not read the changes. [Refresh the list](#refresh-a-list) to try again. |
| **(no diff)** | git has no text to show for this file. |
| **(new file)** | git does not track this file yet. Its first lines follow. |
| **(new file, unreadable)** | The computer cannot open the new file. |
| **(new file, outside the folder)** | The new file is a link to a file outside the folder, so the bridge does not show it. |
| **(empty folder)** | The folder is empty, or the computer cannot read it. |
| **... more not shown** | The list has more lines than the tab can show. See the rest on the computer. |
| **No answer from the computer** | The computer did not answer within 8 seconds. Press **OK** to try again, or see [Troubleshooting](troubleshooting.md#bluetooth-connection). |

## Next steps

Read one of these pages next.

<Cards>
  <Card title="Send a saved message" href="/docs/usage/saved-messages" img="tab-queue.png">Give the agent its next instruction from the Flipper.</Card>
  <Card title="Answer permission prompts" href="/docs/usage/questions" img="permission.png">Allow or deny a Claude Code tool from the Flipper.</Card>
</Cards>
