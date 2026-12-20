"""The wing `top` through the table and at a start: `wing` naming `top` is refused in words as any
unknown choice is, and nothing changes; a start over a kept layout that names `top` opens without error and without
it. Expected values are written out here, never produced by the code under test."""
import asyncio                                                               # the table's call is a coroutine

from ade.usecases.commands.table import PAGE_CALLER                          # a person's page
from ade.usecases.view import ViewHub                                        # a start over the same store
from tests.fakes.clock import FakeClock                                      # stands still
from tests.fakes.log import FakeLog                                          # events in memory
from tests.usecases.rig import Rig                                           # the real wiring over the fakes


def test_wing_top_is_refused_in_words_and_changes_nothing(tmp_path):
    """`wing top` answers not ok, naming the argument, the two choices and the value; the view is as it was."""
    # Catches: a `top` wing still accepted (a ghost in the view that no page draws), or refused without the words.
    rig = Rig(tmp_path)                                                      # a first start
    before = rig.hub.state()["view"]                                         # the view as it is
    answer = asyncio.run(rig.table.call("wing", {"wing": "top", "shown": True}, PAGE_CALLER))  # as a page sends it
    assert answer["ok"] is False                                             # refused
    assert "'top'" in answer["error"] and "['bar', 'menu']" in answer["error"]  # the value and the two choices
    assert rig.hub.state()["view"] == before                                 # nothing changed


def test_a_start_over_a_layout_that_names_top_opens_without_it(tmp_path):
    """A layout kept with `top` in its wings: the next start shows the bar, no error is logged."""
    # Catches: a start that fails, or that pushes a wing the page no longer has, after the update.
    rig = Rig(tmp_path)                                                      # the store of the last start
    rig.store.layout = {"selected": None, "tab": "session", "wings": ["bar", "top"], "file": None,
                        "remembered": None}                                  # written by an older version
    log = FakeLog()                                                          # this start's events
    hub = ViewHub(FakeClock(), rig.store, log)                               # a new backend over the same files
    hub.restore(start="as_left")                                             # as the launcher starts it
    assert hub.state()["view"]["wings"] == ["bar"]                           # without `top`
    assert log.events == []                                                  # read quietly: nothing went wrong
