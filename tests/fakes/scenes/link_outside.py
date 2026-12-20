"""The scene `link_outside` (`--scene mouse --scene link_reveal --scene link_outside`): beside `link_reveal`'s outside
path, a second one that exists and that no file manager can show, for a click whose problem is said in place of the
sentence of a link that leads out.

- `UNSHOWN` exists only for the fake file manager (`there`), as `link_reveal`'s `OUTSIDE` does: it is underlined as
  `outside`. Showing it raises the adapter's own error with `PROBLEM`, as a desktop with no file manager answers; any
  other path is shown as before (the fake prints `REVEALED <absolute path>`).

    .venv/bin/python -m tests.fakes.app --scene mouse --scene link_reveal --scene link_outside
"""
from __future__ import annotations

from pathlib import Path                                                     # what is shown

from ade.adapters.file_manager import FileManagerError                       # the adapter's error, raised as it is

UNSHOWN = "/home/user/made-up-unshown.md"                                    # outside, there, never shown
PROBLEM = "no file manager could be started: made-up-opener: No such file or directory"  # the adapter's form of words


def prepare(adapters, root: Path) -> None:
    """`UNSHOWN` named to the fake file manager; its `reveal` refused for that one path, kept for every other."""
    files = adapters.file_manager                                            # the fake of `tests/fakes/file_manager`
    files.there.add(UNSHOWN)                                                 # one `lstat` would find it
    shown = files.reveal                                                     # the fake's own showing, kept

    def reveal(path: Path) -> str:
        """The fake's answer, but for `UNSHOWN`: the error a desktop with no file manager raises."""
        if str(path) == UNSHOWN:                                             # the one path nothing can show
            raise FileManagerError(PROBLEM)                                  # said by the page as a problem
        return shown(path)                                                   # `item`, kept and printed

    files.reveal = reveal                                                    # the use case calls it at each click
