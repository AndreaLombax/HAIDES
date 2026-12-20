"""The panels whose first read for the selected session is under way (`panels.pending`), as names. Pure.

Each name is a panel the page draws with its sign until that read ends: `files` (the Files tree, read by
`usecases.tree`), `diff` (the Diff tab, `usecases.changes`), `artifacts` (the Artifacts, `usecases.transcripts`). The
strip has no name: it draws nothing while it waits. The bookkeeping over the hub is `usecases.pending`.
"""
from __future__ import annotations

from typing import Sequence                                                  # the names as pushed

NAMES = ("files", "diff", "artifacts")                                       # every panel with a sign, in the page's order


def without(names: Sequence[str], name: str) -> list[str]:
    """`names` with `name` taken out, the others in their order (a name not there: the same names)."""
    return [n for n in names if n != name]                                   # a new list: the pushed one is not changed
