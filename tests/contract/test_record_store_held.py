"""Contract of `adapters.record_store`: the app's label and a hidden entry are written and read back; an entry
the person hid while Claude Code lists it (`held`) is written with `"held": true` and read
back so, while every other entry keeps its ten fields (a file written with no `held` field reads the
same). Only inside `tmp_path`; every expected value is written out here.
"""
import asyncio                                                               # the store's methods are coroutines
import json                                                                  # the file's text
from dataclasses import replace                                              # an entry, held
from pathlib import Path                                                     # folders

import pytest                                                                # both sides

from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.record_store import RecordRead, RecordStore                # under test
from ade.model.record import HIDDEN, OPEN, Entry, Record                     # what is kept
from tests.fakes.record_store import FakeRecordStore                         # the same contract, in memory

S1, S2 = "00000000-0000-4000-8000-0000000000a1", "00000000-0000-4000-8000-0000000000b2"  # made-up conversations
STAMP = "20270115T080000Z"                                                   # the caller's stamp
TEN = ["cwd", "first_started_at", "hidden_at", "id", "kind", "label", "last_listed", "name", "pid", "state"]


def environ(root: Path) -> dict[str, str]:
    """The app's folders under the test's own folder; nothing of the person's."""
    return {"HOME": str(root / "home"), "XDG_CONFIG_HOME": str(root / "config"), "XDG_DATA_HOME": str(root / "data")}


def labelled() -> Record:
    """A labelled open entry and a hidden one."""
    return Record("/made-up-config", {
        S1: Entry(S1, "000000a1", 4242, "background", "made-up a", "my parser", "/home/user/project-1", 1, 2.0, OPEN),
        S2: Entry(S2, None, None, "interactive", None, None, "/home/user/project-2", 3, 4.0, HIDDEN, 5.0)})


def store(tmp_path: Path, side: str, fake: FakeRecordStore):
    """The real store over the test's folders, or the fake."""
    return RecordStore(Env(environ(tmp_path))) if side == "real" else fake


@pytest.mark.parametrize("side", ["real", "fake"])
def test_a_label_and_a_hidden_entry_are_written_and_read_back(tmp_path, side):
    # Catches: a label or a hidden entry lost at a restart of the app.
    fake = FakeRecordStore()

    async def body():
        await store(tmp_path, side, fake).write(labelled())                  # both
        return await store(tmp_path, side, fake).read(STAMP)                 # a new start
    assert asyncio.run(body()) == RecordRead(labelled(), None)


@pytest.mark.parametrize("side", ["real", "fake"])
def test_a_held_entry_is_written_with_held_and_read_back_held(tmp_path, side):
    # Catches: the person's hide of a listed session forgotten at a restart (reopened at the next read).
    fake, held = FakeRecordStore(), Record("/made-up-config", {S2: replace(labelled().entries[S2], held=True)})

    async def body():
        await store(tmp_path, side, fake).write(held)                        # held
        return await store(tmp_path, side, fake).read(STAMP)                 # a new start
    assert asyncio.run(body()) == RecordRead(held, None)
    if side == "real":                                                       # the file itself
        data = json.loads((tmp_path / "data" / "haides" / "record.json").read_text(encoding="utf-8"))
        assert sorted(data["entries"][S2]) == sorted(TEN + ["held"]) and data["entries"][S2]["held"] is True


def test_an_entry_not_held_keeps_the_ten_fields_and_a_file_of_before_reads_as_not_held(tmp_path):
    # Catches: every record written with no `held` field set aside at the first start (the person's sessions lost), or a
    # new field written into every entry of the file.
    async def body():
        await RecordStore(Env(environ(tmp_path))).write(labelled())          # nothing held
        return await RecordStore(Env(environ(tmp_path))).read(STAMP)         # read back
    read = asyncio.run(body())
    data = json.loads((tmp_path / "data" / "haides" / "record.json").read_text(encoding="utf-8"))
    assert sorted(data["entries"][S1]) == TEN and sorted(data["entries"][S2]) == TEN
    assert read.set_aside is None and read.record.entries[S2].held is False


def test_a_held_field_of_another_type_sets_the_file_aside(tmp_path):
    # Catches: a hand-edited `held` taken as true (an entry hidden for ever).
    path = tmp_path / "data" / "haides" / "record.json"
    path.parent.mkdir(parents=True)
    entry = {"id": None, "pid": None, "kind": "interactive", "name": None, "label": None, "cwd": "/home/user/p",
             "first_started_at": 1, "last_listed": 2.0, "state": "hidden", "hidden_at": 3.0, "held": "yes"}
    path.write_text(json.dumps({"version": 1, "folder": None, "entries": {S1: entry}}), encoding="utf-8")
    read = asyncio.run(RecordStore(Env(environ(tmp_path))).read(STAMP))
    assert read.record == Record(None, {}) and read.set_aside is not None    # set aside, never overwritten
