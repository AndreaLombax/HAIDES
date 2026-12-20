"""`Changes.file_diff` beside its reference (the reference is `test_changes_reference.py`): the caps and the cut stated, and
what is named instead of drawn (a binary file, a conflict, a submodule, an unchanged file, a folder outside any
repository), a git that fails said as an error, the checkout itself refused. Git's answers are scripted.
"""
import asyncio                                                               # the use case is async

import pytest                                                                # refusals

from ade.model.paths import OutsideRoot                                      # the checkout itself
from ade.model.settings import DIFF_MAX_LINES                                # the per-file cap
from tests.usecases.changes_rig import DIFF, STATUS, DiffRig, ordinary, status, untracked  # the rig


def asked(rig: DiffRig, path: str, *records: bytes) -> None:
    """Script `git status -- :(literal)<path>`: the file's own records."""
    rig.git.answer(*STATUS, "--", f":(literal){path}", stdout=status(*records))  # what git says of it


def diff_of(rig: DiffRig, path: str):
    """`file_diff` of the rig's session."""
    return asyncio.run(rig.changes.file_diff(rig.session(), path))           # one loop


def test_long_files_are_capped_and_the_cut_said():
    # Catches: a file's lines sent whole whatever their number (the page frozen by a generated file), or a cut
    # not stated, so the page draws a cut file as complete.
    rig = DiffRig()                                                          # a checkout
    rig.repository()                                                         # located
    rig.fs.add_file("big.txt", "".join(f"{n}\n" for n in range(DIFF_MAX_LINES + 5)))  # over the cap
    asked(rig, "big.txt", untracked(b"big.txt"))                             # untracked
    big = diff_of(rig, "big.txt")                                            # its lines
    assert (len(big["lines"]), big["cut"], big["lines"][-1]["new"]) == (DIFF_MAX_LINES, True, DIFF_MAX_LINES)
    hunk = b"@@ -1,0 +1,2005 @@\n" + b"".join(b"+%d\n" % n for n in range(DIFF_MAX_LINES + 5))  # a tracked one
    asked(rig, "gen.py", ordinary(b"gen.py"))                                # changed
    rig.git.answer(*DIFF, ":(literal)gen.py", stdout=b"diff --git a/gen.py b/gen.py\n" + hunk)  # git's lines
    gen = diff_of(rig, "gen.py")                                             # its lines
    assert (len(gen["lines"]), gen["cut"], gen["lines"][0]) == (DIFF_MAX_LINES, True,
                                                                {"kind": "+", "old": None, "new": 1, "text": "0",
                                                                 "pieces": [["", "0"]]})


@pytest.mark.parametrize("record, note", [
    (b"u UU N... 100644 100644 100644 100644 " + b"a" * 40 + b" " + b"b" * 40 + b" " + b"c" * 40 + b" x.py",
     "conflict"),                                                            # unmerged
    (ordinary(b"x.py", sub=b"SC.."), "submodule"),                           # a gitlink
    (None, "no change against HEAD"),                                        # git reports nothing for it
])
def test_named_not_drawn(record, note):
    # Catches: a conflict or a submodule drawn as lines it does not have, or an unchanged file drawn as an empty
    # diff without saying why.
    rig = DiffRig()                                                          # a checkout
    rig.repository()                                                         # located
    rig.fs.add_file("x.py", "x\n")                                           # on disk
    asked(rig, "x.py", *(() if record is None else (record,)))               # its record, or none
    assert diff_of(rig, "x.py") == {"path": "x.py", "lines": [], "cut": False, "more": None, "note": note}
    assert all(call[1] != "diff" for call in rig.git.calls)                  # never asked for lines


def test_binary_files_are_named():
    # Catches: a binary file's bytes split into made-up lines, tracked or untracked.
    rig = DiffRig()                                                          # a checkout
    rig.repository()                                                         # located
    asked(rig, "logo.png", ordinary(b"logo.png"))                            # tracked, changed
    rig.git.answer(*DIFF, ":(literal)logo.png", stdout=b"diff --git a/logo.png b/logo.png\nindex 1..2 100644\n"
                   b"Binary files a/logo.png and b/logo.png differ\n")      # git's words for it
    assert diff_of(rig, "logo.png")["note"] == "binary"                      # named
    rig.fs.add_file("blob.bin", b"\x00\x01")                                 # untracked, not text
    asked(rig, "blob.bin", untracked(b"blob.bin"))                           # untracked
    assert diff_of(rig, "blob.bin") == {"path": "blob.bin", "lines": [], "cut": False, "more": None, "note": "binary"}


def test_outside_a_repository_failing_git_and_the_checkout_itself():
    # Catches: a folder outside any repository answered as «no change», a failing git drawn as an empty file,
    # or the whole checkout diffed when the path names its root.
    rig = DiffRig()                                                          # git: «not a git repository»
    rig.fs.add_file("notes.txt", "x\n")                                      # a file of the folder
    assert diff_of(rig, "notes.txt")["note"] == "not a git repository: nothing to compare"
    rig.repository()                                                         # now a checkout
    rig.git.answer(*STATUS, "--", ":(literal)notes.txt", code=128, stderr="fatal: index file corrupt\n")
    with pytest.raises(RuntimeError, match="git status exited 128: fatal: index file corrupt"):
        diff_of(rig, "notes.txt")                                            # an error, with git's words
    with pytest.raises(OutsideRoot):                                         # the checkout is no file
        diff_of(rig, ".")
