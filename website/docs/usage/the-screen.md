---
title: The screen
sidebar_label: The screen
description: Home list, session tabs, badges, and buttons.
---

# The screen

This is what you look at. The home list is every agent. Open a row and the tabs are the work, the numbers, the subagents, a message you can send back, the folder, the diff, and the session itself.

A question takes over the screen until you press a button.

The Flipper shows a home list of sessions and, inside a session, seven tabs.

![Home list: the Agents 6 header, the Bluetooth icon, and four rows with a badge, an agent mark, a project name, and a state or tool name](/img/home-list.png)

![Question screen with the title Commit the screen.., a body line, and the options Commit and push, Commit only and Not yet](/img/question.png)

## Badges

| Badge | State | Meaning |
|---|---|---|
| ring | `idle` | Session open, waiting. |
| spinner, four frames | `running` | The agent is working. |
| bell | `ask` | A question is waiting. |
| check | `done` | Finished. |
| cross | `failed` | Failed. |

The words on the row are Idle, Working, Needs you, Done, and Failed. A running session with a title shows that title instead of "Working", so the list reads like a live log (`Bash`, `Edit`, `New task`).

## Home list

The header is `Agents N` plus a Bluetooth icon, a bell while any question is waiting, and the word `silent` while Silence is on ([Settings](settings.md#silence)). Up to four rows are visible. A scrollbar appears when there are more.

The last two rows are **Launch**, with a play mark, and **Settings**, with a gear. OK opens them. Right on the home list is a shortcut to Launch, and Left to Settings.

With no sessions the screen says `No agents yet` and `Linked. Waiting for agents`, and shows the two rows. The Launch row is selected.

When the app was opened by hand and has no link, the header reads `Not linked`. The computer connects by itself; if it does not, check that Bluetooth is on and that the phone's Flipper app is closed. The app closes 8 seconds after the last key press, but stays open while Settings is on screen.

Each row has the state badge, the agent's 10 px mark, the project name in bold, and the state word or tool title on the right. The selected name rolls sideways when it does not fit: hold 2 seconds, one character every half second, hold at the end, repeat.

**List order** (Settings → General):

- **Newest first** (default). The session updated last is on top. The selection follows the session, not the slot.
- **Active first.** Needs you, then working, idle, failed, done. Newest first inside a state.

A row with a pending question reads "Needs you".

| Button | On the home list |
|---|---|
| Up / Down | Move. Wraps over the sessions and the two last rows. |
| OK | Open the selected session (its question, if one is waiting), Launch, or Settings. |
| Right | Launch. |
| Left | Settings. |
| Back | Close the app. |

Holding Back closes the app from any screen.

For about 2 seconds after Back returns to the list, a new message does not open its screen. A question still does, so a second Back can close the app.

## Session detail

OK on a row opens the session. When the session has a waiting question, OK opens the question instead. There is no header.

The tab bar is `Feed | Stats | Subs | Queue | Files | Diff | Info`. The open tab is filled. Tabs that have content get a short underline.

The state badge sits at the right.

The bar is a window: it always includes the open tab, with a 2 px mark at the edge where more tabs are hidden. Left and Right move the window. Holding them does not repeat.

A new message that opens the screen starts on Feed. A quiet update leaves the open tab alone.

| Button | On a session |
|---|---|
| Left / Right | Previous / next tab. Wraps. |
| Up / Down | Scroll. On Feed, the window follows the newest line while the agent works, until you scroll back; scrolling to the bottom pins it again. On Queue, select a message. On Files and Diff, move in the list or scroll a file. |
| OK | Open this session's question, if one is waiting. On Queue, confirm the selected message. On Info, toggle Keep screen on. On Files and Diff, open the selected entry. |
| Back | Home list. On Files and Diff, first up one level: see [Files and Diff](files-and-diff.md). |

When a new message opened the session, the screen returns to the home list about 6 seconds later. Any key on the session stops that. **Keep screen on** (Info tab) holds this session on screen with the backlight lit until Back.

### Feed

The title is bold and rolls when it is wider than the screen. A message without a title shows the state word. Then the body.

While an agent works:

- The title is the tool name as the agent sent it.
- The turn's output tokens sit on the right of that line in the small font, after a down-arrow (`↓5.7k`). A turn longer than the 1 MB transcript tail the hook reads shows no count until the next turn.
- The body is the last four tool calls, oldest first, each starting with `> `.

When the turn ends, the title is Done and the body is the agent's answer, up to 600 characters, shown from the top.

![Feed tab with the tool title Bash, the output tokens 23k and the last tool calls](/img/tab-now.png)

A longer body wraps to at most 48 lines. Up and Down scroll it. Only the question screen rolls its body by itself.

### Stats

One stat per line. A bar for every percentage. A value the computer never sent is left out.

An empty tab says "No stats yet".

Order, each only when known: Context, Plan 5h, `5h resets in`, Plan week, `Week resets in`, Cost, Model, Turns, Context tokens, Turn output.

Plan rows and Cost come from [the Claude Code status line](claude-code.md#status-line). Context tokens are the input tokens of the last assistant message (input plus cache read plus cache creation), for example `719k`.

### Subs

The tab label reads `Subs(N)` while N subagents are running, otherwise `Subs`. The first line is `N running`. Then come up to four running names, and `+N more` when more run than are named.

Then a Finished heading with the last three finished subagents' text, newest first. With nothing running the first line is `none`, or `none running` when there are finished ones.

### Queue

Canned messages from `messages.txt`, one per line, the selected line inverted. Up and Down select. They stop at the first and the last line.

OK asks "Queue for \<project\>?" with Cancel (Back) and Queue (OK). After Queue, a notice says `Queued` or `Not queued` for 4 seconds or until a key. Then the session shows Feed.

Full behaviour: [Questions and the queue](questions-and-queue.md).

### Files and Diff

Arriving on the tab asks the computer for the page. Up, Down, OK, and Back move inside the page. Both tabs are read-only. [Files and Diff](files-and-diff.md).

### Info

The first row is `Keep screen on` (off/on, OK toggles). Then Agent, Session (the row key, for example `claude:1a2b3c4d`), Model when known, and Folder: the working directory over up to four lines, or "Folder unknown".

## Launch

Launch lists the launch templates that live on the computer and starts one. Opening the screen asks the computer for the list.

| State | The screen shows |
|---|---|
| Waiting for the list | `Loading...` |
| No answer after 8 seconds | `No answer from the computer (OK: retry)` |
| No templates | `No templates. Add one on the computer: flipper-bridge launch add`. OK asks again. |
| No link | `Not linked.` and what to check. |
| Templates | Up to 8 rows, five visible, with the position (`2/5`) in the header and a scrollbar when there are more. |

Each row has the template name at the left and the next run at the right (`09:00`, `Mon 09:00`, `in 5m`, or `-`). A small play mark before the name means the template is running now. The selected name rolls when it does not fit.

| Button | On Launch |
|---|---|
| Up / Down | Move. Wraps. |
| OK | Opens `Start <name>?` with the template's description, or a fixed sentence when it has none. OK starts it. Back or Left cancels. Two presses are needed, so a press in a pocket cannot start an agent. After `No answer` or `No templates`, OK asks again. |
| Back | Home list, with the Launch row selected. |

After OK on `Start <name>?` the screen shows `Starting...`, then the computer's answer:

- `Started` or `Not started`, with the template name and the computer's note.
- `No answer` after 8 seconds: the computer may still start it.
- `Not started` and `No computer link.` when there is no link.

The answer closes after 4 seconds or on any key. Any key also closes `Starting...`. The list is then asked again, so the running marks are current.

While Launch is open, only a new question takes over the screen, as on Settings. The device log records `launch open`, `launch list sent=1`, `launchlist n=3 bytes=<n>`, `launch name=<name> sent=1` and `launched ok=1 name=<name> note=<note>`.

## Question screen

The first row is the agent's mark, the question as a bold title (`Question` when it has none), and a bell. Then up to two lines of body, when the options leave room (it rolls: one line per second, two seconds paused at each end; Left and Right scroll by hand and stop the roll). Options are full-width rows.

The selected row is filled. When there is room, the hints are `Back: skip` and Pick (OK). An empty option is not shown.

Up and Down move the cursor and wrap. OK answers. Back dismisses.

The agent receives index `-1` on Back. After an answer the screen shows the session on Feed, with the title `Answered` or `Dismissed`.

### Badge question

The computer can mark a question as one that needs your NFC badge (a risky command you listed there). The screen then has no option rows. Under the title and up to three lines of body, a framed line says what to do:

| Line | When | What happens |
|---|---|---|
| `Tap badge to approve` | The NFC setting is on. | Hold your badge to the back of the Flipper. The computer checks it. |
| `Turn NFC on in Settings` | The NFC setting is off. | The Flipper cannot read a badge. The computer's own prompt takes over when the wait ends. |
| `NFC not available` | The reader could not start. | The same: answer on the computer. |

OK does nothing on this screen: a button cannot approve. Up and Down do nothing. Left and Right scroll the body.

Back (hint `Back: skip`) dismisses, as on any question, and the agent receives index `-1`.

The NFC reader runs for as long as a badge question is open, on whatever screen you are.

- The right badge: the question closes, the session's row reads `Answered`, and the computer's note shows in a box for 4 seconds.
- Another tag: a box says `Wrong badge` and the question stays.
- No tap: the question waits like any other, then the computer asks.

A badge proves that an object is present. Anyone who can read the tag can copy its UID. See the security note in the NFC documentation.

## Reader messages

With the NFC or the IR remote setting on ([Settings](settings.md#nfc)), the answer to a tag or a remote key shows in a framed box in the middle of the screen, over whatever is there, for 4 seconds: `Started Morning review`, `Unknown tag`, `Not linked`, `Wrong badge`, `NFC not available`, `IR not available`. A tag answer without a note shows `Tag accepted` or `Tag refused`. The backlight comes on for it.

Any key closes the box and still does what it does. The box never changes the screen under it and never hides a question for longer than those 4 seconds.

![Settings: the last row of General, Disconnect, selected](/img/settings-disconnect.png)

Settings itself is documented in [Settings](settings.md).
