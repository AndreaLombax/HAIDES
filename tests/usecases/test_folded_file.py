"""The read command of the edge peek's right edge: `folded-file`, any caller's, no argument, answered
by `usecases/filepane`: the facts `pane_for` gives for the file the last fold put away (`View.remembered.file`) of the
selected session, and `null` when there is none or while a file is open. It reads: nothing is applied, kept or
pushed. Expected values are written out here, never produced by the code under test.
"""
import asyncio                                                               # the table is async

from ade.model.state import CountsState, DiffPanel, FileState                # the Diff tab as pushed
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the page, and an outside caller
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

CALLER = Caller(Via.CONTROL, "00000000-0000-4000-8000-0000000000ff", "made-up caller")  # another session


def changed(path: str) -> DiffPanel:
    """A Diff tab that lists `path` as modified, in its first group."""
    return DiffPanel(label="", first=[FileState(path=path, status="modified", counts=None, old_path=None, drawable=True)],
                     listed=[], second=[], counts=CountsState(added=0, removed=0), notes=[])  # as `Changes` pushes it


async def folded(rig: Rig, path: str) -> None:
    """The row selected, `path` opened in the file pane, then `fold`: the file put away."""
    await rig.sessions.poll_once()                                           # listed
    await rig.table.call("select", {"session": "0000000a"}, PAGE_CALLER)     # selected
    await rig.table.call("open-file", {"path": path}, PAGE_CALLER)           # open
    await rig.table.call("fold", {}, PAGE_CALLER)                            # put away


def test_the_file_a_fold_put_away_is_answered_and_nothing_moves(tmp_path):
    """A file open, then `fold`: the read answers its facts (`text`, it is not in the Diff tab); the view, the kept
    layout and the pushed `panels.file` are what they were before the read; an outside caller gets the same."""
    # Catches: a peek drawn from a file nobody put away, a read that writes the view or the layout (the peek would
    # then change the shared view), or a command a person's only.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        await folded(rig, "src/a.py")                                        # put away
        pushed = []                                                          # what a page receives
        rig.hub.subscribe(pushed.append)                                     # one page
        before = (rig.hub.view, dict(rig.store.layout), rig.hub.state()["panels"]["file"], len(pushed))  # as it is
        page = await rig.table.call("folded-file", {}, PAGE_CALLER)          # the page's read
        after = (rig.hub.view, dict(rig.store.layout), rig.hub.state()["panels"]["file"], len(pushed))  # after it
        outside = await rig.table.call("folded-file", {}, CALLER)            # an outside caller's (the table records
        kept = (rig.hub.view, dict(rig.store.layout), rig.hub.state()["panels"]["file"])  # it in `driving`)
        return page, outside, before, after, kept, rig.hub.view
    page, outside, before, after, kept, view = asyncio.run(body())           # one run
    assert page == {"ok": True, "result": {"path": "src/a.py", "mode": "text", "note": None, "file_kind": "code"}}  # its facts
    assert outside == page                                                   # any caller's, the same answer
    assert after == before and kept == before[:3]                            # nothing applied, kept or pushed
    assert view.file is None and view.remembered.file == "src/a.py"          # still put away


def test_a_changed_file_reads_diff(tmp_path):
    """The file put away is listed by the Diff tab: its mode is `diff`, by the file pane's one rule."""
    # Catches: a peek that shows a changed file's text where the pane would show its diff.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        await folded(rig, "src/app.py")                                      # put away
        rig.hub.put("panels.diff", changed("src/app.py"))                    # the Diff tab lists it
        return await rig.table.call("folded-file", {}, PAGE_CALLER)          # the read
    assert asyncio.run(body()) == {"ok": True, "result": {"path": "src/app.py", "mode": "diff", "note": None, "file_kind": "code"}}


def test_nothing_put_away_and_an_open_file_answer_null(tmp_path):
    """A first start (no fold), a fold that put no file away, and a file open and shown: `ok` with `null`."""
    # Catches: a peek of a file that is already shown, or of nothing (a fold of wings alone), or a refusal where the
    # answer is simply «none».
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        await rig.sessions.poll_once()                                       # listed
        first = await rig.table.call("folded-file", {}, PAGE_CALLER)         # nothing ever folded
        await rig.table.call("wing", {"wing": "bar", "shown": True}, PAGE_CALLER)  # a wing, no file
        await rig.table.call("fold", {}, PAGE_CALLER)                        # put away: the wing alone
        wings_only = await rig.table.call("folded-file", {}, PAGE_CALLER)    # no file in it
        await rig.table.call("fold", {}, PAGE_CALLER)                        # back
        await rig.table.call("open-file", {"path": "src/a.py"}, PAGE_CALLER)  # a file open and shown
        await rig.table.call("fold", {}, PAGE_CALLER)                        # put away with the bar
        await rig.table.call("fold", {}, PAGE_CALLER)                        # brought back: shown again
        shown = await rig.table.call("folded-file", {}, PAGE_CALLER)         # open: nothing to peek
        return first, wings_only, shown, rig.hub.view.file
    first, wings_only, shown, file = asyncio.run(body())                     # one run
    assert first == wings_only == shown == {"ok": True, "result": None}      # none, said as null
    assert file == "src/a.py"                                                # the file is open and shown
