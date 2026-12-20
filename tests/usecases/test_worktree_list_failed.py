"""A failed worktree listing is said in the Files head: when `git worktree list` of a session's repository exits
non-zero, is cut, times out or prints what does not parse, `panels.files` carries one note of kind `worktree` with
git's own words (or the reason), drawn where the head draws its notes; it leaves when a later read succeeds. A folder
outside any repository says nothing, as before. Over the worktree rig (`tests/usecases/worktree_rig.py`): the real
wiring over fakes, every value made up.
"""
import asyncio                                                               # the backend's coroutines

import pytest                                                                # the ways a list fails

from tests.fakes.worktree_git import LIST, porcelain                         # the list's line; its output
from tests.usecases.changes_rig import REV_PARSE                             # where git says «not a repository»
from tests.usecases.worktree_rig import A, B, ELSEWHERE, MAIN, TREES, WorktreeRig  # the rig, its rows and folders

REFUSAL = "fatal: made-up refusal of the list\n"                             # git's own words, made up
FAILURES = {                                                                 # name → (answer, the note's first words)
    "exits": ({"code": 128, "stderr": REFUSAL}, "git worktree list exited 128: fatal: made-up refusal of the list"),
    "times-out": ({"code": None, "stderr": ""}, "git worktree list timed out: nothing said"),
    "cut": ({"stdout": porcelain(*TREES)[:30], "cut": True}, "git worktree list printed more than it may: "),
    "unparsed": ({"stdout": b"worktree " + MAIN.encode() + b"\0HEAD"},
                 "git worktree list could not be read: git worktree list: the output ends inside a record"),
}


def worktree_notes(rig: WorktreeRig) -> list[dict]:
    """The notes of kind `worktree` in `panels.files` as last pushed."""
    return [n for n in rig.files()["notes"] if n["kind"] == "worktree"]       # the head's own


@pytest.mark.parametrize("name", sorted(FAILURES))
def test_a_failed_list_is_said_once_and_leaves_with_a_good_read(name, tmp_path):
    # Catches: a list git could not give drawn as one worktree in silence (the person cannot tell the others exist),
    # a note said again at each read, or one that stays after git answers again.
    answer, words = FAILURES[name]                                           # how it fails; what is said
    async def body():
        rig = WorktreeRig(tmp_path)                                          # three worktrees …
        rig.git.answer_in(MAIN, *LIST, **answer)                             # … but the list fails
        await rig.start()                                                    # A selected and followed
        said = worktree_notes(rig)                                           # the head's notes
        assert len(said) == 1 and said[0]["message"].startswith(words) and rig.files()["worktrees"] is None
        await rig.call("worktrees", session=A)                               # read again, still failing
        assert worktree_notes(rig) == said                                   # one note, never one more
        rig.git.answer_in(MAIN, *LIST, stdout=porcelain(*TREES))             # git answers again
        await rig.call("worktrees", session=A)                               # a good read
        assert worktree_notes(rig) == [] and rig.files()["worktrees"] is not None  # gone; the list drawn
    asyncio.run(body())


def test_the_note_arrives_when_the_tree_pushed_before_the_list_was_read(tmp_path):
    # Catches: a note kept only for the tree's next push (the Files head silent until something else changes), or
    # the head's notes rewritten without the tree's own.
    async def body():
        rig = WorktreeRig(tmp_path)                                          # three worktrees, a good list
        await rig.start()                                                    # the tree pushed: no note
        assert worktree_notes(rig) == []                                     # nothing to say yet
        rig.git.answer_in(MAIN, *LIST, code=128, stderr=REFUSAL)             # the list fails from now on
        await rig.call("worktrees", session=A)                               # the worktrees' read, after the push
        assert [n["message"] for n in worktree_notes(rig)] == [
            "git worktree list exited 128: fatal: made-up refusal of the list"]  # pushed by that read
        assert worktree_notes(rig)[0]["raw"] == REFUSAL                       # git's whole words, on hover
        await rig.select(B)                                                  # another row
        await rig.select(A)                                                  # back: followed again
        assert len(worktree_notes(rig)) == 1                                 # still true, said once
    asyncio.run(body())


def test_a_folder_outside_any_repository_says_nothing(tmp_path):
    # Catches: a folder that is no checkout said as a failed list (a note where nothing failed).
    async def body():
        rig = WorktreeRig(tmp_path)                                          # A in the repository
        rig.git.answer_in(ELSEWHERE, *REV_PARSE, code=128,
                          stderr="fatal: not a git repository (or any of the parent directories): .git\n")
        rig.git.answer_in(MAIN, *LIST, code=128,                             # git: no repository there either
                          stderr="fatal: not a git repository (or any of the parent directories): .git\n")
        await rig.start()                                                    # A: its list says «not a repository»
        assert worktree_notes(rig) == []                                     # outside any repository: nothing
        await rig.select(B)                                                  # B: outside any repository
        assert worktree_notes(rig) == [] and "worktree list" not in {c[1] for c in rig.git.calls if c[0] == ELSEWHERE}
    asyncio.run(body())
