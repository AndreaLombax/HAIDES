"""The scene `mouse` (`--scene mouse`, the wheel inside a session): the attach's stand-in asks for the
mouse before it echoes, as Claude Code's attached view does (the probe of 2026-11-27 saw it set 1000 and 1006, among
others). It prints the two mode settings, VT200 mouse tracking (`?1000h`) and the SGR encoding (`?1006h`), then runs
`cat -v` in raw mode: a mouse report the widget sends comes back as text (`^[[<64;10;5M` for a turn up), so a test
reads on the screen what reached the pty. Every other line (a launch) is the fake composition's own.

The default stand-in of `tests/fakes/app.py` is never changed: every other browser check runs with no mouse asked.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.app import CatPty                                           # `cat -v`, and the launch that ends

MODES = "\\033[?1000h\\033[?1006h"                                           # mouse tracking, SGR reports (printf)


class MousePty(CatPty):
    """The fake composition's pty, whose attach asks for the mouse first."""
    CAT = ("sh", "-c", f"stty raw -echo && printf '{MODES}' && exec cat -v")  # the two modes, then as received


def prepare(adapters, root: Path) -> None:
    """Every pty of the app is the one above."""
    adapters.new_pty = lambda: MousePty(root)                                # an attach asks for the mouse
