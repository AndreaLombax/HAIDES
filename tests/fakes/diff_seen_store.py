"""`diff_seen.json` in memory: what is written is what the next read returns; nothing is touched on disk. A test makes
the file unreadable or the disk refuse a write, and reads every write made."""
from __future__ import annotations

from typing import Mapping                                                   # what is written

from ade.adapters.diff_seen_store import DiffSeenStore, DiffSeenStoreError, Mark  # the adapter it stands for


class FakeDiffSeenStore:
    """`marks` is the file's content; `writes` every content written, in order."""
    ADAPTER = DiffSeenStore                                                  # checked against it

    def __init__(self):
        """A first start: no file."""
        self.marks: dict[str, Mark] = {}                                     # the file's marks
        self.writes: list[dict[str, Mark]] = []                              # every write, in order
        self.unreadable: str | None = None                                   # a reason: `read` raises with it
        self.unwritable: str | None = None                                   # a reason: `write` raises with it

    async def read(self) -> dict[str, Mark]:
        """The marks, or `DiffSeenStoreError` when the test made the file unreadable."""
        if self.unreadable is not None:                                      # damaged, as the test says
            raise DiffSeenStoreError(f"diff_seen.json: {self.unreadable}")   # named, as the real store names it
        return dict(self.marks)                                              # a copy

    async def write(self, marks: Mapping[str, Mark]) -> None:
        """Keep a copy, or `OSError` when the test made the disk refuse."""
        if self.unwritable is not None:                                      # the disk refuses
            raise OSError(28, self.unwritable)                               # as the system raises
        self.marks = dict(marks)                                             # the file, whole
        self.writes.append(dict(marks))                                      # recorded
