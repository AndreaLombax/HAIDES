"""The shapes the worktree switch pushes in `panels.files`. Pure. Apart from `model/state` so that
the state's module takes one import and one key for it (`FilesPanel.worktrees`) and stays within its budget.
The words and every choice of what is drawn are already made in the values below.
"""
from __future__ import annotations

from typing import NotRequired, TypedDict                                    # JSON shapes; fields added later


class WorktreeState(TypedDict):
    """One worktree of the session's repository, as a row of the Files head's list."""
    folder: str                                                              # as git prints it (links resolved): what `worktree` takes
    shown: str                                                               # as the person reads it: `~/…`
    branch: str                                                              # its branch, or its short commit when detached
    own: bool                                                                # the session's own worktree
    picked: bool                                                             # the one Files shows now
    worked: NotRequired[bool]                                                # a checkout the session worked in, not a worktree


class WorktreesState(TypedDict):
    """The list under the Files head and what the head says of the worktree shown; pushed only when the session's
    repository has more than one worktree, or the session worked in another checkout (`None` otherwise: the head as
    before the switch)."""
    rows: list[WorktreeState]                                                # the session's own first, then git's order
    head: str                                                                # the folder Files shows, as the person reads it
    other_word: str | None                                                   # the head's word when it is not the session's own
    commit: str | None                                                       # a detached worktree shown: its short commit
    own_word: str                                                            # the own row's mark in the list
    worked_word: NotRequired[str]                                            # a worked-in row's mark, when one is listed
