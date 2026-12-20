"""Contract of `FsReader.list_folders`: the names of the directories directly under a path, a link
that leads to a directory counted; no file named, nothing opened; raising as the disk does. The same folder laid out
on disk under `tmp_path` (the real reader) and in memory under the same absolute paths (the fake), the same
assertions on both."""
import asyncio                                                               # the reader's coroutines
import os                                                                    # links
from pathlib import Path                                                     # folders

import pytest                                                                # parametrised sides

from ade.adapters.fs_reader import FsReader                                  # under test
from tests.fakes.fs_reader import FakeFsReader                               # the same contract, in memory

DIRS = ("alpha", "beta/inner", ".hidden")                                    # made-up folders under the base
FILES = ("notes.txt", "beta/file.txt")                                       # made-up files
LINKS = {"to-alpha": "alpha", "to-notes": "notes.txt", "broken": "nowhere"}  # a folder's, a file's, none's


def lay_out(which: str, base: Path):
    """`base/home` with `DIRS`, `FILES` and `LINKS`, on disk or in the fake; (reader, the folder's path)."""
    home = base / "home"                                                     # the folder listed
    if which == "fake":                                                      # in memory, same paths
        fake = FakeFsReader(str(home))                                       # the fake disk
        for rel in DIRS:                                                     # each folder
            fake.add_dir(rel)                                                # in memory
        for rel in FILES:                                                    # each file
            fake.add_file(rel, "made-up\n")                                  # in memory
        for rel, target in LINKS.items():                                    # each link
            fake.add_link(rel, target)                                       # as written
        return fake, str(home)                                               # the reader, the folder
    for rel in DIRS:                                                         # on disk
        (home / rel).mkdir(parents=True)                                     # each folder
    for rel in FILES:                                                        # each file
        (home / rel).write_text("made-up\n", encoding="utf-8")               # its text
    for rel, target in LINKS.items():                                        # each link
        os.symlink(target, home / rel)                                       # as `ln -s` writes it
    return FsReader(), str(home)                                             # the reader, the folder


@pytest.fixture(params=["real", "fake"])
def side(request, tmp_path):
    """Each side of the contract, laid out the same."""
    return lay_out(request.param, tmp_path)                                  # (reader, folder)


def test_folders_only_a_link_to_a_folder_counts(side):
    # Catches: a file named in the list, a link to a file or a broken link offered as a folder, or a link to a
    # folder left out (a person's folders are often links).
    reader, home = side                                                      # this side
    assert sorted(asyncio.run(reader.list_folders(home))) == [".hidden", "alpha", "beta", "to-alpha"]


def test_a_folder_under_it_is_listed_alone(side):
    # Catches: a listing that walks down (only the folders directly under the path are named).
    reader, home = side                                                      # this side
    assert asyncio.run(reader.list_folders(f"{home}/beta")) == ["inner"]     # its one folder, not its file


@pytest.mark.parametrize("rel, error", [("missing", FileNotFoundError), ("notes.txt", NotADirectoryError)])
def test_a_path_that_is_no_folder_raises_as_the_disk_does(side, rel, error):
    # Catches: a missing folder answered as an empty one (the person would read «no folders here»).
    reader, home = side                                                      # this side
    with pytest.raises(error):
        asyncio.run(reader.list_folders(f"{home}/{rel}"))                    # raised, never an empty list
