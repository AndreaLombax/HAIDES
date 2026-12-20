"""The scene `view_dispatch` (`--scene agents_row --scene view_dispatch`): Claude Code's agent view dispatches a
session. Every name, id and folder is made up.

Over `agents_row` (two own running sessions, `WORKS` and `LEDGER`; the list read every second), the agent view's pty
is a stand-in that draws a made-up list and stands for the view's two acts the person makes there: the key `n` typed
into it lists one new background session, `NEW` (what a dispatch from the view gives: started now, in `GARDEN`, not
the app's own until the view's claim takes it), and the key `q` ends it (the person left the view). The bytes reach the
stand-in through the real adapter's one write; the scene only watches them on their way. Every other line is
`agents_row`'s.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.adapters.pty_bridge import Pty                                      # the real pty adapter
from tests.fakes.scenes.agents_row import GARDEN, VIEW_TEXT, AgentsPty, own  # the scene under this one

NEW = "0000a0d9"                                                             # the dispatched session's short id
DISPATCH, LEAVE = b"n", b"q"                                                 # the two keys the stand-in takes
VIEW = ("sh", "-c", "stty raw -echo && printf '\\033[0m%s\\r\\n' \"$0\" && "  # the list, then a key at a time:
        "while c=$(dd bs=1 count=1 2>/dev/null); do [ \"$c\" = q ] && exit 0; printf '%s' \"$c\"; done", VIEW_TEXT)
                                                                             # `q` ends it, any other is echoed


class DispatchPty(AgentsPty):
    """`agents_row`'s stand-in, whose agent view lists `NEW` at `n` and ends at `q`."""

    def __init__(self, root: Path, cli):
        """`cli` is the fake `claude`, whose list the dispatch adds to."""
        super().__init__(root)                                               # `agents_row`'s
        self._cli, self._view = cli, False                                   # the list; whether this pty is the view

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """The view's line runs this scene's stand-in; any other, `agents_row`'s."""
        if tuple(argv[1:2]) != ("agents",):                                  # an attach or a launch line
            return await super().open(argv, cwd, env, cols, rows)            # as `agents_row` opens it
        self._view = True                                                    # this pty is the view
        await Pty.open(self, VIEW, str(self._root), env, cols, rows)         # the real adapter runs the stand-in

    def feed_pty(self, data: bytes) -> None:
        """The person's bytes, written as the real adapter writes them; in the view, `n` lists `NEW` once."""
        if self._view and DISPATCH in data and not any(e.get("id") == NEW for e in self._cli.entries):  # a dispatch
            self._cli.entries = [*self._cli.entries, own(NEW, GARDEN, 30, 7609)]  # listed from the next read on
        super().feed_pty(data)                                               # the one write, unchanged


def prepare(adapters, root: Path) -> None:
    """The view's stand-in that dispatches, `NEW` a stranger to the fakes' claim policy (only the view's claim may make
    it own); the rest is `agents_row`'s (given before this scene)."""
    adapters.new_pty = lambda: DispatchPty(root, adapters.cli)               # every pty: the view's acts in it
    adapters.claim.strangers.add(NEW)                                        # own only by the view's claim
