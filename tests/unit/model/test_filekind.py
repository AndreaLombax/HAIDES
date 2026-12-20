"""A file's kind for its icon: ONE pure rule in
`model/` decides one of nine kinds by the file's name, and both the tree's nodes and the Diff tab's files carry
it, so that neither page decides it (one dim glyph per kind).
"""
import pytest                                                                # cases

from ade.model.filekind import ARCHIVE, CODE, DATA, IMAGE, OTHER, TEXT, file_kind  # under test
from tests.usecases.changes_rig import DiffRig, ordinary, untracked          # C's `Changes` over a scripted git
from tests.usecases.tree_rig import TreeRig, make_row, run                   # D's `Tree` over C's `Changes`


@pytest.mark.parametrize("name, kind", [
    ("loader.py", CODE), ("App.TSX", CODE), ("build.sh", CODE), ("style.css", CODE), ("Main.java", CODE),
    ("pyproject.toml", DATA), ("data.JSON", DATA), ("ci.yml", DATA), ("uv.lock", DATA), (".env", DATA),
    ("README.md", TEXT), ("Makefile", CODE), ("logo.png", IMAGE), ("py", OTHER), ("archive.tar.gz", ARCHIVE)])
def test_the_rule_by_the_name(name, kind):
    # Catches: a kind decided by anything but the name's extension, or a case-sensitive extension.
    assert file_kind(name) == kind


def test_both_pages_are_given_the_kind():
    # Catches: a page left to decide the colour of an icon (the rule written twice, drifting).
    rig, row = TreeRig(), make_row()
    rig.fs.add_file("a.py", "a\n"), rig.fs.add_file("conf.toml", "c\n"), rig.fs.add_dir("src")
    rig.select(row)
    run(rig.tree.follow(row))
    tree = {n["name"]: n["file_kind"] for n in rig.pushes.files()["listings"][""]["nodes"]}
    assert tree == {"src": OTHER, "a.py": CODE, "conf.toml": DATA}           # a folder takes no colour of its own
    diff = DiffRig()
    diff.repository(ordinary(b"a.py"), untracked(b"notes.md"), numstat=b"1\t0\ta.py\0")
    diff.fs.add_file("notes.md", "n\n")
    panel = run(diff.changes.groups(diff.session()))
    assert {f["path"]: f["file_kind"] for f in panel["second"]} == {"a.py": CODE, "notes.md": TEXT}
