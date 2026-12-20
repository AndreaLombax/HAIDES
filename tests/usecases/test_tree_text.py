"""`Tree.file_text`: a file's text for the file pane, confined after every link is followed, split by the
highlighter's classes, capped by `FILE_MAX_BYTES`; a file that is not text, or a folder, is named, not drawn.
"""
import pytest                                                                # the refusals

from ade.adapters.highlighter import Highlighter                             # the real classes, for one case
from ade.model.paths import OutsideRoot                                      # a path that leaves the checkout
from ade.model.settings import FILE_MAX_BYTES                                # the cap per file shown
from tests.usecases.tree_rig import ROOT, TreeRig, make_row, run             # the rig


def test_text_is_split_into_lines_of_pieces():
    """Each line a list of `[class, piece]` (plain with the fake highlighter); the highlighter is asked by the
    checkout-relative path; nothing cut. Would catch: lines lost, joined or reshaped for the page."""
    rig, row = TreeRig(), make_row()
    rig.fs.add_file("src/a.py", "x = 1\n\n# done\n")                         # three lines, one empty
    text = run(rig.tree.file_text(row, "src/a.py"))
    assert text == {"path": "src/a.py", "lines": [[["", "x = 1"]], [["", ""]], [["", "# done"]]], "cut": False,
                    "note": None}
    assert rig.highlighter.calls == ["src/a.py"] and rig.fs.read == [(f"{ROOT}/src/a.py", FILE_MAX_BYTES)]


def test_text_carries_the_highlighters_classes():
    """With the real highlighter a Python line carries its keyword and name classes. Would catch: the classes
    dropped between the highlighter and the page."""
    rig, row = TreeRig(highlighter=Highlighter()), make_row()                # the real classes
    rig.fs.add_file("f.py", "def go():\n")
    text = run(rig.tree.file_text(row, "f.py"))
    assert text["lines"] == [[["keyword", "def"], ["", " "], ["name", "go"], ["", "():"]]]


def test_a_large_file_is_cut_at_the_cap():
    """A file over `FILE_MAX_BYTES` is read up to the cap and said cut. Would catch: an uncapped read, or a cut
    file shown as whole."""
    rig, row = TreeRig(), make_row()
    rig.fs.add_file("big.txt", "a" * (FILE_MAX_BYTES + 10))                  # ten bytes over
    text = run(rig.tree.file_text(row, "big.txt"))
    assert text["cut"] is True and len(text["lines"][0][0][1]) == FILE_MAX_BYTES  # cut at the cap


def test_a_binary_file_is_named_not_drawn():
    """A file with a NUL byte answers no lines and a note. Would catch: binary bytes drawn as text."""
    rig, row = TreeRig(), make_row()
    rig.fs.add_file("img.bin", b"\x89PNG\x00\x01")
    text = run(rig.tree.file_text(row, "img.bin"))
    assert text == {"path": "img.bin", "lines": [], "cut": False, "note": "img.bin: not text"}


def test_a_folder_is_named_not_drawn():
    """A folder asked as a file answers a note. Would catch: an error page for a folder clicked in the pane."""
    rig, row = TreeRig(), make_row()
    rig.fs.add_file("docs/a.md", "a\n")
    text = run(rig.tree.file_text(row, "docs"))
    assert text == {"path": "docs", "lines": [], "cut": False, "note": "docs: a folder, not a file"}


def test_a_path_outside_is_refused_and_nothing_is_read():
    """A climbing path, an absolute path elsewhere and a link that leads out are refused before any read. Would
    catch: a file outside the checkout shown in the pane."""
    rig, row = TreeRig(), make_row()
    rig.fs.add_file("/home/user/secret.txt", "s\n")                          # outside the checkout
    rig.fs.add_link("leak.txt", "/home/user/secret.txt")                     # a link inside, leading out
    for path in ("../secret.txt", "/home/user/secret.txt", "leak.txt"):      # three ways out
        with pytest.raises(OutsideRoot):
            run(rig.tree.file_text(row, path))
    assert rig.fs.read == []                                                 # nothing was read
