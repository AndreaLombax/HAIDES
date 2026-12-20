"""The commands that run sessions («Run sessions»): start, stop, restart, delete; hide, hide-all, restore and
forget (`usecases/hiding`); adopt (`usecases/own`). Open to any caller but `forget`, `forget-all` and `hide-all`, a
person's; the stated differences between a person and a caller are decided from the caller record. A
session outside the app is refused to every command that names one (`usecases.own.refuse_outside`) but `adopt`.
The new-session panel's past conversations: `resumable` lists a folder's, `resume` continues one, `trust` runs one
Claude Code refused for its folder in the pane, where it asks; all a person's (the listing reads any conversation's
opening words). Its last row: `agent-view` opens Claude Code's agent view in the
pane (`usecases/agent_view`), a person's (a view that dispatches sessions, driven by the person's keys alone); the
view then keeps a row at the top of the list, which `agent-view-close` removes, a person's too.
"""
from __future__ import annotations

from typing import Mapping                                                   # who builds what

from ade.adapters.claude_cli import CliResult                                # a command's outcome
from ade.usecases.agent_view import close_agent_view, follow_ends, open_agent_view  # the agent view; its row
from ade.model.command import Arg, Kind, Spec                                # an entry
from ade.model.record import HIDDEN                                          # a conversation the history holds
from ade.model.settings import AUTO, EFFORTS, MODELS                         # a start's two closed lists, and «auto»
from ade.model.trust import NotTrusted                                       # a resume refused for its folder
from ade.model.view_state import view_state                                  # `restore`'s answer
from ade.usecases.commands.table import Caller, Deps, Handler, Table, Via, actionable, named_row  # the table
from ade.usecases.hiding import Hiding                                       # hide, restore, forget
from ade.usecases.lifecycle import Started, said                             # how a start ended; a command's words
from ade.usecases.own import adopt, refuse_outside                           # one adopted; its refusal
from ade.usecases.record import Recorder                                     # the reader of past conversations
from ade.usecases.sessions import Sessions                                   # the rows that hold a conversation

FAMILY = "run"                                                               # this file's name in a stub's message
SESSION = Arg("session", "session", help="a session's id, a unique prefix of it, or its exact name")
CONVERSATION = Arg("session_id", "str", help="the conversation's id of a hidden session, as the history lists it")
CHOSEN = Arg("folder", "path", help="the folder chosen in the new-session panel")
PAST = Arg("session_id", "str", help="the conversation's id, as `resumable` lists it")
SPECS: tuple[Spec, ...] = (
    Spec("start", Kind.OPEN, (Arg("folder", "path", help="where the session runs; edits are in place"),
         Arg("prompt", "str", False, help="its first prompt"), Arg("select", "bool", False, help="then select it"),
         Arg("model", "choice", False, (AUTO, *MODELS), help="the model it runs; auto: Claude Code's own default; "
             "left out: the person's last choice"),                          # `auto` first, as the panel draws it
         Arg("effort", "choice", False, (AUTO, *EFFORTS), help="its effort; auto: Claude Code's own default; left "
             "out: the person's last choice")),
         "start a background session", view_if="select"),                     # model, effort after select
    Spec("stop", Kind.OPEN, (SESSION,), "stop a session's process; its conversation is kept"),
    Spec("restart", Kind.OPEN, (SESSION,), "restart a session, running or not"),
    Spec("delete", Kind.OPEN, (SESSION,), "delete a session; a refusal is shown as Claude Code wrote it"),
    Spec("hide", Kind.OPEN, (SESSION,), "take a session out of the list, stopping it when the app runs it; the history "
         "brings it back", changes_view=True),                               # the key `d` pressed twice
    Spec("hide-all", Kind.PERSON, (), "take every session the list draws out of it, as `hide` takes one: all of them "
         "first, then those the app runs are stopped; one whose stop fails is kept and said", changes_view=True),
    Spec("restore", Kind.OPEN, (CONVERSATION,), "bring a hidden session back into the list and select it; one that is "
         "asleep is woken by its id, by a person only", changes_view=True),  # the history's ↵
    Spec("adopt", Kind.OPEN, (SESSION,), "open in the app a listed session that runs outside it (`elsewhere` lists "
         "them): it joins the list for good and is selected as an arrow selects", changes_view=True),  # made own
    Spec("forget", Kind.PERSON, (CONVERSATION,), "forget a hidden session for good: Claude Code's own delete first when "
         "it lists it; no conversation's file is deleted"),                  # the history's control
    Spec("forget-all", Kind.PERSON, (), "forget for good every hidden session the history lists, one after the other, "
         "as `forget` does; one Claude Code refuses to delete is kept and said, the rest go on"),  # the history's head
    Spec("resumable", Kind.PERSON, (CHOSEN,), "the folder's past Claude Code conversations, newest first (fifty at "
         "most), each with its first prompt's opening words, and what was not searched or could not be read"),
    Spec("resume", Kind.PERSON, (PAST, CHOSEN), "continue a past conversation of the folder in the background, made "
         "the app's own and selected; one the app hides is restored as the history restores it", changes_view=True),
    Spec("trust", Kind.PERSON, (PAST, CHOSEN), "after a resume Claude Code refused for its folder («Workspace not "
         "trusted»): run that resume in the pane, where Claude Code asks whether to trust the folder and the person "
         "answers; then it is made the app's own and selected", changes_view=True),  # the offer's press, never ↵
    Spec("agent-view", Kind.PERSON, (CHOSEN, Arg("model", "choice", False, MODELS, help="the model of the sessions it "
         "dispatches; left out: no flag"), Arg("effort", "choice", False, EFFORTS, help="their effort; left out: no "
         "flag")), "open Claude Code's agent view in the pane, in the folder: every background session, in Claude "
         "Code's own list"),                                                 # the panel's last row
    Spec("agent-view-close", Kind.PERSON, (), "remove Claude Code's agent view's row from the list: the view closes "
         "when the pane runs it, and the pane goes to the selected session"),  # the row's trash, pressed twice
)
STAGE: Mapping[str, str] = {spec.name: "3" for spec in SPECS}                # one build label for the family


