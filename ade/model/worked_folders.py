"""Which folders a session's worked paths are looked for checkouts in, and which checkouts the Files switch lists.
Pure: path arithmetic only; `usecases.worked_folders` follows links and asks git before `keep` is asked.

A worked path's folder is its parent, `..` folded; compared whole segment by segment (`model.paths.is_inside`), so
`/u/p-10` is never under `/u/p-1`. The temporary folders hold scratch files (a session's plan, its scratchpad) and
are never offered; `ignored` is Claude Code's own `<config>/projects` (transcripts and auto-memory), never the whole
config folder, which may hold repositories.
"""
from __future__ import annotations

import posixpath                                                             # lexical path arithmetic: no disk
from typing import Iterable, Sequence                                        # paths; folders

from ade.model.paths import is_inside                                        # whole segments, `..` folded

TEMP_FOLDERS = ("/tmp", "/var/tmp", "/dev/shm")                              # scratch files only, never a checkout offered
WORKED_FOLDERS_MAX = 5                                                       # the folders listed at most (the list shows eight)


def candidates(paths: Iterable[str], ignored: Sequence[str]) -> tuple[str, ...]:
    """The distinct folders of the absolute `paths`, `..` folded, in order of first path, without a folder at or
    under one of `TEMP_FOLDERS` or of `ignored`; a relative or empty path gives none."""
    out: dict[str, None] = {}                                                # ordered, each folder once
    for path in paths:                                                       # each worked path
        if not isinstance(path, str) or not path.startswith("/") or "\0" in path:  # only absolute paths compare
            continue                                                         # no folder
        folder = posixpath.dirname("/" + posixpath.normpath(path).lstrip("/"))  # its parent, `..` folded
        if not any(is_inside(base, folder) for base in (*TEMP_FOLDERS, *ignored)):  # not scratch, not transcripts
            out.setdefault(folder, None)                                     # kept at its first path
    return tuple(out)                                                        # in order


def keep(tops: Iterable[str], own_root: str, trees: Sequence[str]) -> tuple[str, ...]:
    """The checkouts listed, from the tops found in order: each once, never the session's own (`own_root`) nor one
    of its repository's worktrees (`trees`); one nested in the start folder is listed. At most `WORKED_FOLDERS_MAX`,
    the first found first."""
    out: dict[str, None] = {}                                                # ordered, each top once
    for top in tops:                                                         # in order of first work
        if top != own_root and top not in trees:                             # another checkout
            out.setdefault(top, None)                                        # kept once
    return tuple(out)[:WORKED_FOLDERS_MAX]                                   # the first five
