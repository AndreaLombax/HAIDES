"""The scene `view_row` (`--scene agents_row --scene view_row`): the agent view's row at the top of the list. Every
name and folder is made up.

Over `agents_row` (two own running sessions, `WORKS` and `LEDGER`; the list read every second), the agent view's
stand-in keeps the line it was opened with (`RowPty.argv`, with its folder) and draws it under the made-up list, the
program's name and the inline settings left out (`opened_line`), so that a check reads what the row's press sent
from the screen; it ends by itself at a key, as the person's acts there: `q` with code 0 (the person quit it), `x` with
code 3 (it failed), and at the end of its input (the pty closed). Any other key is echoed. Every other line is
`agents_row`'s.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.adapters.pty_bridge import Pty                                      # the real pty adapter
from tests.fakes.scenes.agents_row import GONE, VIEW_TEXT, AgentsPty         # the scene under this one

QUIT, FAIL = "q", "x"                                                        # the keys that end the view: 0, 3
OPENED = "made-up view line:"                                               # what precedes the line on its screen
VIEW = ("sh", "-c", "stty raw -echo && printf '\\033[0m%s\\r\\n%s\\r\\n' \"$0\" \"$1\" && while :; do "  # the list, the
        "c=$(dd bs=1 count=1 2>/dev/null; echo .); c=${c%.}; [ -z \"$c\" ] && exit 0; "  # line, then a key at a time
        "[ \"$c\" = q ] && exit 0; [ \"$c\" = x ] && exit 3; printf '%s' \"$c\"; done", VIEW_TEXT)  # (the dot keeps a
                                                                             # newline): none left 0, `q` 0, `x` 3


def opened_line(argv, cwd: str) -> str:
    """What the stand-in draws of the line it was given: its words after the program's name, the inline settings left
    out, then the folder."""
    words = [a for i, a in enumerate(argv) if i > 0 and a != "--settings" and argv[i - 1] != "--settings"]  # the rest
    return f"{OPENED} {' '.join(words)} in {cwd}"                            # e.g. `… agents --model opus in /…`


class RowPty(AgentsPty):
    """`agents_row`'s stand-in, whose agent view keeps and draws its line and ends at `q` (0) or `x` (3)."""

    def __init__(self, root: Path):
        """Nothing opened yet."""
        super().__init__(root)                                               # `agents_row`'s
        self.argv: tuple[str, ...] | None = None                             # the view's line, once opened

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """The view's line runs this scene's stand-in, which draws it; any other, `agents_row`'s."""
        if tuple(argv[1:2]) != ("agents",) or cwd == GONE:                   # an attach, a launch, a gone folder
            return await super().open(argv, cwd, env, cols, rows)            # as `agents_row` opens it
        self.argv = tuple(argv)                                              # kept
        await Pty.open(self, (*VIEW, opened_line(argv, cwd)), str(self._root), env, cols, rows)  # drawn, then keys


def prepare(adapters, root: Path) -> None:
    """The view's stand-in above; the rest is `agents_row`'s (given before this scene)."""
    adapters.new_pty = lambda: RowPty(root)                                  # every pty: the view's acts in it
