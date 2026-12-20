"""The window in the shell's mode (`ade --shell`): given in place of `Browser`, so that the three
places that open an address (`launcher.Backend.open_window`, `usecases.links`, the `open-window` command) need no
change.

The backend's own address goes to the parent as an `ADDRESS` line (the shell then shows its window and loads it);
every other `http` or `https` address goes to the opener, the person's default browser; anything else raises
`BrowserError`, as `Browser` does. **Own** is exactly: scheme `http`, host `127.0.0.1`, the port this backend bound
(read when asked: it is known only after the bind), any path. A loopback address on another port (a development
server clicked in a terminal), `localhost` and `[::1]` are outside addresses. No browser is ever started with `--app`.
"""
from __future__ import annotations

from typing import Callable                                                  # the port, the opener
from urllib.parse import urlsplit                                            # the address's parts (no network)

from ade.adapters.browser import _checked, open_default                      # the same refusal; the default browser
from ade.adapters.parent_link import ParentLink                              # where the own address goes

OWN_HOST = "127.0.0.1"                                                       # the loopback the backend binds (launcher.HOST)


class ShellWindow:
    """Opens the app's own window through the parent, any other address in the default browser."""

    def __init__(self, parent: ParentLink, port: Callable[[], int], opener: Callable[[str], None] = open_default):
        """`port` answers the port the backend bound; `opener` opens an outside address (a test gives a recording
        one)."""
        self._parent, self._port, self._opener = parent, port, opener        # the three ways out

    def open_window(self, url: str) -> None:
        """The backend's own address → one `ADDRESS` line; another `http(s)` address → the opener. Returns at once.
        Raises `BrowserError` for an address that is not `http(s)` with a host and no control character."""
        parts = urlsplit(_checked(url))                                      # refused before anything else
        if parts.scheme == "http" and parts.netloc == f"{OWN_HOST}:{self._port()}":  # exactly the app's own
            self._parent.say_address(url)                                    # the shell shows and loads its window
        else:                                                                # a page of the outside world
            self._opener(url)                                                # the person's default browser
