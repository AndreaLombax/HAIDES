"""The worktree picked in Files, kept in the view per session (the last push, W): the pure transitions of
`model.view` (`pick_worktree`, `drop_pick`, `picked`), their bound, what a follow carries and what the layout never
keeps. Every expected value is written out here.
"""
import pytest                                                                # refusals

from ade.model import view                                                   # under test
from ade.model.view import Shown, View, Wing                                 # the shared view; the fold's memory

A, B = "0000000a", "0000000b"                                                # two made-up rows
SIDE = "/var/home/u/repo-side"                                               # a listed worktree, as git prints it


def test_a_pick_is_kept_for_its_session_and_the_own_goes_back():
    # Catches: a pick kept for no session or for every session, or a pick of the own that keeps the other one.
    v = view.pick_worktree(View(selected=A), A, SIDE)                        # A shows another worktree
    assert (view.picked(v, A), view.picked(v, B)) == (SIDE, None)            # A's only
    assert view.picked(view.pick_worktree(v, A, None), A) is None            # the own: back, nothing kept
    assert view.pick_worktree(v, A, None).picks == ()                        # no entry left behind


def test_a_pick_closes_the_open_file_and_drops_the_fold_s_file():
    # Catches: a file of the old worktree left open, or unfolded later from the fold's memory, and read in the new
    # one under the same relative path.
    start = View(selected=A, file="src/a.py", centre=False, remembered=Shown(frozenset({Wing.BAR}), "b.py"))
    v = view.pick_worktree(start, A, SIDE)                                   # another worktree
    assert (v.file, v.centre, v.remembered) == (None, True, Shown(frozenset({Wing.BAR}), None))  # wings kept
    back = view.pick_worktree(View(selected=A, file="x.py", picks=((A, SIDE),)), A, None)  # the own again
    assert back.file is None                                                 # closed too: another worktree shown
    same = View(selected=A, file="x.py", picks=((A, SIDE),))                 # the same pick again
    assert view.pick_worktree(same, A, SIDE) == same                         # nothing moves


def test_a_pick_for_another_key_than_the_selected_one_keeps_the_file():
    # Catches: the fallback of a session that is not selected closing the selected session's file.
    v = view.drop_pick(View(selected=B, file="x.py", picks=((A, SIDE),)), A)  # A's pick is gone
    assert (v.picks, v.file) == ((), "x.py")                                 # B's file stays


def test_nothing_selected_is_refused_in_words():
    # Catches: a pick kept under no key (`None`), which no read would ever follow.
    with pytest.raises(ValueError, match="no session is selected: a worktree is picked for the selected session"):
        view.pick_worktree(View(), None, SIDE)


def test_bounded_by_sessions_the_one_used_longest_ago_forgotten():
    # Catches: the view growing with every session ever picked for (it is pushed and compared at every change).
    v = View()
    for n in range(view.UNFOLDED_SESSIONS + 1):                              # one more than the bound
        v = view.pick_worktree(View(selected=f"k{n}", picks=v.picks), f"k{n}", f"/w/{n}")
    assert len(v.picks) == 20 and view.picked(v, "k0") is None and view.picked(v, "k20") == "/w/20"


def test_follow_row_carries_the_pick_to_the_new_key():
    # Catches: a background row whose key moved losing its pick, or keeping two entries.
    v = view.follow_row(View(selected=A, picks=((A, SIDE), (B, "/w/b"))), B)  # A's conversation is now under B
    assert v.picks == ((B, SIDE),)                                           # moved; B's old entry replaced


def test_the_layout_never_keeps_a_pick():
    # Catches: a start that shows a worktree picked before it (every start shows the session's own).
    v = View(selected=A, picks=((A, SIDE),))                                 # a pick
    assert "picks" not in view.to_layout(v)                                  # not written
    assert view.from_layout({**view.to_layout(v), "picks": [[A, SIDE]]}).picks == ()  # not read either
