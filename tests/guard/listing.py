"""How the guard lists the files it reads: the paths in git's index, through the app's read-only git reader.

Never a walk of the tree, which would read `.venv/`, the build's output and any file nobody tracks. The index is
listed by `diff --cached --name-only` against git's empty tree, so a tree made a repository by `git add -A` with no
commit (an exported tree's copy, a CI's checkout) is listed whole; the files added with `git add -N` (in the index
with no content yet, so that listing passes over them) are added from `diff --name-only --diff-filter=A`, the index
against the work tree, each path once. Not a repository, or git failing, raises `RuntimeError`: never an empty list,
which would pass every rule.
"""
import asyncio                                                               # the git reader is a coroutine
from pathlib import Path                                                     # the root

from ade.adapters.git_reader import GitReader                                # the app's one runner of git

EMPTY_TREES = {"sha1": "4b825dc642cb6eb9a060e54bf8d69288fbee4904",           # git's empty tree, by object format
               "sha256": "6ef19b41225c5369f1c104d45d8d85efa9b057b53b14b4b9b939dd74decc5321"}


async def _paths(git: GitReader, repo: Path, *argv: str) -> "list[str]":
    """The paths a `git diff --name-only -z` form lists; `RuntimeError` when it fails or is cut."""
    listed = await git.run(str(repo), "diff", "--name-only", "--no-renames", "-z", *argv)  # NUL-separated paths
    if listed.code != 0 or listed.cut:                                       # failed, or cut at the reader's bound
        raise RuntimeError(f"git diff failed: {listed.stderr.strip() or 'output cut'}")  # said
    return [p for p in listed.stdout.decode("utf-8", "surrogateescape").split("\0") if p]  # one path each


async def _index(repo: Path) -> "list[str]":
    """The paths in git's index: `diff --cached --name-only` against the empty tree lists every one with content,
    then the ones added with `git add -N` (the index against the work tree, `--diff-filter=A`), each path once."""
    git = GitReader()                                                        # bounded in bytes, time and calls
    form = await git.run(str(repo), "rev-parse", "--show-object-format")    # sha1 or sha256
    if form.code != 0:                                                       # not a repository, or git failed
        raise RuntimeError(f"git rev-parse failed: {form.stderr.strip()}")   # said, never an empty list
    empty = EMPTY_TREES[form.stdout.decode().strip()]                        # the empty tree of that format
    staged = await _paths(git, repo, "--cached", empty)                      # the index, its content
    intended = await _paths(git, repo, "--diff-filter=A")                    # the intent-to-add paths
    seen = set(staged)                                                       # what the first listing gave
    return staged + [p for p in intended if p not in seen]                   # merged, without doubles


def tracked(repo: Path) -> "list[str]":
    """Every path in `repo`'s git index, relative to it, in git's order."""
    return asyncio.run(_index(repo))                                         # one loop for the two calls
