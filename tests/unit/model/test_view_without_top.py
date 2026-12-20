"""No wing `top` in the model (the one line over the session is no wing): the
view has two wings, the bar and the key menu, and a layout kept by an older version that names `top` (in its wings
or in the fold's memory) is read without it and never refused. Expected values are written out here."""
from ade.model import view                                                   # under test
from ade.model.view import Shown, Wing                                       # the wings and what a fold remembers


def test_the_view_has_two_wings_the_bar_and_the_key_menu():
    """`Wing` names the bar and the key menu, in that order, and nothing else."""
    # Catches: the top line's wing left in the model after its region left the page.
    assert [w.value for w in Wing] == ["bar", "menu"]                        # two wings


def test_a_kept_layout_that_names_top_is_read_without_it():
    """`top` in the wings and in the fold's memory is dropped; the known names stay; nothing raises."""
    # Catches: a start that refuses, or keeps a ghost wing from, a layout an older version wrote.
    left = view.from_layout({"selected": "0000000a", "wings": ["bar", "top", "menu"],
                             "remembered": {"wings": ["top", "bar"], "file": None}})  # an older version's file
    assert left.wings == frozenset({Wing.BAR, Wing.MENU})                    # read without `top`
    assert left.remembered == Shown(frozenset({Wing.BAR}), None)             # the memory without it too
    alone = view.from_layout({"wings": ["top"], "remembered": {"wings": ["top"], "file": None}})  # only `top`
    assert (alone.wings, alone.remembered) == (frozenset(), None)            # no wing, nothing remembered
