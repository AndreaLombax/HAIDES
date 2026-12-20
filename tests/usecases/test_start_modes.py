"""The setting `start` («Open on») at a start, through `launcher.start` over the fakes: what is selected, which
session the view keeps as the last one selected (`View.last`, offered by the start card's «Resume»), and what
attaches. The default is the start screen: the layout that was left with nothing selected, so that nothing attaches
until the person picks; «as left» opens and attaches what was left; «session alone» is the home view. `last` survives
a deselect, a save and a load; a layout file written before `last` existed loads with its selection as the last one.
Expected values are written out here, never produced by the code under test.
"""
import asyncio                                                               # the use cases are async

from ade import launcher                                                     # the start sequence
from ade.model import view as views                                          # the transitions and the layout
from ade.model.view_state import view_state                                  # the pushed view
from tests.usecases.rig import Rig, Sink, entry                              # the real wiring over the fakes

A, B = "0000000a", "0000000b"                                                # two live sessions
LEFT = {"selected": A, "tab": "diff", "wings": ["bar", "menu"]}               # what was left: A on its Diff tab


def attaches(rig) -> list[str]:
    """The ids each pty was attached to, in order (`claude attach <id>`)."""
    return [p.opened.argv[2] for p in rig.ptys if p.opened and p.opened.argv[1] == "attach"]  # every attach


async def started(tmp_path, start: "str | None", layout: dict) -> Rig:
    """A start with the setting `start` kept (None: never set, the default) over the layout `layout`; a page joins and
    the fake clock runs past the rest."""
    rig = Rig(tmp_path, [entry(A), entry(B)])                                # two sessions
    rig.store.settings = {} if start is None else {"start": start}           # the person's setting, or none
    rig.store.layout = dict(layout)                                          # what the last run left
    await launcher.start(rig.backend)                                        # the start sequence
    rig.terminal.join(Sink())                                                # the first page opens
    await rig.clock.advance(1.0)                                             # well past the rest
    await rig.settle()                                                       # what it started
    return rig                                                               # for the checks


def facts(rig) -> dict:
    """What the start left: the pushed view's selection, last, tab and wings; what attached; the pane's card kind."""
    view, card = rig.hub.state()["view"], rig.hub.state()["terminal"]["card"]  # as pushed
    return {"selected": view["selected"], "last": view["last"], "tab": view["tab"], "wings": view["wings"],
            "attached": attaches(rig), "card": card["kind"] if card else None}


def test_the_default_opens_the_start_screen_with_the_last_session_kept_and_nothing_attached(tmp_path):
    """No setting kept: the layout left, nothing selected, the Session tab, `last` the row that was selected."""
    # Catches: the old default (as left) still attaching a session at a start, a start screen drawn under the Diff tab
    # (no card there), or the last session forgotten so that «Resume» has nothing to offer.
    seen = asyncio.run(started(tmp_path, None, LEFT))                        # one start
    assert facts(seen) == {"selected": None, "last": A, "tab": "session", "wings": ["bar", "menu"],
                           "attached": [], "card": "none"}


def test_each_value_of_start_at_a_start(tmp_path):
    """`start_screen`, `as_left`, `session_alone`, each over the same layout left."""
    # Catches: a value read as another (the start screen attaching, as left not attaching), or `last` lost by one.
    async def body():
        out = {}                                                             # value → facts
        for n, value in enumerate(("start_screen", "as_left", "session_alone")):  # each in its own start
            out[value] = facts(await started(tmp_path / str(n), value, LEFT))  # what it left
        return out
    seen = asyncio.run(body())                                               # three starts
    assert seen["start_screen"] == {"selected": None, "last": A, "tab": "session", "wings": ["bar", "menu"],
                                    "attached": [], "card": "none"}
    assert seen["as_left"] == {"selected": A, "last": A, "tab": "diff", "wings": ["bar", "menu"],
                               "attached": [A], "card": "attaching"}  # its loader until the pty's first bytes
    assert seen["session_alone"] == {"selected": None, "last": A, "tab": "session", "wings": [],
                                     "attached": [], "card": "none"}


def test_a_start_screen_keeps_the_last_session_when_nothing_was_selected(tmp_path):
    """A layout left with nothing selected and `last` B: the start screen keeps B."""
    # Catches: `last` taken only from the selection, so that a second start on the start screen forgets it.
    seen = asyncio.run(started(tmp_path, "start_screen", {"selected": None, "last": B}))  # one start
    assert (facts(seen)["selected"], facts(seen)["last"], facts(seen)["attached"]) == (None, B, [])


def test_last_survives_a_deselect_a_save_and_a_load_and_follows_its_conversation():
    """`select` writes `last` for a row and keeps it for none; the layout carries it both ways; `follow_row` moves it."""
    # Catches: `last` cleared with the selection, dropped from the layout file, or left on a key the conversation
    # moved away from (`follow_row` does not go through `select`).
    view = views.select(views.select(views.View(), A), None)                 # A, then nothing selected
    assert (view.selected, view.last) == (None, A)                           # kept
    assert views.to_layout(view)["last"] == A                                # saved
    assert views.from_layout(views.to_layout(view)).last == A                # loaded
    assert views.follow_row(views.select(views.View(), A), B).last == B      # followed to its new key
    assert view_state(view)["last"] == A                                     # pushed


def test_an_older_layout_file_loads_with_its_selection_as_the_last_session():
    """A file written before `last` existed: its selection is the last one; a file with neither gives none."""
    # Catches: an older file refused, or loaded with no last session although one was selected.
    assert (views.from_layout({"selected": A}).last, views.from_layout({}).last) == (A, None)
    assert views.from_layout({"selected": A, "last": 7}).last == A           # another shape: the selection
