"""The scene `bar_pass_one_tree` (`--scene worktrees --scene bar_pass_one_tree`): the scene `worktrees`, whose
repository then lists ONE worktree, its own on `main`, so that the worktree list opened on the branch shows a list of
one, while the pushed list and the `<n> worktrees ▾` control stay as they are with one (none). Every name and value is
made up.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.scenes.worktrees import CHECKOUT                            # the rows' checkout
from tests.fakes.worktree_git import LIST, porcelain                         # the line that lists, as git prints it

ALONE = porcelain((CHECKOUT, "HEAD " + "1" * 40, "branch refs/heads/main"))  # its own worktree alone


def prepare(adapters, root: Path) -> None:
    """The checkout's list of worktrees, with its own alone (the scene `worktrees` must come first)."""
    adapters.git.answer_in(CHECKOUT, *LIST, stdout=ALONE)                    # replaces the three
