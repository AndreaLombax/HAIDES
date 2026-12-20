"""A control file in memory: what `adapters.control_file` writes, read back as it reads it, with no folder touched."""
from __future__ import annotations

import os                                                                    # the writing process's pid, as the real one

from ade.adapters.control_file import ControlFile, ControlInfo               # the adapter it stands for; what it holds


class FakeControlFile:
    """`info` is the file as written (None: no file); `damaged` makes it read as none, as a file that does not
    parse. `pid` is the pid a write records: this process's unless a test names another (a backend that is gone)."""
    ADAPTER = ControlFile                                                    # checked against it

    def __init__(self, env=None, pid: int | None = None):
        """No file yet. `env` is taken for the real one's shape and not read."""
        self.info: ControlInfo | None = None                                 # the file's content
        self.damaged = False                                                 # True: it reads as none
        self.pid = os.getpid() if pid is None else pid                       # what a write records

    def write(self, address: str, token: str) -> None:
        """Hold the file with `pid`, replacing any earlier one whole."""
        self.info, self.damaged = ControlInfo(address=address, token=token, pid=self.pid), False  # a new file

    def remove(self) -> None:
        """Remove the file when it is this backend's own (or damaged); a missing file is fine."""
        if self.damaged or (self.info is not None and self.info.pid == self.pid):  # ours, or no readable file
            self.info, self.damaged = None, False                            # gone

    def read(self) -> ControlInfo | None:
        """The file's content, or None when there is none or it is damaged."""
        return None if self.damaged else self.info                           # as the real one reads it

    def damage(self) -> None:
        """Make the file one that does not parse (a test's case)."""
        self.damaged = True                                                  # read as none from now on
