"""The Diff numbers once seen (the person: «when i open the diff tab, i want the number of the diff to be gone instead of
sticking there indefinitely»). Pure.

A row's `+n,-n` is seen while its sums equal its mark: the sums the person last had in view on its Diff tab. While the
shared view shows the Diff tab of the selected row, in a visible window and with the centre shown (the file alone
hides it), that row's mark follows its sums at every push, so sums that change while the tab is in view stay seen;
seen, neither the tab nor the row draws them, and they come back when the sums change. A key that moves (the same
conversation under a new key, `view.follow_row`) takes its mark with it; the marks kept are those of the rows still
listed. The marks are written at most once every `WRITE_EVERY_S` while the tab is in view (`usecases/diff_seen`).
"""
from __future__ import annotations

from typing import Mapping, Set                                              # read-only inputs

from ade.model.changes import Counts                                         # a row's `+n,-n`
from ade.model.view import Tab, View                                         # the shared view

WRITE_EVERY_S = 30.0                                                         # seconds: a write at most this often in view
Mark = tuple[int, int]                                                       # (added, removed) the person had in view


def seen(counts: Counts | None, mark: Mark | None) -> bool:
    """True when `counts` are the sums of `mark`; no sums, or no mark, are never seen."""
    return counts is not None and mark is not None and (counts.added, counts.removed) == tuple(mark)  # the same sums


def in_view(view: View, visible: bool) -> str | None:
    """The key whose Diff tab is in view: the selected row's while the view shows the Diff tab with the centre shown
    and a window is `visible`; None otherwise."""
    shown = visible and view.selected is not None and view.tab is Tab.DIFF and view.centre  # the tab on screen
    return view.selected if shown else None                                  # that row, or nobody


def after_push(marks: Mapping[str, Mark], key: str | None, counts: Counts | None) -> dict[str, Mark]:
    """The marks after a push: the row `key` in view takes its sums (no sums: no mark); with nothing in view they stay.
    A new dict; `marks` is never changed."""
    out = dict(marks)                                                        # a copy
    if key is None:                                                          # nothing in view
        return out                                                           # as they were
    if counts is None:                                                       # nothing to call seen
        out.pop(key, None)                                                   # no mark
    else:                                                                    # the sums in view
        out[key] = (counts.added, counts.removed)                            # seen from now on
    return out                                                               # the new marks


def moved(marks: Mapping[str, Mark], old: str | None, new: str) -> dict[str, Mark]:
    """The marks once the selection followed its conversation from `old` to `new`: the mark moves, replacing one kept
    under `new` (as `view.follow_row` moves the unfolded files); with no mark under `old` they stay."""
    out = dict(marks)                                                        # a copy
    if old is None or old == new or old not in out:                         # nothing to move
        return out                                                           # as they were
    out[new] = out.pop(old)                                                  # under its new key
    return out                                                               # the new marks


def kept(marks: Mapping[str, Mark], listed: Set[str]) -> dict[str, Mark]:
    """The marks of the rows in `listed` only: a session gone takes its mark with it."""
    return {key: mark for key, mark in marks.items() if key in listed}       # the others dropped
