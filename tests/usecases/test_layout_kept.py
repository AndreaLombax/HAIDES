"""The layout through the table: a width sent with `widths` is kept; folding and unfolding restore exactly the
wings and the file; a start (`ViewHub.restore` over the same store) restores what was left, the fold's memory
included. Expected values are written out here, never produced by the code under test.
"""
import asyncio                                                               # the table's call is a coroutine

from ade.usecases.commands.table import PAGE_CALLER                          # a person's page
from ade.usecases.view import ViewHub                                        # a second start over the same store
from tests.fakes.clock import FakeClock                                      # stands still
from tests.fakes.log import FakeLog                                          # events in memory
from tests.usecases.rig import Rig                                           # the real wiring over the fakes


def call(rig: Rig, *calls: "tuple[str, dict]") -> list[dict]:
    """Each command through the table, as the page sends it; the answers in order."""
    async def body():
        return [await rig.table.call(name, args, PAGE_CALLER) for name, args in calls]  # one after the other
    return asyncio.run(body())                                               # one loop


def restarted(rig: Rig) -> ViewHub:
    """A new backend's hub over the same store, restored as a start restores it."""
    hub = ViewHub(FakeClock(), rig.store, FakeLog())                         # nothing in memory but the files
    hub.restore()                                                            # as `launcher.start` does
    return hub                                                               # what the next start shows


def test_a_dragged_width_is_kept_and_restored_and_the_bar_stays_unset_until_dragged(tmp_path):
    """`widths file` leaves the bar null (the page's rule); `widths bar` keeps a number; both survive a start."""
    # Catches: a drag of the file pane that fixes the bar's width, or a width lost at the next start.
    rig = Rig(tmp_path)                                                      # a first start
    call(rig, ("widths", {"file": 600}))                                     # the file pane dragged
    assert rig.hub.state()["view"]["widths"] == {"bar": None, "file": 600, "shell": None}  # the bar the page's rule
    call(rig, ("widths", {"bar": 420}))                                      # the bar dragged
    assert rig.store.layout["widths"] == {"bar": 420, "file": 600, "shell": None}  # kept, the shell's too
    assert restarted(rig).state()["view"]["widths"] == {"bar": 420, "file": 600, "shell": None}  # restored


def test_fold_and_unfold_restore_exactly_the_wings_and_the_file_also_after_a_start(tmp_path):
    """Two wings and a file shown; fold hides them and remembers; a start keeps the memory; unfold brings back
    exactly those two wings and that file."""
    # Catches: an unfold that brings all three wings, or loses the file, or a memory lost at a start.
    rig = Rig(tmp_path)                                                      # a first start
    call(rig, ("wing", {"wing": "bar", "shown": True}), ("wing", {"wing": "menu", "shown": True}),
         ("open-file", {"path": "src/a.py"}), ("fold", {}))                  # two wings, a file, then fold
    view = rig.hub.state()["view"]                                           # folded
    assert (view["wings"], view["file"], view["remembered"]) == ([], None, {"wings": ["bar", "menu"], "file": "src/a.py",
                                                                    "centre": True})
    hub = restarted(rig)                                                     # the next start
    assert hub.state()["view"]["remembered"] == {"wings": ["bar", "menu"], "file": "src/a.py", "centre": True}  # kept
    answer = call(rig, ("unfold", {}))[0]                                    # the reserved chord's command
    assert answer["ok"] and (answer["result"]["wings"], answer["result"]["file"]) == (["bar", "menu"], "src/a.py")
    assert answer["result"]["remembered"] is None                            # the memory spent
