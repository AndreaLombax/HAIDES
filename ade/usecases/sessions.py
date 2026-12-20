"""The poll loop and the follow rule. Claude Code is the source of truth: no session list is stored.

Acting on sessions is `usecases/lifecycle`; this module reads them. A list that cannot be read, or that changed
shape, is pushed raw as `rows_problem`; its rows are then not shown as if they were true: the last poll's rows are
what was read, and a failed read has none (said, never a silent empty state).
"""
from __future__ import annotations

import asyncio                                                               # one read of the list at a time
from dataclasses import replace                                              # a row, enriched
from typing import Mapping, Protocol, Sequence                               # the two seams; the groups

from ade.adapters.claude_cli import ClaudeCli, CliError                      # the list
from ade.adapters.clock import Clock, Timer                                  # the poll's timer
from ade.adapters.env import Env                                             # the folder the list is read from
from ade.adapters.fs_reader import FsReader                                  # the home and a folder, resolved on disk
from ade.adapters.log import Log                                             # events
from ade.model.behind import behind                                          # an older Claude Code than the installed
from ade.model.complete import FolderMatchState                              # the field's answer
from ade.model.pin import is_pinned, pinned_first                            # the pinned rows first
from ade.model.session import (EntryShapeError, Row, followed_conversation, followed_key, folder_counts,  # a session
                               order_rows, row_from_entry, state_words, waited_words)
from ade.model.settings import COUNTS_TICK_S, poll_interval                # the counts' tick; the list's interval
from ade.model.state import FolderState, Problem, row_state, with_pin        # what the page receives
from ade.model.used import used_folders                                      # the folders sessions run in
from ade.model.view import follow_row                                        # the selection follows
from ade.usecases.changes import Changes                                     # every row's counts
from ade.usecases.pending import Pending                                     # the panels' signs while they read
from ade.usecases.diff_seen import DiffSeen                                  # the Diff numbers once seen
from ade.usecases.folders import folders_matching                            # the new-session panel's folder list
from ade.usecases.layer_seam import row_answer                               # an optional layer's answer, checked
from ade.usecases.list_problems import list_problem, shape_problem           # a read that failed or misshaped
from ade.usecases.notify import Notices                                      # desktop notifications' events
from ade.usecases.ready_mark import ReadyMarks                               # «ready»: finished, not looked at
from ade.usecases.record import Recorder, visible                            # the app's own record; the rows seen
from ade.usecases.seen import Seen                                           # which question was looked at
from ade.usecases.shown_folders import learn_shown                          # a folder as the person reads it
from ade.usecases.transcripts import Transcripts                             # whether a row has had a prompt
from ade.usecases.view import ViewHub                                        # the selection; the pushed rows

RAW_MAX_CHARS = 20_000                                                       # what a problem shows of the raw output


def _held_of(row: Row) -> tuple[str, str | None, str, str | None]:
    """What roots the followers on `row`: a change of any of the four re-roots them."""
    return row.key, row.name, row.cwd, row.session_id                        # (key, name, cwd, session_id)


class Follower(Protocol):
    """A use case that is rooted on the selected row and is re-rooted when that row moves."""

    async def follow(self, row: Row | None) -> None:
        """Root on `row`, or on nothing."""

    def let_go(self) -> None:
        """Forget the row it is rooted on and push its empty shape at once, with no read; a call still under way
        for that row writes and pushes nothing afterwards."""


class Layer(Protocol):
    """An optional collaborator, installed by `usecases.layer_seam`: all the core sees of a layer."""

    async def state(self, session_id: str | None, cwd: str) -> Mapping[str, object] | None:
        """One session's answer (`model.layer_answer`: string keys, JSON values), or None."""