def register(table: Table, deps: Deps) -> None:
    """Enter this family's commands. `start` from `Via.PAGE` is `deps.lifecycle.start_for_person` (it runs in the
    pane and is never refused by the cap); from `Via.CONTROL` it is `start_for_caller` with the caller's label.
    `stop`, `restart`, `delete` call the same `deps.lifecycle` method for both; a person's delete was confirmed
    by the page before it was sent."""
    handlers = {"start": _start, "stop": _stop, "restart": _restart, "delete": _delete,  # one each
                "hide": _hide, "restore": _restore, "forget": _forget,       # the history's three
                "hide-all": _hide_all,                                       # the edit mode's head control
                "forget-all": _forget_all,                                   # the history cleared in one go
                "adopt": _adopt,                                             # a session from outside made own
                "resumable": _resumable, "resume": _resume,                  # the panel's past conversations
                "trust": _trust,                                             # a refused resume's offer
                "agent-view": _agent_view,                                   # the panel's last row
                "agent-view-close": _agent_view_close}                       # its row's trash
    for spec in SPECS:                                                       # every command of the family
        table.register(spec, handlers[spec.name](deps))                      # bound to its collaborators


def _started(started: Started) -> object:
    """A start's answer: the new session's id and sessionId; several: their keys; none: its text as an error."""
    if started.row is not None:                                              # the one new session
        r = started.row                                                      # its fields
        return {"key": r.key, "id": r.id, "session_id": r.session_id, "name": r.name, "cwd": r.cwd,
                "selected": started.selected, "note": started.note}          # whether it was selected, and why not
    if started.several:                                                      # several at once: none selected
        return {"key": None, "several": [r.key for r in started.several]}    # the caller tells them apart
    if started.trust is not None:                                            # refused for its folder
        raise NotTrusted(started.error or "not resumed", started.trust)      # its words; the offer apart
    raise RuntimeError(started.error or "not started")                       # the launch's own text, as written


def _start(deps: Deps) -> Handler:
    """`start folder [prompt] [select] [model] [effort]`: a person's in the pane, a caller's without a pty;
    a model or an effort left out is the person's last choice; `auto` reaches the use case as the word, which
    `model.settings.start_choice` turns into no value."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The same launch line either way; only a caller is capped, only a caller's start may not select."""
        folder, prompt = str(args["folder"]), args.get("prompt")             # where, and the first prompt
        choice = {"model": args.get("model"), "effort": args.get("effort")}  # None: left out; `auto` as it is
        if caller.via is Via.PAGE:                                           # a person, in the pane
            return _started(await deps.lifecycle.start_for_person(folder, prompt, **choice))  # selected and attached
        return _started(await deps.lifecycle.start_for_caller(folder, prompt, bool(args.get("select", False)),
                                                              caller.label, **choice))  # capped; selects when asked
    return handler                                                           # registered


