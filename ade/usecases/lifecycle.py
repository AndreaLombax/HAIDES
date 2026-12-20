"""Acting on sessions: start, stop, restart, delete, and the optional cap. Split from
`usecases/sessions`, which reads them.

Every command line comes from `adapters.claude_cli` with its working directory. A person's start runs in
the pane's pty; an outside caller's runs without one. A start's folder is resolved through the file reader (links
followed, as the list reports a session's `cwd`), launches in one folder run one at a time, a second launch in the
pane is refused, and the new session is the entry that is new in the list for that folder. Nothing here
answers a dialog: what the launch shows in the pane is answered there by a person.
"""
from __future__ import annotations

import asyncio                                                               # locks, and the wait for a new entry
import posixpath                                                             # an absolute folder
from dataclasses import dataclass, replace                                   # the two outcomes
from typing import Sequence                                                  # lists of rows

from ade.adapters.claude_cli import ClaudeCli, CliError, CliResult, CommandLine  # the command lines and their results
from ade.adapters.clock import Clock                                         # bounded waits for the new entry
from ade.adapters.fs_reader import FsReader                                  # a start's folder, resolved
from ade.adapters.log import Log                                             # each command run, without its prompt
from ade.model import pane                                                   # the card of a launch that could not start
from ade.model.driving import PtyKind, in_quiet_period                       # the pane's pty; the person typing
from ade.model.session import Row                                            # a session
from ade.model.state import TrustOffer                                       # a resume refused for its folder
from ade.model.trust import untrusted                                        # told once, there
from ade.model.settings import LAUNCH_SETTINGS, start_choice                 # the inline launch settings;
                                                                             # a start's model and effort
from ade.model.view import select                                            # selecting the new session
from ade.usecases import own                                                 # a launch's rows: the app's own
from ade.usecases.sessions import Sessions                                   # the list, before and after
from ade.usecases.settings import SettingsService                            # the cap; the palette's kind
from ade.usecases.terminal import Terminal                                   # a person's launch runs in the pane
from ade.usecases.view import ViewHub                                        # selecting the new session

NEW_ENTRY_READS, NEW_ENTRY_WAIT_S = 5, 1.0                                   # after a launch: reads until its entry shows
PERSON = "the person"                                                        # who started a session from the pane


@dataclass(frozen=True)
class Started:
    """How a start ended."""
    row: Row | None                                                          # the one new session; None otherwise
    several: tuple[Row, ...] = ()                                            # several new entries: none is selected
    error: str | None = None                                                 # the launch's own text, as written («not started»)
    selected: bool = False                                                   # the new session was selected and attached
    note: str | None = None                                                  # why it was not selected (a caller's start)
    trust: TrustOffer | None = None                                          # a resume refused for its folder: the act


@dataclass(frozen=True)
class Deleted:
    """How a delete ended."""
    deleted: bool                                                            # False: still in the list, so it was refused
    message: str                                                             # Claude Code's message, as written


class CapReached(RuntimeError):
    """An outside caller's start was refused: the cap of live background sessions is reached."""


def folder_path(cwd: str) -> str:
    """A start's folder as given, when it is absolute; a relative one is refused: the backend has no folder of its
    own a person would mean. Never normalised lexically (`link/..` is not the link's parent): the folder is resolved
    on disk by `Lifecycle`."""
    if not posixpath.isabs(cwd):                                             # `~/x`, `x`, `./x`
        raise ValueError(f"the folder must be an absolute path, not {cwd!r}")  # refused: the message says why
    return cwd                                                               # resolved later, links followed


def _also(result: CliResult) -> str:
    """What a resume that listed nothing printed, after its words (`: <Claude Code's words>`), or nothing."""
    text = result.stderr.strip() or result.stdout.strip()                    # its own words, if any
    return f": {text}" if result.code != 0 and text else ""                  # only a failure's


