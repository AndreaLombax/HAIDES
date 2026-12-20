"""The detached start of `ade --no-window`: the backend started as a process of a session of
its own, apart from the terminal that typed the command (closing it hangs up nothing there), with its standard
input, output and error on the null device: the app's own log holds what it says, and no new file is written. The
one place of the app that starts a process it does not wait for; `ade --no-window` waits for its control file
instead, and ends.

A process that leads its own session (`leads_its_session`) is the one this start made, or one a service manager
started that way: it has no terminal to lose and serves where it is.
"""
from __future__ import annotations

import os                                                                    # the session's leader
import subprocess                                                            # a process not waited for
import sys                                                                   # the interpreter, as invoked
from pathlib import Path                                                     # the folder it starts in
from typing import Mapping, Sequence                                         # the program; an environment

PROGRAM = ("-m", "ade", "--no-window")                                       # what the interpreter runs
FOLDER = Path(__file__).parents[2]                                           # the folder that holds the `ade` package


def leads_its_session() -> bool:
    """True when this process leads its own session: started apart by `BackendStart`, or by a service manager."""
    return os.getsid(0) == os.getpid()                                       # its session is its own


class BackendStart:
    """Starts the backend with no window, apart, and leaves it running."""

    def __init__(self, program: Sequence[str] = PROGRAM, env: Mapping[str, str] | None = None,
                 interpreter: str | None = None, folder: Path = FOLDER):
        """`program` follows the interpreter (a test gives the fake app's); `env` None: this process's, inherited
        (a test gives its own); `interpreter` None: `sys.executable` as invoked, never resolved (a virtual
        environment's `bin/python` is a link to the system's); `folder` the one that holds the package."""
        self._program, self._env = tuple(program), env                       # what runs; with what
        self._interpreter, self._folder = interpreter or sys.executable, folder  # by which interpreter; where

    def start(self) -> subprocess.Popen:
        """Start it in a session of its own, its three standard streams on the null device; not waited for. The
        caller reads its `pid` and, with `poll()`, whether it already ended. Raises the system's `OSError` when it
        cannot start."""
        return subprocess.Popen([self._interpreter, *self._program], cwd=str(self._folder),  # `-m` reads from here
                                env=None if self._env is None else dict(self._env),  # inherited, or the test's
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,  # no terminal, nothing written
                                stderr=subprocess.DEVNULL, start_new_session=True)  # a hang-up never reaches it
