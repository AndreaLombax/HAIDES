"""The scene `behind` (`--scene waits --scene behind`): four rows run an older Claude Code than the one installed
(`NEW`, `SHORT`, `BUSY`, `DONE`), two the installed one (`FLIP`, `LONG`); a `restart` of a row gives it a new process
on the installed one, so the next read empties its `behind`. Every path is made up.

The fake `claude` answers the installed program (`installed`), and the fake reader's table gives each of the scene's
pids its program (`programs`), as the real ones read `~/.local/bin/claude`'s link and `/proc/<pid>/exe`. Given after
`waits`, whose rows, pids and folder it keeps.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.scenes.waits import BUSY, DONE, FLIP, LONG, NEW, SHORT     # the scene under this one

VERSIONS = "/home/user/.local/share/claude/versions"                         # where each version is a file (made up)
OLD, INSTALLED = f"{VERSIONS}/2.1.346", f"{VERSIONS}/2.1.347"                # one older, one installed
PIDS = {key: 7040 + n for n, key in enumerate((NEW, FLIP, LONG, SHORT, BUSY, DONE), 1)}  # as `waits` lists them
WORDS = "runs Claude Code 2.1.346; 2.1.347 is installed"                     # what an older row carries
OLDER = (NEW, SHORT, BUSY, DONE)                                             # the rows on the older program


def prepare(adapters, root: Path) -> None:
    """`OLDER` on the older program, the others on the installed one; a restart moves a row onto the installed one."""
    adapters.cli.installed = INSTALLED                                       # what a run would start
    adapters.fs.programs.update({pid: OLD if key in OLDER else INSTALLED for key, pid in PIDS.items()})  # each process
    respawn = adapters.cli.respawn                                           # `waits`' own
    async def restarted(session: str, cwd: str):                             # `respawn`'s signature
        """The restarted session's new process runs the installed program; then as `waits` answers."""
        adapters.fs.programs[PIDS[session]] = INSTALLED                      # read so at the next list read
        return await respawn(session, cwd)                                   # recorded, as `waits` records it
    adapters.cli.respawn = restarted                                         # this scene's `claude` only