def _result(result: CliResult) -> object:
    """A command's outcome, as written; a failure (a code other than 0, or no answer in time) is an error with
    Claude Code's own words, never `ok: true`."""
    if result.code != 0:                                                     # refused, failed or silent
        raise RuntimeError(said(result))                                     # its text, as written
    return {"code": result.code, "stdout": result.stdout, "stderr": result.stderr}  # never rephrased


def _stop(deps: Deps) -> Handler:
    """`stop session`: only while its process lives."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """`claude stop <id>` in its folder."""
        refuse_outside(deps.sessions, str(args["session"]))                  # own rows only
        row = actionable(named_row(deps.sessions.rows(), str(args["session"])), "stop")  # a live background row
        return _result(await deps.lifecycle.stop(row))                       # as written
    return handler                                                           # registered


def _restart(deps: Deps) -> Handler:
    """`restart session`: running or not."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """`claude respawn <id>` in its folder."""
        refuse_outside(deps.sessions, str(args["session"]))                  # own rows only
        row = actionable(named_row(deps.sessions.rows(), str(args["session"])), "restart")  # a background row
        return _result(await deps.lifecycle.restart(row))                    # as written
    return handler                                                           # registered


def _delete(deps: Deps) -> Handler:
    """`delete session`: Claude Code's safe delete; a refusal is answered as Claude Code wrote it."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """`claude rm <id>` and one read of the list; nothing further, whatever it says."""
        refuse_outside(deps.sessions, str(args["session"]))                  # own rows only
        row = actionable(named_row(deps.sessions.rows(), str(args["session"])), "delete")  # a background row
        done = await deps.lifecycle.delete(row)                              # one command, one read
        if not done.deleted:                                                 # refused, or not known to be gone
            raise RuntimeError(done.message)                                 # its message, as written
        return {"deleted": True, "message": done.message}                    # gone from the list
    return handler                                                           # registered


def _hiding(deps: Deps) -> Hiding:
    """The hiding use case over the table's collaborators (it keeps no state of its own)."""
    return Hiding(deps.sessions, deps.lifecycle, deps.terminal, deps.hub, deps.wake)  # one per handler


def _hide(deps: Deps) -> Handler:
    """`hide session` (the key `d` pressed twice): named in what is drawn, an asleep row included."""
    hiding = _hiding(deps)                                                   # the use case

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Stopped when the app runs it, marked hidden first; refused in Claude Code's words when the stop fails."""
        refuse_outside(deps.sessions, str(args["session"]))                  # own rows only
        return await hiding.hide(named_row(deps.sessions.shown_rows(), str(args["session"])))  # a drawn row too
    return handler                                                           # registered