class Sessions:
    """Polls `claude agents --json --all`, builds the rows, applies the follow rule."""

    def __init__(self, cli: ClaudeCli, clock: Clock, env: Env, hub: ViewHub, log: Log, transcripts: Transcripts,
                 changes: Changes, fs: FsReader, followers: Sequence[Mapping[str, Follower]] = (),
                 layer: Layer | None = None, seen: Seen | None = None, notices: Notices | None = None,
                 record: Recorder | None = None):
        """No row until the first poll. `followers` are groups re-rooted side by side, each one follower after the
        other in its order, each named by its panel in `panels.pending` (`model.pending.NAMES`; another name has no
        sign). With no `layer`, no row ever carries a layer's answer. `fs` resolves
        the home once, at the first poll, and a folder under no home once per path (`cwd_shown`, `shown`). `seen`
        judges, at every poll, which question the person has looked at; with None, none ever is.
        `notices` hears every read, with whether it was whole; with None, no event is ever made.
        `record` keeps the app's own sessions (only those are shown) and gives the rows of
        those that were open when the app or the machine stopped; with None, every row is shown."""
        self._cli, self._clock, self._env, self._hub, self._log = cli, clock, env, hub, log  # the outside world
        self._fs, self._homes = fs, None                                     # the disk; the two homes, read once
        self._shown: dict[str, str] = {}                                     # folder → as read, learnt once per path
        self._transcripts, self._changes = transcripts, changes              # the rows' enrichment
        self._groups = tuple(dict(group) for group in followers)            # re-rooted side by side, each in order
        self._followers = tuple(f for group in self._groups for f in group.values())  # every one, for `let_go`
        self._layer, self._said = layer, set()                               # a layer; its failures said
        self._seen, self._notices = seen, notices                            # what was not seen; notifications
        self._record = record                                                # the app's own record
        self._rows: tuple[Row, ...] = ()                                     # the last poll's rows, in order
        self._drawn: tuple[Row, ...] = ()                                    # the record's rows the last poll drew
        self._shown_rows: tuple[Row, ...] = ()                               # both, in order: what the person sees
        self._problem: Problem | None = None                                 # the last poll's problem
        self._held: tuple[str, str | None, str, str | None] | None = None    # (key, name, cwd, session_id) followed
        self._callers: dict[str, str] = {}                                   # row key → the outside caller that started it
        self._first: dict[tuple[str, str], int] = {}                         # ("key"|"sid", name) → the first start seen
        self._visible, self._running = True, False                           # a window is visible; timers set
        self._poll_timer: Timer | None = None                                # the list's timer
        self._counts_timer: Timer | None = None                              # the other rows' counts
        self._lock = asyncio.Lock()                                          # one read of the list at a time
        self._locks = tuple(asyncio.Lock() for _ in self._groups)            # one re-root of a group at a time
        self._epoch = 0                                                      # moved by `let_go`: a re-root under way stops
        self._pending = Pending(hub)                                         # `panels.pending`: the signs
        self._soon: set[asyncio.Task] = set()                                # re-roots of `follow_soon`; the first counts
        self._listeners: list = []                                           # told the selected row after each poll
        self._moved: list = []                                               # told the row the followers moved to
        self._pushed = lambda problem: problem                               # what `rows_problem` shows (a verdict's seam)
        self._diff_seen: DiffSeen | None = None                              # the Diff numbers once seen; None: never
        self._ready: ReadyMarks | None = None                                # «ready» marks; None: no row is ever ready

    def start(self) -> None:
        """Poll on the clock (`clock.every`), every `poll_visible_s` while a window is visible or the setting `notify`
        is not `off`, and `poll_hidden_s` otherwise (`model.settings.poll_interval`); the other rows'
        counts on `COUNTS_TICK_S`. The launcher polls once before (`poll_once`), so the first timed poll comes one
        interval later. The counts' first run starts at once, in a task nobody waits for (the start is not slowed),
        so that a pick in the first seconds finds the rows' transcripts read; the tick's runs follow as before."""
        self.stop()                                                          # never two series
        self._running = True                                                 # `set_visible` may reschedule
        self._poll_timer = self._clock.every(self._interval(), self.poll_once)  # the list
        self._counts_timer = self._clock.every(COUNTS_TICK_S, self._refresh_counts)  # the others' counts
        self._keep(asyncio.get_running_loop().create_task(self._refresh_counts()))  # their first run, now

    def stop(self) -> None:
        """Cancel the timers, the re-roots `follow_soon` started and the counts' first run. No session is touched."""
        for timer in (self._poll_timer, self._counts_timer):                 # both series
            if timer is not None:                                            # set
                timer.cancel()                                               # withdrawn
        self._poll_timer = self._counts_timer = None                         # none pending
        for task in list(self._soon):                                        # a re-root, or the first counts, under way
            task.cancel()                                                    # ended with the backend
        self._running = False                                                # `set_visible` schedules nothing

    async def poll_once(self) -> None:
        """One read of the list: `cli.list_raw(home)`, each entry through `model.session.row_from_entry` (its
        raw `state`, `status`, `waitingFor` and the entry itself stay on the row), enriched with
        `transcripts.has_prompt`, `changes.counts`, the caller that started it and the layer's `state`, given the
        start first seen for it, merged into the app's record (`Recorder.merge`), the own
        rows judged by `Seen.judge`, ordered by `order_rows`, pushed as `rows` (own rows only),
        `need_you` and `panels.folders`. A failed list or a changed shape (`CliError`, `EntryShapeError`) is pushed
        raw as `rows_problem`, never as an empty list; a failing layer is logged and leaves the rows intact. The
        record's lost sessions are drawn beside the rows (`shown_rows`), never in `rows`. Then `follow`; the
        selected row's transcripts are read again."""
        async with self._lock:                                               # a caller's poll waits for a running one
            await self._read()                                               # then reads afresh
        held = self._held                                                    # who the followers were rooted on
        await self.follow()                                                  # the follow rule
        row = self._selected()                                               # the selected row, as just read
        if row is not None and self._held == held:                           # not re-rooted: still read what was added
            await self._transcripts.refresh(row)                             # the strip and the artifacts stay live
        for listener in self._listeners:                                     # the terminal follows its process
            await listener(row)                                              # the selected row as listed now

    def rows(self) -> tuple[Row, ...]:
        """The rows of the last poll, in order: every session Claude Code lists, own or not,
        never a row of the app's record (a launch's «before», the bring's and the wake's steps, the cap, a delete's
        check, the control endpoint's caller read this; a command that takes a session reads own rows only)."""
        return self._rows                                                    # what was read; nothing when it failed

    def shown(self, cwd: str) -> str:
        """A folder as the person reads it (`~/…`), as a read learnt it; as written when none did."""
        return self._shown.get(cwd, cwd)                                     # learnt once per path

    def adopted(self, row: Row) -> None:
        """The person adopted `row`: the state it has now raises no notification."""
        if self._notices is not None:                                        # desktop notifications
            self._notices.known([row])                                       # its words now, as the last poll's

    def shown_rows(self) -> tuple[Row, ...]:
        """What the person sees: the rows of the last poll but the hidden ones and the record's
        drawn rows (`Row.recorded`), in order: what is pushed, what `select` looks a key up in, what the panels follow."""
        return self._shown_rows                                              # the listed and the drawn

    async def load_record(self) -> None:
        """The record the last run kept (`Recorder.load`), read once at start before the first poll; or nothing."""
        if self._record is not None:                                         # built with one
            await self._record.load()                                        # `record.json`

    async def hide(self, session_id: str | None) -> None:
        """An accepted delete hides its conversation's entry (`Recorder.hide`); or nothing."""
        if self._record is not None:                                         # built with one
            await self._record.hide(session_id)                              # never drawn asleep again

    @property
    def record(self) -> Recorder | None:
        """The app's own record, or None: what `hide`, `restore`, `rename` and `history` act on."""
        return self._record                                                  # as built

    def problem(self) -> Problem | None:
        """The last poll's problem: the list failed or changed shape (`rows_problem`), or None."""
        return self._problem                                                 # as pushed

    async def follow(self) -> None:
        """The follow rule: take the selected row's `name`, `cwd` and `session_id` from the
        last poll, never from what was held; when any changed, or the row is another one or gone, call every
        follower's `follow(row)` so that title, tree, diff and transcript readers are re-rooted. A follower that
        fails is logged; the others are still re-rooted.

        The groups run side by side, each under a lock of its own (never the list's: a click's re-root does not wait
        for a read of the list; a pick after a pick waits only for the old group that holds the same lock), so that
        the tree never waits for a transcript's read. The selection is read once, at the call, so the last selection
        wins; a `let_go` meanwhile stops each group before its next follower. While a session row's followers read,
        `panels.pending` names their panels (`usecases.pending`): each name leaves when its follower returns or
        raises."""
        await self._follow(None)                                             # no sign begun before the call

    def let_go(self) -> None:
        """The selection is moving: every follower forgets its row and pushes its empty shape at
        once (Files, the Diff tab, the Artifacts and the strip empty), the file pane's panel goes with them, no
        panel is pending any more, and nothing is held, so that the next `follow` re-roots whatever is selected then
        (A → B → A included). Synchronous, no read: the caller moves the view right after, with no await between."""
        self._epoch += 1                                                     # a re-root under way stops
        for follower in self._followers:                                     # worktrees, tree, transcripts, changes
            try:
                follower.let_go()                                            # emptied at once
            except Exception as error:                                       # noqa: BLE001 — one failing follower
                self._log.event("follow.failed", name=type(follower).__name__,  # must not keep the others' panels
                                error=f"{type(error).__name__}: {error}")    # said, not hidden
        self._hub.put("panels.file", None)                                   # the view's `select` closes the file too
        self._pending.clear()                                                # no sign; a late end ends nothing
        self._held = None                                                    # nothing held: the next follow re-roots

    def follow_soon(self) -> asyncio.Task:
        """`follow` in a task of its own, kept until it ends and cancelled by `stop`; returned, so that a caller (a
        test) can await it. `select` and a start never await it: the selection does not wait for the reads. When the
        selected row is a session row the follow will root (not the row held already), its panels are named pending
        at once, in the caller's own step: the page never gets the new selection with emptied panels and no sign."""
        row = self._selected()                                               # as listed or drawn now
        roots = row is not None and _held_of(row) != self._held              # a follow will re-root it
        begun = self._pending.begin() if roots else None                     # the signs, from this step on
        return self._keep(asyncio.get_running_loop().create_task(self._follow(begun)))  # the re-root, in the background

    async def _follow(self, begun: int | None) -> None:
        """`follow`, given the token of the signs `follow_soon` began for it (or None): a follow that roots nothing
        ends them (no follower would); one that roots a session row begins them again, then runs the groups."""
        epoch, row = self._epoch, self._selected()                           # the generation served; the row now
        held = None if row is None else _held_of(row)                        # what roots the followers
        if held == self._held:                                               # nothing moved
            self._pending.end_all(begun)                                     # its signs, unless a newer begin took over
            return                                                           # the followers stay as they are
        self._held = held                                                    # from now on
        for told in self._moved:                                             # the selection moved (the filter's folder)
            told(row)                                                        # the row now selected, or None
        self._put_folders()                                                  # the panel's first folder, at once
        token = None if row is None else self._pending.begin()               # a session row: its signs, anew
        if row is None:                                                      # nothing selected, or not shown now
            self._pending.clear()                                            # no sign
        await asyncio.gather(*(self._group(group, lock, row, epoch, token)  # side by side
                               for group, lock in zip(self._groups, self._locks)))

    async def _group(self, group: Mapping[str, Follower], lock: asyncio.Lock, row: Row | None, epoch: int,
                     token: int | None) -> None:
        """One group's followers, one after the other under the group's lock; the generation checked before each
        (a `let_go` meanwhile stops it). Each follower's panel leaves `panels.pending` when it returns or raises."""
        async with lock:                                                     # this group's re-roots never interleave
            for name, follower in group.items():                             # in the group's order
                if epoch != self._epoch:                                     # the selection moved on meanwhile
                    return                                                   # the next re-root takes it (token stale)
                try:
                    await follower.follow(row)                               # re-rooted, or emptied with None
                except Exception as error:                                   # noqa: BLE001 — one failing follower
                    self._log.event("follow.failed", name=type(follower).__name__,  # must not stop the others
                                    error=f"{type(error).__name__}: {error}")  # said, not hidden
                finally:                                                     # read, failed or cancelled
                    if token is not None:                                    # a session row's re-root
                        self._pending.end(name, token)                       # its sign goes

    def _keep(self, task: asyncio.Task) -> asyncio.Task:
        """Keep `task` until it ends (cancelled by `stop`), and return it."""
        self._soon.add(task)                                                 # kept: not collected mid-way
        task.add_done_callback(self._soon.discard)                           # forgotten once it ended
        return task                                                          # for a caller

    async def folders_matching(self, typed: str) -> FolderMatchState:
        """The «another folder» field's answer: `usecases.folders` given this
        reader, the home as the environment gives it, read at the call (the homes `learn_shown` keeps are None until a
        list was read), and the folders the last poll's rows run in (`model.used.used_folders`, as the list writes
        them). Here only so that neither the launcher nor the table's `Deps` changes."""
        used = used_folders(self._rows, self._shown)                         # their one order, as read
        return await folders_matching(self._fs, str(self._env.home()), typed, used)  # one delegation

    def set_visible(self, visible: bool) -> None:
        """A page reported whether any window is visible: the poll takes the interval `model.settings.poll_interval`
        gives (the slow one only while hidden with `notify` `off`; a change of `notify` applies here, at
        the next change of visibility). Turning visible polls at once, so that what the person sees is fresh."""
        if visible == self._visible:                                         # nothing changed
            return                                                           # the series goes on
        self._visible = visible                                              # the new interval
        if not self._running:                                                # not started (tests, the start itself)
            return                                                           # nothing to reschedule
        self._poll_timer.cancel()                                            # the old series
        self._poll_timer = self._clock.every(self._interval(), self.poll_once)  # the new one
        if visible:                                                          # the person looks again
            self._clock.call_later(0, self.poll_once)                        # fresh rows now

    def use_layer(self, layer: Layer | None) -> None:
        """Take an optional layer, or None: the seam's call at start, once the settings are loaded."""
        self._layer = layer                                                  # from the next poll on

    def use_pushed_problem(self, given) -> None:
        """Push `given(problem)` as `rows_problem` (a verdict in its place); `problem()` keeps the read's own."""
        self._pushed = given                                                 # from the next push on

    def use_diff_seen(self, diff_seen: DiffSeen | None) -> None:
        """Take the Diff numbers once seen (`usecases/diff_seen`): every push of the rows carries `counts_seen`."""
        self._diff_seen = diff_seen                                          # from the next push on

    def use_ready(self, ready: ReadyMarks | None) -> None:
        """Take the «ready» marks (`usecases/ready_mark`): every read is handed to them, every push of the rows stamped."""
        self._ready = ready                                                  # from the next read on

    def put_rows(self) -> None:
        """Push the last poll's rows again, nothing read: the `tab` and `select` commands' call, so that the Diff
        numbers go (or come back) at once rather than at the next poll."""
        self._put_rows(whole=False)                                          # the listing as the last read gave it

    def order_again(self) -> None:
        """The shown rows ordered again from the last poll's rows and pushed, nothing read (`pin`'s call: a pin
        moves its row at once, never through a read of the list, which can fail; and a «ready» mark cleared by a look,
        the launcher's)."""
        self._shown_rows = self._ordered(self._rows, self._drawn)            # the pins as the record holds them now
        self._put_rows(whole=False)                                          # the listing as the last read gave it

    def _ordered(self, rows: Sequence[Row], drawn: Sequence[Row]) -> tuple[Row, ...]:
        """The rows the person sees, in order: `order_rows`, then the pinned ones first (`model.pin.pinned_first`); the
        listed ones stamped with the «ready» marks (`ReadyMarks.stamp`): the one place the shown rows are made."""
        pins = {} if self._record is None else self._record.pins()          # none without a record
        listed = visible(self._record, rows)                                 # none hidden
        listed = listed if self._ready is None else self._ready.stamp(listed)  # «ready» on the rows that are
        return pinned_first(order_rows((*listed, *drawn)), pins)             # the record's rows beside them

    def on_selected(self, listener) -> None:
        """Be told, after every poll, the selected row as listed (or None): an `async (row) -> None`."""
        self._listeners.append(listener)                                     # called in order

    def on_moved(self, listener) -> None:
        """Be told, at once, each time the selection moves to another row (or none): a `(row) -> None`."""
        self._moved.append(listener)                                         # called in order

    def set_caller(self, key: str, caller: str) -> None:
        """Remember that the row `key` was started by an outside caller, so that the window shows it."""
        self._callers[key] = caller                                          # kept for the backend's life

    def _selected(self) -> Row | None:
        """The selected row of the last poll, listed or drawn, or None (none selected, or not shown now)."""
        key = self._hub.view.selected                                        # the shared view's selection
        return next((r for r in self._shown_rows if r.key == key), None) if key else None  # by its key

    def _interval(self) -> float:
        """The poll's interval now: `model.settings.poll_interval` of the settings as pushed by `usecases.settings` and
        of the windows' visibility; decided there."""
        return poll_interval(self._hub.state()["settings"]["values"], self._visible)  # the settings as they are now

    async def _read(self) -> None:
        """Read the list once and publish what was read, or the problem."""
        try:
            entries = await self._cli.list_raw(str(self._env.app_dirs().home))  # every session, whoever started it
        except CliError as error:                                            # failed, timed out, or not an array
            self._log.event("list.failed", error=str(error))                 # the message names the line, not a prompt
            self._publish((), list_problem(error, RAW_MAX_CHARS), self._drawn_rows((), False))  # none shown as true
            return                                                           # done
        rows, bad = [], []                                                   # parsed rows; misshapen entries
        for entry in entries:                                                # each entry, as written
            try:
                rows.append(row_from_entry(entry))                           # raw values kept
            except EntryShapeError as error:                                 # a changed shape
                bad.append(error)                                            # shown, never dropped in silence
        installed = await self._cli.installed_program()                      # once a read: what a run would start
        enriched = [await self._enrich(row, installed) for row in rows]      # prompt, counts, caller, layer, behind
        placed = [self._first_start(row) for row in enriched]                # where each row stays (rows never move)
        if self._record is not None:                                         # the own sessions recorded
            await self._record.merge(placed, whole=not bad)                  # after the placing
        if self._seen is not None:                                           # «needs you» is what was not seen
            placed = await self._judged(placed, whole=not bad)               # own rows only; no mark dropped if misshapen
        if self._notices is not None and self._record is not None:           # a row the record showed on its own
            self._notices.known([row for row in placed if row.key in self._record.revealed()])  # notifies nothing now
        drawn = self._drawn_rows(placed, not bad)                            # what was open when the app stopped
        self._homes = await learn_shown(self._fs, self._env, self._homes, self._shown, [*placed, *drawn])  # as read
        followed = None if bad else self._followed(placed)                   # a whole read only
        if followed is not None:                                             # read and moved with no await between
            old = self._hub.view.selected                                    # the key it leaves
            self._hub.apply(lambda view: follow_row(view, followed))         # the conversation's new key, tab and file kept
            if self._diff_seen is not None:                                  # the Diff numbers once seen
                self._diff_seen.moved(old, followed)                         # its mark goes with it
        self._publish(order_rows(placed), shape_problem(bad, len(entries), RAW_MAX_CHARS) if bad else None, drawn)

    async def _judged(self, rows: Sequence[Row], whole: bool) -> list[Row]:
        """`Seen.judge` over the own rows only (`seen.json` holds no key of a session not
        own), after this read's merge (a row claimed by it is judged at once); the others as read."""
        own = [row for row in rows if self._record is None or self._record.owns(row)]  # the app's own
        judged = {row.key: row for row in await self._seen.judge(own, whole)}  # marks and waits
        return [judged.get(row.key, row) for row in rows]                    # in the order given

    def _drawn_rows(self, rows: Sequence[Row], whole: bool) -> tuple[Row, ...]:
        """The record's rows drawn beside `rows` (`Recorder.drawn`: after a read that was not whole, none it did not
        draw at the last whole read); none with no record."""
        return () if self._record is None else self._record.drawn(rows, whole)  # the record's asleep rows

    def _followed(self, rows: Sequence[Row]) -> str | None:
        """Where the selection follows its conversation after a whole read: a `sid:` key to its background row
        (`followed_key`), or a drawn row's key to the row its conversation is listed under now
        (`followed_conversation`)."""
        selected = self._hub.view.selected                                   # read now, moved with no await between
        drawn = {row.key: row.session_id for row in self._drawn}             # the last poll's drawn rows
        return followed_key(rows, selected) or followed_conversation(rows, selected, drawn)  # either, or None

    def _first_start(self, row: Row) -> Row:
        """`row` with the start first seen for it («Rows never move»), looked up by its key and by its
        conversation (`session_id`): either hit keeps the first start, the key's first, and both are then recorded (a
        background row's key is its id; its `session_id` changes on `/clear` and on a branch; a restart may change
        the id). Kept in memory for the backend's life; nothing prunes it. A row this run has not placed yet takes the
        start an earlier run placed it by, from the app's record (rows never move across restarts)."""
        names = [("key", row.key)] + ([("sid", row.session_id)] if row.session_id else [])  # its two names
        first = next((self._first[n] for n in names if n in self._first), None)  # kept by this run
        if first is None and self._record is not None:                       # an earlier run's, by the record
            first = self._record.first_start(row.key, row.session_id)        # its key first, then its conversation
        first = row.started_at if first is None else first                   # or as listed now
        for name in names:                                                   # both, from now on
            self._first[name] = first                                        # the first start seen
        return replace(row, first_started_at=first)                          # placed by it

    async def _enrich(self, row: Row, installed: str | None) -> Row:
        """The row with what the list does not say: whether it has had a prompt (only where it decides the
        words: blocked with nothing named), its counts, its outside caller, the layer's answer, and whether its
        process runs an older Claude Code than `installed` (`model.behind`: one link read, a background row with a
        pid only; a restart is what updates it, and only a background row has one)."""
        first_wait = row.state == "blocked" and row.waiting_for is None      # the one case a prompt decides
        has_prompt = await self._transcripts.has_prompt(row) if first_wait else None  # None reads as «a prompt»
        live = row.kind == "background" and row.pid is not None              # a process of its own to read
        running = await self._fs.program_of(row.pid) if live and installed else None  # its program, as linked
        return replace(row, has_prompt=has_prompt, counts=self._changes.counts(row),  # the first group's sums
                       caller=self._callers.get(row.key), layer=await self._layer_state(row),
                       behind=behind(running, installed))                    # the words, or ""

    async def _layer_state(self, row: Row) -> Mapping[str, object] | None:
        """The layer's answer for one row (`layer_seam.row_answer`: as given, or `{"failed": True}` alone, the rest of
        the row intact, said once per row and type); with no layer, None on every row."""
        return None if self._layer is None else await row_answer(self._layer, row, self._log, self._said)

    def _publish(self, rows: tuple[Row, ...], problem: Problem | None, drawn: Sequence[Row] = ()) -> None:
        """Keep and push what one poll read: the rows (each with how long it waited, on the wall clock) and the drawn
        rows of the record beside them, in order, «n need you», the oldest wait, the
        folders' table, the problem; then the notifications' events of this read (`Notices.poll`, whole when there is
        no problem). Only the listed rows count, notify and carry a conversation."""
        self._rows, self._problem = rows, problem                            # the last poll's
        if self._ready is not None:                                          # the «ready» marks, as read
            self._ready.read(visible(self._record, rows), whole=problem is None)  # set or cleared at a whole read
        self._drawn, self._shown_rows = tuple(drawn), self._ordered(rows, drawn)  # none hidden; the pinned first
        self._transcripts.carry(rows)                                        # each row's conversation, remembered
        now = self._clock.now()                                              # the wall clock
        self._put_rows(whole=problem is None)                                # every row the person sees
        self._hub.put("need_you", sum(1 for row in visible(self._record, rows) if state_words(row).orange))  # orange
        since = [row.waiting_since for row in visible(self._record, rows) if row.waiting_since is not None]  # waits
        self._hub.put("waited", waited_words(now - min(since)) if since else "")  # the oldest, in words
        self._put_folders()                                                  # the new-session panel's table
        self._hub.put("rows_problem", self._pushed(problem))                 # None when all was read; a verdict
        if self._notices is not None:                                        # desktop notifications
            self._notices.poll(visible(self._record, rows), whole=problem is None)  # whole only; none hidden

    def _put_rows(self, whole: bool) -> None:
        """Push `rows`: the shown rows in order, each with `counts_seen` (`DiffSeen.apply`; `whole` False keeps the
        last whole read's listing for the marks it drops) and how long it waited, on the wall clock."""
        rows = self._shown_rows if self._diff_seen is None else self._diff_seen.apply(self._shown_rows, whole)  # seen
        shown, now = self._shown.get, self._clock.now()                      # a folder as read; the wall clock
        pins = {} if self._record is None else self._record.pins()          # whether each row is pinned
        self._hub.put("rows", [with_pin(row_state(row, n, shown(row.cwd, row.cwd), now), is_pinned(row, pins))
                               for n, row in enumerate(rows, 1)])            # each row, and its pin

    def _put_folders(self) -> None:
        """`panels.folders` from the last poll's rows, the selected session's folder first and pre-chosen:
        at every poll, and by `follow` as soon as it sees the selection moved, so that the new-session panel never
        pre-chooses the previous session's folder. No read."""
        shown, first = self._shown.get, getattr(self._selected(), "cwd", None)  # a folder as read; the selected one
        self._hub.put("panels.folders", [FolderState(path=f.path, sessions=f.sessions, shown=shown(f.path, f.path))
                                         for f in folder_counts(visible(self._record, self._rows), first)])  # C

    async def _refresh_counts(self) -> None:
        """The other rows' counts (the selected row's follow the watcher)."""
        selected = self._hub.view.selected                                   # its counts follow its watcher
        for row in visible(self._record, self._rows):                        # every own session shown
            if row.key != selected:                                          # the others
                await self._changes.refresh(row)                             # one bounded status call each
