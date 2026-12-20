"""Contract of `adapters.ready_store`: `ready.json`, the «ready» marks kept across a start (the rows ready, the rows that
read «working» at the last whole read), only inside `tmp_path` with the app's folders pointed there; the fake answers
the same reads and writes in memory. What one start writes the next start reads. Every expected value is written out
here.
"""
import asyncio                                                               # the store's methods are coroutines
import os                                                                    # a file's mode
import stat                                                                  # the mode's bits
import threading                                                             # which thread read and wrote
from pathlib import Path                                                     # folders

import pytest                                                                # both sides; expected refusals

from ade.adapters import ready_store                                         # the module, for its thread and its move
from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.ready_store import ReadyFile, ReadyStore, ReadyStoreError  # under test
from tests.fakes.ready_store import FakeReadyStore                           # the same contract, in memory

A, B, C = "0000000a", "0000000b", "0000000c"                                 # three row keys
S = "sid:00000000-0000-4000-8000-0000000000b1"                               # a row named by its conversation


def environ(root: Path) -> dict[str, str]:
    """The app's folders under the test's own folder; nothing of the person's."""
    return {"HOME": str(root / "home"), "XDG_CONFIG_HOME": str(root / "config"), "XDG_DATA_HOME": str(root / "data")}


def files_under(root: Path) -> list[str]:
    """Every file under `root`, relative, sorted (hidden temporary files included)."""
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


@pytest.mark.parametrize("side", ["real", "fake"])
def test_what_is_written_is_what_the_next_start_reads(tmp_path, side):
    # Catches: marks kept in memory only (every finished row grey after a restart), or a first start that fails
    # because no file was ever written.
    fake = FakeReadyStore()

    def store():                                                             # a new start over the same folders
        return ReadyStore(Env(environ(tmp_path))) if side == "real" else fake

    async def body():
        empty = await store().read()                                         # a first start: no file
        await store().write([A, S], [C])
        await store().write([B], [])                                         # whole: the others are gone
        return empty, await store().read()
    assert asyncio.run(body()) == (ReadyFile([], []), ReadyFile([B], []))


def test_the_file_is_private_whole_and_in_the_data_folder(tmp_path):
    # Catches: a file other users can read, a temporary file left behind, or the file written elsewhere.
    asyncio.run(ReadyStore(Env(environ(tmp_path))).write([A, S], [C]))
    path = tmp_path / "data" / "haides" / "ready.json"
    assert files_under(tmp_path) == ["data/haides/ready.json"]              # alone, no temporary name left
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600                      # the person's only
    assert stat.S_IMODE(os.stat(path.parent).st_mode) == 0o700              # its folder too
    assert path.read_text(encoding="utf-8") == ('{\n "ready": [\n  "0000000a",\n  '
                                                 '"sid:00000000-0000-4000-8000-0000000000b1"\n ],\n'
                                                 ' "working": [\n  "0000000c"\n ]\n}\n')  # as written


@pytest.mark.parametrize("text, why", [
    ("{not json", "not JSON"), ('["0000000a"]', "an object of ready and working"),
    ('{"ready": []}', "an object of ready and working"),
    ('{"ready": [], "working": [], "x": []}', "an object of ready and working"),
    ('{"ready": {}, "working": []}', "ready is not a list of row keys"),
    ('{"ready": [1], "working": []}', "ready is not a list of row keys"),
    ('{"ready": [""], "working": []}', "ready is not a list of row keys"),
    ('{"ready": [], "working": [null]}', "working is not a list of row keys"),
    ('{"ready": ["0000000a", "0000000a"], "working": []}', "ready names a row twice"),
    ('{"ready": [], "working": ["0000000b", "0000000b"]}', "working names a row twice"),
])
def test_a_damaged_file_is_refused_with_its_name(tmp_path, text, why):
    # Catches: a damaged file read as marks (a row lit by a guess) or one that stops the start unnamed.
    path = tmp_path / "data" / "haides" / "ready.json"
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ReadyStoreError, match=why) as refused:
        asyncio.run(ReadyStore(Env(environ(tmp_path))).read())
    assert str(path) in str(refused.value)                                   # the file is named


def test_a_file_that_is_not_text_is_refused_with_its_name(tmp_path):
    # Catches: bytes that are not UTF-8 raised as a bare decoding error (the start would not say which file).
    path = tmp_path / "data" / "haides" / "ready.json"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"\xff\xfe\x00")                                        # not text
    with pytest.raises(ReadyStoreError, match="cannot be read") as refused:
        asyncio.run(ReadyStore(Env(environ(tmp_path))).read())
    assert str(path) in str(refused.value)                                   # the file is named


