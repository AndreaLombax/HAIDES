"""Job files that are a mapping: short id → the parent's `sessionId` its file names (None: a file read whole that
names none); a short id the mapping does not hold has no file. Every id asked is kept, in order. Nothing is read."""
from __future__ import annotations

from typing import Mapping                                                   # the files given

from ade.adapters.fork_source import ForkSource                              # the adapter it stands for
from ade.model.fork import JobFile                                           # what a file read whole says


class FakeForkSource:
    """`parents` may be changed by a test or a scene at any time; `asked` holds every `parent` call's id."""
    ADAPTER = ForkSource                                                     # checked against it

    def __init__(self, parents: Mapping[str, str | None] | None = None):
        """`parents`: short id → the parent's `sessionId` (None: a job file with no such field)."""
        self.parents: dict[str, str | None] = dict(parents or {})            # the job files there are
        self.asked: list[str] = []                                           # every id asked, in order

    def parent(self, short_id: str) -> JobFile | None:
        """The file of `short_id` read whole, or None when there is none."""
        self.asked.append(short_id)                                          # counted
        return JobFile(self.parents[short_id]) if short_id in self.parents else None  # as given
