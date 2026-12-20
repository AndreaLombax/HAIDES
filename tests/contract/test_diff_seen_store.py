"""Contract of `adapters.diff_seen_store` (C6 of the look's second round): `diff_seen.json`, the sums each session's Diff tab last
showed the person, only inside `tmp_path` with the app's folders pointed there; the fake answers the same reads and
writes in memory. What one start writes the next start reads (the persistence half of H5, M-3). Every expected value
is written out here.
"""
import asyncio                                                               # the store's methods are coroutines
import os                                                                    # a file's mode
import stat                                                                  # the mode's bits
import threading                                                             # which thread wrote
from pathlib import Path                                                     # folders

import pytest                                                                # both sides; expected refusals

from ade.adapters import diff_seen_store                                     # the module, for its thread
from ade.adapters.diff_seen_store import DiffSeenStore, DiffSeenStoreError   # under test
from ade.adapters.env import Env                                             # a made-up environment
from tests.fakes.diff_seen_store import FakeDiffSeenStore                    # the same contract, in memory


def environ(root: Path) -> dict[str, str]:
    """The app's folders under the test's own folder; nothing of the person's."""
    return {"HOME": str(root / "home"), "XDG_CONFIG_HOME": str(root / "config"), "XDG_DATA_HOME": str(root / "data")}


def files_under(root: Path) -> list[str]:
    """Every file under `root`, relative, sorted (hidden temporary files included)."""
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


@pytest.mark.parametrize("side", ["real", "fake"])
def test_what_is_written_is_what_the_next_start_reads(tmp_path, side):
    # Catches: marks kept in memory only (every seen `+n,-n` back after a restart), or a first start that fails
    # because no file was ever written.
    fake = FakeDiffSeenStore()

    def store():                                                             # a new start over the same folders
        return DiffSeenStore(Env(environ(tmp_path))) if side == "real" else fake

    async def body():
        empty = await store().read()                                         # a first start: no file
        await store().write({"0000000a": (3, 1), "sid:00000000-0000-4000-8000-0000000000b1": (0, 7)})
        await store().write({"0000000a": (5, 2)})                            # whole: the other one is gone
        return empty, await store().read()
    assert asyncio.run(body()) == ({}, {"0000000a": (5, 2)})


def test_the_file_is_private_whole_and_in_the_data_folder(tmp_path):
    # Catches: a file other users can read, a temporary file left behind, or the file written elsewhere.
    asyncio.run(DiffSeenStore(Env(environ(tmp_path))).write({"0000000b": (4, 0), "0000000a": (3, 1)}))
    path = tmp_path / "data" / "haides" / "diff_seen.json"
    assert files_under(tmp_path) == ["data/haides/diff_seen.json"]          # alone, no temporary name left
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600                      # the person's only
    assert stat.S_IMODE(os.stat(path.parent).st_mode) == 0o700              # its folder too
    assert path.read_text(encoding="utf-8") == ('{\n "0000000a": {\n  "added": 3,\n  "removed": 1\n },\n'
                                                 ' "0000000b": {\n  "added": 4,\n  "removed": 0\n }\n}\n')  # sorted


@pytest.mark.parametrize("text, why", [
    ("{not json", "not JSON"), ('["0000000a"]', "not a JSON object"),
    ('{"0000000a": [3, 1]}', "is not a row key with its sums"), ('{"0000000a": {"added": 3}}', "is not a row key"),
    ('{"0000000a": {"added": -1, "removed": 0}}', "is not a row key"),
    ('{"0000000a": {"added": true, "removed": 0}}', "is not a row key"),
    ('{"0000000a": {"added": 1.5, "removed": 0}}', "is not a row key"),
    ('{"0000000a": {"added": 1, "removed": 0, "x": 1}}', "is not a row key"), ('{"": {"added": 1, "removed": 0}}', "is not a row key"),
])
def test_a_damaged_file_is_refused_with_its_name(tmp_path, text, why):
    # Catches: a damaged file read as marks (sums hidden by a guess) or one that stops the start unnamed.
    path = tmp_path / "data" / "haides" / "diff_seen.json"
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    with pytest.raises(DiffSeenStoreError, match=why) as refused:
        asyncio.run(DiffSeenStore(Env(environ(tmp_path))).read())
    assert str(path) in str(refused.value)                                   # the file is named


def test_the_fake_refuses_as_the_real_one_does():
    # Catches: a fake that cannot play an unreadable file or a full disk (the use case's two failures untested).
    fake = FakeDiffSeenStore()
    fake.unreadable, fake.unwritable = "made-up damage", "made-up full disk"  # both failures
    with pytest.raises(DiffSeenStoreError, match="made-up damage"):
        asyncio.run(fake.read())
    with pytest.raises(OSError):
        asyncio.run(fake.write({"0000000a": (1, 0)}))
    assert fake.writes == []                                                 # nothing recorded


def test_the_write_runs_in_a_worker_thread(tmp_path, monkeypatch):
    # Catches: the disk written on the loop's thread (the backend's loop would wait for the disk at each write).
    seen, loop_thread = [], []                                               # the threads that wrote; the loop's
    real = diff_seen_store.os.replace                                        # the move into place

    def replace(src, dst):                                                   # the same move, its thread recorded
        seen.append(threading.get_ident())
        return real(src, dst)
    monkeypatch.setattr(diff_seen_store.os, "replace", replace)

    async def body():
        loop_thread.append(threading.get_ident())                            # the loop's own thread
        await DiffSeenStore(Env(environ(tmp_path))).write({"0000000a": (2, 0)})
    asyncio.run(body())
    assert len(seen) == 1 and seen[0] != loop_thread[0]                      # written once, off the loop
