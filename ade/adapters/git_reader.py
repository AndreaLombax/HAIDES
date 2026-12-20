"""The only module that runs `git` (guard): read-only subcommands of one allow-list, raw output, each call
bounded in bytes, time and concurrency. Parsing is `model.changes` and `model.difftext`.
"""
from __future__ import annotations

import asyncio                                                               # the concurrency bound
from dataclasses import dataclass                                            # a result

from ade.adapters import _process                                            # bounded runs, always reaped

EXECUTABLE = "git"                                                           # found on the PATH
ALLOWED = ("status", "diff", "rev-parse", "merge-base", "worktree list", "show")  # read-only; the guard holds the same list
BASE_OPTIONS = ("--no-optional-locks", "-c", "core.fsmonitor=false")         # optional locks off, monitors disabled
MAX_BYTES, TIMEOUT_S, CONCURRENCY = 4 * 1024 * 1024, 10.0, 4                 # per call; calls at once
_WRITING_OPTION = "--output"                                                 # `diff` and `show` write a file with it


class GitRefused(ValueError):
    """A subcommand outside `ALLOWED`: nothing was run."""


@dataclass(frozen=True)
class GitResult:
    """What one call printed."""
    code: int | None                                                         # the exit code; None when it timed out
    stdout: bytes                                                            # raw, up to MAX_BYTES
    stderr: str                                                              # as printed: «not a git repository» is shown as written
    cut: bool                                                                # True when stdout reached MAX_BYTES


def _argv(subcommand: str, args: tuple[str, ...]) -> tuple[str, ...]:
    """The whole line, or `GitRefused` before anything runs: a subcommand outside the list, an option that makes
    a reading subcommand write a file (`--output`), or an argument that is not one plain string."""
    if subcommand not in ALLOWED:                                            # e.g. commit, push, worktree add
        raise GitRefused(f"git {subcommand!r} is not one of the read-only subcommands {list(ALLOWED)}")
    for arg in args:                                                         # each argument as given
        if not isinstance(arg, str) or "\0" in arg:                          # not one argument
            raise GitRefused(f"not a git argument: {arg!r}")                 # refused
        if arg == _WRITING_OPTION or arg.startswith(_WRITING_OPTION + "="):  # git would write a file
            raise GitRefused(f"git {subcommand} {arg}: writes a file; this reader never writes")
    return (EXECUTABLE, *BASE_OPTIONS, *subcommand.split(" "), *args)        # `worktree list` is two words


class GitReader:
    """Runs git; never writes with it."""

    def __init__(self):
        """No call yet; the bound on calls at once is made on the first one, on the running loop."""
        self._slots: tuple[asyncio.AbstractEventLoop, asyncio.Semaphore] | None = None  # (loop, semaphore)

    async def run(self, cwd: str, subcommand: str, *args: str) -> GitResult:
        """`git <BASE_OPTIONS> <subcommand> <args…>` in `cwd`. `subcommand` is one entry of `ALLOWED` (two words for
        `worktree list`); anything else raises `GitRefused`. A non-zero exit is a result, not an error. No `git`
        on the PATH, or no such folder, raises the `OSError` that says so."""
        argv = _argv(subcommand, args)                                       # refused before any process
        async with self._semaphore():                                        # at most CONCURRENCY at once
            ran = await _process.run(argv, cwd, None, TIMEOUT_S, MAX_BYTES)  # bounded in time and bytes
        return GitResult(ran.code, ran.stdout, ran.stderr.decode("utf-8", "replace"), ran.cut)  # raw

    def _semaphore(self) -> asyncio.Semaphore:
        """The bound of the running loop (a new loop, as in tests, gets its own)."""
        loop = asyncio.get_running_loop()                                    # where the calls wait
        if self._slots is None or self._slots[0] is not loop:                # first call on this loop
            self._slots = (loop, asyncio.Semaphore(CONCURRENCY))             # the bound
        return self._slots[1]                                                # shared by every call on it
