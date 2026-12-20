"""The fake composition's claim policy: every listed row is the app's own at a whole read,
unless a scene or a test names it a stranger (by its row key or its conversation's id). With it, the fakes' rows,
lists changed mid-run and records replaced after the build keep behaving as before the own rule.

A real start claims nothing by itself: under the real rule (`model.own.claimed`) a start's row is own by the launch's
mark (`Lifecycle._settle`) or its claim, never by this policy. A check of that mark names the started row a stranger
here, or builds with the real rule.
"""
from __future__ import annotations

from typing import Iterable, Sequence                                        # the names given; the rows of a read

from ade.model.own import LaunchClaim, Policy                                # what it stands for
from ade.model.record import Record                                          # the record before the merge
from ade.model.session import Row                                            # a listed row


class FakeClaim:
    """`Policy`: every listed row but a stranger's. `strangers` may be changed by a test at any time."""
    ADAPTER = Policy                                                         # checked against it

    def __init__(self, strangers: Iterable[str] = ()):
        """`strangers`: row keys or conversation ids of sessions that run outside the app."""
        self.strangers: set[str] = set(strangers)                            # changed by a test as it likes

    def __call__(self, record: Record, rows: Sequence[Row], claims: Sequence[LaunchClaim], now: float) -> frozenset[str]:
        """Every row but a stranger's and a drawn one (a drawn row is the record's own already)."""
        return frozenset(row.key for row in rows if not row.recorded and row.key not in self.strangers
                         and row.session_id not in self.strangers)           # the rest are own


def all_but(strangers: Iterable[str] = ()) -> FakeClaim:
    """The fakes' policy: every listed row is own but those `strangers` names (row keys or conversation ids)."""
    return FakeClaim(strangers)                                              # one per composition
