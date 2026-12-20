"""The Diff tab's unfolded files, kept in the view per session: the pure
transitions `unfold_file` and `fold_file` of `model.view`, their two bounds, what a selection and a follow keep, what
the layout never keeps, and the selected session's paths as the page receives them (`model.state.view_state`).
"""
import pytest                                                                # refusals

from ade.model import state, view                                            # under test
from ade.model.view import UNFOLDED_PATHS, UNFOLDED_SESSIONS, View           # the two bounds; the shared view

A, B = "0000000a", "0000000b"                                                # two made-up rows


def unfolded_of(v: View, key: str) -> list[str]:
    """The paths kept for `key`, in the order they were unfolded."""
    return list(dict(v.unfolded).get(key, ()))                               # none: an empty list


def test_a_file_unfolded_then_folded_again():
    # Catches: a press that unfolds nothing, a fold that leaves the file open, or a path kept for no session.
    v = view.unfold_file(View(selected=A), "src/a.py")                       # one file of A
    assert unfolded_of(v, A) == ["src/a.py"] and state.view_state(v)["unfolded"] == ["src/a.py"]
    v = view.fold_file(v, "src/a.py")                                        # folded again
    assert v.unfolded == () and state.view_state(v)["unfolded"] == []       # nothing kept for A


def test_twice_is_once_and_a_folded_file_folded_again_changes_nothing():
    # Catches: a path kept twice (two presses), or a fold of a closed file that opens or drops another one.
    v = view.unfold_file(view.unfold_file(View(selected=A), "b.py"), "a.py")  # two files
    assert view.unfold_file(v, "a.py") == v                                  # the same file again: as it was
    assert unfolded_of(view.fold_file(v, "c.py"), A) == ["b.py", "a.py"]     # a closed file: both stay
    assert state.view_state(v)["unfolded"] == ["a.py", "b.py"]               # pushed sorted


def test_kept_as_given():
    # Catches: a path rewritten on its way (the page matches heads by the path exactly as the panel lists it).
    v = view.unfold_file(View(selected=A), "docs/./read me.md")              # an odd spelling, kept
    assert unfolded_of(v, A) == ["docs/./read me.md"]


def test_nothing_selected_is_refused_in_words():
    # Catches: paths kept under no session (they would fill the bound with junk), or a refusal with no words.
    for change in (view.unfold_file, view.fold_file):                        # both ways
        with pytest.raises(ValueError, match="no session is selected"):      # said
            change(View(), "a.py")                                           # nothing selected


def test_each_session_keeps_its_own_and_gets_them_back_when_selected_again():
    # Catches: one session's unfolded files shown in another's Diff tab, or lost when another row is selected.
    v = view.unfold_file(View(selected=A), "a.py")                           # A's file
    v = view.select(v, B)                                                    # another session
    assert state.view_state(v)["unfolded"] == []                             # B has none
    v = view.unfold_file(v, "b.py")                                          # B's file
    v = view.select(v, A)                                                    # A again
    assert state.view_state(v)["unfolded"] == ["a.py"]                       # A's, back
    assert unfolded_of(v, B) == ["b.py"]                                     # B's kept


def test_the_bound_by_paths_folds_the_oldest_unfolded():
    # Catches: a session keeping paths without end (a press each, for months), or the newest dropped instead.
    v = View(selected=A)                                                     # one session
    for n in range(UNFOLDED_PATHS + 2):                                      # two past the bound
        v = view.unfold_file(v, f"f{n:03}.py")                               # one at a time
    kept = unfolded_of(v, A)                                                 # in their order
    assert UNFOLDED_PATHS == 100 and len(kept) == 100                        # at the bound
    assert kept[0] == "f002.py" and kept[-1] == "f101.py"                    # the two oldest folded


def test_the_bound_by_sessions_forgets_the_one_used_longest_ago():
    # Catches: a view growing a key for every session ever looked at, or a recently used session forgotten.
    v = View()                                                               # nothing yet
    for n in range(UNFOLDED_SESSIONS + 1):                                   # one past the bound
        v = view.unfold_file(view.select(v, f"{n:08x}"), "a.py")             # each session unfolds one file
    v = view.unfold_file(view.select(v, "00000001"), "b.py")                 # the second oldest used again
    v = view.unfold_file(view.select(v, "000000ff"), "a.py")                 # and one more new session
    keys = [key for key, _paths in v.unfolded]                               # the oldest used first
    assert UNFOLDED_SESSIONS == 20 and len(keys) == 20                       # at the bound
    assert "00000000" not in keys and "00000002" not in keys                 # the two used longest ago forgotten
    assert keys[-2:] == ["00000001", "000000ff"]                             # the two used last, last
    assert unfolded_of(v, "00000001") == ["a.py", "b.py"]                    # what it had, and the new one


def test_a_follow_moves_the_unfolded_files_to_the_new_key():
    # Catches: a session followed to its new key with every file folded again, and the old key's entry
    # left behind taking a place of the bound.
    v = view.unfold_file(view.unfold_file(View(selected="sid:s1"), "a.py"), "b.py")  # the interactive row's files
    v = view.unfold_file(view.select(v, B), "c.py")                          # another session's, used after
    v = view.select(v, "sid:s1")                                             # back to the first
    after = view.follow_row(v, "000000b1")                                   # its conversation, under a new key
    assert after.selected == "000000b1" and state.view_state(after)["unfolded"] == ["a.py", "b.py"]
    assert [key for key, _paths in after.unfolded] == ["000000b1", B]        # moved in its place; nothing left behind
    assert view.follow_row(View(selected=B), B) == View(selected=B, last=B)  # the same key: nothing moves


def test_the_layout_never_keeps_them():
    # Catches: a reading state written to `layout.json` (every file is folded again at a start), or read from it.
    v = view.unfold_file(View(selected=A), "a.py")                           # one file unfolded
    layout = view.to_layout(v)                                               # what a start would read
    assert "unfolded" not in layout and "a.py" not in str(layout)            # not written
    assert view.from_layout({**layout, "unfolded": [[A, ["a.py"]]]}).unfolded == ()  # nor read
