"""A failed worktree listing is said in the Files head, in headless Chrome at 1440×900 on the fake app with the scenes
`worktrees` and `worktree_fails` (the repository's `git worktree list` exits 128 in the session's own checkout): the
head draws one worktree (no dot on the branch's icon) and its note line says git's words, git's whole output on
hover; the scene `worktrees` alone says nothing there. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_worktree_note.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.test_worktree_switch import MARK, evidence_of, opened, run_with  # the switch's own helpers
from tests.fakes.scenes.worktree_fails import REFUSAL                        # git's words, made up

pytestmark = pytest.mark.browser                                             # collected only with --e2e
NOTE = "(p => p ? [p.innerText, p.title] : null)(document.querySelector('#files .problem'))"  # the head's note line


async def checks(person) -> dict:
    """Row 00000002 selected, its Files drawn: the dot, the note line's words and hover."""
    seen, page = {}, person.page                                             # what was found; the page
    await opened(person)                                                     # row 00000002, its own worktree
    seen["mark"] = await page.eval(MARK)                                     # the branch's dot
    seen["note"] = await page.eval(NOTE)                                     # the note line, as drawn
    await person.shot("worktree-note-01")
    return seen                                                              # for the assertions


def test_a_failed_list_is_said_in_the_head(tmp_path, request):
    # Catches: a list git could not give drawn as one worktree in silence, or the note pushed and not drawn.
    evidence = evidence_of(tmp_path, request)                                # one folder for both runs
    failed = asyncio.run(run_with(tmp_path / "failed", ("worktrees", "worktree_fails"), checks, evidence))
    good = asyncio.run(run_with(tmp_path / "good", ("worktrees",), checks, evidence))
    print(f"seen: {json.dumps([failed, good], ensure_ascii=False)}")         # every value, before any is judged
    assert failed["mark"] is False                                           # one worktree drawn
    assert failed["note"] == ["git worktree list exited 128: fatal: made-up refusal of the worktree list",
                              REFUSAL]                                       # git's words; its whole output on hover
    assert good["mark"] is True and good["note"] == ["", ""]                 # nothing to say when it is read
