"""The only module that starts a browser: an app-mode window of the first Chrome found, else the default browser.

The order: the Flatpak of Chrome, checked before anything starts (`flatpak info`, bounded); then `google-chrome`,
`chromium` and `chromium-browser`, each tried by starting it, the next one tried when the start raises `OSError` (the
process start itself looks the name up on the `PATH`); then the person's default browser. A machine with none of them
gets a typed error, never a window that silently fails to appear.

The browser is never waited for, yet never left a zombie: `adapters/spawn` starts it apart and a daemon thread
reaps it whenever it ends.

`open_default(url)` is the default browser's half of `Browser.open_window`: the shell's mode
(`adapters/shell_window`) opens an outside address with it, so that an address reaches `xdg-open` from this one
home (`adapters/file_manager` hands it a folder, never an address).
"""
from __future__ import annotations

import subprocess                                                            # the installed-check's process
from urllib.parse import urlsplit                                            # the address's scheme (no network)

from ade.adapters.spawn import spawn                                         # started apart, reaped

CHROME_APP = ("flatpak", "run", "com.google.Chrome")                         # the reference browser, as installed here
_CHROME_INFO = (CHROME_APP[0], "info", CHROME_APP[2])                        # exit 0 only when that app is installed
_PATH_CHROMES = ("google-chrome", "chromium", "chromium-browser")            # then these names, in this order
_DEFAULT_OPENER = ("xdg-open",)                                              # the person's default browser
_CHECK_TIMEOUT_S = 5.0                                                       # the installed-check; a hang means «missing»
_SCHEMES = ("http", "https")                                                 # what a window is ever opened on


class BrowserError(RuntimeError):
    """No window was opened: the address is not `http(s)`, or no browser could be started. Nothing was started."""


def _checked(url: str) -> str:
    """The address, when it is an `http` or `https` one with a host and no control character."""
    parts = urlsplit(url)                                                    # parsed, never fetched
    if parts.scheme.lower() not in _SCHEMES or not parts.netloc or any(ord(c) < 33 or c == "\x7f" for c in url):
        raise BrowserError(f"not an http or https address: {url!r}")         # refused: nothing starts
    return url                                                               # as given


def _chrome_installed() -> bool:
    """True when the Flatpak of the reference browser is installed; False when `flatpak` is missing, says no, or
    does not answer within the bound (it is then killed and waited for by `subprocess.run`)."""
    try:
        done = subprocess.run(_CHROME_INFO, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=_CHECK_TIMEOUT_S, check=False)  # read-only
    except (OSError, subprocess.TimeoutExpired):                             # no flatpak, or a hang
        return False                                                         # the names on the PATH then
    return done.returncode == 0                                              # installed


class Browser:
    """Opens windows; never fetches anything."""

    def open_window(self, url: str) -> None:
        """Open `url` in an app-mode window (`--app=<url>`, one argument) of the first Chrome found: the Flatpak,
        then `google-chrome`, `chromium`, `chromium-browser`; in the default browser when none of them starts.
        Returns at once; the browser is not waited for. The url carries the one-time code, never the secret. Also
        used for an artifact's link and an `http` address clicked.
        Raises `BrowserError` for an address that is not `http(s)` and when no browser can be started."""
        _checked(url)                                                        # before any process
        if _chrome_installed():                                              # the reference browser
            _started([*CHROME_APP, f"--app={url}"])                          # one argument each
        elif not _first_started([[name, f"--app={url}"] for name in _PATH_CHROMES]):  # none of the names started
            open_default(url)                                                # the person's default browser


def open_default(url: str) -> None:
    """Open `url` in the person's default browser (`xdg-open <url>`), started apart and reaped, never waited for.
    Raises `BrowserError` for an address that is not `http(s)` and when `xdg-open` cannot be started."""
    _started([*_DEFAULT_OPENER, _checked(url)])                              # checked before any process


def _first_started(lines: list[list[str]]) -> bool:
    """Start the first of `lines` that can be started; True when one was, False when each raised `OSError`."""
    for argv in lines:                                                       # in the list's order
        try:
            spawn(argv)                                                      # the process start looks the name up
        except OSError:                                                      # absent, or not runnable
            continue                                                         # the next name
        return True                                                          # started: the rest not tried
    return False                                                             # none could be started


def _started(argv: list[str]) -> None:
    """Start `argv` (`spawn`); `BrowserError` naming the program when it cannot be started."""
    try:
        spawn(argv)                                                          # apart and reaped
    except OSError as error:                                                 # `xdg-open` missing too
        raise BrowserError(f"no browser could be started: {argv[0]}: {error.strerror}") from error
