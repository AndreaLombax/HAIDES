"""The scene `shell_ends` (`--scene shell --scene shell_ends`): the shell's stand-in ends by
itself once four bytes were typed into it, as a person's shell does at `exit`. The line of a shell is `<program> -l`
(`usecases/shell.py`); every other line (an attach, a launch) keeps the fake composition's own stand-in. No shell of
the person is ever started.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.app import CatPty                                           # `cat -v`, and the launch that ends

ENDS = ("sh", "-c", "stty raw -echo && head -c 4 | cat -v")                  # four bytes echoed, then it ends


class EndingShellPty(CatPty):
    """The fake composition's pty, whose shell ends after four typed bytes."""

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """A shell's line gets the stand-in that ends; any other line is opened as the fake composition opens it."""
        if tuple(argv[1:]) == ("-l",):                                       # `<program> -l`: the person's shell
            self.CAT = ENDS                                                  # this pty's stand-in alone
        await super().open(argv, cwd, env, cols, rows)                       # the real adapter does the rest


def prepare(adapters, root: Path) -> None:
    """Every pty of the app is the one above."""
    adapters.new_pty = lambda: EndingShellPty(root)                          # a shell that ends at its fourth byte
