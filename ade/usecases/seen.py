"""«needs you» is what was not seen yet, and since when a row needs you. A
session that ends its turn with a question reads `blocked` with nothing in `waitingFor` until it is answered, whatever
the person does in the app; so the app marks when the person looked at it: the row's live terminal on a reported
screen for `model.settings.SEEN_AFTER_S`.

The mark is the conversation's turns (`Transcripts.turns`: its `user` and `assistant` lines), never its size: a file
also takes lines nobody answered. A row is seen while its turns equal its mark, and is then calm at once («your
turn», `model.session.group_of`): rows never move, so nothing waits for the selection to leave it.

A wait is the wall-clock instant (`clock.now()`) the app first saw a row orange in its present wait, with the row's
turns then: it ends when the row stops being orange, and starts again when the turns change (the conversation went
on). Turns that cannot be read (None) are no change: they neither start nor end a wait. The marks and the waits are
kept in `seen.json` (`adapters/seen_store`), written at a new mark and when a wait starts or ends, never at every poll.
"""
from __future__ import annotations

import asyncio                                                               # one write at a time
from dataclasses import replace                                              # a row, judged
from typing import Mapping, Sequence                                         # the rows of a poll

from ade.adapters.clock import Clock                                         # when the look began; since when it waits
from ade.adapters.log import Log                                             # what could not be kept
from ade.adapters.seen_store import SeenStore, SeenStoreError, Wait          # `seen.json`
from ade.model.session import Row, answer_awaited, state_words               # a session; the one block a look calms
from ade.model.settings import SEEN_AFTER_S                                  # how long a look lasts
from ade.usecases.terminal import Terminal                                   # whether a page shows its terminal
from ade.usecases.transcripts import Transcripts                             # a conversation's turns
from ade.usecases.view import ViewHub                                        # the selection, the pane as pushed


def _blocked(row: Row) -> bool:
    """A background row blocked on someone: the rows whose turns are read (a question, a pending dialog)."""
    return row.kind == "background" and row.state == "blocked"               # the only rows that may be orange


