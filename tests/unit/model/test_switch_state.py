"""The Files switch with the checkouts a session worked in (`model.worktrees.switch_rows`, `switch_state`). Pure.
With no such folder it is exactly the worktree switch. Every expected value is written out here."""
from ade.model import worktrees                                              # under test
from ade.model.worktrees import Worktree                                     # a listed worktree

MAIN, SIDE = "/var/home/u/repo", "/var/home/u/repo-side"                     # git's spelling
AGENT = "/var/home/u/repo/.claude/worktrees/agent-1"                         # an agent's, detached
CLONE, LIB = "/var/home/u/clone-1", "/var/home/u/plain/vendor/lib-1"         # checkouts worked in
HOMES = ("/home/u", "/var/home/u")                                           # the home as given, then resolved
TREES = (Worktree(MAIN, "main", "1" * 40), Worktree(SIDE, "b", "2" * 40), Worktree(AGENT, None, "3" * 40))


def test_no_folder_worked_in_is_the_worktree_switch():
    # Catches: a list or a word that changes for a session that worked in no other checkout (the switch of a
    # repository with worktrees, and its absence with one).
    for picked in (None, SIDE, AGENT):                                       # each pick
        assert worktrees.switch_state(TREES, MAIN, picked, HOMES, "~/repo/sub", ()) == worktrees.worktrees_state(
            TREES, MAIN, picked, HOMES, "~/repo/sub")
        assert worktrees.switch_rows(TREES, MAIN, picked, HOMES, ()) == worktrees.worktree_rows(TREES, MAIN, picked, HOMES)
    assert worktrees.switch_state(TREES[:1], MAIN, None, HOMES, "~/repo", ()) is None  # one worktree: none
    assert worktrees.switch_state((), "/var/home/u/plain", None, HOMES, "~/plain", ()) is None  # no repository: none


def test_the_folders_follow_the_worktrees_marked_in_words():
    # Catches: a folder worked in listed before the worktrees, carrying a branch it was never asked for, without its
    # word, or pushed as git spells it; a picked folder not marked (or the own still marked beside it); the head
    # without «other folder».
    state = worktrees.switch_state(TREES, MAIN, CLONE, HOMES, "~/repo/sub", (CLONE,))
    assert state == {
        "rows": [{"folder": MAIN, "shown": "~/repo", "branch": "main", "own": True, "picked": False},
                 {"folder": SIDE, "shown": "~/repo-side", "branch": "b", "own": False, "picked": False},
                 {"folder": AGENT, "shown": "~/repo/.claude/worktrees/agent-1", "branch": "3333333", "own": False,
                  "picked": False},
                 {"folder": CLONE, "shown": "~/clone-1", "branch": "", "own": False, "picked": True, "worked": True}],
        "head": "~/clone-1", "other_word": "other folder", "commit": None, "own_word": "this session's",
        "worked_word": "worked in by this session"}
    own = worktrees.switch_state(TREES, MAIN, None, HOMES, "~/repo/sub", (CLONE,))  # nothing picked
    assert (own["head"], own["other_word"], [r["picked"] for r in own["rows"]]) == (
        "~/repo/sub", None, [True, False, False, False])
    side = worktrees.switch_state(TREES, MAIN, AGENT, HOMES, "~/repo/sub", (CLONE,))  # a worktree picked
    assert (side["head"], side["other_word"], side["commit"]) == ("~/repo/.claude/worktrees/agent-1", "other worktree",
                                                                  "3333333")


def test_outside_a_repository_the_own_is_made():
    # Catches: no switch for a session started outside any repository (the observed case: the clone never offered),
    # or its own row given a branch.
    plain = "/var/home/u/plain"                                              # the start folder, no repository
    state = worktrees.switch_state((), plain, None, HOMES, "~/plain", (CLONE, LIB))
    assert state["rows"] == [
        {"folder": plain, "shown": "~/plain", "branch": "", "own": True, "picked": True},
        {"folder": CLONE, "shown": "~/clone-1", "branch": "", "own": False, "picked": False, "worked": True},
        {"folder": LIB, "shown": "~/plain/vendor/lib-1", "branch": "", "own": False, "picked": False, "worked": True}]
    assert (state["head"], state["other_word"], state["commit"]) == ("~/plain", None, None)
    assert worktrees.switch_rows((), plain, LIB, HOMES, (CLONE, LIB))[2]["picked"] is True  # a pick marked alone
