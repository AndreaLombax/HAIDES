"""The watcher's helper process: `FsWatch.start` runs it as

    <the app's own interpreter> -m ade.adapters._watch_helper [--max-dirs N] <root>…

Building a recursive watch walks the whole tree and holds the interpreter's lock while it does (17.8 s on a home
folder, 0.6–1.2 s on a project, measured on 20 Nov; a worker thread does not help), so it is built here, in a
process of its own, never on the backend's loop. The only importer of `watchfiles` beside `fs_watch` (guard).

It counts the directories under the roots first (each once, no link followed), stopping past the bound
(`model.settings.WATCH_MAX_DIRS` unless `--max-dirs` says another); over it, the tree is not watched (a home folder,
the root). Its output is one JSON line each: `{"unavailable": "<why>"}` and the end; or `{"ready": true}`, then one
line per debounced batch, a list of `[change, path]` pairs as the backend gives them (1 added, 2 modified,
3 deleted). It ends when its standard input closes (the backend closed the stream, or ended), on SIGTERM, and when
its output can no longer be written: it never outlives the backend.
"""
from __future__ import annotations

import json                                                                  # one line per answer
import os                                                                    # the directory count
import sys                                                                   # the pipes, the arguments, the exit code
import threading                                                             # the stop flag the Rust loop reads
from typing import Sequence                                                  # the roots

from watchfiles._rust_notify import RustNotify                               # the backend `awatch` wraps (pinned 1.3.0)

from ade.model.settings import WATCH_DEBOUNCE_MS, WATCH_MAX_DIRS             # the quiet period; the bound

_MAX_BATCH_MS, _TIMEOUT_MS = 1600, 1000                                       # a steady stream still comes this often; a
                                                                             # quiet watch returns this often, to re-check


def _over_bound(roots: Sequence[str], bound: int) -> str | None:
    """The root under which the count of directories passed `bound` (the roots themselves counted, a root inside
    another counted once with it, no link followed, an unreadable folder counted but not entered), or None."""
    kept = [r for r in roots if not any(r != o and r.startswith(o.rstrip("/") + "/") for o in roots)]  # outermost
    seen = 0                                                                 # directories counted so far
    for root in kept:                                                        # each tree
        stack = [root]                                                       # to visit
        while stack:                                                         # depth first
            folder = stack.pop()                                             # one directory
            seen += 1                                                        # counted
            if seen > bound:                                                 # past the bound: stop at once
                return root                                                  # the tree that passed it
            try:
                with os.scandir(folder) as entries:                          # its entries
                    stack.extend(e.path for e in entries if e.is_dir(follow_symlinks=False))  # its folders
            except OSError:                                                  # unreadable, or gone meanwhile
                continue                                                     # counted, not entered
    return None                                                              # within the bound


def _say(value: object) -> None:
    """One JSON line on standard output, at once."""
    sys.stdout.write(json.dumps(value) + "\n")                               # ASCII: a path's odd bytes escaped
    sys.stdout.flush()                                                       # the backend reads it now


def _stop_when_input_closes(stop: threading.Event) -> None:
    """Read standard input until it closes, then set the stop flag (the backend closed the stream or ended)."""
    try:
        while sys.stdin.buffer.read(4096):                                   # nothing is ever sent: only the end
            pass                                                             # ignored
    finally:                                                                 # closed, or unreadable
        stop.set()                                                           # the watch loop returns within a step


def _arguments(argv: Sequence[str]) -> tuple[int, list[str]]:
    """The bound and the roots: `[--max-dirs N] <root>…`."""
    if len(argv) >= 2 and argv[0] == "--max-dirs":                           # a bound given (the tests' small one)
        return int(argv[1]), list(argv[2:])                                  # it, and the roots
    return WATCH_MAX_DIRS, list(argv)                                        # the default bound


def _watch(notify: RustNotify, stop: threading.Event) -> int:
    """Print each debounced batch until stopped; the exit code."""
    while True:                                                              # one blocking watch per turn
        raw = notify.watch(_MAX_BATCH_MS, WATCH_DEBOUNCE_MS, _TIMEOUT_MS, stop)  # returns within a step of the flag
        if raw == "stop":                                                    # the input closed
            return 0                                                         # a clean end
        if raw == "signal":                                                  # interrupted
            _say({"unavailable": "the watcher was interrupted by a signal"})  # said, not hidden
            return 1                                                         # ended
        if raw != "timeout":                                                 # a batch (a timeout: look again)
            _say([[int(change), path] for change, path in raw])              # the pairs as the backend gives them


def main(argv: Sequence[str]) -> int:
    """Count, build, say ready, watch; the exit code."""
    bound, roots = _arguments(argv)                                          # what to watch
    if not roots:                                                            # nothing asked for
        _say({"unavailable": "no folder to watch"})                          # said
        return 0                                                             # ended
    passed = _over_bound(roots, bound)                                       # counted first
    if passed is not None:                                                   # too many folders (a home, the root)
        _say({"unavailable": f"more than {bound:,} folders under {passed}: not watched"})
        return 0                                                             # ended
    try:                                                                     # recursive; every error raised: with
        notify = RustNotify(roots, False, False, 300, True, False)           # True, 1.3.0 ignores a missing root too
    except Exception as error:                                               # a missing root, the watch limit
        _say({"unavailable": f"the watcher cannot start on {roots}: {error}"})
        return 0                                                             # ended
    stop = threading.Event()                                                 # read by the Rust loop at each step
    threading.Thread(target=_stop_when_input_closes, args=(stop,), daemon=True).start()  # the backend's end
    try:
        _say({"ready": True})                                                # watching from now on
        return _watch(notify, stop)                                          # until stopped
    except BrokenPipeError:                                                  # the backend stopped reading
        return 0                                                             # nobody to tell
    except Exception as error:                                               # the backend failed while watching
        _say({"unavailable": f"the watcher stopped: {error}"})               # said, then ended
        return 1                                                             # ended
    finally:
        notify.close()                                                       # the watches released


if __name__ == "__main__":                                                   # `python -m ade.adapters._watch_helper`
    try:
        sys.exit(main(sys.argv[1:]))                                         # its exit code
    except BrokenPipeError:                                                  # the backend went while it spoke
        sys.exit(0)                                                          # nobody to tell
