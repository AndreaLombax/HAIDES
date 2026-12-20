"""The app lists and remembers only its own sessions (in the person's words: «save only the
state of the sessions opened in the ADE … We'll give the possibility of opening them into the ADE»). The rules are
`model/own`'s and `model/record`'s; the record is `Sessions.record`. This module holds:

- **the marks**: a launch's new rows (`launched`, at the top of `Lifecycle._settle`) and a resume's copy (`mark`, from
  `usecases/wake`) become own at once, then one read shows them, before anything selects them (mark → poll → select);
  a launch that found no new row leaves a claim on its folder (`Recorder.claim`);
- **`elsewhere`**: the listed sessions that are not own, as the new-session panel's last section draws them;
- **`adopt`**: one of them made own, joined to the list at its place and selected as an arrow selects;
- **`refuse_outside`**: the one lookup every handler that takes a session calls first: a name that names a
  listed session that is not own is refused in words that say so and name the way in;
- **`as_left`**: the start «as left» lets a left selection that is not own go.

With no record (none is built today), every row is own and nothing is marked.
"""
from __future__ import annotations

from typing import Sequence                                                  # the rows of a mark

from ade.model.elsewhere_state import ElsewhereState, elsewhere_state        # the answer's shape
from ade.model.session import Row, SessionNameError, find_row                # a session; a name that names it
from ade.model.view import View, select                                      # the selection
from ade.usecases.sessions import Sessions                                   # the rows; the record
from ade.usecases.terminal import Terminal                                   # the attach rule
from ade.usecases.view import ViewHub                                        # the view

NOT_OWN = "{name} runs outside the app: `adopt` it first, or open it from the new-session panel"  # the refusal
NO_RECORD = "adopt: this backend keeps no record of sessions: nothing was done"  # built with no `Recorder`
ALREADY = "adopt: {name} is in the list already: nothing was done"            # an own session named
NONE_SUCH = "adopt: no listed session outside the app is named {name}: nothing was done"  # nothing named


class NotOwn(ValueError):
    """A command named a listed session that is not the app's own: refused, nothing done."""


def owns(sessions: Sessions, row: Row) -> bool:
    """Whether `row` is the app's own (`Recorder.owns`); every row is with no record."""
    record = sessions.record                                                 # the app's own record, if any
    return record is None or record.owns(row)                                # an entry, a pending key, a drawn row


def strangers(sessions: Sessions) -> tuple[Row, ...]:
    """The listed rows of the last poll that are not own, in the list's order."""
    return tuple(row for row in sessions.rows() if not owns(sessions, row))  # every listed row minus own


def listed_name(row: Row) -> str:
    """A row's name as the list words it: its label, else Claude Code's name, else its key."""
    return row.label or row.name or row.key                                  # never empty


def refuse_outside(sessions: Sessions, name: str) -> None:
    """The one lookup: `NotOwn` in words when `name` (an id, a prefix, an exact name or a key) names, alone, a listed
    row that is not own, among every listed row or among every listed and drawn row; else nothing (the handler's own
    lookup decides, and can then find only an own row in every listed row)."""
    listed = sessions.rows()                                                 # every listed row, own or not
    drawn = tuple(row for row in sessions.shown_rows() if row.recorded)      # the record's asleep rows
    for pool in (listed, listed + drawn):                                    # what each handler looks a name up in
        try:
            row = find_row(pool, name)                                       # the one row it names
        except SessionNameError:                                             # none, or several
            continue                                                         # the handler says so in its words
        if not owns(sessions, row):                                          # a session outside the app
            raise NotOwn(NOT_OWN.format(name=listed_name(row)))              # nothing is done for it


async def mark(sessions: Sessions, rows: Sequence[Row]) -> None:
    """Rows the app itself produced (a launch's new rows, a resume's copy) become own now (`Recorder.mark`), then one
    read publishes them, so that whatever selects them next finds them drawn (mark, then poll). Nothing when they
    are own already, or with no record."""
    fresh = [row for row in rows if not owns(sessions, row)]                 # not own yet
    if sessions.record is None or not fresh:                                 # nothing to mark
        return                                                               # and no read
    await sessions.record.mark(fresh)                                        # an entry, or a pending key; written
    await sessions.poll_once()                                               # drawn, counted, followed


async def launched(sessions: Sessions, new: Sequence[Row], cwd: str) -> None:
    """A launch's end (the top of `Lifecycle._settle`): every new row it found marked own, several included; none
    found leaves a claim on `cwd` (`Recorder.claim`, `model.own.CLAIM_S`) over the keys listed now."""
    if new:                                                                  # one, or several
        await mark(sessions, new)                                            # own, then drawn
    elif sessions.record is not None:                                        # nothing new after the reads
        sessions.record.claim(cwd, [row.key for row in sessions.rows()])     # the next new row of that folder


def elsewhere(sessions: Sessions) -> list[ElsewhereState]:
    """`elsewhere`: the listed sessions that are not own, in the list's order, as the panel draws them."""
    return [elsewhere_state(row, sessions.shown(row.cwd)) for row in strangers(sessions)]  # its folder as read


async def adopt(sessions: Sessions, hub: ViewHub, terminal: Terminal, name: str) -> View:
    """`adopt session`: a listed session that is not own made own (an entry, or a pending key), drawn at its place
    and selected as an arrow selects (the attach rule after its rest: nothing attached, woken, stopped or started by
    `adopt` itself). The state it has now raises no notification (`Sessions.adopted`). Refused in words: no record, a
    name that names no listed session outside the app, or one that is own already."""
    if sessions.record is None:                                              # nothing could keep it
        raise RuntimeError(NO_RECORD)                                        # said
    row = _stranger(sessions, name)                                          # the one it names, or refused
    sessions.adopted(row)                                                    # its state now gives no notification
    await mark(sessions, [row])                                              # own, then drawn
    shown = next((r for r in sessions.shown_rows() if r.key == row.key), None)  # as drawn now
    sessions.let_go()                                                        # the old row's panels empty at once
    view = hub.apply(lambda v: select(v, row.key))                           # selected
    sessions.follow_soon()                                                   # re-rooted in the background
    await terminal.attach(shown, explicit=False)                             # the attach rule, as an arrow's
    return view                                                              # as applied


def _stranger(sessions: Sessions, name: str) -> Row:
    """The listed session outside the app that `name` names; `LookupError` (none, several) or `ValueError` (own
    already) in words."""
    try:
        return find_row(strangers(sessions), name)                           # among those outside the app
    except SessionNameError as error:                                        # none, or several
        if error.candidates:                                                 # ambiguous
            raise LookupError(f"adopt: {error}: candidates {', '.join(error.candidates)}") from None
    try:
        mine = find_row(sessions.shown_rows(), name)                         # an own row of that name?
    except SessionNameError:                                                 # none either
        raise LookupError(NONE_SUCH.format(name=name)) from None             # said
    raise ValueError(ALREADY.format(name=listed_name(mine)))                 # nothing to adopt


def as_left(sessions: Sessions, hub: ViewHub) -> Row | None:
    """The start «as left» (`launcher.start`): the listed row the left selection names when it is own; a left
    selection listed but not own is let go (nothing selected); None for a selection not listed."""
    key = hub.view.selected                                                  # the row left selected, if any
    row = next((r for r in sessions.rows() if r.key == key), None) if key else None  # as listed now
    if row is not None and not owns(sessions, row):                          # a session outside the app now
        hub.apply(lambda v: select(v, None))                                 # let go: nothing selected
        return None                                                          # nothing to attach
    return row                                                               # own, or not listed
