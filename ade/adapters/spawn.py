"""The one way an adapter starts a program apart from the backend's signals and streams, reaped by a daemon thread
whenever it ends, so that no zombie is left: `spawn` never waits for it (`adapters/browser` for a window,
`adapters/file_manager` for a folder); `start` hands the process back, for a caller that also waits a bounded while
for its answer beside the reaper (`adapters/default_app` for a file)."""
from __future__ import annotations

import subprocess                                                            # the child's process
import threading                                                             # its reaper

REAPER_NAME = "ade-browser-reaper"                                           # the threads that wait for the children


def spawn(argv: list[str]) -> None:
    """Start `argv` apart from the backend's signals and streams; a daemon thread reaps it whenever it ends.
    Raises `OSError` when the program cannot be started."""
    start(argv)                                                              # the one start; never waited for here


def start(argv: list[str]) -> subprocess.Popen:
    """Start `argv` as `spawn` does and hand the process back: a caller may wait for it a bounded while (the reaper
    waits all the same). Raises `OSError` when the program cannot be started."""
    proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, start_new_session=True)  # apart from our signals
    threading.Thread(target=proc.wait, name=REAPER_NAME, daemon=True).start()  # reaped whenever it ends
    return proc                                                              # for a bounded wait of its caller's
