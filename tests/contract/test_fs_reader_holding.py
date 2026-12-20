"""Contract of `FsReader.folders_holding`: in one look, which folders directly under a folder hold a relative path,
each with where it leads; a name that starts with a dot never looked in; a link to a folder counted, a broken link
and a loop of links not, and neither fails the look; None past the cap; raising as the disk does for the folder
itself. The same folder laid out on disk under `tmp_path` (the real reader) and in memory under the same absolute
paths (the fake), the same assertions on both."""
import asyncio                                                               # the reader's coroutines
import os                                                                    # links
from pathlib import Path                                                     # folders

import pytest                                                                # parametrised sides

from ade.adapters.fs_reader import FsReader                                  # under test
from tests.fakes.fs_reader import FakeFsReader                               # the same contract, in memory

FILES = ("code/Task/x.md", ".hidden/Task/y.md", "other/z.md", "notes.txt")   # made-up files
LINKS = {"code-link": "code", "broken": "nowhere", "loop": "loop", "to-notes": "notes.txt",
         "other/round": "round"}                                             # a folder's, none's, loops, a file's


def lay_out(which: str, base: Path):
    """`base/home` with `FILES` and `LINKS`, on disk or in the fake; (reader, the folder's path)."""
    home = base / "home"                                                     # the folder looked in
    if which == "fake":                                                      # in memory, same paths
        fake = FakeFsReader(str(home))                                       # the fake disk
        for rel in FILES:                                                    # each file, its folders
            fake.add_file(rel, "made-up\n")                                  # in memory
        for rel, target in LINKS.items():                                    # each link
            fake.add_link(rel, target)                                       # as written
        return fake, str(home)                                               # the reader, the folder
    for rel in FILES:                                                        # on disk
        (home / rel).parent.mkdir(parents=True, exist_ok=True)               # its folders
        (home / rel).write_text("made-up\n", encoding="utf-8")               # its text
    for rel, target in LINKS.items():                                        # each link
        os.symlink(target, home / rel)                                       # as `ln -s` writes it
    return FsReader(), str(home)                                             # the reader, the folder


@pytest.fixture(params=["real", "fake"])
def side(request, tmp_path):
    """Each side of the contract, laid out the same."""
    return lay_out(request.param, tmp_path)                                  # (reader, folder)


def look(reader, folder: str, path: str, most: int = 128):
    """One look, run to its end."""
    return asyncio.run(reader.folders_holding(folder, path, most))           # the answer


def test_the_holders_in_name_order_two_names_of_one_file_alike(side):
    # Catches: a dot folder looked in, a link to a folder left out, a broken link or a loop failing the whole look
    # (C1), the names out of order, or the real path missing (C6 could not tell one file under two names).
    reader, home = side                                                      # this side
    found = look(reader, home, "Task/x.md")                                  # `code` and its link hold it
    assert [name for name, _ in found] == ["code", "code-link"], found
    assert found[0][1] == found[1][1] and found[0][1].endswith("/code/Task/x.md"), found
    assert look(reader, home, "Task/y.md") == []                             # only `.hidden` holds it: skipped


def test_nothing_held_a_loop_below_and_a_file_asked_as_a_folder_are_no_holders(side):
    # Catches: a path no folder holds answered with a folder, or a loop of links one level down raised out of the look.
    reader, home = side                                                      # this side
    assert look(reader, home, "Task/none.md") == []                          # nobody holds it
    assert look(reader, home, "round/x.md") == []                            # `other/round` loops: skipped
    assert look(reader, home, "z.md/x") == []                                # a file asked as a folder


def test_past_the_cap_the_answer_is_none_counted_after_the_dot_names(side):
    # Catches: a cap that counts the dot folders or the links that lead nowhere, or a look that goes on past it (D2).
    reader, home = side                                                      # this side: `code`, `code-link`, `other`
    assert [name for name, _ in look(reader, home, "Task/x.md", 3)] == ["code", "code-link"]
    assert look(reader, home, "Task/x.md", 2) is None                        # the third folder is past the cap


@pytest.mark.parametrize("rel, error", [("missing", FileNotFoundError), ("notes.txt", NotADirectoryError)])
def test_a_folder_that_is_no_folder_raises_as_the_disk_does(side, rel, error):
    # Catches: a missing folder answered as one holding nothing (C1: the caller must see the disk's refusal).
    reader, home = side                                                      # this side
    with pytest.raises(error):
        look(reader, f"{home}/{rel}", "Task/x.md")                           # raised, never an empty list
