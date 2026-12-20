# Sessions

To the app, a session is an entry of Claude Code's own list, `claude agents --json --all`. Claude Code is the source
of truth: the app reads that list again and again, keeps each entry whole beside the row it draws from it, and keeps
no list of sessions of its own. What it does keep is a small record of which sessions are its own (below).

An entry is one of two kinds:

- **background**: a session started with `claude --bg`. It has a short id, which `claude attach` takes; the app can
  attach it in its pane, stop it, restart it and delete it.
- **interactive**: a session open in a terminal of its own, somewhere else. The app shows its changes and its folder,
  and nothing more: no terminal, no stop, no restart, no delete. It can bring it over (below).

## The `claude` commands the app runs

Eleven command lines, all built in `ade/adapters/claude_cli.py`, the one module that names the `claude` executable.
Each runs in a folder that is always given (never the app's current one), with no shell in between, under a time
bound: 30 s for the list, 10 s for each of the two checks, 120 s for the others; what runs in the pane's terminal
(the attach, the agent view, a person's start) runs until it ends or the pane closes it. Each gets the app's
environment without the variables of another terminal or of a Claude Code session.

| command line | where it runs | what it is for |
|---|---|---|
| `claude agents --json --all` | the home folder | the list: every session, whoever started it |
| `claude --bg --model <model> --effort <effort> --settings <json> [-- <prompt>]` | the folder chosen | a start |
| `claude attach <id>` | the session's folder | the pane's live terminal on a background session |
| `claude agents --settings <json> [--model <model>] [--effort <effort>]` | the folder chosen in the new-session panel | Claude Code's own agent view in the pane: every background session |
| `claude --resume <sessionId> --bg [--name <label>] --settings <json>` | the session's folder, or the folder chosen in the new-session panel | a conversation continued here, in the background, under its own id; run in the pane for «trust this folder and open it» |
| `claude stop <id>` | the session's folder | its process stopped; the conversation is kept |
| `claude respawn <id>` | the session's folder | a restart, running or not |
| `claude rm <id>` | the session's folder | a delete |
| `claude logs <id>` | the session's folder | its recent output, for the `logs` command |
| `claude --version` | the home folder | whether Claude Code is there, and recent enough |
| `claude auth status --json` | the home folder | whether an account is signed in; for the account's menu, which one |
| `claude auth login` | the home folder, in the pane | the account menu's `Switch account…` or `Sign in…`: Claude Code's own login, typed into by the person; no session needs to be selected |

- **The list** is read every 2 s while a window is visible or desktop notifications are on, and every 10 s otherwise
  (both are settings). A list that cannot be read, or that changed shape, is shown as it came, as a problem; it is
  never drawn as an empty list.
- **A start** names a model (`haiku`, `sonnet`, `opus` or `fable`) and an effort (`low`, `medium`, `high`, `xhigh` or
  `max`); left out by an outside caller, they are the person's last choice. Its inline settings make the session edit
  its folder in place and use Claude Code's ANSI theme of the palette's kind, light or dark. A prompt follows a bare
  `--`, so that it is never read as an option. The person's start runs in the pane's pty, so that whatever Claude Code
  shows (a trust dialog, an error) is answered there by the person; an outside caller's runs with no pty. The new
  session is the one entry new in the list for that folder.
- **A resume** names neither a model nor an effort: it continues a conversation as it was. `--name` carries the app's
  label for it, when there is one. It runs when a session is brought over, woken or restored, and when the person
  picks a past conversation in the new-session panel (below).
- **A delete** that Claude Code refuses leaves the session in the list, and its message is shown as written. The
  command it may suggest to force the delete is never run.
- **A session on an older Claude Code.** At each read of the list, for each background session with a process, the
  program that process runs (`/proc/<pid>/exe`) is compared with the `claude` the app would start (the first on the
  PATH it gives a session, its links followed). When the running version, the last part of its path, is lower by
  numbers, the row carries `runs Claude Code <a>; <b> is installed` and the key menu offers `restart to update`,
  pressed twice: the app's restart, `claude respawn`. No process is started for it and nothing is installed. Nothing
  is said where a program cannot be read or carries no version in its path (another kind of install, a system with no
  `/proc`). The entry may stay after a restart if Claude Code's own supervisor still runs the older version (not
  verified). A pid read just after the list may belong to another process for one read: at worst a wrong word until
  the next.
- **The two checks** run at the backend's start, then every 30 s while they find something wrong, and again when a
  read of the list fails. Three things are said, in the list's bar and in the pane: Claude Code is absent, it is
  older than the oldest version the app supports, or no account is signed in; each with the one command that fixes
  it. What cannot be judged is said nothing of.
  `ade/model/supported.py` holds the oldest supported version, 2.1.317, and the newest the app was checked on,
  2.1.332. For these words the output of `auth status` never leaves the adapter: only «signed in», «signed out» or
  «unknown». The top bar's account menu reads it once more (after the first frame, at each opening, and when its
  login ends) and shows how Claude Code is signed in, else «signed out» or «unknown»; the address it gives is
  shown only when asked for, goes to the page and is never logged. HAIDES never reads, copies or stores Claude
  Code's login file; sessions already running may keep the old account until they are reopened.

