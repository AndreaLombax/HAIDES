"""The app's own record of its own sessions («Like an IDE»: only the sessions started in the app or opened
into it): what was open when the app or the machine stopped
comes back in the list, asleep, at its place.

The rules are `model/record`'s; this module holds the record for the backend's life and asks the outside world:
`record.json` (`adapters/record_store`, read once at `load`, written when `model.record.due` says so, off the loop),
the clock (every instant, and the stamp of a file set aside), and the disk through the transcript reader (whether a
conversation's file is still there: at the first whole read after the start and once an hour on the app's clock,
never at every poll). A disk that refuses is logged and the record kept in memory: the list never fails for it.
Nothing of a conversation's content is kept or logged.

Which listed rows with no entry become own at a whole read is the claim policy the record is given (`model.own.Policy`;
the real composition gives `model.own.claimed`, the fakes `tests/fakes/own.all_but`); the app's own marks (a launch's
rows, a resume's copy, an adopted session) are `mark`; a launch that found no row leaves a `claim`; Claude Code's agent
view opened in the pane leaves its own (`claim_view`, `model.own.view_claimed`), applied beside the policy. A file written
before the own rule (version 1) is brought over at `load` (`model.own.brought_over`) and version 2 written at once,
before the first read of the list; the log says how many stayed and how many went, never a name.

A fork of an own session (`model.fork`) that arrives while the app runs is own too, labelled `<its parent's shown
name> - Fork`, when a source of the forks' job files is given (`use_forks`; none: no fork joins). At a whole read every
job file still to be read is read first, in ONE hop off the loop; then the policy's, the view's and the fork's claims,
the merge and the labels run with no await between them. Kept in memory for the run, never written: when a whole read
first listed each background row, and what each job file read whole said.

One writer: one backend per person.
"""
from __future__ import annotations

import asyncio                                                               # one write at a time
from dataclasses import replace                                              # a record with its folder
from typing import Awaitable, Callable, Collection, Sequence                 # the rows of a read; a resolver

from ade.adapters.clock import Clock                                         # every instant; the hour of a prune
from ade.adapters.env import Env                                             # the config folder the check reads
from ade.adapters.fork_source import ForkSource                              # the forks' job files
from ade.adapters.log import Log                                             # what could not be read or kept
from ade.adapters.record_store import RecordStore                            # `record.json`
from ade.adapters.transcript_reader import TranscriptReader                  # whether a conversation's file is there
from ade.model import record as rules                                        # the record's rules
from ade.model.fork import JobFile, first_listed, fork_candidates, fork_claimed, fork_labelled  # a fork's rules
from ade.model.own import (CLAIM_S, LaunchClaim, Policy, ViewClaim, brought_over, claimed, claims_left,  # own
                           view_claimed)
from ade.model.history_state import HiddenState, hidden_state                # the history's rows
from ade.model.record import OPEN, Entry, Record                             # an entry's state; an entry; the record
from ade.model.resumable import ResumeListState                              # a folder's past conversations
from ade.model.session import Row                                            # a row, read or drawn
from ade.model.transcript import first_prompt, split_complete_lines         # a first prompt's opening words
from ade.usecases.resumable import listing                                   # the panel's past conversations, read

PRUNE_EVERY_S = 3600.0                                                       # a prune at the start, then hourly