def said(result: CliResult) -> str:
    """What a command printed, as written (its error first); when it printed nothing, how it ended: its exit code,
    or that it did not answer in time."""
    text = (result.stderr.strip() or result.stdout.strip())                  # Claude Code's own words
    shown = "`" + " ".join(result.line.redacted()) + "`"                     # the line, the prompt redacted
    ended = "did not answer in time" if result.code is None else f"ended with exit code {result.code}"
    return text or f"{shown} {ended}"                                        # never empty


class Lifecycle:
    """Starts, stops, restarts and deletes sessions; never answers a dialog."""

    def __init__(self, cli: ClaudeCli, clock: Clock, hub: ViewHub, log: Log, sessions: Sessions, terminal: Terminal,
                 settings: SettingsService, fs: FsReader):
        """No launch is running. `fs` resolves a start's folder."""
        self._cli, self._clock, self._hub, self._log, self._fs = cli, clock, hub, log, fs  # the outside world
        self._sessions, self._terminal, self._settings = sessions, terminal, settings  # fellow use cases
        self._folders: dict[str, asyncio.Lock] = {}                          # one launch per folder at a time
        self._pane = asyncio.Lock()                                          # one launch in the pane at a time
        self._capped = asyncio.Lock()                                        # a caller's cap check and its launch, together

    async def start_for_person(self, cwd: str, prompt: str | None = None, model: str | None = None,
                               effort: str | None = None) -> Started:
        """A person's start: `cli.launch_argv(cwd, LAUNCH_SETTINGS[palette kind], model, effort, prompt)` run by
        `terminal.launch` inside the pane's pty; when it ends, `sessions.poll_once` and `find_new_session`; one
        new session is selected and attached (`terminal.attach(row, explicit=True)`); several select none and the
        pane says so; none leaves the launch's output on screen under «not started». Never refused by the cap.
        A list that cannot be read before the launch refuses it: the new session could not be told apart. A person
        who selected or opened any row while the launch ran (which closed its pane) keeps that selection and pane.
        A second start while a launch runs in the pane is refused at once.
        `model` and `effort` each hold a named value, `model.settings.AUTO` (no value: Claude Code's own default) or
        None (left out: the person's last choice, and with none kept, no value), turned into what runs by
        `model.settings.start_choice` right after the folder is resolved; a start is never refused for a missing
        choice. A start that worked (code 0 and at least one new row) keeps what it ran with as the person's last
        choice (`settings.keep_last_choice`), None for what was auto."""
        cwd = await self._resolved(cwd)                                      # links followed: the list's spelling
        model, effort = start_choice(model, effort, self._settings.get())    # named or None from here on
        if self._pane.locked():                                              # a launch waits on its dialog
            raise RuntimeError("a launch is running in the pane: answer it, or select a row to close it")
        async with self._pane, self._folder(cwd):                            # the pane's one launch; this folder's
            before = await self._listed("before the launch")                 # who is there already
            line = self._line(cwd, prompt, model, effort)                    # the one launch line
            self._log.event("launch", argv=list(line.redacted()), cwd=cwd, caller=PERSON)  # never the prompt
            try:
                code = await self._terminal.launch(line)                     # in the pane: a person answers its dialogs
            except OSError as error:                                         # the folder is gone, no `claude`
                self._terminal.put_card(pane.card(pane.NOT_STARTED, reason=str(error)))  # no pty: a card
                return Started(None, error=str(error))                       # as raised
            new, unread = await self._new_rows(before, cwd, code)            # the entries that are new for this folder
            if code == 0 and new:                                            # it worked: one row, or several
                self._settings.keep_last_choice(model, effort)               # the panel opens on it next time
            return await self._settle(new, cwd, unread or f"not started (exit code {code})", True, True)

    async def start_for_caller(self, cwd: str, prompt: str | None, select: bool, caller: str,
                               model: str | None = None, effort: str | None = None) -> Started:
        """An outside caller's start: refused with `CapReached` unless `cap_allows`; the same line, run without
        a pty (`cli.run_launch`); the answer is the new row, or the error text as written («Workspace not
        trusted» included). The row is remembered with its caller (`sessions.set_caller`); the selection moves
        only when `select`, and never while the person is typing (the quiet period, asked again when the launch
        ends). `model` and `effort` as a person's start reads them: what the caller leaves out is the person's last
        choice, borrowed and never changed; `AUTO`, or nothing kept, is no value."""
        cwd = await self._resolved(cwd)                                      # links followed: the list's spelling
        model, effort = start_choice(model, effort, self._settings.get())    # named or None from here on
        async with self._folder(cwd), self._capped:                          # the folder first: others are not held
            before = await self._listed("before the launch")                 # who is there already
            cap = self._settings.get().cap                                   # a person's setting
            if not self.cap_allows(before, cap):                             # that many live sessions already
                raise CapReached(f"the cap of {cap} live background sessions is reached: nothing was started")
            line = self._line(cwd, prompt, model, effort)                    # the same line as a person's
            self._log.event("launch", argv=list(line.redacted()), cwd=cwd, caller=caller)  # never the prompt
            result = await self._cli.run_launch(line)                        # no pty: its text comes back
            new, unread = await self._new_rows(before, cwd, result.code)     # the entries that are new for this folder
            if len(new) == 1:                                                # the one new session
                self._sessions.set_caller(new[0].key, caller)                # the window shows who started it
                new = (replace(new[0], caller=caller),)                      # and so does the answer
            return await self._settle(new, cwd, unread or said(result), select, False)

    def find_new_session(self, before: Sequence[Row], after: Sequence[Row], cwd: str) -> tuple[Row, ...]:
        """The background rows of `after` whose `cwd` is `cwd` and whose key is not in `before`: one is the new
        session; none or several are told apart by the caller."""
        known = {row.key for row in before}                                  # who was there already
        return tuple(row for row in after if row.kind == "background" and row.cwd == cwd and row.key not in known)

    async def stop(self, row: Row) -> CliResult:
        """`cli.stop(row.id, row.cwd)`: while the process lives. The list is read again afterwards."""
        result = await self._cli.stop(row.id, row.cwd)                       # in the session's own folder
        self._log.event("stop", session=row.key, code=result.code)           # what ran and how it ended
        await self._sessions.poll_once()                                     # the window shows what it did
        return result                                                        # as written

    async def restart(self, row: Row) -> CliResult:
        """`cli.respawn(row.id, row.cwd)`: for a session that is running or not, in its own folder."""
        result = await self._cli.respawn(row.id, row.cwd)                    # from another folder: «not trusted»
        self._log.event("restart", session=row.key, code=result.code)        # what ran and how it ended
        await self._sessions.poll_once()                                     # the window shows what it did
        return result                                                        # as written

    async def resume(self, session_id: str, cwd: str, name: str | None = None) -> CliResult:
        """A bring's resume and a wake's: `cli.resume(session_id, cwd, LAUNCH_SETTINGS[palette
        kind])` under the folder's launch lock, logged as a start is (the line redacted); `name`, the conversation's
        label, passed as `--name` only when there is one (a fake that replaces `resume`
        with three parameters still runs an unlabelled one). Never bounded by the cap: a bring is a person's. A
        program that cannot start comes back as its result, its words as written."""
        settings = LAUNCH_SETTINGS[self._settings.palette().kind]            # the inline settings of a launch
        async with self._folder(cwd):                                        # one launch in a folder at a time
            try:
                result = await (self._cli.resume(session_id, cwd, settings) if name is None
                                else self._cli.resume(session_id, cwd, settings, name=name))  # `--name` only with one
            except CliError as error:                                        # no `claude`, no such folder
                result = error.result                                        # its words, as a result
        self._log.event("resume", argv=list(result.line.redacted()), cwd=cwd, code=result.code)  # never a prompt
        return result                                                        # as written

    async def delete(self, row: Row) -> Deleted:
        """`cli.remove(row.id, row.cwd)`, then one `sessions.poll_once`: a row still in the list means the delete
        was refused; its message is returned as written and nothing more is run. The confirmation is the
        page's, for a person; the override Claude Code may print is never run. A list that cannot be read
        afterwards proves nothing: the answer is then «not known to be deleted», with both texts. An accepted delete
        hides the conversation's entry in the app's record: it never comes back asleep."""
        result = await self._cli.remove(row.id, row.cwd)                     # the one command of a delete
        self._log.event("delete", session=row.key, code=result.code)         # what ran and how it ended
        await self._sessions.poll_once()                                     # one read: is it still there?
        problem = self._sessions.problem()                                   # a failed or misshapen read
        if problem is not None:                                              # its absence would prove nothing
            return Deleted(False, f"{said(result)}\n(the list could not be read afterwards: {problem['message']})")
        still = any(r.key == row.key for r in self._sessions.rows())         # listed after the delete?
        await self._sessions.hide(None if still else row.session_id)         # accepted: never back asleep
        return Deleted(not still, said(result))                             # refused when still listed; never retried

    def cap_allows(self, rows: Sequence[Row], cap: int | None) -> bool:
        """True with no cap, or while fewer than `cap` background rows have a live process (`pid` present),
        whoever started them."""
        if cap is None:                                                      # no cap by default
            return True                                                      # never refused
        return sum(1 for r in rows if r.kind == "background" and r.pid is not None) < cap  # live ones only

    async def resolve_path(self, path: str) -> str:
        """`path` with every link followed by the file reader (the spelling the list writes: `/home` is a link on this
        machine), or as given when it cannot be (gone, a loop of links, no access)."""
        try:
            return await self._fs.resolve(path)                              # the adapter's `realpath`
        except OSError:                                                      # nothing to follow
            return path                                                      # as given

    def _folder(self, cwd: str) -> asyncio.Lock:
        """The lock of one folder's launches, by its resolved path (one lock per folder however it was typed)."""
        return self._folders.setdefault(cwd, asyncio.Lock())                 # made at the first launch there

    async def _resolved(self, cwd: str) -> str:
        """A start's folder with every link followed by the file reader, so that it is the list's spelling
        (`/home` is a link on some machines); a folder that does not exist is refused."""
        try:
            return await self._fs.resolve(folder_path(cwd))                  # absolute, then resolved on disk
        except OSError as error:                                             # missing, a loop of links, no access
            raise ValueError(f"the folder {cwd!r} cannot be used: {error.strerror or error}") from error

    def _line(self, cwd: str, prompt: str | None, model: str | None, effort: str | None) -> CommandLine:
        """The launch line: in place, with the `-ansi` theme of the palette's kind, the model and the
        effort the start runs with, each written only when named (None: no flag)."""
        kind = self._settings.palette().kind                                 # dark or light
        return self._cli.launch_argv(cwd, LAUNCH_SETTINGS[kind], model, effort, prompt)  # no id

    async def _listed(self, when: str) -> tuple[Row, ...]:
        """The list read now; a list that cannot be read raises with its message (`when` says what waits on it)."""
        await self._sessions.poll_once()                                     # a fresh read
        problem = self._sessions.problem()                                   # failed, or misshapen
        if problem is not None:                                              # the rows could not be compared
            raise RuntimeError(f"the list could not be read {when}: {problem['message']}; nothing was started")
        return self._sessions.rows()                                         # every session listed now

    async def _new_rows(self, before: Sequence[Row], cwd: str, code: int | None) -> tuple[tuple[Row, ...], str | None]:
        """Read the list until an entry new for `cwd` shows, a few times one second apart (bounded); after a
        launch that failed, once. The new rows, and, when the last read failed, why nothing can be known
        («not started» is said only of a list that was read)."""
        unread = None                                                        # the last read's failure
        for attempt in range(NEW_ENTRY_READS):                               # bounded
            if attempt:                                                      # not before the first read
                await self._sleep(NEW_ENTRY_WAIT_S)                          # the supervisor may list it a moment later
            await self._sessions.poll_once()                                 # the list now
            problem = self._sessions.problem()                               # failed, or misshapen
            unread = None if problem is None else ("not known whether a session started: the list could not be "
                                                   f"read after the launch: {problem['message']}")
            new = () if problem else self.find_new_session(before, self._sessions.rows(), cwd)  # by difference
            if new or code != 0:                                             # found, or the launch said it failed
                return new, None if new else unread                          # as found
        return (), unread                                                    # none showed, or none could be read

    async def _settle(self, new: tuple[Row, ...], cwd: str, failure: str, select_it: bool, person: bool) -> Started:
        """First, every new row is marked the app's own and one read shows it, several included; none leaves a claim
        on the folder (`usecases.own.launched`: mark, then poll, then select). Then one new
        session: selected and attached when asked (at once for a person's start in the pane, by the rest of the
        attach rule for a caller's); several: none selected; none: not started. A person's start speaks in the pane,
        and takes it, only while its launch still holds it: any selection or attach since the launch opened (the
        same row again included) closed it, and the person's pane is then left alone. A caller's start
        never writes in the pane."""
        await own.launched(self._sessions, new, cwd)                         # own, drawn; or a claim on the folder
        holds = person and self._terminal.kind is PtyKind.LAUNCH             # the launch's pty is still the pane's
        if len(new) > 1:                                                     # a session started elsewhere at that moment
            if holds:                                                        # the pane shows this launch
                self._terminal.note(f"{len(new)} new sessions in {cwd}: none was selected")  # said in the pane
            return Started(None, several=new)                                # the caller tells them apart
        if not new:                                                          # nothing new for this folder
            if holds:                                                        # under the launch's output
                self._terminal.note(failure if failure.startswith("not known") else
                                    f"not started: no new session is listed for {cwd}")  # said in the pane
            return Started(None, error=failure)                              # its own text
        if not (holds or (select_it and not person)):                        # not asked, or the person moved on
            return Started(new[0])                                           # the one new session, unselected
        if not person and self._typing():                                    # a caller's select while the person types
            return Started(new[0], note="not selected: the person is typing (the quiet period)")  # the person first
        await self.select_new(new[0], explicit=person)                       # selected, attached by the rule
        return Started(new[0], selected=True)                                # the one new session

    async def select_new(self, row: Row, explicit: bool) -> None:
        """The steps that follow a new row made the app's own and drawn (a start's, a resume's): the old row's panels
        emptied at once, `row` selected, its panels re-rooted with no poll, then the attach rule (`explicit`: at once,
        as a person's own start or pick)."""
        self._sessions.let_go()                                              # the old row's panels empty at once
        self._hub.apply(lambda view: select(view, row.key))                  # the new session is selected
        self._sessions.follow_soon()                                         # its panels, with no poll
        await self._terminal.attach(row, explicit=explicit)                  # attached by the attach rule

    async def resume_for_person(self, session_id: str, cwd: str, name: str | None = None) -> Started:
        """A person's pick of a past conversation in the new-session panel: the folder resolved as a start's (one that
        is gone is refused), the list read (one that cannot be read refuses it), a conversation the list holds refused
        (a resume of a listed conversation starts a copy), then the resume line (`resume`), the rows new for the folder
        awaited as a start's and made the app's own (none leaves a claim on the folder), and the conversation's row
        (else the one new row) selected and attached at once, only while the selection is still the one of the pick.
        No row: «not resumed», with Claude Code's words when it printed any."""
        cwd = await self._resolved(cwd)                                      # links followed: the list's spelling
        before = await self._listed("before the resume")                     # who is there already
        if any(row.session_id == session_id for row in before):              # running, here or elsewhere
            raise ValueError(f"the conversation {session_id} is open now: nothing was resumed")
        selected = self._hub.view.selected                                   # what the person had selected
        result = await self.resume(session_id, cwd, name)                    # the one line, under the folder's lock
        new, unread = await self._new_rows(before, cwd, result.code)         # the rows new for this folder
        trust = TrustOffer(session_id=session_id, folder=cwd) if untrusted(result.code, result.stderr + result.stdout) \
            else None                                                        # refused for its folder: the act offered
        return await self._resumed(session_id, cwd, new, selected, unread, _also(result), trust)

    async def trust_and_resume(self, session_id: str, cwd: str, name: str | None = None) -> Started:
        """A person's «trust this folder and open it», after a resume Claude Code refused for its folder: the folder
        resolved (one that is gone is refused, nothing opened), the list read, a conversation it holds refused, then
        THE resume's line (`ClaudeCli.resume_argv`) run in the pane's pty as a person's start (`Terminal.launch`), so
        that Claude Code's own trust dialog shows there and the person answers it: the app never answers it, never
        types into it, never reads Claude Code's files. Then the resume's own end: the rows new for the folder
        awaited, own, and the conversation's row selected and attached (a «no» lists none: the pane keeps Claude
        Code's words, nothing is selected). Refused at once while a launch holds the pane."""
        cwd = await self._resolved(cwd)                                      # links followed; a gone one refused
        if self._pane.locked():                                              # a launch waits on its dialog
            raise RuntimeError("a launch is running in the pane: answer it, or select a row to close it")
        async with self._pane, self._folder(cwd):                            # the pane's one launch; this folder's
            before = await self._listed("before the resume")                 # who is there already
            if any(row.session_id == session_id for row in before):          # running, here or elsewhere
                raise ValueError(f"the conversation {session_id} is open now: nothing was resumed")
            line = self._cli.resume_argv(session_id, cwd, LAUNCH_SETTINGS[self._settings.palette().kind], name)
            self._log.event("trust", argv=list(line.redacted()), cwd=cwd, caller=PERSON)  # what runs, and where
            selected = self._hub.view.selected                               # what the person had selected
            try:
                code = await self._terminal.launch(line)                     # in the pane: Claude Code asks there
            except OSError as error:                                         # the folder is gone, no `claude`
                self._terminal.put_card(pane.card(pane.NOT_STARTED, reason=str(error)))  # no pty: a card
                return Started(None, error=str(error))                       # as raised
            new, unread = await self._new_rows(before, cwd, code)            # the rows new for this folder
            return await self._resumed(session_id, cwd, new, selected, unread, "", None)

    async def _resumed(self, session_id: str, cwd: str, new: tuple[Row, ...], selected: str | None,
                       unread: str | None, also: str, trust: TrustOffer | None) -> Started:
        """A resume's own end: the new rows own (none leaves a claim on the folder); the conversation's row, else the
        one new row, selected and attached at once while the selection is still `selected`; none: «not resumed»,
        with `also` (Claude Code's words) and the trust act when its folder was refused."""
        await own.launched(self._sessions, new, cwd)                         # own, drawn; or a claim on the folder
        row = next((r for r in new if r.session_id == session_id), new[0] if len(new) == 1 else None)
        if row is None:                                                      # none, or several of other conversations
            words = unread or f"not resumed: no session of it is listed in {cwd}"  # as a start says it
            return Started(None, error=words + also, trust=trust)            # said in the panel
        if self._hub.view.selected != selected:                              # the person moved on meanwhile
            return Started(row)                                              # left alone
        await self.select_new(row, explicit=True)                            # selected and attached now
        return Started(row, selected=True)                                   # the conversation's row

    def _typing(self) -> bool:
        """True inside the quiet period: the person pressed something within `quiet_seconds`."""
        quiet = self._settings.get().quiet_seconds                           # a person's setting
        return in_quiet_period(self._hub.driving, self._clock.monotonic(), quiet)  # the person comes first

    async def _sleep(self, seconds: float) -> None:
        """Wait on the clock (a test advances it)."""
        done = asyncio.get_running_loop().create_future()                    # resolved by the timer
        self._clock.call_later(seconds, lambda: done.done() or done.set_result(None))  # once
        await done                                                           # until then
