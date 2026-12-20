"""H5 (C6 of the look's second round), the pure part: `model/diff_seen`. A session's `+n,-n` is seen while its sums equal the sums
the person last had in view on its Diff tab (its mark); while the shared view shows the Diff tab of the selected
session, in a visible window, that session's mark follows its sums; a key that moves takes its mark with it; the marks
kept are those of the rows still listed. Expected values written out.
"""
import pytest                                                                # tables of cases

from ade.model import diff_seen                                              # under test
from ade.model.changes import Counts                                         # a row's `+n,-n`
from ade.model.view import Tab, View                                         # the shared view


def test_the_write_bound_is_the_reviews():
    # Catches: «at most once every 30 s while in view» changed in passing.
    assert diff_seen.WRITE_EVERY_S == 30.0


@pytest.mark.parametrize("counts, mark, seen", [
    (Counts(3, 1), (3, 1), True),                                            # the sums the person had in view
    (Counts(4, 1), (3, 1), False),                                           # changed since: drawn again
    (Counts(3, 1), None, False),                                             # never in view
    (None, (3, 1), False),                                                   # no sums: nothing to call seen
    (Counts(0, 0), (0, 0), True),                                            # even sums of nothing
])
def test_seen_is_sums_equal_to_the_mark(counts, mark, seen):
    # Catches: sums hidden that were never in view, or kept hidden after they changed.
    assert diff_seen.seen(counts, mark) is seen


@pytest.mark.parametrize("view, visible, key", [
    (View(selected="a", tab=Tab.DIFF), True, "a"),                           # the Diff tab of the selected row, seen
    (View(selected="a", tab=Tab.DIFF), False, None),                         # no window visible: nobody sees it
    (View(selected="a", tab=Tab.SESSION), True, None),                       # another tab
    (View(selected="a", tab=Tab.SHELL), True, None),                         # another tab
    (View(selected=None, tab=Tab.DIFF), True, None),                         # no session selected
    (View(selected="a", tab=Tab.DIFF, file="x.py", centre=False), True, None),  # the file alone hides the centre
    (View(selected="a", tab=Tab.DIFF, file="x.py"), True, "a"),              # a file beside: the tab still shown
])
def test_in_view_is_the_selected_rows_diff_tab_in_a_visible_window(view, visible, key):
    # Catches: sums marked seen while no window is visible, on another tab, or while the file alone hides the tab.
    assert diff_seen.in_view(view, visible) == key


def test_the_row_in_view_takes_its_sums_and_the_others_keep_theirs():
    # Catches: a mark that does not follow the sums while the tab is in view (sums changed in view come back), or
    # another row's mark moved or dropped by it.
    marks = {"a": (3, 1), "b": (7, 0)}                                       # two marks kept
    assert diff_seen.after_push(marks, "a", Counts(5, 2)) == {"a": (5, 2), "b": (7, 0)}  # follows
    assert diff_seen.after_push(marks, "c", Counts(1, 0)) == {"a": (3, 1), "b": (7, 0), "c": (1, 0)}  # a new mark
    assert diff_seen.after_push(marks, "a", None) == {"b": (7, 0)}           # no sums now: no mark
    assert diff_seen.after_push(marks, None, Counts(9, 9)) == marks          # nothing in view: unchanged
    assert marks == {"a": (3, 1), "b": (7, 0)}                               # never changed in place


def test_a_key_that_moves_takes_its_mark_with_it():
    # Catches: the numbers back after a resume (the same conversation under a new key, `view.follow_row`).
    marks = {"old": (3, 1), "new": (1, 1), "b": (7, 0)}                      # one kept under the new key already
    assert diff_seen.moved(marks, "old", "new") == {"new": (3, 1), "b": (7, 0)}  # replaced, as `follow_row` does
    assert diff_seen.moved(marks, "none", "new") == marks                    # no mark to move: unchanged
    assert diff_seen.moved(marks, None, "new") == marks                      # nothing selected: unchanged


def test_only_the_listed_rows_keep_their_marks():
    # Catches: marks of sessions long gone kept for ever in the file.
    assert diff_seen.kept({"a": (3, 1), "b": (7, 0)}, {"b", "c"}) == {"b": (7, 0)}