DEEP = "[" * 100_000 + "]" * 100_000                                         # nested past what the parser's stack holds
LONG = '{"ready": [' + "1" * 5000 + '], "working": []}'                      # a number of 5000 digits: past 4300
LARGE = '{"ready": [], "working": []}' + " " * (1024 * 1024)                 # well formed, yet past the 1 MiB bound


# DEEP: refused as unreadable where the parser's stack ends first, as not the two lists where it holds (a larger stack)
@pytest.mark.parametrize("text, why", [(DEEP, "cannot be read|an object of ready and working is expected"),
                                       (LONG, "cannot be read"), (LARGE, "larger than")],
                         ids=["nested", "digits", "large"])
def test_a_file_too_deep_too_long_or_too_large_is_refused_with_its_name(tmp_path, text, why):
    # Catches: a damaged file whose error is not the store's (a `RecursionError`, a bare `ValueError`) leaving the
    # start unnamed, or a file far larger than any real one read whole.
    path = tmp_path / "data" / "haides" / "ready.json"
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ReadyStoreError, match=why) as refused:
        asyncio.run(ReadyStore(Env(environ(tmp_path))).read())
    assert str(path) in str(refused.value)                                   # the file is named


def test_a_key_in_both_lists_is_read_as_written(tmp_path):
    # Catches: a file refused because one row is in both lists (the rule decides what it means at the next read).
    path = tmp_path / "data" / "haides" / "ready.json"
    path.parent.mkdir(parents=True)
    path.write_text('{"working": ["0000000a"], "ready": ["0000000a"]}', encoding="utf-8")
    assert asyncio.run(ReadyStore(Env(environ(tmp_path))).read()) == ReadyFile([A], [A])


def test_an_interrupted_write_leaves_the_old_file_or_the_new_one(tmp_path, monkeypatch):
    # Catches: a crash in the middle of a write leaving half a file (read as damaged at the next start: every mark
    # lost) or a temporary file behind.
    store = ReadyStore(Env(environ(tmp_path)))                               # one data folder
    asyncio.run(store.write([A], []))                                        # the old file
    real = ready_store.os.replace                                            # the move into place

    def crash(src, dst):                                                     # the process dies before the move
        raise OSError(5, "made-up crash before the move")
    monkeypatch.setattr(ready_store.os, "replace", crash)
    with pytest.raises(OSError, match="made-up crash"):
        asyncio.run(store.write([B], [C]))
    monkeypatch.setattr(ready_store.os, "replace", real)                     # the disk works again
    old = asyncio.run(store.read())                                          # what a start would find now
    left = files_under(tmp_path)                                             # no temporary name
    asyncio.run(store.write([B], [C]))                                       # the next write
    assert (old, left, asyncio.run(store.read())) == (ReadyFile([A], []), ["data/haides/ready.json"],
                                                      ReadyFile([B], [C]))


def test_the_fake_refuses_as_the_real_one_does():
    # Catches: a fake that cannot play an unreadable file or a full disk (the use case's two failures untested).
    fake = FakeReadyStore()
    fake.unreadable, fake.unwritable = "made-up damage", "made-up full disk"  # both failures
    with pytest.raises(ReadyStoreError, match="made-up damage"):
        asyncio.run(fake.read())
    with pytest.raises(OSError):
        asyncio.run(fake.write([A], []))
    assert fake.writes == []                                                 # nothing recorded


def test_the_read_and_the_write_run_in_a_worker_thread(tmp_path, monkeypatch):
    # Catches: the disk read or written on the loop's thread (the backend's loop would wait for the disk).
    seen, loop_thread = [], []                                               # the threads that touched it; the loop's
    real_replace, real_read = ready_store.os.replace, ready_store._read      # the move into place; the read

    def replace(src, dst):                                                   # the same move, its thread recorded
        seen.append(threading.get_ident())
        return real_replace(src, dst)

    def read(path):                                                          # the same read, its thread recorded
        seen.append(threading.get_ident())
        return real_read(path)
    monkeypatch.setattr(ready_store.os, "replace", replace)
    monkeypatch.setattr(ready_store, "_read", read)

    async def body():
        loop_thread.append(threading.get_ident())                            # the loop's own thread
        store = ReadyStore(Env(environ(tmp_path)))
        await store.write([A], [])
        await store.read()
    asyncio.run(body())
    assert len(seen) == 2 and loop_thread[0] not in seen                     # once each, off the loop
