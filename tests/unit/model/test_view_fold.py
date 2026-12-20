"""`model/view.fold`: folding remembers what was shown, unfolding gives back exactly that."""
from ade.model import view                                                   # under test
from ade.model.view import Shown, View, Wing                                 # the view and what a fold remembers

ALL = frozenset({Wing.BAR, Wing.MENU})                                       # both wings, written out


def test_fold_then_unfold_restores_wings_and_file():
    """Fold hides the shown wings and the file and remembers them; the next fold brings back exactly those."""
    # Catches: an unfold that shows both wings instead of the one that was open, or forgets the file (with two
    # wings, one of the two is what tells «exactly those» from «all»).
    start = View(selected="00000001", wings=frozenset({Wing.BAR}), file="src/a.py")  # one wing, a file
    folded = view.fold(start)                                                # the fold control
    assert (folded.wings, folded.file) == (frozenset(), None)                # everything hidden, the file closed
    assert folded.remembered == Shown(frozenset({Wing.BAR}), "src/a.py")     # and remembered
    unfolded = view.fold(folded)                                             # pressed again, nothing shown
    assert (unfolded.wings, unfolded.file) == (frozenset({Wing.BAR}), "src/a.py")  # exactly that
    assert unfolded.selected == "00000001" and unfolded.remembered is None   # nothing else moved; memory spent


def test_next_fold_remembers_what_was_opened_while_folded():
    """A wing or a file opened while folded is simply shown, and the next fold remembers the new set."""
    # Catches: a fold that keeps the old memory (unfolding would reopen what the person had since replaced), or an
    # opening while folded that unfolds everything.
    folded = view.fold(View(wings=ALL, file="old.py"))                       # everything folded away
    opened = view.open_file(view.set_wing(folded, Wing.MENU, True), "new.py")  # a wing and a file opened by themselves
    assert (opened.wings, opened.file) == (frozenset({Wing.MENU}), "new.py")  # simply shown, nothing else
    refolded = view.fold(opened)                                             # something is shown: it hides
    assert refolded.remembered == Shown(frozenset({Wing.MENU}), "new.py")    # the new set, not the old one
    assert (view.fold(refolded).wings, view.fold(refolded).file) == (frozenset({Wing.MENU}), "new.py")  # and back


def test_fold_with_nothing_remembered_brings_the_three_wings():
    """The home state folded open: both wings (the bar and the key menu), no file."""
    unfolded = view.fold(View())                                             # nothing shown, nothing remembered
    assert (unfolded.wings, unfolded.file, unfolded.remembered) == (ALL, None, None)  # both wings, no file


def test_only_a_file_is_something_to_fold():
    """A file open with every wing hidden still folds, and comes back alone."""
    folded = view.fold(View(file="a.py"))                                    # the file is shown
    assert folded.file is None and folded.remembered == Shown(frozenset(), "a.py")  # hidden, remembered
    assert (view.fold(folded).wings, view.fold(folded).file) == (frozenset(), "a.py")  # the file alone


def test_selecting_another_session_drops_the_remembered_file():
    """A file belongs to its session's checkout: a new selection closes it and drops it from the fold's memory."""
    # Catches: unfolding after a new selection opening the old session's relative path in the new checkout.
    folded = view.fold(View(selected="a", wings=frozenset({Wing.BAR}), file="src/a.py"))  # a file remembered
    moved = view.select(folded, "b")                                         # another session
    assert moved.remembered == Shown(frozenset({Wing.BAR}), None)            # the wings stay remembered
    assert (view.fold(moved).wings, view.fold(moved).file) == (frozenset({Wing.BAR}), None)  # no stray file
