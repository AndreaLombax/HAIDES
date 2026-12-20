"""Contract of `adapters.fs_reader`: the same checkout laid out on disk in `tmp_path` (the real reader) and in
memory under the same absolute paths (the fake), then the same assertions on both."""
import asyncio                                                               # the reader's coroutines
import os                                                                    # links and a named pipe
import threading                                                             # a read that may never end, watched
from pathlib import Path                                                     # folders

import pytest                                                                # parametrised sides

from ade.adapters import fs_reader                                           # its look at the path, stood in for
from ade.adapters.fs_reader import BinaryFile, FsReader                      # under test
from ade.model.tree import DIR, FILE, LINK, DirEntry                         # what a listing holds
from tests.fakes.fs_reader import FakeFsReader                               # the same contract, in memory

FILES = {"src/app.py": "print('hi')\n", "src/empty.txt": "", "big.txt": "é" * 10, "bin.dat": b"\x00\x01",
         "latin.txt": b"caff\xe8\n"}                                         # made-up files under the checkout
LINKS = {"inside-link": "src/app.py", "dir-link": "src", "outside-link": "../outside/secret.txt",
         "dangling-out": "../elsewhere/nothing"}                             # links as `ln -s` writes them


def lay_out(which: str, base: Path):
    """The checkout `base/checkout` with `FILES`, `LINKS` and a file outside it, on disk or in the fake."""
    root = base / "checkout"                                                 # the session's folder
    if which == "fake":                                                      # in memory, same paths
        fake = FakeFsReader(str(root))                                       # the fake disk
        for rel, data in FILES.items():                                      # each file
            fake.add_file(rel, data)                                         # in memory
        for rel, target in LINKS.items():                                    # each link
            fake.add_link(rel, target)                                       # as written
        fake.add_file(str(base / "outside" / "secret.txt"), "made-up")       # outside the checkout
        return fake, str(root)                                               # the reader and its root
    for rel, data in FILES.items():                                          # each file, on disk
        (root / rel).parent.mkdir(parents=True, exist_ok=True)               # its folder
        (root / rel).write_bytes(data.encode() if isinstance(data, str) else data)  # its bytes
    for rel, target in LINKS.items():                                        # each link, on disk
        os.symlink(target, root / rel)                                       # as written
    (base / "outside").mkdir()                                               # outside the checkout
    (base / "outside" / "secret.txt").write_text("made-up", encoding="utf-8")  # a file there
    return FsReader(), str(root)                                             # the reader and its root


@pytest.fixture(params=["real", "fake"])
def checkout(request, tmp_path):
    """Each test runs on both sides; `tmp_path` resolved so that no link lies above the checkout."""
    return lay_out(request.param, tmp_path.resolve())                        # (reader, root)


def test_list_dir_lists_names_kinds_and_links_without_following_them(checkout):
    """Every name with its kind; a link is a link (never followed), `outside` when it resolves out of the root,
    a dangling one included. Would catch: a link to `/etc` listed as a folder and then walked into."""
    reader, root = checkout                                                  # either side
    listed = sorted(asyncio.run(reader.list_dir(root, root)), key=lambda e: e.name)  # unsorted by contract
    assert listed == [DirEntry("big.txt", FILE), DirEntry("bin.dat", FILE), DirEntry("dangling-out", LINK, True),
                      DirEntry("dir-link", LINK, False), DirEntry("inside-link", LINK, False),
                      DirEntry("latin.txt", FILE), DirEntry("outside-link", LINK, True), DirEntry("src", DIR)]
    assert sorted(e.name for e in asyncio.run(reader.list_dir(root + "/src", root))) == ["app.py", "empty.txt"]


def test_read_text_bounds_the_read_and_never_splits_a_character(checkout):
    """Text up to `max_bytes`, with whether it was cut; a cut through a two-byte character leaves it out; an empty
    file is `("", False)`; a link is read through. Would catch: a whole 1 GB file read, or a broken character shown."""
    reader, root = checkout                                                  # either side
    read = lambda rel, n: asyncio.run(reader.read_text(f"{root}/{rel}", n))  # one read
    assert read("src/app.py", 1024) == ("print('hi')\n", False)              # whole
    assert read("big.txt", 20) == ("é" * 10, False)                          # exactly the bound: not cut
    assert read("big.txt", 5) == ("éé", True)                                # the fifth byte splits a character
    assert read("src/empty.txt", 10) == ("", False) and read("inside-link", 6) == ("print(", True)


