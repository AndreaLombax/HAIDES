"""`usecases/tree`: one directory at a time, confined, hidden folders left out, capped, changed files marked; the
pushed `panels.files` follows a create, a rename and a delete by reading again only the directory each names.
The events are the watcher's vocabulary (`tests/contract/test_fs_watch.py::test_event_vocabulary`): a
create is one `added`, a delete one `deleted`, a rename one `added` (new name) and one `deleted` (old name).
"""
import pytest                                                                # the refusals

from ade.model.changes import Counts, FileEntry, Status                      # what git reported
from ade.model.paths import OutsideRoot                                      # a path that leaves the checkout
from ade.model.settings import DIR_MAX_ENTRIES                               # the cap per directory
from ade.model.tree import ADDED, DELETED, MODIFIED, FsEvent                 # the watcher's vocabulary
from tests.usecases.tree_rig import ROOT, TreeRig, make_row, names, run      # the rig


def checkout(rig: TreeRig) -> None:
    """A small checkout: two folders, three files, a hidden folder and a `node_modules`."""
    for path in ("src/old.txt", "src/main.py", "gone.txt", "keep.txt", ".git/HEAD", "node_modules/x.js", "docs/a.md"):
        rig.fs.add_file(path, "x\n")                                         # each with a line


def test_tree_follows_create_rename_delete():
    """After `follow` and opening `src`, a create, a rename and a delete each show in `panels.files`, and
    each batch lists only the directory its events name. Would catch: a full re-read on every event, a rename
    seen as one change, a delete that leaves its line, or an event in a folder never opened causing a read."""
    rig, row = TreeRig(), make_row()                                         # an empty checkout
    checkout(rig)                                                            # filled
    rig.select(row)                                                          # the selected session

    async def body():
        await rig.tree.follow(row)                                           # the root listed
        await rig.tree.listing(row, "src")                                   # a folder opened
        seen = {}                                                            # what each step showed
        rig.fs.listed.clear()                                                # from here, count the reads
        rig.fs.add_file("new.txt", "n\n")                                    # a create
        await rig.tree.on_events(row, [FsEvent(ADDED, f"{ROOT}/new.txt")])
        seen["create"] = (names(rig.pushes.files()["listings"][""]), list(rig.fs.listed))
        rig.fs.listed.clear()
        rig.fs.remove("src/old.txt"), rig.fs.add_file("src/renamed.txt", "x\n")  # a rename
        await rig.tree.on_events(row, [FsEvent(ADDED, f"{ROOT}/src/renamed.txt"), FsEvent(DELETED, f"{ROOT}/src/old.txt")])
        seen["rename"] = (names(rig.pushes.files()["listings"]["src"]), list(rig.fs.listed))
        rig.fs.listed.clear()
        rig.fs.remove("gone.txt")                                            # a delete
        await rig.tree.on_events(row, [FsEvent(DELETED, f"{ROOT}/gone.txt")])
        seen["delete"] = (names(rig.pushes.files()["listings"][""]), list(rig.fs.listed))
        rig.fs.listed.clear()
        rig.fs.add_file("docs/b.md", "b\n")                                  # in a folder never opened
        await rig.tree.on_events(row, [FsEvent(ADDED, f"{ROOT}/docs/b.md"), FsEvent(MODIFIED, f"{ROOT}/keep.txt")])
        seen["unlisted"] = list(rig.fs.listed)
        return seen
    seen = run(body())
    assert seen["create"] == ([["docs", "dir", None], ["src", "dir", None], ["gone.txt", "file", None],
                               ["keep.txt", "file", None], ["new.txt", "file", None]], [ROOT])  # the root alone
    assert seen["rename"] == ([["main.py", "file", None], ["renamed.txt", "file", None]], [f"{ROOT}/src"])  # src alone
    assert seen["delete"] == ([["docs", "dir", None], ["src", "dir", None], ["keep.txt", "file", None],
                               ["new.txt", "file", None]], [ROOT])           # the root alone
    assert seen["unlisted"] == []                                            # nothing listed was touched


def test_follow_pushes_the_root_with_hidden_folders_left_out():
    """`follow` lists the root: folders first, then files, by name; `.git` and `node_modules` left out; the
    panel's root is the session's folder. Would catch: a hidden folder listed, or an unsorted listing."""
    rig, row = TreeRig(), make_row()
    checkout(rig)
    rig.select(row)
    run(rig.tree.follow(row))                                                # listed and pushed
    files = rig.pushes.files()                                               # as the page gets it
    assert files["root"] == ROOT and list(files["listings"]) == [""] and files["notes"] == []
    assert names(files["listings"][""]) == [["docs", "dir", None], ["src", "dir", None], ["gone.txt", "file", None],
                                            ["keep.txt", "file", None]]
    assert files["listings"][""]["more"] == 0                                # nothing cut


