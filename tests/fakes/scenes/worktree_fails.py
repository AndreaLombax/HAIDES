"""The scene `worktree_fails` (`--scene worktrees --scene worktree_fails`): the repository of the scene `worktrees`,
whose `git worktree list` fails in the session's own checkout (exit 128, git's words made up), so that the Files head
says why it draws one worktree. Given after `worktrees`, whose git it changes. Every word is made up.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.scenes.worktrees import CHECKOUT                            # the rows' own checkout
from tests.fakes.worktree_git import LIST                                    # the list's line

REFUSAL = "fatal: made-up refusal of the worktree list\n"                     # what git prints, made up


def prepare(adapters, root: Path) -> None:
    """The list fails in the rows' checkout; every other answer stays the scene `worktrees`'s."""
    adapters.git.answer_in(CHECKOUT, *LIST, code=128, stderr=REFUSAL)        # exits 128, its words on stderr
