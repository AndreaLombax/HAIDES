"""The follow rule for the tree: `Tree.follow(row)` re-roots the Files section when the selected row, or its folder,
changes, forgets what was opened in the old one, and empties the section for None. Also the case it cannot list:
a folder gone. A folder below its checkout's top is listed too: tests/usecases/test_tree_subfolder.py.
"""
import asyncio                                                               # a held read

from ade.model.tree import ADDED, FsEvent                                    # the watcher's vocabulary
from tests.usecases.tree_rig import ROOT, TreeRig, make_row, names, run      # the rig

OTHER = "/home/user/project-2"                                               # a second made-up checkout


def two_checkouts(rig: TreeRig) -> None:
    """`project-1` with a folder and a file; `project-2` with one file."""
    rig.fs.add_file("src/a.py", "a\n"), rig.fs.add_file("one.txt", "1\n")    # the first
    rig.fs.add_file(f"{OTHER}/two.txt", "2\n")                               # the second


def test_follow_re_roots_on_another_row_and_empties_for_none():
    """Following another row lists its folder alone (the old row's opened `src` is forgotten); None
    empties `panels.files`. Would catch: the previous session's tree left under the new selection, or a tree that
    stays after the selection is gone."""
    rig, one, two = TreeRig(), make_row(), make_row("0000000b", cwd=OTHER)
    two_checkouts(rig)

    async def body():
        rig.select(one)
        await rig.tree.follow(one)                                           # the first row
        await rig.tree.listing(one, "src")                                   # a folder opened
        first = rig.pushes.files()                                           # as pushed
        rig.select(two)
        await rig.tree.follow(two)                                           # the selection moved
        second = rig.pushes.files()
        await rig.tree.follow(None)                                          # nothing selected
        return first, second, rig.pushes.files()
    first, second, gone = run(body())
    assert first["root"] == ROOT and sorted(first["listings"]) == ["", "src"]  # both listed
    assert second["root"] == OTHER and list(second["listings"]) == [""]     # the new root alone
    assert names(second["listings"][""]) == [["two.txt", "file", None]]      # its own file
    assert gone is None                                                      # emptied


def test_follow_re_roots_when_the_rows_folder_changes():
    """The same row (same key) reported in another folder is listed there. Would catch: a tree kept
    by the row's key while its folder moved."""
    rig, row = TreeRig(), make_row()
    two_checkouts(rig)
    moved = make_row(cwd=OTHER)                                              # the same id, another folder

    async def body():
        rig.select(row)
        await rig.tree.follow(row)
        await rig.tree.follow(moved)                                         # the poll saw the new folder
    run(body())
    files = rig.pushes.files()
    assert files["root"] == OTHER and names(files["listings"][""]) == [["two.txt", "file", None]]


def test_events_of_a_row_no_longer_followed_are_dropped():
    """A batch that names the old row after the tree moved on reads nothing. Would catch: a late batch of the
    old watcher listing the old checkout into the new tree."""
    rig, one, two = TreeRig(), make_row(), make_row("0000000b", cwd=OTHER)
    two_checkouts(rig)

    async def body():
        await rig.tree.follow(one)
        await rig.tree.follow(two)
        rig.fs.listed.clear()                                                # from here
        await rig.tree.on_events(one, [FsEvent(ADDED, f"{ROOT}/x.txt")])     # the old row's batch
    run(body())
    assert rig.fs.listed == [] and rig.pushes.files()["root"] == OTHER        # nothing read, the new tree kept


def test_a_folder_that_cannot_be_read_is_said():
    """A selected row whose folder is gone: `panels.files` says so in its notes, with no listing. Would catch: an
    empty tree drawn for a folder that could not be read."""
    rig, row = TreeRig(), make_row(cwd="/home/user/gone")                    # never made
    rig.select(row)
    run(rig.tree.follow(row))
    files = rig.pushes.files()
    assert files["root"] == "/home/user/gone" and files["listings"] == {}
    assert [n["kind"] for n in files["notes"]] == ["files"]                  # said
    assert files["notes"][0]["message"] == "the session's folder is gone"   # said in the app's words


def test_a_follow_overtaken_by_a_later_one_writes_and_pushes_nothing():
    """The tree's own guard: `follow(B)` held at its first read, `follow(C)` run to its end, then
    B's read released: nothing of B is written or pushed, C's tree stays. Would catch: a re-root that writes its
    row's place, listings and notes after an await without checking it is still the current one (B's tree drawn
    under C's selection, or C's listings mixed with B's)."""
    third = "/home/user/project-3"                                           # a third made-up checkout
    rig, b, c = TreeRig(), make_row("0000000b", cwd=OTHER), make_row("0000000c", cwd=third)
    two_checkouts(rig)
    rig.fs.add_file(f"{third}/three.txt", "3\n")                             # C's one file
    gate, run_git = asyncio.Event(), rig.git.run                             # B's first read, held

    async def git(cwd, subcommand, *args):
        """Git answers for B's folder only once the gate opens."""
        if cwd == OTHER:                                                     # B's
            await gate.wait()                                                # slow
        return await run_git(cwd, subcommand, *args)                         # as built
    rig.git.run = git                                                        # what `Changes` asks

    async def body():
        held = asyncio.create_task(rig.tree.follow(b))                       # B's re-root, held at its first read
        await asyncio.sleep(0)                                               # started
        rig.select(c)
        await rig.tree.follow(c)                                             # C's, to its end
        mark, listed = len(rig.pushes.states), len(rig.fs.listed)            # from here
        gate.set()                                                           # B's read ends
        await held                                                           # raises nothing
        return rig.pushes.states[mark:], rig.fs.listed[listed:]
    after, listed = run(body())
    assert after == [] and listed == []                                      # nothing pushed, nothing listed for B
    files = rig.pushes.files()                                               # as drawn now
    assert files["root"] == third and names(files["listings"][""]) == [["three.txt", "file", None]]  # C's alone


def test_a_follow_let_go_during_its_status_read_raises_writes_and_pushes_nothing():
    """The tree's own guard, its second read: `follow(B)` held at its status read (the marks),
    `let_go()`, then the read released: no exception leaves `follow`, nothing of B is listed, written or pushed.
    Would catch: the listing that follows the marks run on the emptied place (`_read(None, …)`: a `TypeError`
    that `Sessions.follow` logs whenever the selection travels fast)."""
    rig, b = TreeRig(), make_row("0000000b", cwd=OTHER)
    two_checkouts(rig)
    gate, status = asyncio.Event(), rig.changes.status                       # the marks' read, held

    async def held_status(row):
        """B's status answers once the gate opens."""
        await gate.wait()                                                    # slow
        return await status(row)                                             # as read
    rig.changes.status = held_status                                         # what `Tree._remark` asks

    async def body():
        rig.select(b)
        held = asyncio.create_task(rig.tree.follow(b))                       # B's re-root
        for _ in range(5):                                                   # up to its status read
            await asyncio.sleep(0)
        rig.tree.let_go()                                                    # the selection moves on
        mark, listed = len(rig.pushes.states), len(rig.fs.listed)            # from here
        gate.set()                                                           # the read ends
        await held                                                           # raises nothing
        return rig.pushes.states[mark:], rig.fs.listed[listed:]
    after, listed = run(body())
    assert after == [] and listed == [] and rig.pushes.files() is None       # nothing pushed, listed, kept
