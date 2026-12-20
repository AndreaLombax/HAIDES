# Guide

A walk through the HAIDES window, by what you want to do. Every picture comes from the app's own test fixture: the
sessions, folders, branches and lines in them are made up, and the terminal in them is a stand-in that echoes what
is typed. None of them is a screen of Claude Code itself.

## First start

HAIDES lists the Claude Code sessions that run in the background on your machine (`claude --bg`), so Claude Code must
be installed and signed in with your own account; HAIDES has no account of its own. At its start, and every 30
seconds while something is wrong, it checks three things and says each in the list's bar and in the pane, with the
one command that fixes it: Claude Code is missing, it is older than the oldest version HAIDES supports, or no
account is signed in.

Whenever no session is selected, the pane shows the start screen: the mark and the name, then New session (`n`),
Resume where I left (`↵`, with the last session's name) and Settings (`,`). Each line is a key and also takes a
click. With no session at all the same screen shows New session and Settings: press `n` (or the `+` beside the
Sessions head) to start the first session. While the list is not shown, a fourth line, Choose a session (`↑↓`),
opens the session switcher.

Leaving a session keeps its tab (Session, Diff or Shell), its open file and whether its shell's drawer was open;
picking it again brings them back, the same shell still running. A Shell tab or drawer whose shell has ended comes
back with its words, and ↵ or a click starts a new one. Resume where I left brings back the last session the same way;
when the window opened on the session alone, it also brings back the bars that were shown, at the widths you left.

At a start the mark is on screen from the window's first picture to the start screen, always in the window's middle:
the start screen keeps it there, with its name and its lines under it, whether the list is shown or not. Only a window
too narrow beside the list, or too short, moves the start screen's mark, just enough for the screen to stay whole.

## The list and what its marks mean

![The window: the list of sessions on the left, the selected one's terminal in the centre](images/window.png)

The left bar has three sections: Sessions, Files and Artifacts. Each takes the height its rows need and, when they
need more than the bar has, an equal share. The line between two sections drags (a double press balances them again),
and a section's label folds it. The room that is left goes to the lowest open section: a folded section under it
stands at the bar's bottom, and with Sessions folded the sections under it come up.

The row under the pointer, in each of the three sections, stands on a quiet petrol band across the bar; the selected
session, the open file and the page last opened keep their own look.

Each row of Sessions shows a session's name, its folder, and its state as Claude Code reports it: working, waiting for
your approval, asking a question; a session at rest shows its folder alone, its grey dot saying it waits for you. A
session that needs you has an orange dot and words such as «needs approval»; the head counts them («2 need you») and
`w` jumps to the next one. A working session's dot is the accent colour, whole, with a soft halo that breathes slowly;
an idle dot is a quieter grey; an orange dot glows. A session whose turn ended while you were looking at another one
shows a green dot, lit and still, and the word «ready»: it turns grey again as soon as you open it, and `ready` typed
in the filter shows those sessions alone. A session that finished while HAIDES was closed, or that was «ready» and not
opened before you closed it, is «ready» again when HAIDES starts, with no notice and no sound. The selected row
carries a marker in the accent colour. The counts at the right of a row (`+80,−48`) are the lines its folder has added
and removed.

The list holds the sessions started from the window, the ones you opened into it, and those started or resumed from
Claude Code's agent view. Once opened, that view keeps the row «Agent view» at the top of the list, «Background
sessions» under it; press it (or ↑ from the first session) to go back to it. A session started in a plain terminal
shows «Open in another terminal»: type `/bg` there and it moves here. Rename a session by a double press on its name.
Edit mode (`m`, or the pencil) hides sessions, one at a time with the trash on a row or all at once with the red trash
after the lens (each pressed twice); a hidden session stays Claude Code's and is listed in the history (`h`, or the
clock), where it can be restored or forgotten. The filter (`/`, or the lens) narrows the list as you type. Opened with
nothing typed, it first offers the folders the sessions run in, each with its count: press one (or reach it with ↓ and
press ↵) to see that folder's sessions alone; the folder then stands in the line and what you type narrows inside it.
⌫ in the empty line, or a press on the folder in the line, shows every folder again; Esc closes the filter. Two
folders of one name are told apart by their parent. With more than six folders, the last line of the offer, `n more
folders`, unfolds every folder with one press (or ↵); the same line, now `fewer folders`, folds them back to six;
closing the filter folds them too.

Pin a session to keep it at the top of the list: right-click its row and choose «Pin», press `p` with the row
selected, or press the pin beside its trash in the list's edit mode. Pinned sessions stand above all the others, the
last pinned first, each with a small pin under its number. «Unpin», or `p` again, puts the session back in its place.
Hiding a session ends its pin.

A `/clear` or a `/branch` typed in a session keeps its row, and the row keeps the name you gave it and its pin. The
conversation it left goes to the history under that name; `/resume` typed in the session is the way back to it while
that session runs, and ↵ in the history once it has ended.

Type `/fork` in a session and Claude Code's copy of the conversation joins the list as `<name> - Fork` within a second
or two, while you keep working in the original. Rename it as any row; the name you give stays. A fork made before the
app started is not taken: it is listed with the sessions that run elsewhere.

A right click on a session opens a small menu: Rename, Remove, then «New session in <folder>» and History. «New
session in <folder>» starts one more session in that row's folder in one press, with no first prompt and the model and
effort last chosen. On the «Agent view» row it offers Remove, New session and History; on empty room of the list under
its last row, New session and History. Remove asks twice: after the first press the entry reads «again to remove ·
esc», and a second press within five seconds removes the row as its trash does (a session is hidden and listed in the
history). With the keys in the lists, the Menu key or Shift+F10 opens the menu of the row under the pointer. A right
click never selects a session.

## The terminal

The selected session is attached in the centre and behaves as in a terminal: its commands and keys are Claude Code's
own, typed by you. Press ↵ in the list to type in it; `Ctrl+Q`, from anywhere, gives the keys back to the list. One
line takes the accent colour where the keys are: under the tabs for the terminal or a panel, the drawer's top edge
for its shell, a field's own box while you type in it; none in the list. A control or a drag handle under the
pointer also takes it.

In the terminal every key but the window's few chords is Claude Code's: Esc interrupts it, Shift+Enter starts a new
line, Ctrl+C is its own. A path or an address the terminal underlines while the pointer rests on it opens with a
click: a file of the session's folder beside the session, an http address in your browser. A link a program prints
under a text of its own (the text may differ from the address) opens with Shift+click only. A path written from a
folder directly under the session's folder is found too, when exactly one such folder holds it. Ctrl+click an
underlined file to see it in its folder in your file manager, the file selected. A path outside the session's folder
that exists is underlined as well, with a dashed line instead of a solid one: a click on it, with or without Ctrl,
shows it in its folder in your file manager, and the message line says «outside this session's folder · shown in the
file manager» until the next key or pointer press.

![The session alone, taking the whole window](images/session-alone.png)

`f`, or the control at the right of the tabs' line, gives the session the whole window under the top bar, as a
session in a terminal of its own; help and the way back stand at the bar's right, and the same key brings the list
back. There, ↑ or ↓ (the keys outside the terminal) opens a small box in the centre with the sessions as the list
numbers them: ↑ ↓ move its mark, ↵ or a click chooses, Esc or a press outside closes it. Ctrl+Tab opens it from
anywhere, and the start card's fourth line, «Choose a session», does too.

In the session alone, with the edge peek on, the pointer resting at the window's left edge shows the list over the
session; the arrow at the end of its head, «Keep the left bar», keeps it beside the session, and `f` folds it away
again.

The window has no title bar of the desktop's: its top bar holds the mark, the notice and, at the right, the
account's icon beside the desktop's own controls; drag the bar to move the window. F11 puts it in fullscreen and
brings it back. It opens as it was left: its size, and whether it was maximised or in fullscreen.

The account's icon (a person) opens a small menu: how Claude Code is signed in, «show the address» for the
address itself, and «Switch account…», which opens Claude Code's own login in the pane. With no account signed in
the icon carries an orange dot and the menu offers «Sign in…». Esc or a press elsewhere closes the menu.

## The Diff tab

![The Diff tab: the files the session touched, then the folder's other changes](images/diff.png)

`Tab` in the list moves between Session, Diff and Shell. The Diff tab shows what changed in the session's folder: first
the files the session itself touched, deletions included, then the folder's other changes. It is refreshed as files
change. Each file folds open to its lines; `o` opens the file the pointer rests on beside the session. The tab and the
session's row show the sums of its changed lines (`+n,-n`) until they were seen here; they come back when they change.

## Files and the git icon

![A file opened beside the session, its changed lines marked](images/files.png)

Files is a live tree of the session's folder; a letter at the right of a line says it changed. A click on a file opens
it on the right, its changed lines marked; `e` gives it the window alone, and its `×` closes it. The copy icon in the
file's head puts its whole text in the clipboard in one press, as the pane shows it, also while it shows the changes,
and turns into a check for a moment; a file over 1 MB is copied up to 1 MB, and the message line says so. A file that
is not text, an empty one or a deleted one is not copied, and the line says why.

A right click on a line opens a small menu: Open, Show in the file manager, Open with the default program, Copy path,
Copy relative path. A folder or a link that leads out offers «Show in the file manager» and the two copies; a deleted
file, «Open» and the two copies. A Ctrl+click on a line shows it in your file manager. With the keys in the lists, the
Menu key or Shift+F10 opens the menu of the line under the pointer; ↑ ↓ choose, ↵ acts, Esc closes. Nothing in the
menu writes, renames or deletes. Open with the default program opens a script too (a text file that can run); a
program that is not text, a launcher (a `.desktop` file), a folder or a special file is refused, and when the
desktop's opener fails the message line says so with its code.

Right after a pick, a panel still being read says «Loading…» where its content will be, after a short pause, so a
quick read shows nothing in between. Files keeps its title in place, and its tree does not wait for the Artifacts.

A click on the branch icon in the Files head opens the list of the repository's git worktrees; a right click shows or
hides the branch's name beside it. A dot on the icon says there is more than one, or another checkout to choose. The
chosen one is what Files and the Diff tab show. The list also offers up to five other checkouts the session read or
wrote a file in. In a folder that is not a repository, a folders icon stands in the branch's place. HAIDES only reads
the repository: it runs no git command that writes. When git cannot list the worktrees, the Files head says why, in
git's own words, and Files goes on showing the session's folder.

## Artifacts and subagents

Artifacts lists the pages the selected session published, those made with the claude.ai artifacts connector included;
a press opens one in your browser. Under the terminal, a strip names the session's subagents, each with its state; a
press on one shows what it did.

## The key menu

The line under the centre lists the keys that work where the keys are now, each key bright and its word dim; `?` opens
the help with the whole key map and every command HAIDES answers. The arrow at its right end hides it, as the setting
«Key menu» does. Hidden, it shows again while the pointer rests at the window's lower edge, or over the small grip in
the middle of that edge; a press on the grip keeps it shown.

While the selected session runs an older Claude Code than the one installed, the key menu also shows `restart to
update`: `r restart to update` with the keys in the list, and the same words with no key while you type in the
session, where a press of the pointer does it. Press it twice, as `r`: after the first press it reads `again to
restart`, and it goes back after five seconds or Esc. The session then restarts on the installed version and the entry
goes. HAIDES installs nothing and restarts nothing by itself: Claude Code updates itself on disk, and a session keeps
the program it was started with until it is restarted. The entry is not shown for a session open in another terminal,
in the edit mode, or while the agent view's row is lit; it also shows while the session works.

From anywhere: `Ctrl+Q` back to the list, `` Ctrl+` `` or Ctrl+Shift+S the shell drawer under the session, and Ctrl +,
Ctrl − and Ctrl 0 to zoom. The drawer runs your own login shell in the folder Files shows; its `+` opens a second one.
The Shell tab is a whole-pane shell of the selected session, separate from the drawer.

## The four palettes and the import

| | |
|---|---|
| ![haides](images/palette-haides.png) | ![haides-light](images/palette-haides-light.png) |
| ![dark](images/palette-dark.png) | ![light](images/palette-light.png) |

Four palettes are built in: `haides` («Ink and teal flame», the one a first start takes), `haides-light` (its light
twin), `dark` (from VS Code's bundled Monokai theme) and `light`. A palette applies at once.

![Settings, with the import of a palette open](images/import.png)

Any other palette can be imported from Settings, under «+ import a palette…»: from a GNOME Terminal profile, one click
each, or from a file, a palette file or an editor's colour theme in VS Code's JSON. A palette missing a colour is
refused with the colour named. Sessions started from the window use Claude Code's ANSI theme of the palette's kind,
light or dark.

## The settings

The settings panel (`,`, or «settings» in the key menu) is in groups. Look: the palette and the font (the terminal's
own family first), each opened in place, the text size and the zoom (50 to 200 %). Alerts: notifications and the
notice's sound. Start: what the window opens on, the start screen (the default), as you left it, or the session alone.
«More» holds the rest: the corners (square or round), «Coloured labels» for the first look's colours, the key menu,
the edge peek, Remote typing and a palette's import. Each applies at once and is kept for the next start. When the
settings file is refused at start (it cannot be read, or holds a value HAIDES does not accept), the panel says so and
the defaults apply. The first change after that keeps the file as found beside it, under the name
`settings.json.refused-<time>`, before the new one is written; if that copy cannot be made, the change is not saved
and the panel says why.

![The new-session panel: a folder, an optional first prompt, «Model and effort»](images/new-session.png)

The new-session panel (`n`) starts a session: choose a folder (the ones already open first, or type another), an
optional first prompt, then ↵. «Model and effort» says Auto, which is Claude Code's own default; open it to name a
model or an effort. Its last row opens Claude Code's agent view in the pane, and from then on the list's first
row, «Agent view», opens it again.

## Start at login

From source only: the packaged app refuses `--autostart`.

    haides --autostart on     # from the next login, the backend starts with the desktop, without a window
    haides --autostart status # on, off, or on but switched off in the desktop's settings
    haides --autostart off    # no longer

`on` writes one entry of the desktop's own autostart, which the desktop lists among its startup applications, where it
can also be switched off. Then `haides` opens the window of the backend already running.

## Stopping the backend without stopping sessions

Closing the window, or ending `haides`, leaves every session running: the window never discards work. To end the backend
itself:

    haides --stop             # ends the backend; the sessions keep running

`haides --stop` exits 0 (ended), 2 (none ran) or 1 (refused, or still ending after 10 s). It is not `haides stop <session>`,
which stops one session. One backend runs per person: a second start finds the first and starts nothing.

## The status line (optional)

`extras/statusline.py` draws Claude Code's status line in the look of HAIDES: the model, then the context, the 5-hour
window and the week, each as a meter of ten places with its percentage. It is not part of the app and needs only
Python 3. To use it, add to Claude Code's settings, with `<path>` the folder of this repository:

```json
"statusLine": {"type": "command", "command": "python3 <path>/extras/statusline.py"}
```

Its colours are the dark palette's: on a light terminal the teal reads weak.

## About

![About: the version, the creator, the repository and the licence](images/about.png)

The HAIDES mark is always on screen, at the left end of the window's top bar. A press on it opens About: the
version, the creator, the repository, the licence, and the
notice below. A creator or a repository not chosen yet is drawn as a placeholder (`<creator>`,
`github.com/<owner>/haides`).

---

HAIDES is an independent open-source project. It is not affiliated with, endorsed by or sponsored by Anthropic.
Claude and Claude Code are trademarks of Anthropic, PBC.
