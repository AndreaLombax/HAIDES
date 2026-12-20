"""The scene `parent` (`--scene parent`): the fake app in the shell's mode, so that the shell's checks
run on it. A real `ParentLink` on the process's own standard input and output, and a
`ShellWindow` in place of the fake browser: the first `ADDRESS` line is the window's load, a line `address` on
standard input asks for another, the end of standard input ends the app with exit code 0. An outside address goes to
a recording opener (the fake browser's `open_window`: kept, never opened).

The window's own port is known only after the bind: the scene keeps the backend `launcher.build` makes (the build is
wrapped in this process, as the scene `stop_fails` replaces `launcher.stop`). Standard input that the loop cannot read
(the null device, a file) ends the app before anything is served, as `ade --shell` does: exit code 2.
"""
from __future__ import annotations

import sys                                                                   # the refusal's line
from pathlib import Path                                                     # the app's folder

from ade import launcher                                                     # the composition the app runs
from ade.adapters.parent_link import ParentLink, readable                    # the real link
from ade.adapters.shell_window import ShellWindow                            # the real window of the mode
from tests.fakes.browser import FakeBrowser                                  # the recording opener


def prepare(adapters, root: Path) -> None:
    """`adapters.parent` and `adapters.browser` set; `launcher.build` wrapped to keep the backend it makes."""
    if not readable():                                                       # as `ade --shell` refuses it
        print("fake app: the scene parent reads standard input, which must be a pipe, a socket or a terminal",
              file=sys.stderr)                                               # said
        raise SystemExit(2)                                                  # nothing served
    built: list = []                                                         # the backend, once made
    parent = adapters.parent = ParentLink(adapters.log)                      # standard input and output
    adapters.browser = ShellWindow(parent, lambda: built[-1].access.port, opener=FakeBrowser().open_window)
    build = launcher.build                                                   # the real one

    def kept(given=None):
        """The real build; its backend kept for the window's port."""
        built.append(build(given))                                           # made, kept
        return built[-1]                                                     # served by the app
    launcher.build = kept                                                    # what `tests/fakes/app.py` calls next
