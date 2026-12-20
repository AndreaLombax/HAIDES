"""The Diff tab's watcher is kept when the next follow has the very same roots: a move to another session of the same
checkout, or a rename of the selected one (`Sessions` lets go and follows again), starts no helper again; a change
of `cwd` to another checkout still starts one. Every check is a COUNT over the fake watcher (`starts`, `live`,
`closes`), never a time.

The watcher starts in a kept task beside the first read, so a case lets the loop turn (`settle`) before it counts.
"""
import asyncio                                                               # the use case is async

from ade.model.settings import HIDDEN_FOLDERS                                # what is not watched
from ade.model.tree import ADDED, FsEvent                                    # one change
from tests.usecases.changes_rig import (OTHER, ROOT, STATUS, DiffRig, ordinary, other_checkout,  # the rig
                                        status)                              # git's lines


async def settle() -> None:
    """Let the watcher's task take what was pushed (a few turns of the loop; no time passes)."""
    for _ in range(10):                                                      # enough for a batch, a read, a feed
        await asyncio.sleep(0)                                               # one turn


def one_checkout() -> DiffRig:
    """Project-1 with one change; project-2 answers its own root (for the case that leaves the checkout)."""
    rig = DiffRig()                                                          # project-1
    rig.repository(ordinary(b"src/a.py"), numstat=b"3\t1\tsrc/a.py\x00")     # one change
    other_checkout(rig)                                                      # project-2 exists
    return rig                                                               # for the cases


def recorded(rig: DiffRig) -> list:
    """What the tree's feed hears, as (row key, batch)."""
    fed: list = []                                                           # in order

    async def feed(row, batch):
        """The tree's `on_events`, recorded."""
        fed.append((row.key, tuple(batch)))                                  # who, what
    rig.changes.feed_to(feed)                                                # the launcher's wiring
    return fed                                                               # filled as batches come


async def moved(rig: DiffRig, row) -> None:
    """The selection moves to `row` as `Sessions` moves it: let go at once, then follow."""
    rig.select(row)                                                          # the person's click
    rig.changes.let_go()                                                     # the old row forgotten, the tab emptied
    await rig.changes.follow(row)                                            # rooted again


def test_a_move_to_another_session_of_the_same_checkout_keeps_the_watcher():
    # Catches: a helper started again for every selection move inside one checkout (each start a new process that
    # counts and builds the whole tree), or the kept watcher's batches still read for the row left behind.
    async def body():
        rig = one_checkout()
        fed = recorded(rig)
        a, b = rig.session(), rig.session("0000000b")                        # two sessions in one checkout
        await moved(rig, a)
        await settle()                                                       # A's watcher started
        await moved(rig, b)
        await settle()
        assert (rig.watch.starts, rig.watch.closes, rig.watch.live) == (1, 0, 1)  # one helper, still A's
        assert rig.diff_panel() is not None                                  # B's first read pushed
        rig.git.answer(*STATUS, stdout=status(ordinary(b"src/a.py"), ordinary(b"src/b.py")))  # a file changed
        batch = FsEvent(ADDED, f"{ROOT}/src/b.py")                           # the watcher sees it
        rig.watch.push(batch)
        await settle()
        assert [key for key, seen in fed if seen] == ["0000000b"]            # read and fed for B
        assert [f["path"] for f in rig.diff_panel()["second"]] == ["src/a.py", "src/b.py"]  # B's tab read again
        await rig.changes.follow(None)                                       # nothing selected
        assert (rig.watch.starts, rig.watch.live) == (1, 0)                  # its helper ended
    asyncio.run(body())


def test_a_rename_of_the_selected_session_keeps_the_watcher():
    # Catches: a rename (the poll's held row changes, `Sessions` lets go and follows the same row again) starting
    # the helper again.
    async def body():
        rig = one_checkout()
        row = rig.session()
        await moved(rig, row)
        await settle()
        await moved(rig, rig.session(name="renamed"))                        # the same session, another name
        await settle()
        assert (rig.watch.starts, rig.watch.live) == (1, 1)                  # no helper started again
    asyncio.run(body())


def test_a_change_of_cwd_to_another_checkout_still_starts_a_watcher():
    # Catches: a watcher kept on the old checkout after `/cd` (the new folder's changes never seen), or two left.
    async def body():
        rig = one_checkout()
        row = rig.session()
        await moved(rig, row)
        await settle()
        await moved(rig, rig.session(cwd=OTHER))                             # `/cd` into project-2
        await settle()
        assert (rig.watch.starts, rig.watch.closes, rig.watch.live) == (2, 1, 1)  # A's ended, project-2's started
        assert rig.watch.watched[-1] == ((OTHER, f"{OTHER}/.git"), HIDDEN_FOLDERS)  # rooted there
    asyncio.run(body())


def test_a_start_still_under_way_is_kept_for_a_session_of_the_same_checkout():
    # Catches: a start cancelled and asked again when the person moves on inside the same checkout before the
    # helper answered, or its stream read for the row left behind once it answers.
    async def body():
        rig = one_checkout()
        rig.watch.held = asyncio.Event()                                     # every start waits for the test
        fed = recorded(rig)
        a, b = rig.session(), rig.session("0000000b")                        # one checkout
        await moved(rig, a)
        await settle()                                                       # A's start asked, and held
        await moved(rig, b)
        await settle()
        assert (rig.watch.starts, rig.watch.live) == (1, 1)                  # still the one start
        rig.watch.held.set()                                                 # it answers
        await settle()
        assert (rig.watch.starts, rig.watch.closes, rig.watch.live) == (1, 0, 1)  # one stream
        assert fed == [("0000000b", ())]                                     # caught up for B, never for A
    asyncio.run(body())


def test_a_watcher_that_could_not_start_is_not_kept():
    # Catches: the slow poll taken for a running watcher (the next follow keeping nothing, and never trying again).
    async def body():
        rig = one_checkout()
        rig.watch.unavailable = True                                         # the watch limit is hit
        a, b = rig.session(), rig.session("0000000b")
        await moved(rig, a)
        await settle()                                                       # refused: the slow poll
        await moved(rig, b)
        await settle()
        assert (rig.watch.starts, rig.watch.live) == (2, 0)                  # asked again, as before
    asyncio.run(body())
