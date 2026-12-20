"""Desktop notifications' events: the one use case of `model/notify`.

`Sessions` hands it every read of the list, ordered, with whether the read was whole. A whole read is compared with
the last whole one (`model.notify.changes`), under the setting `notify` as it is at that poll, and becomes the last
one whatever the setting (so that switching it back gives nothing old); a read that failed or was misshapen is not
compared and is not kept. Each event takes a number that begins with the instant of this use case's first call (the
clock's, read then: `launcher.build` reads nothing), so that none is reused across restarts of the app. The last
`model.settings.EVENTS_KEPT` events are the state's part `events`, put only when one is new.
"""
from __future__ import annotations

from typing import Sequence                                                  # the rows of a read

from ade.adapters.clock import Clock                                         # the instant of the first call
from ade.model.notify import changes, event, number, words_of                # the rule, pure
from ade.model.session import Row, Words                                     # a session; its words
from ade.model.settings import EVENTS_KEPT                                   # the bound
from ade.model.state import EventState                                       # the event's shape
from ade.usecases.view import ViewHub                                        # the setting as pushed; the part


class Notices:
    """The last whole read's words, the events made and their count."""

    def __init__(self, hub: ViewHub, clock: Clock):
        """Nothing read, nothing kept: the first call reads the clock."""
        self._hub, self._clock = hub, clock                                  # the pushed tree; the instant
        self._last: dict[str, Words] | None = None                           # the last whole read's words, by key
        self._first_ms: int | None = None                                    # the first call's instant, milliseconds
        self._count = 0                                                      # events made since then
        self._events: tuple[EventState, ...] = ()                            # the last ones, oldest first

    def poll(self, rows: Sequence[Row], whole: bool) -> None:
        """One read of the list (`Sessions._publish`): compared and kept when `whole`, else passed over; the events
        it gives are numbered and put in `events`, the oldest dropped past `EVENTS_KEPT`."""
        if self._first_ms is None:                                           # the first call
            self._first_ms = int(self._clock.now() * 1000)                   # begins every number
        if not whole:                                                        # failed or misshapen: a row may be missing
            return                                                           # neither compared nor kept
        found = changes(self._last, rows, self._setting())                   # the events, under the setting now
        self._last = words_of(rows)                                          # the last whole read, whatever the setting
        if not found:                                                        # nothing new
            return                                                           # nothing to push
        made = []                                                            # this read's events, in the rows' order
        for kind, row in found:                                              # each one numbered
            self._count += 1                                                 # never reused
            made.append(event(number(self._first_ms, self._count), kind, row))  # its shape
        self._events = (self._events + tuple(made))[-EVENTS_KEPT:]           # the last ones
        self._hub.put("events", list(self._events))                          # to every page

    def known(self, rows: Sequence[Row]) -> None:
        """Rows the person brought into the list (`adopt`): their words now are taken as the
        last whole read's, so that the state each has at that moment raises no event; what changes later does. Nothing
        before the first whole read (it gives no event anyway)."""
        if self._last is not None:                                           # a whole read was kept
            self._last.update(words_of(rows))                                # as if listed then

    def _setting(self) -> str:
        """The setting `notify` as it is now: as `usecases.settings` pushed it (the defaults' `all` before)."""
        return str(self._hub.state()["settings"]["values"]["notify"])       # validated by `model.settings`