class Seen:
    """The marks (row key → turns), the waits (row key → since, turns) and the look under way."""

    def __init__(self, store: SeenStore | None, transcripts: Transcripts, terminal: Terminal, hub: ViewHub,
                 clock: Clock, log: Log):
        """Nothing kept until `load`; with no `store` the marks and the waits live as long as the backend."""
        self._store, self._transcripts, self._terminal = store, transcripts, terminal  # the file; turns; the pages
        self._hub, self._clock, self._log = hub, clock, log                  # the view; the instants; events
        self._marks: dict[str, int] = {}                                     # row key → its turns when looked at
        self._waits: dict[str, Wait] = {}                                    # row key → (since, its turns then)
        self._looking: tuple[str, int, float] | None = None                  # (row, turns, since): a question on screen
        self._listed: frozenset[str] | None = None                           # the keys of the last whole read of the list
        self._writing = asyncio.Lock()                                       # one write at a time

    async def load(self) -> None:
        """The marks and the waits the last run kept, read once at start. A file that cannot be read reads as nothing
        kept, said once in the log; a file written before the waits gives its marks and no wait."""
        if self._store is None:                                              # nothing kept
            return                                                           # no mark
        try:
            kept = await self._store.read()                                  # `seen.json`, in a worker thread
        except (OSError, SeenStoreError) as error:                           # damaged, unreadable
            self._log.event("seen.unreadable", error=f"{type(error).__name__}: {error}")  # said once
            return                                                           # no mark, no wait
        self._marks, self._waits = dict(kept.marks), dict(kept.waits)        # as kept

    async def judge(self, rows: Sequence[Row], whole: bool) -> list[Row]:
        """At every poll, over the rows just read and enriched: the look at the selected row (marked once its question
        was on a reported screen for `SEEN_AFTER_S`), each row with its `seen`, then the waits, each row with its
        `waiting_since`. `whole` False (a read with misshapen entries) keeps the last whole read's list: no mark and no
        wait is dropped after such a read. Written once at most, when a mark is new or a wait starts or ends."""
        selected = self._hub.view.selected                                   # the row the person is on
        if whole:                                                            # every entry was read
            self._listed = frozenset(row.key for row in rows)                # the others are dropped
        turns = {row.key: await self._transcripts.turns(row) for row in rows if _blocked(row)}  # questions, dialogs
        marked = await self._look(next((row for row in rows if row.key == selected), None), turns)  # the person's look
        judged = [self._judged(row, turns.get(row.key)) for row in rows]     # in the order given
        if self._waited(judged, turns, whole) or marked:                     # a wait started or ended, a new mark
            await self._save()                                               # kept
        return [replace(row, waiting_since=self._waits[row.key][0]) if row.key in self._waits else row
                for row in judged]                                           # with since when it waits

    def _judged(self, row: Row, turns: int | None) -> Row:
        """`row` with `seen`: a question whose turns equal its mark."""
        seen = answer_awaited(row) and turns is not None and self._marks.get(row.key) == turns  # nothing said since
        return replace(row, seen=seen)                                       # judged

    def _waited(self, rows: Sequence[Row], turns: Mapping[str, int | None], whole: bool) -> bool:
        """The waits after this poll: one begins (now, its turns) for a row orange with none, or orange with other
        known turns than its wait's; one ends for a row that is not orange, and for a row a whole read no longer
        lists. Turns not known (None) change nothing; a wait whose turns were not known takes them when they are.
        True when a wait started or ended."""
        now, changed = self._clock.now(), False                              # the wall clock; nothing yet
        for row in rows:                                                     # each row read
            kept, count = self._waits.get(row.key), turns.get(row.key)      # its wait; its turns now
            if not state_words(row).orange:                                  # calm: no wait
                changed |= self._waits.pop(row.key, None) is not None        # ended, if there was one
            elif kept is None or (count is not None and kept[1] is not None and count != kept[1]):  # a new wait
                self._waits[row.key], changed = (now, count), True           # from now, at these turns
            elif kept[1] is None and count is not None:                      # its turns known at last
                self._waits[row.key] = (kept[0], count)                      # the same wait
        if whole:                                                            # a row no longer listed waits no more
            listed = {row.key for row in rows}                               # this read's rows
            self._waits = {k: w for k, w in self._waits.items() if k in listed}  # in memory; the file at the next write
        return changed                                                       # whether to write

    async def _look(self, row: Row | None, turns: Mapping[str, int | None]) -> bool:
        """The selected row's question on screen: since when (`clock.monotonic()`), and its mark once it was there for
        `SEEN_AFTER_S`. The pane must be a live attach of that row and a visible page must report its terminal on
        screen; a card, no page, another turn or another row starts the look again. True when a mark was made."""
        count = None if row is None or not answer_awaited(row) else turns.get(row.key)  # a question's turns
        if count is None or not self._live(row.key):                         # no question, or not in sight
            self._looking = None                                             # no look under way
            return False                                                     # nothing to mark
        now = self._clock.monotonic()                                        # the instant of this poll
        if self._looking is None or self._looking[:2] != (row.key, count):  # a new look
            self._looking = (row.key, count, now)                            # from now
            return False                                                     # not yet a second
        if now - self._looking[2] >= SEEN_AFTER_S and self._marks.get(row.key) != count:  # looked at long enough
            self._marks[row.key] = count                                     # seen at these turns
            return True                                                      # to be kept
        return False                                                         # marked already, or not long enough

    def _live(self, key: str) -> bool:
        """True when the pane is a live attach of the row `key` and a visible page reports its terminal on screen."""
        pane = self._hub.state()["terminal"]                                 # as pushed by `Terminal`
        attached = pane["kind"] == "attach" and pane["alive"] and pane["session"] == key  # no card: a live pty
        return attached and self._terminal.on_screen                         # and a page shows it

    async def _save(self) -> None:
        """Write every mark and every wait whole, those of rows the last whole read did not list dropped first (never
        after a read that failed or misshaped). A write that fails is logged; both stay in memory."""
        if self._listed is not None:                                         # a whole read was made
            self._marks = {k: t for k, t in self._marks.items() if k in self._listed}  # rows no longer listed
            self._waits = {k: w for k, w in self._waits.items() if k in self._listed}  # dropped with their marks
        if self._store is None:                                              # nothing kept
            return                                                           # in memory only
        async with self._writing:                                            # one write at a time
            try:
                await self._store.write(dict(self._marks), dict(self._waits))  # whole, in a worker thread
            except (OSError, ValueError) as error:                           # the disk refused
                self._log.event("seen.unwritten", error=f"{type(error).__name__}: {error}")  # said
