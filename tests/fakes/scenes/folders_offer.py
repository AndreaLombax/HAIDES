"""The scene `folders_offer` (`--scene folders_offer`): eight own sessions in four folders, for the folders the
filter's line offers. Every name, id and path is made up.

- `WORK_API` (`~/work/api`): three rows, `PINNED` pinned among them; `PLAY_API` (`~/play/api`): one row: two folders
  of one name, each written with its parent.
- `LONG` (`~/` + `LONG_NAME`, forty characters): two rows; the label cut with `…`, its count whole.
- `CAFE` (`~/café crème`, a space and an accent): two rows, `ASLEEP` among them: recorded open by the last run, no
  longer listed, drawn asleep and counted.

The offer, most sessions first then by label: `work/api · 3`, `café crème · 2`, `<LONG_NAME> · 2`, `play/api · 1`.
`prepare_many` (the scene `folders_many`) lists one row in each of eight folders instead: six lines and
the line `2 more folders`. The record is what the last run wrote; the list is read every second.
"""
from __future__ import annotations

import time                                                                  # the record's instants
from pathlib import Path                                                     # the app's folder

from ade.model.record import OPEN, Entry, Record                             # what the last run wrote
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list

HOME = "/home/user"                                                          # the fake app's home (FIXTURE_HOME)
LONG_NAME = "made-up-folder-whose-name-is-forty-chars"                       # forty characters
WORK_API, PLAY_API = f"{HOME}/work/api", f"{HOME}/play/api"                  # one name, two parents
LONG, CAFE = f"{HOME}/{LONG_NAME}", f"{HOME}/café crème"                     # a long name; a space and an accent
T = 1795100000000                                                            # a made-up start, milliseconds
ROWS = (("000000a1", WORK_API), ("000000a2", CAFE), ("000000a3", WORK_API), ("000000a4", LONG),
        ("000000a5", PLAY_API), ("000000a6", LONG), ("000000a7", WORK_API))  # listed: key, folder
ASLEEP = "000000a8"                                                          # in `CAFE`, recorded, not listed
PINNED = "000000a3"                                                          # on top of the list
MANY = tuple(f"{HOME}/made-up-place-{n}" for n in range(1, 9))               # eight folders, one row each
OFFER = [("work/api", "3 sessions"), ("café crème", "2 sessions"), (LONG_NAME, "2 sessions"),
         ("play/api", "1 session")]                                          # as the offer writes it


def sid(short: str) -> str:
    """A made-up conversation id of a short id."""
    return f"00000000-0000-4000-8000-{int(short, 16):012x}"                  # unique per short id


def background(key: str, cwd: str) -> dict:
    """A listed background entry with no process, in the recorded shape."""
    return {"id": key, "cwd": cwd, "kind": "background", "startedAt": T + int(key, 16), "sessionId": sid(key),
            "name": f"made-up {key}", "status": "idle", "state": "done"}     # listed, not running


def entry(key: str, cwd: str, pinned: "float | None" = None) -> Entry:
    """An open entry as the last run wrote it."""
    return Entry(session_id=sid(key), id=key, pid=None, kind="background", name=f"made-up {key}", label=None,
                 cwd=cwd, first_started_at=T + int(key, 16), last_listed=time.time() - 30, state=OPEN,
                 pinned_at=pinned)                                           # its last listed values


def _prepare(adapters, rows, asleep) -> None:
    """`rows` listed and recorded, `asleep` recorded only; their folders on the fake disk; a read every second."""
    adapters.cli = FakeClaudeCli(entries=[background(key, cwd) for key, cwd in rows])  # the list
    pins = {PINNED: time.time() - 60}                                        # pinned a minute ago
    entries = {sid(key): entry(key, cwd, pins.get(key)) for key, cwd in (*rows, *asleep)}  # every own row
    adapters.record.record = Record(None, entries)                           # as the last run wrote it
    for _, cwd in (*rows, *asleep):                                          # every folder exists
        adapters.fs.add_dir(cwd)                                             # on the fake disk
    adapters.store.settings = {"poll_visible_s": 1.0}                        # a push every second


def prepare(adapters, root: Path) -> None:
    """Eight own rows in four folders, one pinned, one asleep."""
    _prepare(adapters, ROWS, ((ASLEEP, CAFE),))                              # seven listed, one asleep


def prepare_many(adapters, root: Path) -> None:
    """One own row in each of eight folders."""
    _prepare(adapters, tuple((f"000000b{n}", cwd) for n, cwd in enumerate(MANY, 1)), ())  # eight listed