def _hide_all(deps: Deps) -> Handler:
    """`hide-all` (the edit mode's head control pressed twice): a person's; the rows the list draws, read once."""
    hiding = _hiding(deps)                                                   # one per backend: one run at a time

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Every drawn session row hidden; what was hidden and what was refused or failed, by key."""
        return await hiding.hide_all()                                       # marked, then stopped
    return handler                                                           # registered


def _restore(deps: Deps) -> Handler:
    """`restore session_id` (the history's ↵): an asleep one is woken by a person only."""
    hiding = _hiding(deps)                                                   # the use case

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Back in the list, selected, opened as a click opens it; the view as pushed."""
        return view_state(await hiding.restore(str(args["session_id"]), outside=caller.via is Via.CONTROL))
    return handler                                                           # registered


def _adopt(deps: Deps) -> Handler:
    """`adopt session`: a listed session outside the app made the app's own
    (`usecases.own.adopt`); open to any caller (every function reachable from another session), refused to one inside
    the quiet period by the table (`changes_view`)."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Own, drawn at its place, selected as an arrow selects; the view as pushed."""
        return view_state(await adopt(deps.sessions, deps.hub, deps.terminal, str(args["session"])))
    return handler                                                           # registered


def _forget(deps: Deps) -> Handler:
    """`forget session_id` (the history's control pressed twice): a person's."""
    hiding = _hiding(deps)                                                   # the use case

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Dropped from the record; Claude Code's delete first when it lists it."""
        return await hiding.forget(str(args["session_id"]))                  # what was done
    return handler                                                           # registered


def _forget_all(deps: Deps) -> Handler:
    """`forget-all` (the history's head control pressed twice): a person's."""
    hiding = _hiding(deps)                                                   # the use case

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Every hidden entry the history lists, forgotten; what was forgotten and what Claude Code refused."""
        return await hiding.forget_all()                                     # one after the other
    return handler                                                           # registered


def _record(deps: Deps, name: str) -> Recorder:
    """The app's record, which holds the transcript reader; a refusal in words when the backend keeps none."""
    record = deps.sessions.record                                            # built by the launcher
    if record is None:                                                       # nothing to read through
        raise RuntimeError(f"{name}: this backend keeps no record of sessions: nothing was done")  # said
    return record                                                            # to ask


def _held(sessions: Sessions) -> frozenset[str]:
    """The conversations a row of the list holds now: every one Claude Code lists (own or not, of either kind) and
    every one drawn asleep (its row opens it). None of them is offered, nor resumed."""
    rows = (*sessions.rows(), *sessions.shown_rows())                        # listed, and drawn
    return frozenset(row.session_id for row in rows if row.session_id)       # by conversation


def _resumable(deps: Deps) -> Handler:
    """`resumable folder` (the new-session panel, once a folder is chosen): `Recorder.resumable`, the folder and the
    home resolved by `Lifecycle.resolve_path`; the conversations rows hold left out. Nothing is resumed."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The rows, newest first, and the dim line."""
        record = _record(deps, "resumable")                                  # the reader's holder
        return await record.resumable(str(args["folder"]), _held(deps.sessions), deps.lifecycle.resolve_path)
    return handler                                                           # registered


def _resume(deps: Deps) -> Handler:
    """`resume session_id folder` (↵ or a press on a row of the panel's past conversations): one the app hides goes
    through the history's restore (one path to one conversation); a conversation a row holds is refused; any other
    is `Lifecycle.resume_for_person` in the folder, with the app's label for it when it keeps one."""
    hiding = _hiding(deps)                                                   # the history's restore

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Restored, or resumed and selected; refused in words."""
        session_id, folder = str(args["session_id"]), str(args["folder"])    # which, and where
        entry = _record(deps, "resume").entry(session_id)                    # the app's entry for it, if any
        if entry is not None and entry.state == HIDDEN:                      # the history holds it
            view = await hiding.restore(session_id, outside=caller.via is Via.CONTROL)  # exactly as the history does
            return {"key": view.selected, "session_id": session_id, "restored": True}  # back in the list, selected
        if session_id in _held(deps.sessions):                               # listed, or drawn asleep
            raise ValueError(f"resume: {session_id} is in the list now: its row opens it; nothing was resumed")
        label = entry.label if entry is not None else None                   # `--name`, as a wake passes it
        return _started(await deps.lifecycle.resume_for_person(session_id, folder, label))  # the row, or its words
    return handler                                                           # registered


def _trust(deps: Deps) -> Handler:
    """`trust session_id folder` (a press on the offer of a resume refused for its folder, in the new-session panel
    or on a bring's or a wake's card; never ↵): a conversation a row holds is refused; any other is
    `Lifecycle.trust_and_resume` in the folder, with the app's label for it when it keeps one."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Resumed and selected; refused in words (a «no» to Claude Code's question included)."""
        session_id, folder = str(args["session_id"]), str(args["folder"])    # which, and where
        if session_id in _held(deps.sessions):                               # listed, or drawn asleep
            raise ValueError(f"trust: {session_id} is in the list now: its row opens it; nothing was resumed")
        entry = _record(deps, "trust").entry(session_id)                     # the app's entry for it, if any
        label = entry.label if entry is not None else None                   # `--name`, as a resume passes it
        return _started(await deps.lifecycle.trust_and_resume(session_id, folder, label))  # the row, or its words
    return handler                                                           # registered


def _agent_view(deps: Deps) -> Handler:
    """`agent-view folder [model] [effort]` (↵ or a press on the new-session panel's last row, or on the view's row):
    `usecases.agent_view.open_agent_view` over the table's collaborators; a model or an effort left out: no flag.
    Built once per backend: the view's own end is followed from here (`follow_ends`), its row cleared by it."""
    follow_ends(deps.hub, deps.clock)                                        # the place goes with the program's end
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Open in the pane once its pty is open; refused in words."""
        return await open_agent_view(str(args["folder"]), args.get("model"), args.get("effort"),  # where, and what
                                     terminal=deps.terminal, cli=deps.cli, lifecycle=deps.lifecycle,
                                     settings=deps.settings, sessions=deps.sessions, hub=deps.hub)  # the table's
    return handler                                                           # registered


def _agent_view_close(deps: Deps) -> Handler:
    """`agent-view-close` (the view's row's trash, pressed twice in the edit mode): `close_agent_view`."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """`{"closed": true}` when a row was removed, `{"closed": false}` with none."""
        return await close_agent_view(terminal=deps.terminal, sessions=deps.sessions, hub=deps.hub)  # the table's
    return handler                                                           # registered
