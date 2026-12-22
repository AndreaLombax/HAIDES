"""The second host's default program for a file: `open <absolute path>`, started apart (`adapters/spawn.start`), its
answer waited for at most the first host's bound; never a shell line.

The first host's refusals hold (a folder, which an application bundle is; a special file; a program that is not
text), and the second host adds its own launchers: a file that the system would run, install, mount or follow
instead of showing (`.command`, `.terminal`, `.pkg`, `.dmg`, `.webloc` and the like, `LAUNCHERS`). A text file with
an execute bit is opened with `open -t`, in the default text editor: the system would run an extensionless script
in a terminal. The program is named by its full path.
"""
from __future__ import annotations

import os                                                                    # the execute bit
from pathlib import Path                                                     # what is opened

from ade.adapters.default_app import PROGRAM, DefaultApp, DefaultAppError, _answer, refusal  # the first host's
from ade.adapters.macos.browser import OPENER                                # the system's opener
from ade.adapters.spawn import start                                         # started apart, reaped, handed back

LAUNCHERS = frozenset({".command", ".tool", ".terminal", ".app", ".workflow", ".action", ".scpt", ".scptd",  # run
                       ".pkg", ".mpkg", ".dmg", ".mobileconfig", ".prefpane", ".saver", ".jar",  # installed, mounted
                       ".webloc", ".inetloc", ".fileloc", ".url", ".shortcut", ".desktop"})  # followed elsewhere
_ANY_EXECUTE = 0o111                                                         # the execute bit of owner, group, others


class MacDefaultApp(DefaultApp):
    """`DefaultApp`, over the system's `open`: one plain file, or a text file that can run, in its program."""

    def open(self, path: Path) -> None:
        """Open the absolute `path` with `open` (`open -t` for a text file that can run), its answer waited for at
        most the bound. Raises `DefaultAppError` with one reason when the path may not be opened, when `open`
        cannot be started, or when it answers a code other than 0 within the bound."""
        reason = refusal(path) or (PROGRAM if path.suffix.lower() in LAUNCHERS else "")  # the first host's, then ours
        if reason:                                                           # not a file to open
            raise DefaultAppError(reason)                                    # nothing starts
        try:
            editor = ["-t"] if os.stat(path).st_mode & _ANY_EXECUTE else []  # text that can run: never run
        except OSError as error:                                             # gone since the refusals' look
            raise DefaultAppError(error.strerror or str(error)) from error   # said in the system's words
        try:
            proc = start([OPENER, *editor, str(path)])                       # no shell
        except OSError as error:                                             # `open` not runnable
            raise DefaultAppError(f"no default program could be started: {OPENER}: {error.strerror}") from error
        code = _answer(proc)                                                 # its end, or 0 at the bound
        if code:                                                             # it said nothing opened
            raise DefaultAppError(unopened(code))                            # in words carrying the code


def unopened(code: int) -> str:
    """The words of an `open` that answered `code`."""
    return f"no program opened it: {OPENER} answered {code}"                 # `open` gives no meaning per code
