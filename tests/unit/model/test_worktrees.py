"""`model/worktrees` (the last push, W: the worktree switch): `git worktree list --porcelain -z` parsed, the session's
own worktree found by its checkout's root, a picked path accepted only when the list names it, and the Files head's
list as the page receives it. Every expected value is written out here.
"""
import pytest                                                                # refusals

from ade.model import worktrees                                              # under test
from ade.model.worktrees import Worktree                                     # one listed worktree

MAIN, SIDE, AGENT = "/var/home/u/repo", "/var/home/u/repo-side", "/var/home/u/repo/.claude/worktrees/agent-1"
C1, C2, C3 = "1" * 40, "2" * 40, "3" * 40                                    # made-up commits
HOMES = ("/home/u", "/var/home/u")                                           # the home as given, and resolved


def record(folder: str, *fields: str) -> bytes:
    """One record as git prints it with `-z`: each attribute ended by a NUL, the record by one more."""
    return b"".join(f.encode() + b"\0" for f in (f"worktree {folder}", *fields)) + b"\0"


def test_two_and_three_worktrees_in_git_s_order():
    # Catches: a record lost or merged into the next one, or the branch kept with its `refs/heads/` prefix.
    two = record(MAIN, f"HEAD {C1}", "branch refs/heads/main") + record(SIDE, f"HEAD {C2}", "branch refs/heads/fix/x")
    assert worktrees.parse_worktrees(two) == (Worktree(MAIN, "main", C1), Worktree(SIDE, "fix/x", C2))
    three = two + record(AGENT, f"HEAD {C3}", "branch refs/heads/worktree-agent-1")
    assert [t.folder for t in worktrees.parse_worktrees(three)] == [MAIN, SIDE, AGENT]


def test_a_detached_worktree_has_no_branch_and_shows_its_short_commit():
    # Catches: `detached` read as a branch name, or a detached worktree labelled with nothing.
    found = worktrees.parse_worktrees(record(MAIN, f"HEAD {C1}", "branch refs/heads/main")
                                      + record(SIDE, f"HEAD {C2}", "detached"))
    assert found[1] == Worktree(SIDE, None, C2)
    assert [worktrees.label(t) for t in found] == ["main", "2222222"]       # the branch; seven characters


def test_a_bare_entry_and_a_prunable_one_are_left_out():
    # Catches: a bare repository or a worktree whose folder is gone offered as something to show.
    raw = (record("/var/home/u/repo.git", "bare") + record(MAIN, f"HEAD {C1}", "branch refs/heads/main")
           + record("/var/home/u/gone", f"HEAD {C2}", "detached", "prunable gitdir file points to non-existent location")
           + record(SIDE, f"HEAD {C3}", "branch refs/heads/b", "locked"))
    assert [t.folder for t in worktrees.parse_worktrees(raw)] == [MAIN, SIDE]  # locked is still there


def test_a_folder_with_a_space_or_a_newline_is_one_folder():
    # Catches: a parse by lines, which cuts a folder holding a newline into two records.
    odd = "/var/home/u/my repo/side\nline"                                   # a space and a newline
    raw = record(MAIN, f"HEAD {C1}", "branch refs/heads/main") + record(odd, f"HEAD {C2}", "branch refs/heads/b")
    assert worktrees.parse_worktrees(raw)[1].folder == odd


def test_output_cut_short_is_said_never_a_crash():
    # Catches: a record cut by the byte bound read as a whole one, or an IndexError instead of words.
    whole = record(MAIN, f"HEAD {C1}", "branch refs/heads/main") + record(SIDE, f"HEAD {C2}", "branch refs/heads/b")
    with pytest.raises(ValueError, match="git worktree list: the output ends inside a record"):
        worktrees.parse_worktrees(whole[:-5])                                # cut inside the last record
    with pytest.raises(ValueError, match="git worktree list: a record without its folder"):
        worktrees.parse_worktrees(b"HEAD " + C1.encode() + b"\0\0")          # no `worktree` line
    assert worktrees.parse_worktrees(b"") == ()                              # nothing printed: nothing listed


def test_the_session_s_own_is_found_by_its_checkout_s_root_and_comes_first():
    # Catches: the own found by a lexical test of the session's folder, which a link defeats: the row's
    # folder is `/home/u/repo/sub/deep` while git prints `/var/home/u/repo`; the checkout's root is git's own.
    trees = (Worktree(SIDE, "b", C2), Worktree(MAIN, "main", C1), Worktree(AGENT, None, C3))
    assert worktrees.own_first(trees, MAIN) == (Worktree(MAIN, "main", C1), Worktree(SIDE, "b", C2),
                                                Worktree(AGENT, None, C3))
    assert worktrees.own_first(trees, "/home/u/repo") is None               # the row's spelling names none of them


def test_a_picked_path_is_accepted_only_when_the_list_names_it():
    # Catches: a path of another repository, or any folder at all, accepted and then read (out of the checkout).
    trees = (Worktree(MAIN, "main", C1), Worktree(SIDE, "b", C2))
    assert worktrees.accepted(trees, SIDE, MAIN) == SIDE                     # listed: picked
    assert worktrees.accepted(trees, SIDE + "/", MAIN) == SIDE               # a trailing slash names the same folder
    assert worktrees.accepted(trees, MAIN, MAIN) is None                     # the session's own reads as none
    assert worktrees.accepted(trees, None, MAIN) is None                     # left out: the session's own
    for path in ("/var/home/u/other-repo", "repo-side", MAIN + "/src", "/var/home/u/repo-side/.."):
        with pytest.raises(ValueError, match="is not a worktree of this session's repository: nothing changed"):
            worktrees.accepted(trees, path, MAIN)                            # refused in words


def test_the_list_as_the_page_receives_it():
    # Catches: a folder pushed as git spells it (`/var/home/…`) where the person reads `~/…`, the own not first or
    # not marked, the shown one not marked, or the list pushed with one worktree.
    trees = (Worktree(SIDE, "b", C2), Worktree(MAIN, "main", C1), Worktree(AGENT, None, C3))
    state = worktrees.worktrees_state(trees, MAIN, AGENT, HOMES, "~/repo/sub")
    assert state == {
        "rows": [{"folder": MAIN, "shown": "~/repo", "branch": "main", "own": True, "picked": False},
                 {"folder": SIDE, "shown": "~/repo-side", "branch": "b", "own": False, "picked": False},
                 {"folder": AGENT, "shown": "~/repo/.claude/worktrees/agent-1", "branch": "3333333", "own": False,
                  "picked": True}],
        "head": "~/repo/.claude/worktrees/agent-1",                         # the folder shown, as read
        "other_word": "other worktree",                                      # it is not the session's own
        "commit": "3333333",                                                 # detached: its commit where the branch stands
        "own_word": "this session's",                                        # the own row's mark
    }
    own = worktrees.worktrees_state(trees, MAIN, None, HOMES, "~/repo/sub")  # nothing picked: the own shown
    assert (own["head"], own["other_word"], own["commit"]) == ("~/repo/sub", None, None)  # the session's folder
    assert [r["picked"] for r in own["rows"]] == [True, False, False]        # the own is the one shown
    assert worktrees.worktrees_state(trees[:1], SIDE, None, HOMES, "~/x") is None  # one worktree: the head as today
    assert worktrees.worktrees_state(trees, "/home/u/repo", None, HOMES, "~/x") is None  # no own found: as today