def test_binary_and_unreadable_files_are_typed_errors(checkout):
    """A NUL or a non-UTF-8 byte is `BinaryFile` naming the file; a folder, a missing file are `OSError`.
    Would catch: a binary file drawn as garbage, or a missing one shown as empty."""
    reader, root = checkout                                                  # either side
    for rel, reason in (("bin.dat", "not text"), ("latin.txt", "not UTF-8 text")):  # named, not drawn
        with pytest.raises(BinaryFile, match=f"{rel}: {reason}"):
            asyncio.run(reader.read_text(f"{root}/{rel}", 1024))
    for rel, error in (("src", IsADirectoryError), ("absent.txt", FileNotFoundError)):  # the system's errors
        with pytest.raises(error):
            asyncio.run(reader.read_text(f"{root}/{rel}", 1024))
    with pytest.raises(FileNotFoundError):                                   # a folder that is not there
        asyncio.run(reader.list_dir(f"{root}/absent", root))


def test_resolve_follows_every_link_for_the_confinement_check(checkout, tmp_path):
    """The absolute path after every link, through a linked folder too; a link out of the checkout resolves out
    of it (the caller then refuses it); a missing path raises. Would catch: a path confined before its links
    were followed."""
    reader, root = checkout                                                  # either side
    resolve = lambda rel: asyncio.run(reader.resolve(f"{root}/{rel}"))       # one resolution
    assert resolve("inside-link") == resolve("dir-link/app.py") == f"{root}/src/app.py"  # both links followed
    assert resolve("outside-link") == str(tmp_path.resolve() / "outside" / "secret.txt")  # out of the checkout
    for rel in ("absent.txt", "dangling-out"):                               # nothing there
        with pytest.raises(OSError):                                         # raised, never a guess
            resolve(rel)


def test_a_named_pipe_is_not_read(tmp_path):
    """A pipe in a checkout is `BinaryFile` («not a regular file»), never opened.
    Would catch: the backend blocked for ever opening a FIFO nobody writes to."""
    os.mkfifo(tmp_path / "pipe")                                             # a named pipe
    with pytest.raises(BinaryFile, match="not a regular file"):              # refused before opening
        asyncio.run(FsReader().read_text(str(tmp_path / "pipe"), 1024))


def test_a_file_swapped_for_a_pipe_after_the_look_never_blocks_the_read(tmp_path, monkeypatch):
    """The swap between a look at the path and its open: the module's `os.stat` answers «a regular file» for a path
    that is a named pipe; the read, in a thread joined with a time limit, has raised `BinaryFile` («not a regular
    file») within a second, and no writer is ever opened. Would catch: the worker thread blocked for good on a pipe
    nobody writes to (the file pane's read never answered)."""
    pipe, regular = tmp_path / "pipe", tmp_path / "regular.txt"              # made-up names in the test's folder
    os.mkfifo(pipe)                                                          # the pipe the file became
    regular.write_text("made-up\n", encoding="utf-8")                        # what the look believes it is
    real_stat = os.stat                                                      # the system's look
    monkeypatch.setattr(fs_reader.os, "stat", lambda path, *args, **kwargs: real_stat(
        regular if str(path) == str(pipe) else path, *args, **kwargs))       # «a regular file» for the pipe only
    outcome: dict = {}                                                       # what the read gave
    def read() -> None:
        """The read as the file pane asks it, in a thread of its own."""
        try:
            outcome["text"] = asyncio.run(FsReader().read_text(str(pipe), 1024))  # the public read
        except Exception as error:                                           # noqa: BLE001 — judged below
            outcome["error"] = error                                         # kept
    worker = threading.Thread(target=read, daemon=True)                      # never holds the run's end
    worker.start()                                                           # the read begins
    worker.join(1.0)                                                         # a second at most
    stuck = worker.is_alive()                                                # still waiting on the pipe
    if stuck:                                                                # the defect: freed after the verdict,
        os.close(os.open(pipe, os.O_WRONLY | os.O_NONBLOCK))                 # so that the run can end
        worker.join(5.0)                                                     # it reads the end and returns
    assert not stuck, "the read waited on a pipe"                            # refused at once
    assert isinstance(outcome.get("error"), BinaryFile) and "not a regular file" in str(outcome["error"]), outcome