def test_changed_files_are_marked_from_the_status_and_a_deleted_file_is_listed():
    """Marks from the Diff tab's status: a modified file `modified`, an untracked one `added`, a folder holding a
    change `modified`, and a file deleted from disk listed in its folder, marked `deleted`. Would catch: marks
    missing, a folder left unmarked, or a deleted file vanishing from the tree (it is drawn struck)."""
    rig, row = TreeRig(), make_row()
    checkout(rig)
    rig.fs.add_file("src/new.py", "n\n")                                     # untracked on disk
    rig.git.entries = [FileEntry("src/lost.py", Status.DELETED, Counts(0, 3)),  # gone from disk
                       FileEntry("src/main.py", Status.MODIFIED, Counts(1, 1)), FileEntry("src/new.py", Status.UNTRACKED)]
    rig.select(row)

    async def body():
        await rig.tree.follow(row)                                           # the root, marked
        return await rig.tree.listing(row, "src")                            # the folder, marked
    src = run(body())
    assert names(rig.pushes.files()["listings"][""])[1] == ["src", "dir", "modified"]  # something under it changed
    assert names(src) == [["lost.py", "file", "deleted"], ["main.py", "file", "modified"], ["new.py", "file", "added"],
                          ["old.txt", "file", None]]                         # the deleted one in its place by name
    assert names(rig.pushes.files()["listings"]["src"]) == names(src)        # joined the pushed panel


def test_a_listing_is_capped_and_says_how_many_more():
    """A directory of more than `DIR_MAX_ENTRIES` names keeps the first ones and counts the rest. Would catch: an
    uncapped listing sent to the page."""
    rig, row = TreeRig(), make_row()
    for i in range(DIR_MAX_ENTRIES + 7):                                     # seven over the cap
        rig.fs.add_file(f"many/f{i:04d}.txt")
    listing = run(rig.tree.listing(row, "many"))
    assert len(listing["nodes"]) == DIR_MAX_ENTRIES and listing["more"] == 7  # cut, the rest counted
    assert listing["nodes"][0]["path"] == "many/f0000.txt"                   # relative to the checkout


def test_a_listing_is_confined():
    """`ls` of a path that climbs out of the checkout, or a link that leads out of it, is refused and nothing is
    listed. Would catch: a directory outside the checkout read."""
    rig, row = TreeRig(), make_row()
    rig.fs.add_dir("/home/user/secret")                                      # outside the checkout
    rig.fs.add_link("out", "/home/user/secret")                              # a link inside, leading out
    with pytest.raises(OutsideRoot):
        run(rig.tree.listing(row, "../secret"))                              # climbing
    with pytest.raises(OutsideRoot):
        run(rig.tree.listing(row, "out"))                                    # through the link
    assert rig.fs.listed == []                                               # nothing was read


def test_another_rows_listing_is_not_pushed():
    """`ls` of a session that is not the followed one answers its listing and leaves `panels.files` alone. Would
    catch: another session's folder drawn under the selected one."""
    rig, row, other = TreeRig(), make_row(), make_row("0000000b", cwd="/home/user/other")
    checkout(rig)
    rig.fs.add_file("/home/user/other/o.txt", "o\n")                         # the other checkout
    rig.select(row)

    async def body():
        await rig.tree.follow(row)                                           # the selected one
        before = rig.pushes.files()                                          # as pushed
        listing = await rig.tree.listing(other, "")                          # another session's root
        return before, listing
    before, listing = run(body())
    assert names(listing) == [["o.txt", "file", None]]                       # its own listing
    assert rig.pushes.files() == before                                      # nothing pushed for it


def test_a_folder_deleted_with_its_listing_is_forgotten():
    """An opened folder deleted on disk: its parent is read again and the folder's own listing goes. Would
    catch: a stale listing of a folder that no longer exists left in the panel."""
    rig, row = TreeRig(), make_row()
    checkout(rig)
    rig.select(row)

    async def body():
        await rig.tree.follow(row)
        await rig.tree.listing(row, "docs")                                  # opened
        rig.fs.remove("docs/a.md"), rig.fs.remove("docs")                    # gone from disk
        await rig.tree.on_events(row, [FsEvent(DELETED, f"{ROOT}/docs/a.md"), FsEvent(DELETED, f"{ROOT}/docs")])
    run(body())
    files = rig.pushes.files()
    assert sorted(files["listings"]) == [""]                                 # `docs` forgotten
    assert [n[0] for n in names(files["listings"][""])] == ["src", "gone.txt", "keep.txt"]


def test_marks_follow_a_batch_that_changes_no_listing():
    """A file modified on disk changes no listing, yet its mark comes from the status read again for the batch.
    Would catch: marks that stay as they were at `follow`."""
    rig, row = TreeRig(), make_row()
    checkout(rig)
    rig.select(row)

    async def body():
        await rig.tree.follow(row)                                           # nothing changed yet
        rig.git.entries = [FileEntry("keep.txt", Status.MODIFIED, Counts(1, 0))]  # now git says it changed
        await rig.tree.on_events(row, [FsEvent(MODIFIED, f"{ROOT}/keep.txt")])
    run(body())
    assert names(rig.pushes.files()["listings"][""])[-1] == ["keep.txt", "file", "modified"]


def test_a_failing_status_is_said_in_the_notes():
    """A status that cannot be read lists the tree without marks and says why in `notes` (kind `git`). Would
    catch: a failure drawn as an unchanged tree in silence."""
    rig, row = TreeRig(), make_row()
    checkout(rig)
    rig.git.records = [b"zz"]                                                # a record git never prints
    rig.select(row)
    run(rig.tree.follow(row))
    files = rig.pushes.files()
    assert files["notes"] == [{"kind": "git", "message": "the marks could not be read",
                               "raw": "git status: unknown record 'zz'"}]
    assert all(n[2] is None for n in names(files["listings"][""]))           # listed, unmarked
