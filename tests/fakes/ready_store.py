"""`ready.json` in memory: what is written is what the next read returns; nothing is touched on disk. A test (or a
scene) sets the two lists a last run wrote, makes the file unreadable or the disk refuse a write, and reads every
write made."""
from __future__ import annotations

from typing import Sequence                                                  # what is written

from ade.adapters.ready_store import ReadyFile, ReadyStore, ReadyStoreError  # the adapter it stands for


class FakeReadyStore:
    """`ready` and `working` are the file's content; `writes` every content written, in order."""
    ADAPTER = ReadyStore                                                     # checked against it

    def __init__(self):
        """A first start: no file."""
        self.ready: list[str] = []                                           # the file's rows ready
        self.working: list[str] = []                                         # the file's rows working at the last read
        self.writes: list[ReadyFile] = []                                    # every write, in order
        self.unreadable: str | None = None                                   # a reason: `read` raises with it
        self.unwritable: str | None = None                                   # a reason: `write` raises with it

    async def read(self) -> ReadyFile:
        """The two lists, or `ReadyStoreError` when the test made the file unreadable."""
        if self.unreadable is not None:                                      # damaged, as the test says
            raise ReadyStoreError(f"ready.json: {self.unreadable}")          # named, as the real store names it
        return ReadyFile(list(self.ready), list(self.working))               # copies

    async def write(self, ready: Sequence[str], working: Sequence[str]) -> None:
        """Keep copies, or `OSError` when the test made the disk refuse."""
        if self.unwritable is not None:                                      # the disk refuses
            raise OSError(28, self.unwritable)                               # as the system raises
        self.ready, self.working = list(ready), list(working)                # the file, whole
        self.writes.append(ReadyFile(list(ready), list(working)))            # recorded
