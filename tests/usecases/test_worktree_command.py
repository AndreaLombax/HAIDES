"""The worktree switch's commands and state: `worktree` picks a worktree the list
of the session's repository names, read at that moment, and nothing else; `worktrees` answers the list as read now;
the pushed `panels.files` carries the list only when there is more than one worktree, each folder in its shown form.
Real wiring over the fakes (`tests/usecases/worktree_rig.py`); every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

from tests.fakes.worktree_git import LIST                                    # the line that lists the worktrees
from tests.usecases.worktree_rig import AGENT, A, B, ELSEWHERE, MAIN, SIDE, WorktreeRig  # the repository

NOT_LISTED = "is not a worktree of this session's repository: nothing changed"  # the refusal's words


def test_a_listed_path_is_picked_and_the_answer_is_the_folder_shown(tmp_path):
    # Catches: a pick that is not kept for the selected session, or an answer that does not say what is shown now.
    async def body():
        rig = WorktreeRig(tmp_path)                                          # three worktrees
        await rig.start()                                                    # A selected
        answer = await rig.call("worktree", path=SIDE)                       # the side worktree
        assert answer == {"ok": True, "result": {"shown": SIDE}}             # the folder shown now
        assert dict(rig.hub.view.picks) == {A: SIDE}                         # kept for A
        back = await rig.call("worktree")                                    # left out: the session's own
        assert back == {"ok": True, "result": {"shown": MAIN}} and rig.hub.view.picks == ()
    asyncio.run(body())


def test_a_path_not_listed_is_refused_in_words_and_nothing_changes(tmp_path):
    # Catches: a folder accepted because it exists, or a path of another repository read as this session's.
    async def body():
        rig = WorktreeRig(tmp_path)                                          # three worktrees
        await rig.start()                                                    # A selected
        before = rig.hub.view                                                # the view as it is
        for path in (ELSEWHERE, MAIN + "/src", "/var/home/u/nowhere", "repo-side"):  # another repository; a folder
            answer = await rig.call("worktree", path=path)                   # of the checkout; nothing; relative
            assert answer == {"ok": False, "error": f"worktree: {path} {NOT_LISTED}"}, path
        assert rig.hub.view == before                                        # the view unchanged
    asyncio.run(body())


def test_the_list_is_read_at_that_moment(tmp_path):
    # Catches: a pick validated against a list read at the selection: a worktree added since is refused, one
    # removed since is still accepted.
    async def body():
        rig = WorktreeRig(tmp_path, trees=((MAIN, "HEAD " + "1" * 40, "branch refs/heads/main"),))  # one worktree
        await rig.start()                                                    # A selected; the list read
        refused = await rig.call("worktree", path=SIDE)                      # not listed yet
        rig.repository(MAIN, ((MAIN, "HEAD " + "1" * 40, "branch refs/heads/main"),
                              (SIDE, "HEAD " + "2" * 40, "branch refs/heads/b")))  # an agent adds one
        picked = await rig.call("worktree", path=SIDE)                       # listed now
        assert (refused["ok"], picked) == (False, {"ok": True, "result": {"shown": SIDE}})
    asyncio.run(body())


def test_the_own_spelled_as_listed_reads_as_none(tmp_path):
    # Catches: the session's own stored as a pick (then never «own» in the list, and counted against the bound).
    async def body():
        rig = WorktreeRig(tmp_path)                                          # three worktrees
        await rig.start()                                                    # A selected
        assert await rig.call("worktree", path=MAIN + "/") == {"ok": True, "result": {"shown": MAIN}}
        assert rig.hub.view.picks == ()                                      # nothing kept
    asyncio.run(body())


def test_nothing_selected_is_refused_in_words(tmp_path):
    # Catches: a pick kept under no session, or read for whatever row comes next.
    async def body():
        rig = WorktreeRig(tmp_path)                                          # three worktrees
        await rig.sessions.poll_once()                                       # the rows, nothing selected
        answer = await rig.call("worktree", path=SIDE)                       # no session
        assert answer == {"ok": False, "error": "worktree: no session is selected: a worktree is picked for the "
                                                "selected session"}
        assert rig.hub.view.picks == ()                                      # nothing kept
    asyncio.run(body())


def test_worktrees_answers_the_list_as_read_now_and_the_panel_follows(tmp_path):
    # Catches: the list read only at the selection, so a worktree an agent made since never shows.
    async def body():
        rig = WorktreeRig(tmp_path, trees=((MAIN, "HEAD " + "1" * 40, "branch refs/heads/main"),))  # one worktree
        await rig.start()                                                    # A selected; one worktree
        assert rig.files()["worktrees"] is None                              # the head as today
        rig.repository(MAIN, ((MAIN, "HEAD " + "1" * 40, "branch refs/heads/main"),
                              (AGENT, "HEAD " + "3" * 40, "detached")))      # an agent adds one
        answer = await rig.call("worktrees", session=A)                      # the list opened
        rows = [{"folder": MAIN, "shown": "~/repo", "branch": "main", "own": True, "picked": True},
                {"folder": AGENT, "shown": "~/repo/.claude/worktrees/agent-1", "branch": "3333333", "own": False,
                 "picked": False}]                                           # as read now
        assert answer == {"ok": True, "result": rows}
        assert rig.files()["worktrees"]["rows"] == rows                      # and pushed
    asyncio.run(body())


def test_panels_files_carries_the_list_only_with_more_than_one(tmp_path):
    # Catches: a list pushed for a session with one worktree (a mark and a click that open nothing), or folders
    # pushed as git spells them.
    async def body():
        rig = WorktreeRig(tmp_path)                                          # three worktrees
        await rig.start()                                                    # A selected
        files = rig.files()                                                  # as pushed
        assert files["root"] == MAIN and files["worktrees"] == {
            "rows": [{"folder": MAIN, "shown": "~/repo", "branch": "main", "own": True, "picked": True},
                     {"folder": SIDE, "shown": "~/repo-side", "branch": "fix/side", "own": False, "picked": False},
                     {"folder": AGENT, "shown": "~/repo/.claude/worktrees/agent-1", "branch": "3333333",
                      "own": False, "picked": False}],
            "head": "~/repo", "other_word": None, "commit": None, "own_word": "this session's"}
        await rig.call("select", session=B)                                  # B: a checkout of its own
        await rig.followed()                                                 # re-rooted
        assert rig.files()["root"] == ELSEWHERE and rig.files()["worktrees"] is None  # one worktree: as today
    asyncio.run(body())


def test_the_own_is_found_through_a_link_from_a_folder_deep_inside(tmp_path):
    # Catches: the own found by a lexical test of the row's folder (`/home/u/repo/sub/deep`) against git's
    # resolved list (`/var/home/u/repo`): no own, nothing first, the head saying «another worktree».
    async def body():
        rig = WorktreeRig(tmp_path, cwd="/home/u/repo/sub/deep")             # spelled through the link
        rig.fs.add_dir(MAIN + "/sub/deep")                                   # on disk
        await rig.start()                                                    # A selected
        listed = rig.files()["worktrees"]                                    # as pushed
        assert [(r["folder"], r["own"], r["picked"]) for r in listed["rows"]] == [
            (MAIN, True, True), (SIDE, False, False), (AGENT, False, False)]  # the own first, and shown
        assert (listed["head"], listed["other_word"]) == ("~/repo/sub/deep", None)  # the session's folder, as read
    asyncio.run(body())


def test_an_unanswered_list_reads_as_one_worktree_and_says_why(tmp_path):
    # Catches: a failed `worktree list` drawn as a list, or drawn as one worktree in silence.
    async def body():
        rig = WorktreeRig(tmp_path)                                          # three worktrees …
        rig.git.answer_in(MAIN, *LIST, code=129, stderr="error: unknown option `z'\n")  # … but the list fails
        await rig.start()                                                    # A selected
        assert (rig.files()["worktrees"], [n["message"] for n in rig.files()["notes"]]) == (
            None, ["git worktree list exited 129: error: unknown option `z'"])  # one worktree, git's words said
        rig.git.answer_in(MAIN, *LIST, stdout=b"worktree " + MAIN.encode() + b"\0HEAD", cut=True)  # cut short
        await rig.call("worktrees", session=A)                               # read again
        assert (rig.files()["worktrees"], [n["message"][:44] for n in rig.files()["notes"]]) == (
            None, ["git worktree list printed more than it may: "])          # still one worktree, the cut said
    asyncio.run(body())
