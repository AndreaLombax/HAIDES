"""The scene `highlighter` (`--scene highlighter`): the real syntax highlighter instead of the
fake's plain lines, so that the Diff tab and the file pane draw the `syntax-*` roles. A library
call over the scene's own made-up text: nothing is read from disk or the network."""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.adapters.highlighter import Highlighter                             # the real adapter


def prepare(adapters, root: Path) -> None:
    """The real highlighter; nothing else changes."""
    adapters.highlighter = Highlighter()                                     # its five classes
