"""Contract of `adapters.seen_store` (the waits beside the marks), only inside
`tmp_path` with the app's folders pointed there; the fake answers the same reads and writes in memory. A file written
before the waits (`{row key: turns}`) still loads: its marks, no wait. Every expected value is written out here.
"""
import asyncio                                                               # the store's methods are coroutines
import os                                                                    # a file's mode
import stat                                                                  # the mode's bits
import threading                                                             # which thread wrote
from pathlib import Path                                                     # folders

import pytest                                                                # both sides; expected refusals

from ade.adapters import seen_store                                          # the module, for its thread
from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.seen_store import SeenFile, SeenStore, SeenStoreError      # under test
from tests.fakes.seen_store import FakeSeenStore                             # the same contract, in memory


def environ(root: Path) -> dict[str, str]:
    """The app's folders under the test's own folder; nothing of the person's."""
    return {"HOME": str(root / "home"), "XDG_CONFIG_HOME": str(root / "config"), "XDG_DATA_HOME": str(root / "data")}


def files_under(root: Path) -> list[str]:
    """Every file under `root`, relative, sorted (hidden temporary files included)."""
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


@pytest.mark.parametrize("side", ["real", "fake"])
def test_what_is_written_is_what_the_next_start_reads(tmp_path, side):
    # Catches: marks or waits kept in memory only (every question orange again, every age gone, after a restart),
    # or a read of a first start that fails because no file was ever written.
    def store():                                                             # a new start over the same folders
        return SeenStore(Env(environ(tmp_path))) if side == "real" else fake
    fake = FakeSeenStore()

    async def body():
        empty = await store().read()                                         # a first start: no file
        await store().write({"0000000a": 2, "sid:00000000-0000-4000-8000-0000000000b1": 7}, {"0000000b": (1.5, 3)})
        await store().write({"0000000a": 4}, {"0000000c": (1800000000.25, None)})  # whole: the others are gone
        return empty, await store().read()
    assert asyncio.run(body()) == (SeenFile({}, {}), SeenFile({"0000000a": 4}, {"0000000c": (1800000000.25, None)}))


def test_the_file_is_private_whole_and_in_the_data_folder(tmp_path):
    # Catches: a file other users can read, a temporary file left behind, or the file written elsewhere.
    asyncio.run(SeenStore(Env(environ(tmp_path))).write({"0000000a": 2}, {"0000000b": (1800000000.5, 3)}))
    path = tmp_path / "data" / "haides" / "seen.json"
    assert files_under(tmp_path) == ["data/haides/seen.json"]                   # alone, no temporary name left
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600                      # the person's only
    assert stat.S_IMODE(os.stat(path.parent).st_mode) == 0o700              # its folder too
    assert path.read_text(encoding="utf-8") == ('{\n "marks": {\n  "0000000a": 2\n },\n "waits": {\n  "0000000b": '
                                                 '{\n   "since": 1800000000.5,\n   "turns": 3\n  }\n }\n}\n')  # as written


@pytest.mark.parametrize("text, expected", [
    ('{"0000000a": 2, "sid:00000000-0000-4000-8000-0000000000b1": 0}',
     SeenFile({"0000000a": 2, "sid:00000000-0000-4000-8000-0000000000b1": 0}, {})),  # a flat file of marks, no waits
    ("{}", SeenFile({}, {})),                                                # an old file with no mark
    ('{"marks": {}, "waits": {"0000000a": {"since": 7, "turns": null}}}', SeenFile({}, {"0000000a": (7, None)})),
])
def test_a_file_written_before_the_waits_still_loads(tmp_path, text, expected):
    # Catches: a `seen.json` written before this change refused (its marks lost), or a wait whose turns are not
    # known refused.
    path = tmp_path / "data" / "haides" / "seen.json"
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    assert asyncio.run(SeenStore(Env(environ(tmp_path))).read()) == expected


@pytest.mark.parametrize("text, why", [
    ("{not json", "not JSON"), ('["0000000a"]', "not a JSON object"), ('{"0000000a": "2"}', "is not a row key"),
    ('{"0000000a": -1}', "is not a row key"), ('{"0000000a": true}', "is not a row key"), ('{"": 2}', "is not a row key"),
    ('{"marks": {"0000000a": -1}, "waits": {}}', "is not a row key"), ('{"marks": {}}', "marks and waits"),
    ('{"marks": {}, "waits": [], "x": 1}', "marks and waits"), ('{"marks": {}, "waits": []}', "is not an object"),
    ('{"marks": {}, "waits": {"0000000a": {"since": "now", "turns": 1}}}', "is not a wait"),
    ('{"marks": {}, "waits": {"0000000a": {"since": true, "turns": 1}}}', "is not a wait"),
    ('{"marks": {}, "waits": {"0000000a": {"since": 1, "turns": -2}}}', "is not a wait"),
    ('{"marks": {}, "waits": {"0000000a": {"since": 1}}}', "is not a wait"),
    ('{"marks": {}, "waits": {"": {"since": 1, "turns": 2}}}', "is not a wait"),
])
def test_a_damaged_file_is_refused_with_its_name(tmp_path, text, why):
    # Catches: a damaged file read as marks (a question calmed by a guess) or one that stops the start unnamed.
    path = tmp_path / "data" / "haides" / "seen.json"
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    with pytest.raises(SeenStoreError, match=why) as refused:
        asyncio.run(SeenStore(Env(environ(tmp_path))).read())
    assert str(path) in str(refused.value)                                   # the file is named


def test_the_write_runs_in_a_worker_thread(tmp_path, monkeypatch):
    # Catches: the disk written on the loop's thread (the backend's loop would wait for the disk at each mark).
    seen, loop_thread = [], []                                               # the threads that wrote; the loop's
    real = seen_store.os.replace                                             # the move into place

    def replace(src, dst):                                                   # the same move, its thread recorded
        seen.append(threading.get_ident())
        return real(src, dst)
    monkeypatch.setattr(seen_store.os, "replace", replace)

    async def body():
        loop_thread.append(threading.get_ident())                            # the loop's own thread
        await SeenStore(Env(environ(tmp_path))).write({"0000000a": 2}, {})
    asyncio.run(body())
    assert len(seen) == 1 and seen[0] != loop_thread[0]                      # written once, off the loop
