"""The scene `shell` (`--scene shell`): the folders of the rows listed so far are on the fake disk, so that
the person's shell can start in them. Given after the scenes that list the rows (`--scene whole --scene shell`), or
alone over the default fixture. The shell's program is the fake environment's made-up path, which the fake
composition's pty replaces by its `cat -v` stand-in in raw mode: what is typed in the drawer comes back as text. No
shell of the person is ever started.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder


def prepare(adapters, root: Path) -> None:
    """Every listed row's folder made on the fake disk."""
    for entry in adapters.cli.entries:                                       # the rows as listed now
        if isinstance(entry.get("cwd"), str):                                # a folder named
            adapters.fs.add_dir(entry["cwd"])                                # there, for the shell's start
