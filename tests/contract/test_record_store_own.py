"""Contract of `adapters.record_store` under the own rule: version 2 carries the pending keys
and whether a bring-over waits for its first read; a file of version 1 is read as it was, copied once beside it under
the caller's stamp (never renamed), and said to be one; the fake hands one over the same way. Only inside `tmp_path`,
with the app's folders pointed there. Every expected value is written out here.
"""
import asyncio                                                               # the store's methods are coroutines
import json                                                                  # the file's text
import os                                                                    # a file's mode
import stat                                                                  # the mode's bits
from pathlib import Path                                                     # folders

import pytest                                                                # both sides

from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.record_store import RecordStore                            # under test
from ade.model.record import OPEN, Entry, Record                             # what is kept
from tests.fakes.record_store import FakeRecordStore                         # the same contract, in memory

S1 = "00000000-0000-4000-8000-0000000000a1"                                  # a made-up conversation
STAMP = "20270115T080000Z"                                                   # the caller's stamp
ENTRY = {"id": "000000a1", "pid": 4242, "kind": "background", "name": "made-up a", "label": None,
         "cwd": "/home/user/project-1", "first_started_at": 1794508000001, "last_listed": 1800000000.5,
         "state": "open", "hidden_at": None}                                 # one stored entry, every field
OLD = json.dumps({"version": 1, "folder": "/made-up-config", "entries": {S1: ENTRY}}, indent=1)  # a file of before


def environ(root: Path) -> dict[str, str]:
    """The app's folders under the test's own folder; nothing of the person's."""
    return {"HOME": str(root / "home"), "XDG_CONFIG_HOME": str(root / "config"), "XDG_DATA_HOME": str(root / "data")}


def record() -> Record:
    """The record `OLD` holds."""
    return Record("/made-up-config", {S1: Entry(S1, "000000a1", 4242, "background", "made-up a", None,
                                                "/home/user/project-1", 1794508000001, 1800000000.5, OPEN, None)})


def test_version_two_holds_the_pending_keys_and_the_bring_over(tmp_path):
    # Catches: an own row with no conversation, or a bring-over not finished, forgotten by a restart.
    store = RecordStore(Env(environ(tmp_path)))                              # the real store
    kept = Record("/made-up-config", {}, frozenset({"pid:7202", "0000000e"}), True)
    asyncio.run(store.write(kept))
    path = tmp_path / "data" / "haides" / "record.json"                         # where it went
    assert json.loads(path.read_text(encoding="utf-8")) == {"version": 2, "folder": "/made-up-config", "entries": {},
                                                            "pending": ["0000000e", "pid:7202"], "bring_over": True}
    read = asyncio.run(store.read(STAMP))                                    # the next start
    assert (read.record, read.set_aside, read.v1_copy) == (kept, None, None)


def test_a_version_one_file_is_read_as_it_was_and_copied_once_beside_it(tmp_path):
    # Catches: the person's list emptied by a version it does not know (the old file set aside as unreadable), the
    # old file renamed away, or a copy other users could read.
    path = tmp_path / "data" / "haides" / "record.json"                         # the file of before
    path.parent.mkdir(parents=True)
    path.write_text(OLD, encoding="utf-8")
    read = asyncio.run(RecordStore(Env(environ(tmp_path))).read(STAMP))
    copy = path.with_name(f"record.json.v1-{STAMP}")                         # beside it
    assert (read.record, read.set_aside, read.v1_copy) == (record(), None, copy.name)
    assert path.read_text(encoding="utf-8") == OLD and copy.read_text(encoding="utf-8") == OLD  # both, whole
    assert stat.S_IMODE(os.stat(copy).st_mode) == 0o600                      # the person's only


@pytest.mark.parametrize("text", [
    json.dumps({"version": 2, "folder": None, "entries": {}}),               # version 2 lacks two keys
    json.dumps({"version": 2, "folder": None, "entries": {}, "pending": ["x", 3], "bring_over": False}),
    json.dumps({"version": 2, "folder": None, "entries": {}, "pending": [""], "bring_over": False}),
    json.dumps({"version": 2, "folder": None, "entries": {}, "pending": [], "bring_over": "yes"}),
    json.dumps({"version": 1, "folder": None, "entries": {}, "pending": [], "bring_over": False}),
], ids=["v2-missing", "pending-type", "pending-empty", "bring-over-type", "v1-extra"])
def test_a_misshapen_version_two_or_one_is_set_aside_and_never_copied(tmp_path, text):
    # Catches: a damaged file read as a record (a wrong own list), or copied as if it were the old shape.
    path = tmp_path / "data" / "haides" / "record.json"
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    read = asyncio.run(RecordStore(Env(environ(tmp_path))).read(STAMP))
    assert read.record == Record(None, {}) and read.v1_copy is None and read.set_aside is not None
    assert sorted(p.name for p in path.parent.iterdir()) == [f"record.json.unreadable-{STAMP}"]


def test_the_fake_hands_over_a_version_one_file_until_it_is_written():
    # Catches: a fake that cannot make the use case meet the old file, or that hands it over twice.
    fake = FakeRecordStore(record(), v1=True)                                # a file of before
    first = asyncio.run(fake.read(STAMP))
    again = asyncio.run(fake.read("20270115T080001Z"))                       # a crash before the write: again
    asyncio.run(fake.write(Record("/made-up-config", {})))                   # version 2 written
    last = asyncio.run(fake.read("20270115T080002Z"))
    assert (first.record, first.v1_copy) == (record(), f"record.json.v1-{STAMP}")
    assert again.v1_copy == "record.json.v1-20270115T080001Z" and last.v1_copy is None
    assert fake.copies == [STAMP, "20270115T080001Z"]
