"""`record.json` in memory: what is written is what the next read returns; nothing is touched on disk. A
test makes the file unreadable (the next read sets it aside under the stamp given, as the real store does, and reads
an empty record), makes the disk refuse a write, and reads every write made. Two backends built over one fake share
it, as two starts of the app share the file. A test hands over a file of version 1 (`v1`):
every read says so, under a copy's name of its stamp, until a write makes it version 2."""
from __future__ import annotations

from ade.adapters.record_store import RECORD_FILE, RecordRead, RecordStore  # the adapter it stands for
from ade.model.record import Record                                          # what is kept


class FakeRecordStore:
    """`record` is the file's content; `writes` every record written, in order; `aside` the stamps it was set aside
    under; `v1` whether the file is of version 1; `copies` the stamps it was copied under."""
    ADAPTER = RecordStore                                                    # checked against it

    def __init__(self, record: Record | None = None, v1: bool = False):
        """A first start (no file), or a file that holds `record` (of version 1 with `v1`)."""
        self.record: Record = record if record is not None else Record(None, {})  # the file's content
        self.v1 = v1                                                         # a file written before the own rule
        self.copies: list[str] = []                                          # every stamp it was copied under
        self.writes: list[Record] = []                                       # every write, in order
        self.aside: list[str] = []                                           # every stamp it was set aside under
        self.unreadable: str | None = None                                   # a reason: the next read sets it aside
        self.unwritable: str | None = None                                   # a reason: `write` raises with it

    async def read(self, stamp: str) -> RecordRead:
        """The record; a file the test made unreadable is set aside under `stamp` and read as an empty record."""
        if self.unreadable is not None:                                      # damaged, as the test says
            why, self.unreadable = self.unreadable, None                     # set aside: no file any more
            self.aside.append(stamp)                                         # under the caller's stamp
            self.record = Record(None, {})                                   # nothing in its place
            return RecordRead(Record(None, {}), f"{RECORD_FILE}.unreadable-{stamp}: {why}")  # and why
        if self.v1:                                                          # the old shape: copied beside it
            self.copies.append(stamp)                                        # under the caller's stamp
            return RecordRead(self.record, None, f"{RECORD_FILE}.v1-{stamp}")  # said to be one
        return RecordRead(self.record, None)                                 # as stored

    async def write(self, record: Record) -> None:
        """Keep it, or `OSError` when the test made the disk refuse."""
        if self.unwritable is not None:                                      # the disk refuses
            raise OSError(28, self.unwritable)                               # as the system raises
        self.record, self.v1 = record, False                                 # the file, whole, version 2
        self.writes.append(record)                                           # recorded
