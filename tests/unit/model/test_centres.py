"""Each session's centre kept while another is selected (`model.centres`): the map's rules, its bound, the default
never kept, a file dropped, and the layout's plain JSON. Every expected value is written out here.
"""
from ade.model import centres                                                # under test
from ade.model.centres import CENTRES_MAX, DEFAULT, Kept                     # an entry; the default; the bound

A, B, C = "0000000a", "0000000b", "0000000c"                                 # three made-up rows
DIFF = Kept("diff", "src/a.py", True)                                        # the Diff tab, a file, the drawer


def test_keep_adds_last_and_replaces_the_key_s_old_entry():
    # Catches: a session kept twice, or kept in its old place (the bound would then forget the one used last).
    kept = centres.keep(centres.keep((), A, DIFF), B, Kept("shell"))         # A, then B
    assert kept == ((A, DIFF), (B, Kept("shell")))                           # in their order
    again = centres.keep(kept, A, Kept("diff"))                              # A left again, without its file
    assert again == ((B, Kept("shell")), (A, Kept("diff")))                  # one entry, last


def test_a_default_centre_is_not_kept_and_removes_the_old_entry():
    # Catches: a session left on the default centre whose OLD entry stays and reopens a file closed since (C3).
    kept = centres.keep((), A, DIFF)                                         # A kept with its file
    assert centres.keep(kept, A, DEFAULT) == ()                              # left with nothing: nothing kept
    assert centres.keep((), B, Kept()) == ()                                 # a default is never added


def test_recall_takes_the_entry_out_and_gives_the_default_when_none():
    # Catches: the selected session's entry left in the map (a later leave would then keep two answers).
    kept = centres.keep(centres.keep((), A, DIFF), B, Kept("shell"))         # two entries
    assert centres.recall(kept, A) == (DIFF, ((B, Kept("shell")),))          # A's, taken out
    assert centres.recall(kept, C) == (DEFAULT, kept)                        # none kept: the default, the map as it is


def test_the_bound_forgets_the_session_used_longest_ago():
    # Catches: a layout that grows with every session ever left on a tab of its own.
    kept = ()                                                                # none yet
    for n in range(CENTRES_MAX + 1):                                         # one more than the bound
        kept = centres.keep(kept, f"k{n}", Kept("diff"))                     # each left on the Diff tab
    assert CENTRES_MAX == 64 and len(kept) == 64                             # the bound
    assert kept[0][0] == "k1" and kept[-1][0] == "k64"                       # k0 forgotten, the last one last


def test_drop_and_drop_file():
    # Catches: another session's file kept after its worktree pick (read in another folder), or an entry left with
    # nothing to bring back.
    kept = centres.keep(centres.keep((), A, DIFF), B, Kept(file="b.py"))     # A: tab, file, drawer; B: a file only
    assert centres.drop(kept, A) == ((B, Kept(file="b.py")),)                # A's entry gone
    assert centres.drop_file(kept, A) == ((A, Kept("diff", None, True)), (B, Kept(file="b.py")))  # in its place
    assert centres.drop_file(kept, B) == ((A, DIFF),)                        # left with the default: gone
    assert centres.drop_file(kept, C) == kept                                # none kept: the same


def test_the_layout_s_round_trip_and_a_picked_session_s_file():
    # Catches: a map that does not come back after a start, or a file of a picked worktree written (the layout
    # keeps no pick, so it would be read in the session's own folder).
    kept = centres.keep(centres.keep((), A, DIFF), B, Kept("shell", "b.py"))  # two entries
    saved = centres.to_saved(kept, frozenset())                              # plain JSON
    assert saved == [{"key": A, "tab": "diff", "file": "src/a.py", "drawer": True},
                     {"key": B, "tab": "shell", "file": "b.py", "drawer": False}]
    assert centres.from_saved(saved) == kept                                 # the same map back
    picked = centres.to_saved(kept, frozenset({A}))                          # A's Files show a picked worktree
    assert picked == [{"key": A, "tab": "diff", "file": None, "drawer": True}, saved[1]]  # its file not written
    assert centres.to_saved(((A, Kept(file="a.py")),), frozenset({A})) == []  # nothing left: not written


def test_a_damaged_layout_drops_an_entry_alone():
    # Catches: one damaged entry losing every session's centre, or an error at a start.
    assert centres.from_saved(None) == () and centres.from_saved({"key": A}) == ()  # not a list: none
    saved = ["x", {"tab": "diff"}, {"key": "", "tab": "diff"},               # not an object; no key; an empty key
             {"key": A, "tab": 3, "file": 7, "drawer": "yes"},               # every field of another shape: default
             {"key": B, "tab": "diff", "file": "b.py", "drawer": True},      # whole
             {"key": C, "tab": "shell"}, {"key": C, "tab": "diff"}]          # twice: the last one
    assert centres.from_saved(saved) == ((B, Kept("diff", "b.py", True)), (C, Kept("diff")))  # A's read as default
