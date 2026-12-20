"""Desktop notifications: which events a poll gives («Yes, when the window is hidden»).
Pure.

Two polls are compared by the rows' words, as `model.session.state_words` gives them, by each row's key:
- **«needs you»** (`NEEDS`): a background row whose words are orange now and were not orange at the last whole poll,
  or that was not listed then.
- **«finished»** (`FINISHED`): a background row listed at both polls whose words went from «working» to «your turn».

Nothing when there is no last poll (the first one after a start), nothing for an interactive row, nothing for a row
that left the list. The setting `notify` lets through none (`off`), the first kind (`needs`) or both (`all`); what
the use case keeps as the last poll does not depend on it. A row that stays orange gives nothing, whatever happened
between the two polls. Which page shows an event, and when, is the page's (`js/notify`).
"""
from __future__ import annotations

from typing import Mapping, Sequence                                         # the polls, read-only

from ade.model.session import WORDS_WORKING, WORDS_YOUR_TURN, Row, Words, state_words  # a row and its words
from ade.model.state import EventState, folder_name                          # the event's shape; a row's folder

NEEDS, FINISHED = "needs", "finished"                                        # the two kinds of event
_LET_THROUGH = {"off": (), "needs": (NEEDS,), "all": (NEEDS, FINISHED)}      # each value of the setting
_TITLES = {NEEDS: "{name} needs you", FINISHED: "{name} finished"}           # the notification's first line


def words_of(rows: Sequence[Row]) -> dict[str, Words]:
    """Each row's words by its key: what the next poll is compared with (the use case keeps it)."""
    return {row.key: state_words(row) for row in rows}                       # every listed row, any kind


def _kind(before: Mapping[str, Words], row: Row) -> str | None:
    """The kind of event `row` gives against the last poll's words, or None."""
    if row.kind != "background":                                             # another terminal's: never
        return None                                                          # nothing
    now, then = state_words(row), before.get(row.key)                        # its words now; at the last poll
    if now.orange and (then is None or not then.orange):                     # turned orange, or new and orange
        return NEEDS                                                         # «needs you»
    if then is not None and then.text == WORDS_WORKING and now.text == WORDS_YOUR_TURN:  # its turn ended
        return FINISHED                                                      # «finished»
    return None                                                              # nothing new


def changes(before: Mapping[str, Words] | None, rows: Sequence[Row], setting: str) -> tuple[tuple[str, Row], ...]:
    """The events of this poll, `(kind, row)` in the rows' order (as `Sessions` orders them), against `before`, the
    last whole poll's `words_of` (None: there was none). `setting` is a value of `model.settings.NOTIFY`."""
    if before is None:                                                       # the first poll after a start
        return ()                                                            # nothing to compare with
    allowed = _LET_THROUGH[setting]                                          # what the person lets through
    found = ((_kind(before, row), row) for row in rows)                      # each row against its last words
    return tuple((kind, row) for kind, row in found if kind in allowed)      # the events let through


def number(first_ms: int, count: int) -> str:
    """An event's number, its notification's tag: the instant the use case was first called, in milliseconds, a
    dash, the count (`1800000000000-3`); never reused, even across restarts of the app."""
    return f"{first_ms}-{count}"                                             # as a string


def event(number: str, kind: str, row: Row) -> EventState:
    """The event as the page shows it: the row's name as the list writes it (its label, else its name, else its
    folder's name) in the title, the row's second line (`folder · words`) as the body. Nothing of its
    conversation."""
    folder = folder_name(row.cwd)                                            # as the second line writes it
    title = _TITLES[kind].format(name=row.label or row.name or folder)       # `<name> needs you`, `<name> finished`
    return EventState(number=number, kind=kind, key=row.key, title=title,    # what a click selects
                      body=f"{folder} · {state_words(row).text}")            # where, and what it does now