## The app's own sessions, and sessions elsewhere

The list shows the app's own sessions only. A session becomes the app's own, and stays so, when:

- the app started it;
- the person opened it into the app (`adopt`);
- the app resumed it (a session brought over, woken or restored, or a past conversation picked in the new-session
  panel, below);
- it was started or resumed from Claude Code's agent view opened in the app (below).
- it is a fork (`/fork`) of one of the app's own sessions that shows while the app runs (below).

A `/clear` or a `/branch` gives a row a new conversation; the new one stays the app's own and keeps the row's label
and its pin (see Pin). A start whose session does not show at once leaves a claim on its folder for 60 s: the first
read in that time that lists new background sessions there makes them the app's own.

Every other session Claude Code lists runs **elsewhere**. The new-session panel lists them in its last section, «Or
open a session that runs elsewhere», and `haides elsewhere` prints them. A command that names one of them is refused,
in words that say how to open it. **Adopting** it (↵ on its row, or `haides adopt <session>`) adds it to the list for
good and selects it as an arrow does: it attaches, starts, stops and wakes nothing by itself.

**A fork.** Claude Code's `/fork` copies a conversation into a new background session. When the copied session is the
app's own and the fork's row first shows while the app runs, the fork joins the list at the next read: on top (it is
the newest), under the app's label `<the original's shown name> - Fork` (` 2` to ` 9` when that label is taken; no
label, and Claude Code's own name, after that or when the label would be refused as a rename is). The selection and
the pane do not move, and the state the fork has at that read raises no notification. The label is set once: a rename
wins, and a label given back stays given back. The original is read from the fork's job file under Claude Code's
config folder (`jobs/<short id>/state.json`, the field `forkParentSessionId`: one regular file of at most 256 KiB,
never a link, read only); only when that file says nothing, from the fork's name (`<name> ⑂`, the same folder, an
earlier start, exactly one own session). A file that names a session elsewhere ends the search. A fork already listed
when the app starts (made before, or while the app was closed) is not taken, and neither is a row first listed more
than 60 s earlier: both stay under «Or open a session that runs elsewhere» and can be adopted there. The list does not
say where `/fork` was typed, so a fork made in another terminal on an own session joins too. Nothing of this is kept
in the app's record: the fork's entry and its label are its only trace.

**A pick and the panels.** A pick moves Files, Artifacts and the Diff tab at once. Each one still being read shows
«Loading…» until its own read ends, fails or is overtaken by the next pick; with nothing selected, or on the agent
view's place, no panel shows it. Files is read beside the session's transcript, never after it, also for a pick that
follows another at once.

**A pick and the centre.** Each session keeps its own centre: its tab (Session, Diff, Shell), its open file and
whether the shell's drawer is shown. Leaving a session keeps them and a pick brings them back; a session never picked,
or with nothing kept, shows the Session tab, no file and no drawer, and a pick always shows the session's pane. The
wings, the widths, the collapsed sections and the fold's memory are the window's and do not change at a pick. A kept
Shell tab or drawer comes back as kept: with its shell while it runs, else with its words; no shell is started by a
pick or a start. A file a fold hid is kept with its session, and a file recalled while the window is folded comes back
at the next unfold. Up to 64 sessions keep their centre across starts (the one used longest ago forgotten first). A
file opened under a picked worktree is not kept across a start, since the pick is not; a kept file that is gone closes
when its session is picked. A start that opens on the session alone keeps the widths, the collapsed sections and the
branch's toggle and puts the wings shown into the fold's memory; the first pick, when it is the session that was left
(«Resume where I left»), brings them back.

**Bringing a session over.** An interactive session of the list can be continued in the app: its card's control,
pressed twice, runs `bring`, a command only the person in the window may send. The app reads the list again, sends
the session's process one hang-up (`SIGHUP`, nothing stronger), waits until the list no longer shows it, then runs
the resume line in the session's folder. The conversation continues in the background under the same id, and the
selection follows it. The hang-up is the one signal the app sends to a process that is not its own; before sending
it, `ade/adapters/process_end.py` checks that the process is a `claude` and is neither the backend nor its parent.

**Resuming a past conversation.** Once a folder is chosen, the new-session panel lists under its start the Claude Code
conversations that started in that folder (the first folder their transcript records, compared as written and through
both spellings of the home), the newest first, fifty at most, each with its first prompt's opening words. A
conversation Claude Code lists now, or one drawn asleep, is not offered; one the app hides is marked `hidden`. At each
opening at most 500 transcript files are read, the newest first, each from its start; a dim line says how many older
files were not searched and how many could not be read. ↵ or a press on a row runs the resume line in that folder:
the new row is the app's own, selected and attached. A hidden one is restored, as the history restores it. Both
commands, `resumable` (the list) and `resume`, are the person's only: the list holds any conversation's opening words.

**A folder Claude Code does not trust.** A resume in a folder Claude Code does not trust yet ends with Claude Code's
own words («Workspace not trusted. Run `claude` in <folder> once and accept the trust prompt, then retry.»), shown
as written. Apart from them the app offers one act, «trust this folder and open it»: under the conversations of
the new-session panel, or as the control of the card a bring or a wake leaves. A press runs the same resume line
in the pane, where Claude Code shows its own trust question and the person answers it. The app never answers it,
types nothing into it and reads or writes no file of Claude Code's. After a yes the conversation's row is the
app's own, selected and attached; after a no Claude Code's words stay in the pane and the selection does not
move. A folder that is gone is said in words and nothing is opened. The command, `trust`, is the person's only.

**Claude Code's agent view.** The new-session panel's last row opens, in the pane, Claude Code's own list of every
background session: the view a session started with no prompt shows after ←. Claude Code draws it and dispatches
sessions from it; the person's keys drive it, the app types nothing into it, and an outside caller's `keys` are
refused. It runs in the panel's folder (a table row chosen by a press, the folder typed in «Another folder», or, with
that field empty, the folder the panel opened on) with a start's inline settings and the model and the effort the
panel shows, each left out when none is chosen: they are the defaults of the sessions it dispatches. It stays while
the selection does not move; selecting another row, opening a row, a start, a second press or the last window closing
closes the program, never its row: opened once, the view keeps a row at the top of the list («Agent view», the words
«Background sessions» under it, its folder in the row's hint), kept in `layout.json` across restarts and drawn at
every start without running anything. While it runs that
row is drawn selected and no session row is, and the Session tab's place carries the view's name. A press on the row
(or ↑ from the first session row) opens it again with the same folder, model and effort; while it is lit ↓ goes to the
first session, ↵ gives the keys to the pane, and `s`, `r`, `d` do nothing. The row goes when the program ends by
itself (quit inside, or failed) or by `agent-view-close` (its trash, pressed twice in the edit mode), which closes the
view when the pane runs it and gives the pane to the selected session.
Leaving it gives the pane and the selection to the newest session dispatched or resumed from it, or, with none,
gives the pane back to the selected session by the attach rule. A start in the pane refuses it while the launch
runs. The commands, `agent-view` and `agent-view-close`, are the person's only.

- A session started or resumed from the view is the app's own. While the view is open in the app, and for 60 s after
  it ends (whatever ends it), a read of the list that shows a background session the last whole read before the
  view opened did not list (dispatched from the view), or listed stopped and shows running now (resumed from it),
  makes it the app's own. With no whole read yet, one is made as the view opens. It is drawn at its place; while
  the view runs the selection does not move and the view stays in the pane; the state it has at that read raises
  no notification. When the person leaves the view the list is read once more, and the newest of these sessions,
  by its start, is selected and attached, unless the person moved the selection meanwhile. The app's list does
  not follow which session is open inside the view.
- The list does not say which terminal started a session. So, in that time, a session started in any folder from
  another terminal is taken too, and so is a stopped session elsewhere that is restarted from another terminal (an
  attach restarts a stopped session). A session elsewhere that was already running when the view opened, and is only
  attached to from the view, stays elsewhere (the list cannot see an attach): it is adopted from the panel, as any
  other.
- The view's claim lives in memory: a restart of the app ends it (its row, kept in `layout.json`, stays).
- The shell drawer under the view is the selected session's, not one of the view's folder.
- That a bare `claude agents` draws the view in a terminal, and what `--settings` does to the view itself, are read
  from Claude Code's own help (version 2.1.336), not from a run: the first press in the app is their check.

## What the app remembers, and where

The app's own folders follow the XDG variables:

| folder | default | what it holds |
|---|---|---|
| config | `~/.config/haides` | `settings.json`, `keys.json` (a key map that replaces the default whole), `themes/` (imported palettes) |
| data | `~/.local/share/haides` | `record.json`, `seen.json`, `diff_seen.json`, `ready.json`, `layout.json` (the view left: what is shown, the widths, the open file, each session's kept centre, the agent view's row), `haides.log`; for the desktop window, a folder `shell` with Electron's own profile |
| runtime | `$XDG_RUNTIME_DIR/haides` (the data folder without it) | `control.json` (the backend's address and control token), `ade.lock` (one backend per person) |

Four files hold facts about sessions:

- **`record.json`** holds one entry per conversation of the app's own: what the list last said of its row (its short
  id, process id, kind, name and folder), when it was first started and last listed, the app's label for it, its state
  and, for a hidden one, when it was hidden. It also holds the rows of the app's own that name no conversation yet.
  Nothing of a conversation's content. An entry of a pinned session also holds `pinned_at` (seconds since the epoch),
  written only while the session is pinned and dropped when it is hidden; a record with no pin is written exactly as
  before. A build older than this one cannot read a record that holds a pin: it sets the file aside as
  `record.json.unreadable-<stamp>` and starts with an empty list. The sessions come back, pins included, once the
  newer build is started again and the file is put back by hand as `record.json`; unpin every session before going
  back to an older build.
- **`seen.json`** holds, per row, how many turns its conversation had when the person looked at its question, and
  since when a row has been waiting for the person. That is what «needs you» is computed from.
- **`diff_seen.json`** holds, per row, the sums of its changed lines (`+n,-n`) its Diff tab last showed the person.
  While a row's sums are still those, neither its Diff tab nor its row draws them.
- **`ready.json`** holds two lists of row keys: the rows marked «ready», and the rows that read «working» at the app's
  last whole read of the list. At the next start, a row of the second list that reads «your turn» and a row of the
  first that still does are «ready» again, with no notice and no sound; every other kept key is dropped at the first
  whole read. It is written when one of the two lists changes, never at every read. A missing file is nothing kept; one
  that cannot be read is said once in the log, the app starts with no mark, and the next change writes a good file.

The log holds events, the command lines run (any prompt replaced by a mark), folder paths, session names and short
error messages from Claude Code and the system; never terminal bytes, prompts, typed keys, file contents or diff text.
The files are the person's alone (mode 0600). Each but the log, which is appended to, is written whole to a temporary
name and moved into place, so a crash leaves the old file or the new one. A `record.json` that cannot be read is set
aside under a new name, never overwritten.

Two more files are written only when asked for: `haides --autostart on` writes the desktop's autostart entry,
`~/.config/autostart/haides.desktop` by default; the packaged app writes a small launcher for its client, `bin/haides` in
the data folder.

The app reads Claude Code's own files (a session's transcript and its subagents', under `$CLAUDE_CONFIG_DIR`, else
`~/.claude`; for the new-session panel, the start of the newest transcripts) and never writes them. From them the
Files switch lists the other checkouts whose files the session read, wrote or edited, so a checkout it only ran
commands in (`git clone`, then `cd` and a build) and never read or wrote a file of is not listed.

## Open, asleep and hidden

Each entry of the record is in one of three states.

- **open**: listed by Claude Code at the last whole read of the list.
- **lost**, drawn **asleep**: open when the app or the machine stopped, and not listed since. It is drawn at its
  place in the list. A click or ↵ on it wakes it: the app reads the list again and, unless the conversation is listed
  by then, runs the resume line by its id. A conversation with no transcript, while the transcript of a listed one is
  found, never had anything sent in it: no resume line is run (nor, for a bring, the hang-up), and its card says there
  is nothing to continue and that it can be forgotten from the list.
- **hidden**: it left the list while the app ran (an `/exit`, a closed terminal, a new conversation on the same row),
  a delete was accepted, or the person hid it. A hidden session is never drawn, counted or notified; it is listed in
  the history. One the person hid while Claude Code listed it stays hidden while it is listed, until it runs again: a
  background session that a whole read after the hide listed stopped comes back, open, at its place, at the first read
  that lists it running (resumed from the agent view or another terminal), and the state it has then raises no
  notification. The hide's own stop never brings it back. One hidden while stopped and resumed before the next whole
  read stays hidden; the history restores it.

A read of the list that failed or held an entry of the wrong shape changes nothing in the record. A hidden entry
leaves the record 30 days after it was hidden. An entry that is not listed leaves when its conversation's file is
gone, checked at the first read after a start and then once an hour, and only when the same check found the file of
a listed session (a config folder that cannot be read proves nothing).

## Hide, restore, forget, rename

- **Hide** (`d` pressed twice, the trash on a row in edit mode pressed twice, or `haides hide <session>`): the session
  leaves the list. A background session whose process lives is stopped with `claude stop`; if that stop fails, the
  hide is taken back. A session of another terminal, a stopped one and an asleep one are hidden with no stop.
- **Pin** (`p`, «Pin» or «Unpin» in the row's menu, the pin beside the trash in edit mode; `pin`): the session stands
  at the top of the list, under the agent view's row and above every session not pinned, the last pinned first; a
  small pin is drawn under the number of each pinned row, in the accent (the working dots' colour): a mark, never a
  control, and a press on it is a press on the row. The same act again unpins it and the row goes back to the place
  its start gives it. The command takes `session` and an optional `pinned` (true pins, false unpins, left out turns it
  the other way); it refuses a row with no conversation yet and a session this app did not open, and it selects
  nothing. A pin belongs to the row, as a label does: when a `/clear` or a `/branch` gives the row a new conversation,
  the new one takes the label (copied: the history still names the conversation left by it) and the pin (moved: the
  conversation left holds none). At the first read after a start this holds for a background row only; an interactive
  row, matched by its process id alone, takes nothing then. A wake that continues the conversation keeps its pin; a
  copy a wake starts under another conversation is not pinned, and the asleep row it came from stays pinned. Hiding a
  session ends its pin. A saved key map (`keys.json`) replaces the default whole: it gains the key by a line `"p":
  "pin"`.
- **Hide all** (the red trash after the lens in edit mode, pressed twice; `hide-all`, the person's only): every
  session the list draws at that moment leaves it, as hide takes one; under an open filter these are the filter's
  matches. The first press turns every row's trash red and writes «again to hide all · esc» after the control («again
  · esc» in a narrow bar, nothing in the narrowest); any key, a press elsewhere, five seconds, leaving the edit mode,
  or a change of the rows, of the filter or of the selection takes it back. On the second press all the rows are
  marked hidden first and the list is drawn once without them; then the background sessions that live are stopped one
  after the other. One whose stop fails comes back into the list and is said in Claude Code's words, and the rest go
  on; a row hide would refuse (a session elsewhere, one known by its process only, one being woken) is left as it is
  and said. The agent view's row stays. A second `hide-all` while one still stops sessions is refused.
- **Restore** (↵ in the history, or `haides restore <session_id>`): the session comes back into the list and is
  selected. One Claude Code no longer lists comes back asleep and is woken by its id; one it lists is shown and opened
  as a click opens it, and never resumed (a resume of a listed conversation would start a copy of it). A conversation
  left by a `/clear` or a `/branch` is not restored while its row runs the new one: the restore is refused before
  anything is written, in words that name `/resume` in that session as the way back, and the entry stays in the
  history; once that row has ended it is restored as any other.
- **Forget** (the history's trash, pressed twice; a command only the person in the window may send): the entry leaves
  the record for good. For a session Claude Code lists in the background, `claude rm` runs first, and a refusal keeps
  the entry. The app deletes no conversation's file. **Forget all** («forget all» at the right of the history's head,
  pressed twice; `forget-all`, the person's only) forgets every session the history lists, one after the other, as
  forget does: one whose delete Claude Code refuses is kept and said in its words, and the rest go on.
- **Rename** (a double press on the session's name, ↵ in edit mode, or `haides rename <session> [label]`): the app's own
  label for the session, kept in the record and passed on a resume as `--name`. Nothing is typed into the session; no
  label, or Claude Code's own name, gives Claude Code's name back.

The history shows the fifty sessions hidden last, the last first, each with how long ago it was hidden and the
opening words of its first prompt, read from the start of its transcript and never kept.

## What the app never does to a session

- **It types nothing on its own.** A byte reaches a session's terminal only from the window's terminal (the person's
  keys, paste and mouse, and the widget's own replies), or from `haides keys` while the person's Remote typing switch is
  on, and then only into the selected session, attached and on screen. The switch is off at every start, and ends
  after 60 minutes (a setting) and when the last window closes. In the code, only `ade/adapters/pty_bridge.py` writes
  to a pty, and the guard pins the calls that do to their fixed places (`docs/architecture.md`).
- **It answers no prompt.** No permission prompt, trust dialog or question is answered by the app.
- **Closing the window or ending the backend stops no session.** The pane's attach client is hung up; the session
  runs on. `haides --stop` ends the backend, not a session.
- **It writes nothing of Claude Code's**: no settings file, no hook, no workspace trust. The guard confines the app's
  own writes to its stores, its log, its control file, the autostart entry and the client's launcher. (`claude auth
  status`, which the app runs, may write Claude Code's own config file.)
- **It runs no other `claude` command** than the eleven above, no git command that writes, and no model call of its
  own.
