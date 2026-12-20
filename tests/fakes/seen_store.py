"""`seen.json` in memory (the waits beside the marks): what is written is what the next
read returns; nothing is touched on disk. A test makes the file unreadable or the disk refuse a write, and reads every
write made. A file written before the waits is the marks with no wait (`waits` left empty), as the real store reads
it."""
from __future__ import annotations

from typing import Mapping                                                   # what is written

from ade.adapters.seen_store import SeenFile, SeenStore, SeenStoreError, Wait  # the adapter it stands for


class FakeSeenStore:
    """`marks` and `waits` are the file's content; `writes` every content written, in order."""
    ADAPTER = SeenStore                                                      # checked against it

    def __init__(self):
        """A first start: no file."""
        self.marks: dict[str, int] = {}                                      # the file's marks
        self.waits: dict[str, Wait] = {}                                     # the file's waits: (since, turns)
        self.writes: list[SeenFile] = []                                     # every write, in order
        self.unreadable: str | None = None                                   # a reason: `read` raises with it
        self.unwritable: str | None = None                                   # a reason: `write` raises with it

    async def read(self) -> SeenFile:
        """The marks and the waits, or `SeenStoreError` when the test made the file unreadable."""
        if self.unreadable is not None:                                      # damaged, as the test says
            raise SeenStoreError(f"seen.json: {self.unreadable}")            # named, as the real store names it
        return SeenFile(dict(self.marks), dict(self.waits))                  # copies

    async def write(self, marks: Mapping[str, int], waits: Mapping[str, Wait]) -> None:
        """Keep copies, or `OSError` when the test made the disk refuse."""
        if self.unwritable is not None:                                      # the disk refuses
            raise OSError(28, self.unwritable)                               # as the system raises
        self.marks, self.waits = dict(marks), dict(waits)                    # the file, whole
        self.writes.append(SeenFile(dict(marks), dict(waits)))               # recorded
