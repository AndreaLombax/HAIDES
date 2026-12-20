"""The file alone («a control on the file's head»): `View.centre` says whether the
centre pane is shown; it is hidden only beside an open file. Every transition that moves the centre, the fold's memory
of it and the layout that keeps it across starts. Expected values are written out here.
"""
from dataclasses import replace                                             # the expected view, one field set

import pytest                                                                # a refused transition

from ade.model import view                                                   # under test
from ade.model.view import Shown, Tab, View, Wing                            # values to build

NO_FILE = "no file is open: the session is hidden only beside an open file"  # the refusal's words
ALONE = View(selected="0000000a", file="src/a.py", wings=frozenset({Wing.BAR}), centre=False)  # the file alone


def test_the_centre_is_shown_by_default_and_in_a_fold_memory():
    # Catches: a first start, or an old fold's memory, that hides the session.
    assert View().centre is True and Shown(frozenset(), None).centre is True


def test_the_centre_hides_and_shows_only_beside_an_open_file():
    # Catches: the session hidden with nothing beside it (an empty window), or `centre` with no argument that does
    # not go the other way.
    opened = view.open_file(View(selected="0000000a"), "src/a.py")           # a file open, the centre shown
    alone = view.set_centre(opened, False)                                   # hidden
    assert alone.centre is False and alone.file == "src/a.py"                # the file stays
    assert view.set_centre(alone, None).centre is True                       # the other way: back
    assert view.set_centre(opened, None).centre is False                     # the other way: hidden
    assert view.set_centre(alone, True).centre is True                       # shown, said outright
    assert view.set_centre(View(), True) == View()                           # shown with no file: nothing to do
    for shown in (False, None):                                              # hidden, or the other way, with no file
        with pytest.raises(ValueError) as refused:                           # refused
            view.set_centre(View(), shown)                                   # nothing open
        assert str(refused.value) == NO_FILE                                 # in words a command can answer


def test_closing_the_file_and_moving_elsewhere_bring_the_centre_back():
    # Catches: a window left with nothing in the centre's place after the file closed, or a select, a tab or a
    # subagent asked for while the session is hidden, and so never seen.
    assert view.close_file(ALONE).centre is True                             # `×`
    assert view.select(ALONE, "0000000a").centre is True                     # a click on the selected row
    assert view.select(ALONE, "0000000b").centre is True                     # another row (its file closes)
    assert view.set_tab(ALONE, Tab.DIFF).centre is True                      # a tab named
    assert view.set_tab(ALONE).centre is True                                # the `tab` key
    assert view.show_subagent(ALONE, "a1").centre is True                    # a subagent
    assert view.show_subagent(ALONE, None).centre is True                    # `main`


def test_another_file_opened_leaves_the_centre_as_it_is():
    # Catches: the session coming back when the person browses one file after another.
    assert view.open_file(ALONE, "src/b.py") == View(selected="0000000a", file="src/b.py",
                                                     wings=frozenset({Wing.BAR}), centre=False)
    assert view.open_file(View(), "src/b.py").centre is True                 # shown stays shown


def test_fold_shows_the_centre_and_unfold_restores_exactly():
    # Catches: a fold that leaves the centre hidden with no file (an empty window), or an unfold that brings the
    # file back beside the session when it was alone.
    folded = view.fold(ALONE)                                                # the fold control
    assert folded == View(selected="0000000a", file=None, wings=frozenset(), centre=True,
                          remembered=Shown(frozenset({Wing.BAR}), "src/a.py", False))
    assert view.fold(folded) == ALONE                                        # exactly what was there
    beside = view.fold(view.set_centre(ALONE, True))                         # the file beside the session
    assert beside.remembered == Shown(frozenset({Wing.BAR}), "src/a.py", True)  # remembered shown
    assert view.fold(beside).centre is True                                  # and brought back shown
    assert view.fold(View()) == View(wings=frozenset({Wing.BAR, Wing.MENU}))  # nothing remembered: both wings


def test_the_layout_keeps_the_centre():
    # Catches: the file alone lost at the next start, or a damaged layout that hides the session.
    data = view.to_layout(ALONE)                                             # plain JSON
    assert data["centre"] is False and view.from_layout(data) == replace(ALONE, last=ALONE.selected)  # kept,
                                                                             # restored; its selection the last one
    folded = view.to_layout(view.fold(ALONE))                                # with the fold's memory
    assert folded["remembered"] == {"wings": ["bar"], "file": "src/a.py", "centre": False}
    assert view.from_layout(folded).remembered == Shown(frozenset({Wing.BAR}), "src/a.py", False)


@pytest.mark.parametrize("kept", [{"centre": False}, {"centre": "no"}, {"centre": 0}, {"file": "", "centre": False},
                                  {"remembered": {"wings": ["bar"], "centre": False}}])
def test_a_kept_hidden_centre_without_a_file_reads_as_shown(kept):
    # Catches: a start that hides the session with no file beside it (a damaged or hand-edited layout).
    restored = view.from_layout(kept)                                        # what a start shows
    assert restored.centre is True                                           # the session
    assert restored.remembered is None or restored.remembered.centre is True  # and in the fold's memory
