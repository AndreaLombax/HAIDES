"""The scene `log_file` (`--scene log_file`): the fake app's log written to a file too, so that a check or a person
can read, from outside the fake app's process, what the backend said and when; and a start «as left» to read.

- Every event the backend logs is kept in memory as `FakeLog` keeps it (the real log's own check refuses what it
  refuses) and also written as one JSON line in `<root>/events.jsonl`: `{"t": <wall ms>, "kind": …, <fields>}`, the
  instant from `time.time()` so that it can be set beside a page's own record (wall ms too). Made-up data only: the
  fake app logs nothing else.
- Its first line on standard output is `EVENTS <path of that file>`, before the fake app's `ADDRESS` line.
- When no scene before it kept a layout, it keeps one (`seed`): the first running background row of the list
  selected (`terminal_stream`'s stream row when the list is made at each read), the Session tab shown with the bar and
  the key menu, and the bar's width dragged to `BAR_WIDTH`, which differs from the sheet's rule at every window a
  check uses (`--bar-width`: 360 px from 1125 px wide).
"""
from __future__ import annotations

import json                                                                  # one line per event
import time                                                                  # the wall clock, in ms
from pathlib import Path                                                     # the fake app's folder

from tests.fakes.log import FakeLog                                          # in memory, the real check
from tests.fakes.scenes.terminal_stream import ROW as STREAM_ROW             # that scene's list is made at each read

FILE = "events.jsonl"                                                        # under the fake app's folder
BAR_WIDTH = 300                                                              # px: a kept width the sheet never gives


class FileLog(FakeLog):
    """`FakeLog`, and each event written as one JSON line to `path` with the wall instant in ms."""

    def __init__(self, path: Path):
        """Nothing logged; the file is made empty."""
        super().__init__()                                                   # the events in memory
        self.path = path                                                     # where each line goes
        path.write_text("", encoding="utf-8")                                # made, empty

    def event(self, kind: str, **fields: object) -> None:
        """Checked and kept as `FakeLog` does, then written as one line, at once."""
        super().event(kind, **fields)                                        # refused as the real log refuses
        line = {"t": round(time.time() * 1000, 1), "kind": kind, **fields}   # the instant first
        with open(self.path, "a", encoding="utf-8") as out:                  # appended
            out.write(json.dumps(line, default=str) + "\n")                  # one line, flushed at the close


def first_running(adapters) -> str:
    """The key of the first background row with a process in the fakes' list; `terminal_stream`'s stream row when
    the list is made at each read (empty until then)."""
    for entry in getattr(adapters.cli, "entries", None) or []:               # the list as the fake holds it
        if entry.get("kind") == "background" and entry.get("pid") and entry.get("id"):  # running, attachable
            return str(entry["id"])                                          # a background row's key is its id
    return STREAM_ROW                                                        # its stream row


def seed(adapters, tab: str = "session") -> None:
    """Keep a layout to start «as left» from, unless one is kept already: the first running row selected, `tab`
    shown, the bar and the key menu shown, the bar `BAR_WIDTH` wide; and the setting «Open on» at «as left», so that
    the start opens and attaches it (the default is the start card, which attaches nothing)."""
    adapters.store.settings = {**adapters.store.settings, "start": "as_left"}  # «Open on»: as left
    if adapters.store.layout:                                                # a scene before kept its own
        return                                                               # left as it is
    adapters.store.layout = {"selected": first_running(adapters), "tab": tab, "wings": ["bar", "menu"],  # as left
                             "widths": {"bar": BAR_WIDTH, "file": None, "shell": None}}  # a dragged bar


def prepare(adapters, root: Path) -> None:
    """The log written to `<root>/events.jsonl` too, its path said first; the kept layout, if none is."""
    path = root / FILE                                                       # the events' file
    adapters.log = FileLog(path)                                             # every use case logs through it
    print(f"EVENTS {path}", flush=True)                                      # before the address
    seed(adapters)                                                           # «as left», unless a scene kept one
