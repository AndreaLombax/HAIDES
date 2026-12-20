"""A read of the Diff tab's or the Files tree's that meets a missing or
unreadable file refuses in the app's own words, naming the path as it was asked, never the system's raw error with
its number and the absolute path (`[Errno 2] No such file or directory: '/home/…'`).
"""
import pytest                                                                # the refusals

from tests.usecases.changes_rig import STATUS, DiffRig, status, untracked    # C's `Changes` over a scripted git
from tests.usecases.tree_rig import ROOT, TreeRig, make_row, run             # D's `Tree` over C's `Changes`


def test_a_missing_file_is_refused_in_the_apps_words():
    """`file` of a file that is not there. Would catch: `[Errno 2] No such file or directory: '/home/…'` answered
    to the page as it is."""
    rig, row = TreeRig(), make_row()
    with pytest.raises(FileNotFoundError) as refused:
        run(rig.tree.file_text(row, "src/gone.py"))
    assert str(refused.value) == "src/gone.py: no such file or folder in the checkout"


def test_an_unreadable_file_is_refused_in_the_apps_words():
    """`file` of a file the system does not let ade read. Would catch: the system's error number and the absolute
    path in the answer."""
    rig, row = TreeRig(), make_row()
    rig.fs.add_file("locked.txt", "x\n")
    rig.fs.refused.add(f"{ROOT}/locked.txt")                                 # the system will not let it be read
    with pytest.raises(PermissionError) as refused:
        run(rig.tree.file_text(row, "locked.txt"))
    assert str(refused.value) == "locked.txt: not readable here (permission refused)"


def test_a_missing_folder_is_refused_in_the_apps_words():
    """`ls` of a folder that is not there. Would catch: the system's raw error with the absolute path."""
    rig, row = TreeRig(), make_row()
    rig.fs.add_file("src/a.py", "a\n")
    with pytest.raises(FileNotFoundError) as refused:
        run(rig.tree.listing(row, "nowhere"))
    assert str(refused.value) == "nowhere: no such file or folder in the checkout"


def test_a_file_gone_since_the_status_is_refused_in_the_apps_words():
    """`file-diff` of an untracked file git listed and that is gone before its read. Would catch: the system's raw
    error with the absolute path."""
    rig = DiffRig()
    rig.repository(untracked(b"new.py"))                                     # listed by git, never on disk
    rig.git.answer(*STATUS, "--", ":(literal)new.py", stdout=status(untracked(b"new.py")))  # and of itself
    with pytest.raises(FileNotFoundError) as refused:
        run(rig.changes.file_diff(rig.session(), "new.py"))
    assert str(refused.value) == "new.py: no such file or folder in the checkout"
