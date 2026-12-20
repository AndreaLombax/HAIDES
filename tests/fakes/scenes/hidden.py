"""The scene `hidden` (`--scene hidden`): sessions the person hid, in the history of the new-session panel and
in the filter's results. Every row is in `FOLDER`, every name, id and line made up.

- `LISTED` and `OTHER`: listed background rows, not running.
- `HELD`: a background session the person hid while Claude Code lists it (stopped, `done`): hidden and held.
- `GONE_1` … `GONE_6`: conversations hidden and no longer listed, one every hour back from the app's start, each with
  a first prompt in its transcript (`GONE_1`'s longer than 80 characters).

The record is what the last run wrote (under no folder: the start takes its own), as `record.json` would hold it; the
instants are the app's own clock's (the real one: the fake app runs on it). The list is read every second.
"""
from __future__ import annotations

import json                                                                  # transcript lines
import time                                                                  # the record's instants
from pathlib import Path                                                     # the app's folder

from ade.model.record import HIDDEN, OPEN, Entry, Record                     # what the last run wrote
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list

HOME = "/home/user"                                                          # the fake app's home (FIXTURE_HOME)
FOLDER = f"{HOME}/garden"                                                    # every row's folder
T = 1794980000000                                                            # a made-up start, milliseconds
LISTED, OTHER, HELD = "000000e1", "000000e2", "000000e3"                     # short ids
GONE = [f"0000000{n}" for n in range(1, 7)]                                  # six hidden, unlisted
LONG_PROMPT = "made-up first question about the garden's watering schedule, the soil and every plant in the beds"


def sid(short: str) -> str:
    """A made-up conversation id of a short id."""
    return f"00000000-0000-4000-8000-{int(short, 16):012x}"                  # unique per short id


def background(key: str, start: int, state: str = "done") -> dict:
    """A listed background entry with no process, in the recorded shape."""
    return {"id": key, "cwd": FOLDER, "kind": "background", "startedAt": T + 1000 * start, "sessionId": sid(key),
            "name": f"made-up {key}", "status": "idle", "state": state}      # listed, not running


def entry(key: str, start: int, state: str, hidden_at: "float | None", held: bool = False) -> Entry:
    """An entry as the last run wrote it."""
    return Entry(session_id=sid(key), id=key, pid=None, kind="background", name=f"made-up hidden {key}", label=None,
                 cwd=FOLDER, first_started_at=T + 1000 * start, last_listed=time.time() - 30, state=state,
                 hidden_at=hidden_at, held=held)                             # its last listed values


def prepare(adapters, root: Path) -> None:
    """The listed rows, the record with the hidden ones, their transcripts, a read every second."""
    now = time.time()                                                        # the app's clock: the real one
    adapters.cli = FakeClaudeCli(entries=[background(LISTED, 900), background(OTHER, 800), background(HELD, 700)])
    entries = {sid(LISTED): entry(LISTED, 900, OPEN, None), sid(OTHER): entry(OTHER, 800, OPEN, None),
               sid(HELD): entry(HELD, 700, HIDDEN, now - 60, held=True)}    # hidden a minute ago, still listed
    for n, key in enumerate(GONE, 1):                                        # one an hour back
        entries[sid(key)] = entry(key, 100 + n, HIDDEN, now - 3600 * n)      # hidden, no longer listed
        words = LONG_PROMPT if n == 1 else f"made-up first prompt of {key}"  # its first prompt
        line = {"type": "user", "message": {"role": "user", "content": words}}
        adapters.transcripts.write(sid(key), json.dumps(line).encode() + b"\n", project="-home-user-garden")
    adapters.record.record = Record(None, entries)                           # as the last run wrote it
    adapters.fs.add_dir(FOLDER)                                              # the folder exists
    adapters.store.settings = {"poll_visible_s": 1.0}                        # a push every second
