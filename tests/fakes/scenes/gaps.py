"""The scene `gaps` (`--scene gaps`): two rows the bar cuts, on the guide's checkout of the scene
`diff` (its git table, its files, its session's edits), so that one of them has counts.

- `LONG_NAME`: a session whose name runs on past the width of the bar (its folder short, no counts).
- `LONG_WHERE`: a session with a short name, running in a made-up folder under the guide's checkout whose name runs
  past the bar, so that its second line (`~/guide/… · working`) is cut before its counts; its conversation is the
  guide's, whose edits give the counts (`+80,-48`, as the guide's row of the scene `diff`).
- `SHORT`: a third row that nothing cuts.

Every name and path is made up; the entries are in the recorded shape (Claude Code 2.1.322).
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.scenes import diff                                          # the guide's checkout and its session

LONG_NAME, LONG_WHERE, SHORT = "00000061", "00000062", "00000063"            # the rows' keys
DEEP = f"{diff.GUIDE}/made-up-a-folder-under-the-guide-whose-name-runs-on-past-the-bar"  # the long second line's
BOOKS = "/home/user/books"                                                   # the other two rows' folder (no checkout)
NAME = "a made-up session whose name runs on well past the width of the bar, and on"  # the long first line


def _entry(key: str, name: str, cwd: str, sid: str, started: int) -> dict:
    """A running background entry in the recorded shape."""
    return {"pid": 6100 + started, "id": key, "cwd": cwd, "kind": "background",
            "startedAt": 1794900000000 + 1000 * started, "sessionId": sid, "name": name,
            "status": "busy", "state": "working"}                            # working: a green dot


def entries() -> list[dict]:
    """The three rows, newest first: the long name, the long second line, the short one."""
    return [_entry(LONG_NAME, NAME, BOOKS, "00000000-0000-4000-8000-000000000061", 3),  # cut first line, no counts
            _entry(LONG_WHERE, "made-up long folder", DEEP, diff.SESSION, 2),  # cut second line, the guide's edits
            _entry(SHORT, "made-up short", BOOKS, "00000000-0000-4000-8000-000000000063", 1)]  # nothing cut


def prepare(adapters, root: Path) -> None:
    """The guide's checkout (the scene `diff`), the deep folder on its disk, the three rows."""
    diff.prepare(adapters, root)                                             # the git table, the files, the edits
    adapters.fs.add_dir(DEEP)                                                # the long folder exists
    adapters.fs.add_dir(BOOKS)                                               # the other two rows' folder
    adapters.cli.entries = entries()                                         # what every read of the list says
