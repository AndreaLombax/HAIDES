"""The scene `shell_pair` (`--scene shell_pair`): the drawer's two shells side by side, over the default fixture. The
folders of the listed rows are on the fake disk (the scene `shell`), so that a shell can start in them, the second
one too. Each shell's program is the fake environment's made-up path, which the fake composition's pty replaces by
its `cat -v` stand-in in raw mode: what is typed in either widget comes back as text in that widget only. No shell of
the person is ever started.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.scenes import shell                                         # the listed rows' folders


def prepare(adapters, root: Path) -> None:
    """Every listed row's folder made on the fake disk, as the scene `shell` makes them."""
    shell.prepare(adapters, root)                                            # the folders, once