class Recorder:
    """The record (`model.record.Record`), what was last written, and the drawn conversations of the last whole read."""

    def __init__(self, store: RecordStore | None, reader: TranscriptReader, env: Env, clock: Clock, log: Log,
                 claim: Policy = claimed):
        """Nothing recorded until `load`; with no `store` the record lives as long as the backend. `claim` says which
        listed rows with no entry become own at a whole read."""
        self._store, self._reader, self._env = store, reader, env            # the file; the disk; the config folder
        self._clock, self._log, self._claim = clock, log, claim              # the instants; events; the policy
        self._claims: tuple[LaunchClaim, ...] = ()                           # launches that found no row
        self._record = Record(None, {})                                      # nothing yet
        self._written: Record | None = None                                  # as last written or read; None: unknown
        self._written_at: float | None = None                                # when this run wrote it; None: never
        self._writable = False                                               # True once `load` read the file (or none)
        self._first = True                                                   # no whole read merged since the start
        self._drawn: frozenset[str] | None = None                            # conversations the last whole read drew
        self._revealed: frozenset[str] = frozenset()                         # keys the last merge showed again
        self._whole: tuple[frozenset[str], frozenset[str]] | None = None     # the last whole read: keys, those stopped
        self._view: ViewClaim | None = None                                  # the agent view's claim; None: none
        self._viewing: Callable[[], bool] = lambda: False                    # whether that view is still open
        self._view_keys: tuple[str, ...] = ()                                # the keys that claim took, in order
        self._kept_view: tuple = (None, self._viewing, ())                   # the claim before the last `claim_view`
        self._pruned_at: float | None = None                                 # monotonic; None: not since the start
        self._writing = asyncio.Lock()                                       # one write at a time
        self._forks: ForkSource | None = None                                # the forks' job files; None: no fork joins
        self._listed: dict[str, float | None] = {}                           # background key → first listed (monotonic)
        self._files: dict[str, JobFile] = {}                                 # short id → its job file, read whole

    async def load(self) -> None:
        """The record the last run kept, read once at start (before the first read of the list). A file that cannot
        be read is set aside under the stamp of `clock.now()` and the app starts with an empty record, said once in the
        log; a rename the system refuses leaves the file alone and nothing is written over it. A record with no folder
        takes the config folder read now."""
        folder = str(self._env.config_dir())                                 # where Claude Code keeps its files
        if self._store is None:                                              # kept in memory only
            self._record = Record(folder, {})                                # empty, under this folder
            return                                                           # nothing to read
        try:
            read = await self._store.read(rules.stamp(self._clock.now()))    # in a worker thread
        except OSError as error:                                             # damaged and could not be set aside
            self._writable = False                                           # never written over
            self._log.event("record.unreadable", error=f"{type(error).__name__}: {error}")  # said once
            self._record = Record(folder, {})                                # an empty record in memory
            return                                                           # nothing else
        if read.set_aside is not None:                                       # damaged: renamed, not overwritten
            self._log.event("record.unreadable", error=read.set_aside)       # said once, with its new name
        self._written, self._writable = read.record, True                    # what the disk holds now; ours to write
        self._record = read.record if read.record.folder else replace(read.record, folder=folder)  # a new one's folder
        if read.v1_copy is not None:                                         # written before the own rule
            await self._bring_over(read.v1_copy)                             # brought over, version 2 written now

    async def _bring_over(self, copy: str) -> None:
        """A version 1 record brought over (`model.own.brought_over`), how many stayed and went logged (never a
        name), and written at once, before the first read: a crash before that read cannot bring it over twice."""
        before = len(self._record.entries)                                   # every conversation it saw listed
        self._record = brought_over(self._record)                            # background sessions stay
        stayed = len(self._record.entries)                                   # how many
        self._log.event("record.brought_over", reason=f"{stayed} stayed, {before - stayed} went", path=copy)  # no name
        await self._save()                                                   # due: entries gone, the bring-over set

    async def merge(self, rows: Sequence[Row], whole: bool) -> None:
        """One read of the list merged (`model.record.merge`; `rows` as placed, `whole` False for a read that failed
        or dropped a misshapen entry: nothing changes). A whole read reads the forks' job files first (`_read_forks`,
        its one await before the merge), then claims and merges with no await between, each claimed fork labelled
        before the merge returns; then, at the first whole read and once an hour, the prune; then the write, when due."""
        now, own, view, forks = self._clock.now(), frozenset(), frozenset(), {}  # this read's wall clock; claimed
        if whole:                                                            # only a whole read claims
            at = self._clock.monotonic()                                     # a launch's claim's clock
            await self._read_forks(rows, at)                                 # the job files first: the one await
            own = self._claim(self._record, rows, self._claims, at)          # the policy's rows
            view = self._view_claimed(rows, at) - own                        # the agent view's, beside the policy's
            forks = self._fork_claimed(rows, at, own | view)                 # an own session's forks, beside both
            self._view_keys += tuple(sorted(view - set(self._view_keys)))    # in the order they were taken
            self._claims = claims_left(self._claims, rows, at)               # used or past: gone
            self._whole = _baseline(rows)                                    # what the next view's claim starts from
        before, claimed = self._record, own | view | frozenset(forks)        # what the merge starts from; all claims
        self._record = rules.merge(self._record, rows, now, whole, self._first, claimed)  # the states, the fields
        self._record = fork_labelled(self._record, rows, forks)              # each fork's label, in the same merge
        self._revealed = rules.reopened(before, self._record) | view | frozenset(forks)  # and the forks'
        if whole:                                                            # a read that proves something
            self._first = False                                              # every later one sees what leaves
            if self._pruned_at is None or self._clock.monotonic() - self._pruned_at >= PRUNE_EVERY_S:  # due
                await self.prune()                                           # at the start, then hourly
        await self._save()                                                   # when due

    def revealed(self) -> frozenset[str]:
        """The keys of the rows the last merge made visible on its own: a session the person hid that runs again
        (`model.record.reopened`), those the agent view's claim took (not a launch's), and the forks it claimed. Their
        state at that read is taken as known (`Notices.known`), so it notifies nothing; empty after a read that was not
        whole."""
        return self._revealed                                                # as the last merge left it

    def use_forks(self, source: ForkSource | None) -> None:
        """Take the source of the forks' job files (`adapters.fork_source`), or None: from the next whole read, a fork
        of an own session that arrives while the app runs is own, labelled (`model.fork`); with none, no fork joins
        and the record behaves as without this rule. The composition's one call (`launcher`)."""
        self._forks = source                                                 # read at every whole read

    async def _read_forks(self, rows: Sequence[Row], at: float) -> None:
        """Before any claim of a whole read (`at`, monotonic): each background row's first listing kept
        (`model.fork.first_listed`), what is kept for a row or a short id no longer listed dropped, then the job files
        of the candidates not read whole yet, in ONE hop off the loop; a file not read whole is kept as nothing."""
        if self._forks is None:                                              # the rule is off
            return                                                           # nothing read, nothing kept
        self._listed = first_listed(self._listed, rows, self._first, at)     # arrivals; the first read's are old
        ids = {row.id for row in rows if row.id}                             # the short ids listed now
        self._files = {i: said for i, said in self._files.items() if i in ids}  # the rest dropped
        wanted = sorted({row.id for row in fork_candidates(self._record, rows, self._listed, at)
                         if row.id and row.id not in self._files})           # candidates still to be read
        if not wanted:                                                       # none: no hop at all
            return                                                           # as without the rule
        source = self._forks                                                 # the same one in the thread
        said = await asyncio.to_thread(lambda: {i: source.parent(i) for i in wanted})  # every file, one hop
        self._files.update({i: s for i, s in said.items() if s is not None})  # read whole: never again this run

    def _fork_claimed(self, rows: Sequence[Row], at: float, taken: frozenset[str]) -> dict[str, str]:
        """The forks this whole read claims (`model.fork.fork_claimed`, on the record as it is now), each with its
        parent; none that the policy or the view took (`taken`), none with the rule off."""
        if self._forks is None:                                              # no source given
            return {}                                                        # no fork joins
        found = fork_claimed(self._record, rows, self._files, self._listed, at)  # key → parent
        return {key: parent for key, parent in found.items() if key not in taken}  # theirs stay theirs

    def claim_view(self, viewing: Callable[[], bool]) -> None:
        """Claude Code's agent view opened in the pane: from the next whole read, the rows it dispatches or resumes
        are own (`model.own.view_claimed`), against the last whole read merged before now (with none since the start,
        the claim's first whole read is its baseline and claims nothing). `viewing` says whether the view is still
        open, read at every whole read: the first that finds it closed starts the claim's `model.own.CLAIM_S`. A
        second view replaces the claim; it lives in memory only."""
        self._kept_view = (self._view, self._viewing, self._view_keys)       # for a view that does not open
        self._view = ViewClaim(*self._whole) if self._whole is not None else ViewClaim(None)  # its baseline, or none
        self._viewing, self._view_keys = viewing, ()                         # asked at every whole read; none taken

    def withdraw_view(self) -> None:
        """The view the last `claim_view` was for did not open: the claim before it is back, as it was."""
        self._view, self._viewing, self._view_keys = self._kept_view         # nothing of the withdrawn one stays

    def baseline_known(self) -> bool:
        """Whether a whole read was merged since the start: a view's claim opened now has its baseline."""
        return self._whole is not None                                       # the last whole read, if any

    def claimed_since_view(self) -> tuple[str, ...]:
        """The keys the agent view's claim (the last `claim_view`) took so far, in the order they were taken."""
        return self._view_keys                                               # as merged

    def _view_claimed(self, rows: Sequence[Row], at: float) -> frozenset[str]:
        """The keys the agent view's claim takes at this whole read (`at`, monotonic): its end heard (idempotent),
        its baseline set by this read when it had none (then nothing is taken), the claim dropped once its time is up."""
        view = self._view                                                    # the claim, if any
        if view is None:                                                     # no view opened, or its time is up
            return frozenset()                                               # nothing
        if view.until is None and not self._viewing():                       # the view ended since the last read
            view = replace(view, until=at + CLAIM_S)                         # sixty seconds from now, once
        if view.known is None:                                               # no whole read before the view
            self._view = ViewClaim(*_baseline(rows), until=view.until)       # this one is its baseline
            return frozenset()                                               # it claims nothing
        self._view = None if view.until is not None and at > view.until else view  # past its time: gone
        return view_claimed(view, self._record, rows, at)                    # dispatched or resumed from the view

    def drawn(self, rows: Sequence[Row], whole: bool) -> tuple[Row, ...]:
        """The rows drawn beside `rows` (`model.record.drawn`, as `model.record.as_row`): after a read that was not
        whole, only those the last whole read drew too (none before the first)."""
        entries = rules.drawn(self._record, rows)                            # lost, and not listed
        if whole:                                                            # this read decides
            self._drawn = frozenset(e.session_id for e in entries)           # for the reads that cannot
        else:                                                                # a failed or misshapen read
            entries = tuple(e for e in entries if self._drawn is not None and e.session_id in self._drawn)  # no new one
        return tuple(rules.as_row(e) for e in entries)                       # rows, asleep

    def first_start(self, key: str, session_id: str | None) -> int | None:
        """The start a row was placed by at an earlier start of the app (`model.record.first_start`), or None."""
        return rules.first_start(self._record, key, session_id)              # by its key, then its conversation

    async def hide(self, session_id: str | None) -> None:
        """An accepted delete hides its conversation's entry (`model.record.hidden`), written when due."""
        if session_id:                                                       # a row keyed by its pid has none
            self._record = rules.hidden(self._record, session_id, self._clock.now())  # hidden now
            await self._save()                                               # a state changed: due

    def visible(self, rows: Sequence[Row]) -> tuple[Row, ...]:
        """The rows the person sees (`model.record.visible_rows`): a row not own and
        a hidden conversation's left out, each other with its label."""
        return rules.visible_rows(self._record, rows)                        # drawn, counted, notified

    def owns(self, row: Row) -> bool:
        """Whether `row` is the app's own (`model.record.owns`): an entry of any state, a pending key, a drawn row."""
        return rules.owns(self._record, row)                                 # as held now

    async def mark(self, rows: Sequence[Row]) -> None:
        """Rows the app itself produced, or was asked to adopt, made own now (`model.record.marked`), written at once."""
        self._record = rules.marked(self._record, rows, self._clock.now())   # an entry, or a pending key
        await self._save()                                                   # an entry added: due

    def claim(self, cwd: str, known: Sequence[str]) -> None:
        """A launch in `cwd` that listed no new row: for `model.own.CLAIM_S` of the app's clock, the first whole read
        that lists new background rows there (keys not in `known`) makes them own."""
        until = self._clock.monotonic() + CLAIM_S                            # sixty seconds from now
        self._claims += (LaunchClaim(cwd, until, frozenset(known)),)         # beside any other

    def entry(self, session_id: str) -> Entry | None:
        """The conversation's entry, or None."""
        return self._record.entries.get(session_id)                          # as held now

    def hidden(self) -> tuple[Entry, ...]:
        """Every hidden entry, the last hidden first (`model.record.hidden_entries`): the history."""
        return rules.hidden_entries(self._record)                            # newest first

    async def history(self) -> list[HiddenState]:
        """The history: the `HISTORY_SHOWN` last hidden entries, the last hidden first, each
        with how long ago it was hidden and its first prompt's opening words (`first_prompt`). Nothing of it is kept."""
        now = self._clock.now()                                              # the wall clock: «2h ago»
        return [hidden_state(e, now, await self.first_prompt(e.session_id))  # drawn as it is
                for e in self.hidden()[:rules.HISTORY_SHOWN]]                # the last fifty

    async def first_prompt(self, session_id: str) -> str | None:
        """The opening words of the conversation's first prompt (`model.transcript.first_prompt`), from at most
        `START_READ_BYTES` of its file's start (`TranscriptReader.read_start`, off the loop); None with no file, a file
        that cannot be read, or no prompt in that read. Never logged, never kept."""
        try:
            path = await self._reader.find_transcript(session_id)            # wherever its folder put it
            data = b"" if path is None else await self._reader.read_start(path)  # the start only
        except (OSError, ValueError):                                        # gone, unreadable, not one name
            return None                                                      # nothing said of it
        return first_prompt(split_complete_lines(data)[0])                   # a cut last line dropped

    async def resumable(self, folder: str, held: Collection[str],
                        resolve: Callable[[str], Awaitable[str]]) -> ResumeListState:
        """The new-session panel's past conversations of `folder` (`usecases.resumable.listing`, over this record's
        reader): the folder and the home each compared as given and as `resolve` gives them (links followed), the
        conversations in `held` (a row of the list holds them) left out, each row with this record's entry for its
        conversation (its label, `hidden`), `since` on this record's clock. Nothing of it is kept or logged."""
        home = str(self._env.home())                                         # as the environment gives it
        homes = tuple(dict.fromkeys((home, await resolve(home))))            # and resolved: `/home` is a link here
        spellings = tuple(dict.fromkeys((folder, await resolve(folder))))    # the chosen folder, both ways
        return await listing(self._reader, spellings, homes, self._record.entries, held, self._clock.now())

    async def unwritten(self, session_id: str, listed: Sequence[str]) -> bool:
        """Whether nothing was ever sent in the conversation (Claude Code writes a transcript at the first message, and
        a resume of a conversation with none fails later in its daemon, «source session <id> not found»): True only
        when its transcript is not found while the transcript of a conversation of `listed` (those listed now) is, so
        that the reader is known to see the folder Claude Code writes in (the prune's rule). False when it is found,
        and when nothing can be proved: a config folder that cannot be read, an id the reader refuses, no listed
        conversation's transcript found."""
        try:
            if await self._reader.find_transcript(session_id) is not None:   # written: there is a conversation
                return False                                                 # it can be continued
            for other in listed:                                             # a listed conversation's file vouches
                if other != session_id and await self._found(other):         # the reader sees Claude Code's folder
                    return True                                              # so «none» is known
        except (OSError, ValueError):                                        # no config folder, a refused id
            return False                                                     # proves nothing
        return False                                                         # nothing vouched: proves nothing

    async def hide_now(self, session_id: str, listed: bool) -> Entry | None:
        """The person's hide: the entry marked hidden now (`model.record.hidden_by_person`), held while
        `listed`, written at once; the entry as it was before (None: no entry), for a take back."""
        before = self._record.entries.get(session_id)                        # what a take back restores
        self._record = rules.hidden_by_person(self._record, session_id, self._clock.now(), listed)  # marked
        await self._save()                                                   # a state changed: due
        return before                                                        # for the caller

    async def put_back(self, entry: Entry) -> None:
        """A hide taken back (its stop failed): the entry exactly as it was (`model.record.put_back`), written."""
        self._record = rules.put_back(self._record, entry)                   # as before the mark
        await self._save()                                                   # due again

    async def restore(self, session_id: str, listed: bool) -> None:
        """A hidden entry back (`model.record.restored`): open when listed, else lost (drawn asleep); `LookupError`
        in words for an id that names no hidden entry."""
        self._record = rules.restored(self._record, session_id, listed)      # shown, or asleep
        await self._save()                                                   # a state changed: due

    async def label(self, session_id: str, label: str | None) -> None:
        """The conversation's label set, or cleared with None (`model.record.labelled`), written."""
        self._record = rules.labelled(self._record, session_id, label)       # the app's own name for it
        await self._save()                                                   # a field changed: due

    async def pin(self, session_id: str, pinned: bool) -> None:
        """The conversation's pin set now, or cleared (`model.record.pinned`: never on a hidden entry), written."""
        at = self._clock.now() if pinned else None                           # the instant it was pinned at
        self._record = rules.pinned(self._record, session_id, at)            # on top, or back at its place
        await self._save()                                                   # a field changed: due

    def pins(self) -> dict[str, float]:
        """Every drawn conversation's pin, by its id (`model.record.pins`): `model.pin.pinned_first` orders by it."""
        return rules.pins(self._record)                                      # as held now

    async def forget(self, session_id: str) -> None:
        """The entry dropped for good (`model.record.forgotten`), written."""
        self._record = rules.forgotten(self._record, session_id)             # gone from the record
        await self._save()                                                   # an entry removed: due

    async def prune(self) -> None:
        """Drop what `model.record.kept` drops: hidden for thirty days, or a conversation whose file is gone when the
        check vouches for its folder. The disk is asked through the transcript reader, the open entries first (one
        found is enough), then each entry not listed, and only when one was found. A config folder that cannot be
        read proves nothing (logged); a conversation the reader refuses is not checked."""
        self._pruned_at = self._clock.monotonic()                            # the next one in an hour
        folder = str(self._env.config_dir())                                 # the folder the check reads
        try:
            found = await self._listed_found()                               # a listed session's file, if any
            if any(found.values()) and self._record.folder == folder:        # the check can see that folder
                for entry in self._record.entries.values():                  # each entry not listed
                    if entry.state != OPEN:                                  # lost or hidden
                        found[entry.session_id] = await self._found(entry.session_id)  # its file, or not
        except OSError as error:                                             # no config folder there
            self._log.event("record.unchecked", error=f"{type(error).__name__}: {error}")  # said; nothing pruned
            found = {}                                                       # nothing known
        self._record = rules.kept(self._record, self._clock.now(), {s: f for s, f in found.items() if f is not None},
                                  folder)                                    # the rule decides

    async def _listed_found(self) -> dict[str, bool | None]:
        """The open entries' files, checked until one is found."""
        found: dict[str, bool | None] = {}                                   # session id → found
        for entry in self._record.entries.values():                          # each entry
            if entry.state == OPEN:                                          # listed by the last whole read
                found[entry.session_id] = await self._found(entry.session_id)  # its file
                if found[entry.session_id]:                                  # one is enough
                    break                                                    # the check can see
        return found                                                         # what was checked

    async def _found(self, session_id: str) -> bool | None:
        """Whether the conversation's file is there; None when the reader refuses the id (never «gone» on a guess)."""
        try:
            return await self._reader.find_transcript(session_id) is not None  # in a worker thread
        except ValueError:                                                   # not one name
            return None                                                      # not known

    async def _save(self) -> None:
        """Write the record when `model.record.due` says so; a disk that refuses is logged and the record kept in
        memory (the next due write tries again)."""
        now = self._clock.now()                                              # the wall clock
        if self._store is None or not self._writable:                        # in memory only, or never over that file
            return                                                           # nothing to write
        if self._written is not None and not rules.due(self._written, self._record, self._written_at, now):
            return                                                           # not due
        async with self._writing:                                            # one write at a time
            record = self._record                                            # what is written
            try:
                await self._store.write(record)                              # whole, in a worker thread
            except (OSError, ValueError) as error:                           # the disk refused
                self._log.event("record.unwritten", error=f"{type(error).__name__}: {error}")  # said
                return                                                       # kept in memory
            self._written, self._written_at = record, now                    # as written


def _baseline(rows: Sequence[Row]) -> tuple[frozenset[str], frozenset[str]]:
    """A whole read as an agent view's baseline: every listed row's key, and the keys of those with no process."""
    listed = [row for row in rows if not row.recorded]                       # what Claude Code listed
    return frozenset(r.key for r in listed), frozenset(r.key for r in listed if r.pid is None)  # all; stopped


def visible(record: Recorder | None, rows: Sequence[Row]) -> tuple[Row, ...]:
    """`Recorder.visible` of `record`, or `rows` as they are when the backend keeps no record (the
    one call `Sessions._publish` makes, so that a hidden row is never drawn, counted, notified or gone to)."""
    return tuple(rows) if record is None else record.visible(rows)          # as given, or without the hidden
