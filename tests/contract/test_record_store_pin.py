"""Contract of `adapters.record_store`: an entry the person pinned is written with `"pinned_at": <seconds>` and read
back pinned; every other entry keeps its ten fields, and a file with no pin is byte for byte what the build before the
pin wrote; a file with the key and one without both read; a pin of another type sets the file aside, named; a pin
read on a hidden entry is dropped. Only inside `tmp_path`; every expected value is written out here.
"""
import asyncio                                                               # the store's methods are coroutines
import json                                                                  # the file's text
from pathlib import Path                                                     # folders

import pytest                                                                # both sides

from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.record_store import RecordRead, RecordStore                # under test
from ade.model.record import HIDDEN, LOST, OPEN, Entry, Record               # what is kept
from tests.fakes.record_store import FakeRecordStore                         # the same contract, in memory

S1, S2 = "00000000-0000-4000-8000-0000000000a1", "00000000-0000-4000-8000-0000000000b2"  # made-up conversations
STAMP = "20270115T080000Z"                                                   # the caller's stamp
TEN = ["cwd", "first_started_at", "hidden_at", "id", "kind", "label", "last_listed", "name", "pid", "state"]
UNPINNED = """{
 "bring_over": false,
 "entries": {
  "00000000-0000-4000-8000-0000000000a1": {
   "cwd": "/home/user/project-1",
   "first_started_at": 1,
   "hidden_at": null,
   "id": "000000a1",
   "kind": "background",
   "label": "my parser",
   "last_listed": 2.0,
   "name": "made-up a",
   "pid": 4242,
   "state": "open"
  }
 },
 "folder": "/made-up-config",
 "pending": [],
 "version": 2
}
"""                                                                          # the bytes the build before the pin wrote


def environ(root: Path) -> dict[str, str]:
    """The app's folders under the test's own folder; nothing of the person's."""
    return {"HOME": str(root / "home"), "XDG_CONFIG_HOME": str(root / "config"), "XDG_DATA_HOME": str(root / "data")}


def path_of(root: Path) -> Path:
    """`record.json` under the test's data folder."""
    return root / "data" / "haides" / "record.json"                          # the app's data folder


def one(pinned_at: float | None = None, state: str = OPEN) -> Record:
    """A labelled background entry, pinned at `pinned_at` (None: not pinned), in `state`."""
    return Record("/made-up-config", {S1: Entry(S1, "000000a1", 4242, "background", "made-up a", "my parser",
                                                "/home/user/project-1", 1, 2.0, state, pinned_at=pinned_at)})


def store(tmp_path: Path, side: str, fake: FakeRecordStore):
    """The real store over the test's folders, or the fake."""
    return RecordStore(Env(environ(tmp_path))) if side == "real" else fake


@pytest.mark.parametrize("side", ["real", "fake"])
def test_a_pinned_entry_is_written_with_its_pin_and_read_back_pinned(tmp_path, side):
    # Catches: a pin lost at a restart of the app (the row back at its place, not on top).
    fake, pinned = FakeRecordStore(), one(1_800_000_000.5, LOST)             # pinned, asleep

    async def body():
        await store(tmp_path, side, fake).write(pinned)                      # pinned
        return await store(tmp_path, side, fake).read(STAMP)                 # a new start
    assert asyncio.run(body()) == RecordRead(pinned, None)
    if side == "real":                                                       # the file itself
        data = json.loads(path_of(tmp_path).read_text(encoding="utf-8"))     # as stored
        assert sorted(data["entries"][S1]) == sorted(TEN + ["pinned_at"]) and data["entries"][S1]["pinned_at"] == 1.8e9 + 0.5


def test_a_file_with_no_pin_is_byte_for_byte_the_one_before_and_reads_unpinned(tmp_path):
    # Catches: a new field written into every entry (an older build would set every record aside), or a file of
    # the build before the pin read as anything but what it holds.
    asyncio.run(RecordStore(Env(environ(tmp_path))).write(one()))           # nothing pinned
    assert path_of(tmp_path).read_text(encoding="utf-8") == UNPINNED         # the same bytes
    read = asyncio.run(RecordStore(Env(environ(tmp_path))).read(STAMP))      # this build reads it
    assert read == RecordRead(one(), None) and read.record.entries[S1].pinned_at is None


def test_this_build_reads_a_file_with_the_key_and_one_without(tmp_path):
    # Catches: a pin's key refused by this build (its own file set aside at the next start).
    data = json.loads(UNPINNED)                                              # as written before the pin
    data["entries"][S1]["pinned_at"] = 1_800_000_000                         # an instant, whole seconds
    path_of(tmp_path).parent.mkdir(parents=True)                             # the app's data folder
    path_of(tmp_path).write_text(json.dumps(data), encoding="utf-8")         # with the key
    read = asyncio.run(RecordStore(Env(environ(tmp_path))).read(STAMP))      # read
    assert read.set_aside is None and read.record.entries[S1].pinned_at == 1_800_000_000


@pytest.mark.parametrize("value", ["yes", True, None, [1], float("inf")])
def test_a_pin_of_another_type_sets_the_file_aside_naming_it(tmp_path, value):
    # Catches: a hand-edited pin taken as an instant (a row stuck on top), or a refusal that does not name the file.
    data = json.loads(UNPINNED)                                              # as written before the pin
    data["entries"][S1]["pinned_at"] = value                                 # not an instant
    path_of(tmp_path).parent.mkdir(parents=True)                             # the app's data folder
    path_of(tmp_path).write_text(json.dumps(data), encoding="utf-8")         # written by hand
    read = asyncio.run(RecordStore(Env(environ(tmp_path))).read(STAMP))      # read
    assert read.record == Record(None, {}) and read.set_aside is not None    # set aside, never overwritten
    assert str(path_of(tmp_path)) in read.set_aside and "holds a value of another type" in read.set_aside


def test_a_pin_read_on_a_hidden_entry_is_dropped(tmp_path):
    # Catches: a hidden entry read pinned, which the history's restore would bring back on top.
    data = json.loads(UNPINNED)                                              # as written before the pin
    data["entries"][S1].update(state=HIDDEN, hidden_at=3.0, pinned_at=4.0)   # hidden, a pin left by hand
    path_of(tmp_path).parent.mkdir(parents=True)                             # the app's data folder
    path_of(tmp_path).write_text(json.dumps(data), encoding="utf-8")         # written by hand
    read = asyncio.run(RecordStore(Env(environ(tmp_path))).read(STAMP))      # read
    assert read.set_aside is None and read.record.entries[S1].pinned_at is None
