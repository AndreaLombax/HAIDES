"""A browser that opens nothing: it keeps the addresses it was asked for, and refuses what the real one refuses."""
from __future__ import annotations

from typing import Callable                                                  # the optional listener

from ade.adapters.browser import Browser, BrowserError, _checked             # the adapter it stands for; its check


class FakeBrowser:
    """`opened` holds every url in order; `on_open`, when given, is told each one (the fake app prints it).
    `unavailable` set to True stands for a machine with no browser: `open_window` then raises `BrowserError`."""
    ADAPTER = Browser                                                        # checked against it

    def __init__(self, on_open: Callable[[str], None] | None = None):
        """No window is ever opened."""
        self.opened: list[str] = []                                          # what would have been opened
        self.unavailable = False                                             # a test may take the browser away
        self._on_open = on_open                                              # told each address

    def open_window(self, url: str) -> None:
        """Keep the address; open nothing. An address that is not `http(s)` is refused by the real check."""
        _checked(url)                                                        # the real adapter's refusal
        if self.unavailable:                                                 # no browser on this made-up machine
            raise BrowserError("no browser could be started: xdg-open: No such file or directory")  # as the real one
        self.opened.append(url)                                              # kept
        if self._on_open is not None:                                        # someone wants to know
            self._on_open(url)                                               # told
